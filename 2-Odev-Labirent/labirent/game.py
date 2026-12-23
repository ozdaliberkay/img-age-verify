"""
Labirent - Fare peyniri bulsun (Yazılım Sınama dersi ödevi)

Çalıştırma:  python game.py
Gereksinim:  pip install pygame

Oyun Modları
    1) Kullanıcı peyniri bulsun        (ok tuşları / WASD)
    2) Bilgisayar bulsun - Hafıza (0/1) (kendi yazdığımız algoritma)
    3) Bilgisayar bulsun - Q-Learning  (reinforcement learning)
    4) Çoklu kullanıcı - Oyun kur      (host, 1. fare)
    5) Çoklu kullanıcı - Oyuna bağlan  (istemci, 2. fare)

Tüm modlarda hamle sayısı tutulur ve ekranda gösterilir (Hamle Modu).
"""

import math
import sys
import time

import pygame
from agents import MemoryAgent, QLearningAgent
from maze import Maze, Mouse
from network import DEFAULT_PORT, Host, NetGame, connect, local_ip

CELL = 40
HUD = 86

# Renkler
BRICK = (196, 72, 40)
MORTAR = (150, 50, 30)
PATH = (196, 196, 196)
VISITED = (150, 200, 240)
BG = (30, 34, 42)
WHITE = (245, 245, 245)
YELLOW = (250, 215, 80)
GREEN = (60, 200, 90)
RED = (230, 80, 70)
BLUE = (70, 120, 230)
GREY = (140, 140, 150)

KEYS = {
    pygame.K_UP: "UP", pygame.K_w: "UP",
    pygame.K_DOWN: "DOWN", pygame.K_s: "DOWN",
    pygame.K_LEFT: "LEFT", pygame.K_a: "LEFT",
    pygame.K_RIGHT: "RIGHT", pygame.K_d: "RIGHT",
}

MENU_ITEMS = [
    "1) Kullanıcı peyniri bulsun",
    "2) Bilgisayar bulsun - Hafıza (0/1) algoritması",
    "3) Bilgisayar bulsun - Reinforcement Learning",
    "4) Çoklu kullanıcı - Oyun kur (host)",
    "5) Çoklu kullanıcı - Oyuna bağlan",
]


def font(size, bold=False):
    return pygame.font.SysFont("dejavusans,arial,liberationsans", size, bold=bold)


# ----------------------------------------------------------------------
# Çizim yardımcıları
# ----------------------------------------------------------------------
def draw_brick(surface, rect):
    pygame.draw.rect(surface, BRICK, rect)
    h = rect.height // 4
    for i in range(4):
        y = rect.y + i * h
        pygame.draw.line(surface, MORTAR, (rect.x, y), (rect.right, y), 1)
        offset = 0 if i % 2 == 0 else rect.width // 2
        for x in range(rect.x + offset, rect.right, rect.width):
            pygame.draw.line(surface, MORTAR, (x, y), (x, y + h), 1)


def draw_cheese(surface, center):
    cx, cy = center
    s = CELL // 2 - 5
    points = [(cx - s, cy + s * 0.6), (cx + s, cy + s * 0.6), (cx + s, cy - s * 0.2), (cx - s, cy - s * 0.6)]
    pygame.draw.polygon(surface, YELLOW, points)
    pygame.draw.polygon(surface, (180, 140, 30), points, 2)
    for dx, dy, r in ((-6, 3, 3), (5, 5, 2), (4, -3, 2)):
        pygame.draw.circle(surface, (215, 170, 40), (cx + dx, cy + dy), r)


def draw_mouse(surface, center, color, facing="RIGHT"):
    cx, cy = center
    angle = {"RIGHT": 0, "DOWN": 90, "LEFT": 180, "UP": 270}[facing]
    a = math.radians(angle)
    fx, fy = math.cos(a), math.sin(a)
    # kuyruk
    tail_start = (cx - fx * 10, cy - fy * 10)
    tail_end = (cx - fx * 18 - fy * 4, cy - fy * 18 + fx * 4)
    pygame.draw.line(surface, (60, 60, 60), tail_start, tail_end, 2)
    # gövde
    pygame.draw.circle(surface, color, (cx - fx * 2, cy - fy * 2), 10)
    pygame.draw.circle(surface, color, (cx + fx * 7, cy + fy * 7), 7)
    # kulaklar
    for side in (-1, 1):
        ex = cx + fx * 4 - fy * 7 * side
        ey = cy + fy * 4 + fx * 7 * side
        pygame.draw.circle(surface, (230, 160, 170), (ex, ey), 4)
    # göz ve burun
    pygame.draw.circle(surface, WHITE, (cx + fx * 9 - fy * 3, cy + fy * 9 + fx * 3), 2)
    pygame.draw.circle(surface, (240, 120, 140), (cx + fx * 14, cy + fy * 14), 2)


# ----------------------------------------------------------------------
class App:
    def __init__(self, maze=None):
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption("Labirent - Fare ve Peynir")
        self.maze = maze or Maze()
        self.width = self.maze.width * CELL
        self.height = self.maze.height * CELL + HUD
        self.screen = pygame.display.set_mode((self.width, self.height))
        self.clock = pygame.time.Clock()
        self.f_big = font(30, True)
        self.f_mid = font(18, True)
        self.f_small = font(14)
        self.f_tiny = font(11)
        self.state = "menu"
        self.menu_index = 0
        self.message = ""
        self.ip_text = "127.0.0.1"
        self.host = None
        self.conn = None
        self.ai_delay = 0.12          # saniye / hamle (+ ve - ile değişir)
        self.show_memory = False      # kutulardaki 0/1 sayıları (H ile açılır)
        self.mode = 0
        self.facing = {1: "RIGHT", 2: "RIGHT"}
        self.start_time = 0.0
        self.end_time = None
        self.last_ai = 0.0
        self.mouse = None
        self.agent = None
        self.plan = []
        self.rl = None
        self.net = None
        self.player_id = 1

    # ---------------------------------------------------------------- modlar
    def start_mode(self, index):
        self.close_network()
        self.mode = index
        self.message = ""
        self.facing = {1: "RIGHT", 2: "RIGHT"}
        self.start_time = time.time()
        self.end_time = None
        self.last_ai = time.time()
        if index in (0, 1, 2):
            self.mouse = Mouse(self.maze, 1)
            self.agent = None
            self.plan = []
            if index == 1:
                self.agent = MemoryAgent(self.maze, self.mouse)
            elif index == 2:
                t = time.time()
                rl = QLearningAgent(self.maze)
                rl.train(episodes=500)
                self.rl = rl
                self.plan = rl.greedy_path()
                self.message = f"{len(rl.episode_steps)} bölüm eğitildi ({time.time() - t:.2f} sn)"
            self.state = "play"
        elif index == 3:
            try:
                self.host = Host(DEFAULT_PORT)
            except OSError as exc:
                self.message = f"Port açılamadı: {exc}"
                self.state = "menu"
                return
            self.net = NetGame(self.maze)
            self.player_id = 1
            self.state = "wait"
        elif index == 4:
            self.state = "ip"

    def close_network(self):
        if self.conn:
            self.conn.close()
        if self.host:
            self.host.close()
        self.conn = None
        self.host = None

    def restart(self):
        if self.state in ("play", "won"):
            self.start_mode(self.mode)
        elif self.state == "net" and self.player_id == 1:
            self.net.reset()
            self.conn.send(self.net.to_dict())

    # ---------------------------------------------------------------- olaylar
    def handle_key(self, key):
        if key == pygame.K_ESCAPE:
            return self._handle_escape()
        if self.state == "menu":
            return self._handle_menu_key(key)
        if self.state == "ip":
            return self._handle_ip_key(key)
        return self._handle_play_key(key)

    def _handle_escape(self):
        if self.state == "menu":
            return False
        self.close_network()
        self.state = "menu"
        return True

    def _handle_menu_key(self, key):
        if key in (pygame.K_UP, pygame.K_w):
            self.menu_index = (self.menu_index - 1) % len(MENU_ITEMS)
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.menu_index = (self.menu_index + 1) % len(MENU_ITEMS)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.start_mode(self.menu_index)
        elif pygame.K_1 <= key <= pygame.K_5:
            self.menu_index = key - pygame.K_1
            self.start_mode(self.menu_index)
        return True

    def _handle_ip_key(self, key):
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            try:
                self.conn = connect(self.ip_text.strip(), DEFAULT_PORT)
                self.net = NetGame(self.maze)
                self.player_id = 2
                self.state = "net"
            except OSError as exc:
                self.message = f"Bağlanılamadı: {exc}"
        elif key == pygame.K_BACKSPACE:
            self.ip_text = self.ip_text[:-1]
        return True

    def _handle_play_key(self, key):
        if key == pygame.K_r:
            self.restart()
        elif key in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS):
            self.ai_delay = max(0.01, self.ai_delay / 1.5)
        elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.ai_delay = min(1.0, self.ai_delay * 1.5)
        elif key == pygame.K_h:
            self.show_memory = not self.show_memory
        elif key in KEYS:
            self._apply_direction(KEYS[key])
        return True

    def _apply_direction(self, direction):
        if self.state == "play" and self.mode == 0:
            self.facing[1] = direction
            self.mouse.move(direction)
        elif self.state == "net":
            self.facing[self.player_id] = direction
            if self.player_id == 1:
                self.net.apply_move(1, direction)
                self.conn.send(self.net.to_dict())
            else:
                self.conn.send({"type": "move", "dir": direction})

    # ---------------------------------------------------------------- güncelleme
    def update(self):
        now = time.time()
        if self.state == "play":
            self._update_play(now)
        elif self.state == "wait":
            self._update_wait()
        elif self.state == "net":
            self._update_net()

    def _update_play(self, now):
        if self.mode in (1, 2) and now - self.last_ai >= self.ai_delay:
            self.last_ai = now
            direction = self._ai_step()
            if direction:
                self.facing[1] = direction
        finished = self.agent.done if self.mode == 1 else self.mouse.found_cheese
        if finished:
            self.end_time = now
            self.state = "won"

    def _ai_step(self):
        if self.mode == 1:
            return self.agent.step()
        if self.plan:
            direction = self.plan.pop(0)
            self.mouse.move(direction)
            return direction
        return None

    def _update_wait(self):
        if self.host.connection:
            self.conn = self.host.connection
            self.conn.send(self.net.to_dict())
            self.state = "net"

    def _update_net(self):
        for msg in self.conn.messages():
            self._handle_net_message(msg)

    def _handle_net_message(self, msg):
        if msg["type"] == "disconnect":
            self.message = "Rakibin bağlantısı koptu"
        elif msg["type"] == "move" and self.player_id == 1:
            self.facing[2] = msg["dir"]
            self.net.apply_move(2, msg["dir"])
            self.conn.send(self.net.to_dict())
        elif msg["type"] == "state" and self.player_id == 2:
            self.net.load_dict(msg)

    # ---------------------------------------------------------------- çizim
    def cell_center(self, pos):
        return (pos[1] * CELL + CELL // 2, pos[0] * CELL + CELL // 2)

    def draw_maze(self, memory=None):
        for r in range(self.maze.height):
            for c in range(self.maze.width):
                rect = pygame.Rect(c * CELL, r * CELL, CELL, CELL)
                if (r, c) in self.maze.walls:
                    draw_brick(self.screen, rect)
                    continue
                color = PATH
                if memory is not None and memory[r][c] == 1:
                    color = VISITED
                pygame.draw.rect(self.screen, color, rect)
                if memory is not None and self.show_memory:
                    t = self.f_tiny.render(str(memory[r][c]), True, (90, 90, 100))
                    self.screen.blit(t, (rect.x + 3, rect.y + 2))
        draw_cheese(self.screen, self.cell_center(self.maze.cheese))

    def draw_hud(self, lines, color=WHITE):
        top = self.maze.height * CELL
        pygame.draw.rect(self.screen, BG, (0, top, self.width, HUD))
        y = top + 8
        for i, text in enumerate(lines):
            f = self.f_mid if i == 0 else self.f_small
            surf = f.render(text, True, color if i == 0 else (200, 205, 215))
            self.screen.blit(surf, (12, y))
            y += surf.get_height() + 4

    def banner(self, text, color):
        surf = self.f_big.render(text, True, WHITE)
        box = surf.get_rect(center=(self.width // 2, self.maze.height * CELL // 2))
        pad = box.inflate(40, 24)
        pygame.draw.rect(self.screen, color, pad, border_radius=10)
        self.screen.blit(surf, box)

    def draw(self):
        self.screen.fill(BG)
        if self.state == "menu":
            self.draw_menu()
        elif self.state in ("play", "won"):
            self.draw_play()
        elif self.state == "wait":
            self.draw_maze()
            self.draw_hud([
                "Çoklu kullanıcı - Rakip bekleniyor...",
                f"Rakip bu adrese bağlansın:  IP {local_ip()}   Port {DEFAULT_PORT}",
                "ESC: menü",
            ], YELLOW)
        elif self.state == "ip":
            self.draw_ip()
        elif self.state == "net":
            self.draw_net()
        pygame.display.flip()

    def draw_menu(self):
        self.draw_maze()
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((20, 22, 30, 215))
        self.screen.blit(overlay, (0, 0))
        title = self.f_big.render("LABİRENT  -  Fare ve Peynir", True, YELLOW)
        self.screen.blit(title, title.get_rect(center=(self.width // 2, 60)))
        for i, item in enumerate(MENU_ITEMS):
            selected = i == self.menu_index
            surf = self.f_mid.render(("▶ " if selected else "   ") + item, True, YELLOW if selected else WHITE)
            self.screen.blit(surf, (120, 130 + i * 44))
        hint = self.f_small.render("↑/↓ ile seç, Enter ile başlat (veya 1-5)   ·   ESC: çıkış", True, GREY)
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, self.height - 40)))
        if self.message:
            m = self.f_small.render(self.message, True, RED)
            self.screen.blit(m, m.get_rect(center=(self.width // 2, self.height - 70)))

    def elapsed(self):
        end = self.end_time or time.time()
        return end - self.start_time

    def draw_play(self):
        memory = self.agent.memory if self.mode == 1 else None
        self.draw_maze(memory)
        if self.mode == 2:          # öğrenilen yolu soluk çiz
            for pos in self.mouse.path:
                pygame.draw.circle(self.screen, (120, 170, 120), self.cell_center(pos), 4)
        draw_mouse(self.screen, self.cell_center(self.mouse.pos), (70, 70, 75), self.facing[1])
        self.draw_hud(self._play_hud_lines())
        if self.state == "won":
            self._draw_win_banner()

    def _play_hud_lines(self):
        names = ["Kullanıcı modu", "Bilgisayar - Hafıza (0/1) algoritması",
                 "Bilgisayar - Reinforcement Learning (Q-Learning)"]
        lines = [f"{names[self.mode]}    Hamle: {self.mouse.moves}    Süre: {self.elapsed():.1f} sn"]
        lines.append(self._play_mode_detail())
        lines.append("R: yeniden başlat   +/-: hız   H: 0/1 göster   ESC: menü" if self.mode == 1
                     else "R: yeniden başlat   +/-: hız   ESC: menü")
        return lines

    def _play_mode_detail(self):
        if self.mode == 0:
            return f"Ok tuşları / WASD ile oyna.   Duvara çarpma: {self.mouse.bumps} (hamle sayılmaz)"
        if self.mode == 1:
            agent = self.agent
            cheese = (f"{agent.cheese_seen_at}. hamlede fark edildi, en sona bırakıldı"
                      if agent.cheese_seen_at is not None else "henüz bulunmadı")
            return f"Gezilen kutu: {agent.visited_count}   Peynir yolu: {cheese}   Durum: {agent.phase_name}"
        return self.message + f"   En kısa yol: {self.maze.shortest_path_length(self.mouse.start)} hamle"

    def _draw_win_banner(self):
        if self.mode == 1:
            self.banner("Tüm kutular gezildi, peynire en son ulaşıldı!", GREEN)
        else:
            self.banner(f"Peynir bulundu!  {self.mouse.moves} hamle", GREEN)

    def draw_ip(self):
        self.draw_maze()
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((20, 22, 30, 220))
        self.screen.blit(overlay, (0, 0))
        t = self.f_mid.render("Oyunu kuran bilgisayarın IP adresi:", True, WHITE)
        self.screen.blit(t, (120, 150))
        box = pygame.Rect(120, 190, 400, 44)
        pygame.draw.rect(self.screen, WHITE, box, border_radius=6)
        s = self.f_mid.render(self.ip_text + "|", True, BG)
        self.screen.blit(s, (box.x + 10, box.y + 10))
        h = self.f_small.render(f"Enter: bağlan (port {DEFAULT_PORT})   ESC: menü", True, GREY)
        self.screen.blit(h, (120, 250))
        if self.message:
            m = self.f_small.render(self.message, True, RED)
            self.screen.blit(m, (120, 280))

    def draw_net(self):
        self.draw_maze()
        self._draw_net_mice()
        self.draw_hud(self._net_hud_lines(), BLUE if self.player_id == 1 else YELLOW)
        self._draw_net_winner()

    def _draw_net_mice(self):
        colors = {1: (70, 70, 75), 2: (235, 235, 235)}
        for pid, mouse in self.net.mice.items():
            draw_mouse(self.screen, self.cell_center(mouse.pos), colors[pid], self.facing[pid])

    def _net_hud_lines(self):
        me = "1. fare (koyu, host)" if self.player_id == 1 else "2. fare (beyaz)"
        m1, m2 = self.net.mice[1], self.net.mice[2]
        hint = ("R: yeni tur   " if self.player_id == 1 else "") + "Ok tuşları / WASD   ESC: menü"
        if self.message:
            hint += f"   ·  {self.message}"
        return [
            f"Çoklu kullanıcı  -  Sen: {me}",
            f"1. fare hamle: {m1.moves}      2. fare hamle: {m2.moves}",
            hint,
        ]

    def _draw_net_winner(self):
        if not self.net.winner:
            return
        won = self.net.winner == self.player_id
        text = "Kazandın!" if won else "Rakip peyniri önce buldu!"
        winner_moves = self.net.mice[self.net.winner].moves
        self.banner(f"{text}  ({winner_moves} hamle)", GREEN if won else RED)

    # ---------------------------------------------------------------- döngü
    def run(self):
        running = True
        while running:
            running = self._pump_events(running)
            self.update()
            self.draw()
            self.clock.tick(60)
        self.close_network()
        pygame.quit()

    def _pump_events(self, running):
        for event in pygame.event.get():
            running = self._handle_event(event, running)
        return running

    def _handle_event(self, event, running):
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            return self.handle_key(event.key)
        if self._accept_ip_text(event):
            self.ip_text += event.text
        return running

    def _accept_ip_text(self, event):
        return (
            event.type == pygame.TEXTINPUT
            and self.state == "ip"
            and all(ch.isdigit() or ch == "." for ch in event.text)
            and len(self.ip_text) < 15
        )


if __name__ == "__main__":
    App().run()
    sys.exit(0)
