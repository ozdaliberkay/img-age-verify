"""
Çoklu kullanıcı modu için soket (TCP) katmanı.

Mimari: Sunucu (host) yetkili taraftır.
    - Oyunu kuran oyuncu "host" olur ve 1. fareyi oynatır.
    - Diğer oyuncu host'un IP adresine bağlanır ve 2. fareyi oynatır.
    - İstemci sadece hamle isteği gönderir; hamleyi host uygular,
      güncel durumu her iki tarafa yayınlar. Böylece iki ekran hep aynıdır.

Mesajlar satır sonu ile ayrılmış JSON nesneleridir:
    istemci -> host : {"type": "move", "dir": "UP"}
    host -> istemci : {"type": "state", "players": {...}, "winner": null}
"""

import contextlib
import json
import queue
import socket
import threading

from maze import Maze, Mouse

DEFAULT_PORT = 5555


class NetGame:
    """İki farenin aynı labirentte yarıştığı oyun durumu."""

    def __init__(self, maze=None):
        self.maze = maze or Maze()
        self.mice = {1: Mouse(self.maze, 1), 2: Mouse(self.maze, 2)}
        self.winner = None

    def reset(self):
        for m in self.mice.values():
            m.reset()
        self.winner = None

    def apply_move(self, player_id, direction):
        if self.winner is not None:
            return False
        moved = self.mice[player_id].move(direction)
        if self.mice[player_id].found_cheese:
            self.winner = player_id
        return moved

    def to_dict(self):
        return {
            "type": "state",
            "players": {
                str(pid): {"pos": list(m.pos), "moves": m.moves}
                for pid, m in self.mice.items()
            },
            "winner": self.winner,
        }

    def load_dict(self, data):
        for pid, info in data["players"].items():
            mouse = self.mice[int(pid)]
            mouse.pos = tuple(info["pos"])
            mouse.moves = info["moves"]
        self.winner = data["winner"]


class Connection:
    """Bir TCP soketini JSON mesajlarıyla kullanmayı kolaylaştırır.
    Gelen mesajlar arka planda okunur ve `inbox` kuyruğuna konur, böylece
    oyun döngüsü (pygame) hiç bloklanmaz."""

    def __init__(self, sock):
        self.sock = sock
        self.inbox = queue.Queue()
        self.alive = True
        self._lock = threading.Lock()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        buffer = b""
        try:
            while self.alive:
                chunk = self.sock.recv(4096)
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    if line.strip():
                        self.inbox.put(json.loads(line.decode("utf-8")))
        except (OSError, ValueError):
            pass
        self.alive = False
        self.inbox.put({"type": "disconnect"})

    def send(self, message):
        data = (json.dumps(message) + "\n").encode("utf-8")
        try:
            with self._lock:
                self.sock.sendall(data)
        except OSError:
            self.alive = False

    def messages(self):
        """Kuyrukta bekleyen tüm mesajları döndürür (beklemeden)."""
        items = []
        while True:
            try:
                items.append(self.inbox.get_nowait())
            except queue.Empty:
                return items

    def close(self):
        self.alive = False
        with contextlib.suppress(OSError):
            self.sock.shutdown(socket.SHUT_RDWR)
        self.sock.close()


class Host:
    """Sunucu: portu dinler, arka planda tek bir rakibin bağlanmasını bekler."""

    def __init__(self, port=DEFAULT_PORT, bind="0.0.0.0"):  # noqa: S104  # nosec B104
        # LAN homework: listen on all IPv4 interfaces so a peer can use the advertised local IP.
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind((bind, port))
        self.server.listen(1)
        self.port = self.server.getsockname()[1]
        self.connection = None
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        try:
            sock, _ = self.server.accept()
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.connection = Connection(sock)
        except OSError:
            pass

    def close(self):
        if self.connection:
            self.connection.close()
        self.server.close()


def connect(ip, port=DEFAULT_PORT, timeout=5):
    sock = socket.create_connection((ip, port), timeout=timeout)
    sock.settimeout(None)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    return Connection(sock)


def local_ip():
    """Aynı ağdaki rakibin bağlanacağı IP adresini bulur."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe_ip = socket.inet_ntoa(bytes((10, 255, 255, 255)))
        s.connect((probe_ip, 1))   # paket gönderilmez, sadece arayüz seçilir
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()
