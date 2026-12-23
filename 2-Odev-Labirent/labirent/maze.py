"""
Labirent (Maze) modeli.

Harita karakterleri:
    #  : duvar
    .  : yol
    C  : peynir (cheese)
    1  : 1. farenin başlangıç noktası
    2  : 2. farenin başlangıç noktası (çoklu kullanıcı modu)

Labirent tamamen oyunun mantığını içerir; çizim (pygame) ile hiçbir
bağı yoktur. Bu sayede test case'ler ekran açmadan çalışabilir.
"""

from collections import deque

# Ödevdeki ekran görüntüsüne benzeyen varsayılan harita (19 x 11)
DEFAULT_MAP = [
    "###################",
    "#1..#...#.....#..C#",
    "#.#.#.#.#.###.#.#.#",
    "#.#...#...#...#.#.#",
    "#.#####.###.###.#.#",
    "#...#...#...#...#.#",
    "###.#.###.###.#.#.#",
    "#...#...#.....#...#",
    "#.#####.#####.###.#",
    "#....2..#.........#",
    "###################",
]

# Yönler: (satır farkı, sütun farkı)
DIRECTIONS = {
    "UP": (-1, 0),
    "DOWN": (1, 0),
    "LEFT": (0, -1),
    "RIGHT": (0, 1),
}
DIR_NAMES = list(DIRECTIONS.keys())


class Maze:
    def __init__(self, rows=None):
        rows = rows or DEFAULT_MAP
        self.height = len(rows)
        self.width = len(rows[0])
        self.walls = set()
        self.starts = {}
        self.cheese = None
        for r, line in enumerate(rows):
            self._ingest_row(r, line)
        if self.cheese is None:
            raise ValueError("Haritada peynir (C) yok")
        if 1 not in self.starts:
            raise ValueError("Haritada 1. farenin başlangıcı yok")

    def _ingest_row(self, r, line):
        if len(line) != self.width:
            raise ValueError("Harita satırlarının uzunluğu eşit olmalı")
        for c, ch in enumerate(line):
            self._ingest_cell(r, c, ch)

    def _ingest_cell(self, r, c, ch):
        if ch == "#":
            self.walls.add((r, c))
        elif ch == "C":
            self.cheese = (r, c)
        elif ch in "12":
            self.starts[int(ch)] = (r, c)

    # ------------------------------------------------------------------
    def in_bounds(self, pos):
        r, c = pos
        return 0 <= r < self.height and 0 <= c < self.width

    def is_open(self, pos):
        return self.in_bounds(pos) and pos not in self.walls

    def neighbors(self, pos):
        """Bir hücreden gidilebilecek komşular: [(yön, hücre), ...]"""
        result = []
        for name in DIR_NAMES:
            dr, dc = DIRECTIONS[name]
            nxt = (pos[0] + dr, pos[1] + dc)
            if self.is_open(nxt):
                result.append((name, nxt))
        return result

    def cheese_corridor(self):
        """Peynirin bulunduğu yol (koridor): peynirden başlayıp kavşağa
        (3 veya daha fazla açık komşusu olan kutuya) gelene kadar uzanan kutular."""
        corridor = {self.cheese}
        stack = [self.cheese]
        while stack:
            pos = stack.pop()
            for _, nxt in self.neighbors(pos):
                if nxt not in corridor and len(self.neighbors(nxt)) <= 2:
                    corridor.add(nxt)
                    stack.append(nxt)
        return corridor

    def shortest_path_length(self, start, goal=None):
        """BFS ile en kısa yol uzunluğu (hamle sayısı). Testlerde referans."""
        goal = goal or self.cheese
        queue = deque([(start, 0)])
        seen = {start}
        while queue:
            pos, d = queue.popleft()
            if pos == goal:
                return d
            for _, nxt in self.neighbors(pos):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append((nxt, d + 1))
        return None


class Mouse:
    """Labirentteki bir fare. Her geçerli hamle sayılır (Hamle Modu)."""

    def __init__(self, maze, player_id=1, stop_at_cheese=True):
        self.maze = maze
        self.player_id = player_id
        # False ise fare peynirin üstünden geçip gezmeye devam edebilir
        self.stop_at_cheese = stop_at_cheese
        self.start = maze.starts.get(player_id, maze.starts[1])
        self.reset()

    def reset(self):
        self.pos = self.start
        self.moves = 0          # geçerli hamle sayısı
        self.bumps = 0          # duvara çarpma sayısı (hamle sayılmaz)
        self.path = [self.start]
        self.cheese_moves = 0 if self.start == self.maze.cheese else None  # peynir kaçıncı hamlede bulundu

    def move(self, direction):
        """Fareyi verilen yöne oynatır. Duvarsa hareket etmez, False döner."""
        if self.found_cheese and self.stop_at_cheese:
            return False
        dr, dc = DIRECTIONS[direction]
        nxt = (self.pos[0] + dr, self.pos[1] + dc)
        if not self.maze.is_open(nxt):
            self.bumps += 1
            return False
        self.pos = nxt
        self.moves += 1
        self.path.append(nxt)
        if nxt == self.maze.cheese and self.cheese_moves is None:
            self.cheese_moves = self.moves
        return True

    @property
    def found_cheese(self):
        return self.pos == self.maze.cheese
