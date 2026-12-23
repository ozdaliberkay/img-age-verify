"""TCP socket networking module for Battleship (Server / Client)."""

from __future__ import annotations

import contextlib
import json
import socket
import threading
from collections.abc import Callable


def get_local_ip() -> str:
    """Return the machine's best-effort LAN IP address, or 127.0.0.1."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe_ip = socket.inet_ntoa(bytes((8, 8, 8, 8)))
        sock.connect((probe_ip, 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


class NetworkManager:
    """Manages a single TCP peer connection as either server or client."""

    def __init__(
        self,
        on_connected: Callable[[str], None],
        on_message: Callable[[dict], None],
        on_disconnected: Callable[[str], None],
        on_log: Callable[[str], None],
    ) -> None:
        self.on_connected = on_connected
        self.on_message = on_message
        self.on_disconnected = on_disconnected
        self.on_log = on_log

        self._server_sock: socket.socket | None = None
        self._conn_sock: socket.socket | None = None
        self._running = False
        self._lock = threading.Lock()
        self.role: str | None = None  # "server" or "client"

    @property
    def is_connected(self) -> bool:
        with self._lock:
            return self._conn_sock is not None

    @property
    def is_active(self) -> bool:
        return self._running

    def start_server(self, host: str, port: int) -> None:
        self.stop(silent=True)
        self.role = "server"
        self._running = True

        def _accept_loop() -> None:
            try:
                srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                srv.bind((host, port))
                srv.listen(1)
                srv.settimeout(0.5)
                with self._lock:
                    self._server_sock = srv

                self.on_log("Server is opened!")
                self.on_log("Waiting for your enemy...")

                while self._running:
                    try:
                        conn, addr = srv.accept()
                        with self._lock:
                            self._conn_sock = conn
                        peer_str = f"/{addr[0]}:{addr[1]}"
                        self.on_log(f"Enemy {peer_str} wants to destroy your ships!")
                        self.on_connected(peer_str)
                        self._recv_loop(conn)
                        break
                    except TimeoutError:
                        continue
            except OSError as exc:
                if self._running:
                    self.on_log(f"Server error: {exc}")
                    self.on_disconnected(str(exc))
            finally:
                self._close_sockets()

        threading.Thread(target=_accept_loop, daemon=True).start()

    def connect_client(self, host: str, port: int) -> None:
        self.stop(silent=True)
        self.role = "client"
        self._running = True

        def _connect_and_recv() -> None:
            try:
                self.on_log(f"Connecting to {host}:{port}...")
                conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                conn.settimeout(5.0)
                conn.connect((host, port))
                conn.settimeout(None)
                with self._lock:
                    self._conn_sock = conn
                peer_str = f"/{host}:{port}"
                self.on_log(f"Connected to server {peer_str}!")
                self.on_connected(peer_str)
                self._recv_loop(conn)
            except OSError as exc:
                if self._running:
                    self.on_log(f"Connection failed: {exc}")
                    self.on_disconnected(str(exc))
            finally:
                self._close_sockets()

        threading.Thread(target=_connect_and_recv, daemon=True).start()

    def _recv_loop(self, conn: socket.socket) -> None:
        buffer = ""
        try:
            while self._running:
                data = conn.recv(4096)
                if not data:
                    break
                buffer = self._consume_lines(buffer + data.decode("utf-8", errors="replace"))
        except OSError:
            pass
        finally:
            if self._running:
                self._running = False
                self.on_disconnected("Connection closed by peer.")

    def _consume_lines(self, buffer: str) -> str:
        while "\n" in buffer:
            line, buffer = buffer.split("\n", 1)
            self._dispatch_line(line.strip())
        return buffer

    def _dispatch_line(self, line: str) -> None:
        if not line:
            return
        try:
            self.on_message(json.loads(line))
        except json.JSONDecodeError:
            return

    def send(self, payload: dict) -> bool:
        with self._lock:
            conn = self._conn_sock
        if conn is None:
            return False
        try:
            raw = (json.dumps(payload) + "\n").encode("utf-8")
            conn.sendall(raw)
            return True
        except OSError as exc:
            self.on_log(f"Send error: {exc}")
            return False

    def stop(self, silent: bool = False) -> None:
        was_running = self._running
        self._running = False
        self._close_sockets()
        if was_running and not silent:
            self.on_log("Connection stopped.")

    def _close_sockets(self) -> None:
        with self._lock:
            if self._conn_sock is not None:
                with contextlib.suppress(OSError):
                    self._conn_sock.shutdown(socket.SHUT_RDWR)
                with contextlib.suppress(OSError):
                    self._conn_sock.close()
                self._conn_sock = None

            if self._server_sock is not None:
                with contextlib.suppress(OSError):
                    self._server_sock.close()
                self._server_sock = None
