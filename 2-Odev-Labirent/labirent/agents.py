"""
Bilgisayar kontrollü fareler.

1) MemoryAgent  -> "Kendi yazdığımız kodla hareket ettirme"
   Fare haritayı BİLMEZ, peynirin yerini BİLMEZ. Sadece bulunduğu hücrenin
   dört komşusunda duvar olup olmadığını "hisseder". Bir de koku alır:
   komşu kutu peynirin bulunduğu yola (koridora) aitse bunu fark eder.
   Kendi hafızasında (memory) labirent boyutunda bir tablo tutar:
       0 -> hiç gidilmedi
       1 -> gidildi (geçilen her yer 1 olarak kaydedilir)
   Fare en kısa yolu aramaz, labirentteki TÜM kutuları gezer:
       - Komşular içinde 0 olan (bilmediği) bir hücre varsa oraya gider.
       - Hiç 0 kalmadıysa bildiği yoldan (yığın / stack) geri döner ve
         0 olan bir komşusu kalmış en yakın hücreye ulaşana kadar geri gider.
       - Peynirin olduğu yolun kokusunu alırsa o yola GİRMEZ, en sona bırakır.
   Aşamalar:
       1) explore   : peynir yolu dışındaki tüm kutular gezilir
       2) corridor  : en son peynirin olduğu yola girilir, peynir hariç
                      oradaki kutular da gezilir
       3) to_cheese : bilinen yollardan peynire gidilir; peynir girilen
                      en son kutudur ve oyun orada biter.
   Böylece "bilmediğimden gidip, bildiklerimden gitmeyip" kuralı uygulanır.

2) QLearningAgent -> "Reinforcement learning ile kendi bulacak şekilde"
   Q-öğrenme (tablo tabanlı). Durum = farenin konumu, eylem = 4 yön.
   Ödüller: peynir +100, her adım -1, duvara çarpma -10.
"""

import random
from collections import deque
from typing import ClassVar

from maze import DIR_NAMES, DIRECTIONS


class MemoryAgent:
    PHASE_NAMES: ClassVar[dict[str, str]] = {
        "explore": "kutular geziliyor",
        "corridor": "peynirin yolu geziliyor",
        "to_cheese": "peynire gidiyor",
        "done": "bitti",
    }

    def __init__(self, maze, mouse):
        self.maze = maze
        self.mouse = mouse
        self.memory = [[0] * maze.width for _ in range(maze.height)]
        self.stack = []          # geri dönüş yolu (bildiğimiz yollar)
        self.frontier = set()    # görülen ama henüz gidilmeyen (0) hücreler
        self.route = []          # bilinen yollardan gidilecek hücreler
        self._smell = maze.cheese_corridor()   # fare bunu sadece komşudayken "koklar"
        self.cheese_path = set()     # fark edilen peynir yolu kutuları
        self.cheese_seen_at = None   # peynir yolu kaçıncı hamlede fark edildi
        self.phase = "explore"
        self._mark(mouse.pos)

    # ------------------------------------------------------------ algılama
    def _mark(self, pos):
        """Hücreyi 1 yapar ve komşularını algılar (duvar var/yok, peynir kokusu)."""
        self.memory[pos[0]][pos[1]] = 1
        self.frontier.discard(pos)
        for _, n in self.maze.neighbors(pos):
            if n in self._smell and n not in self.cheese_path:
                self.cheese_path.add(n)
                if self.cheese_seen_at is None:
                    self.cheese_seen_at = self.mouse.moves
            if not self.visited(n):
                self.frontier.add(n)

    def visited(self, pos):
        return self.memory[pos[0]][pos[1]] == 1

    def _allowed(self, pos):
        """Bu aşamada girilebilir mi? Peynir yolu en sona, peynir en en sona kalır."""
        if pos == self.maze.cheese:
            return self.phase == "to_cheese"
        if pos in self.cheese_path:
            return self.phase != "explore"
        return True

    def _open_frontier(self):
        return [p for p in self.frontier if self._allowed(p)]

    @property
    def done(self):
        return self.phase == "done"

    @property
    def phase_name(self):
        return self.PHASE_NAMES[self.phase]

    @property
    def visited_count(self):
        return sum(map(sum, self.memory))

    @staticmethod
    def _direction_to(a, b):
        delta = (b[0] - a[0], b[1] - a[1])
        for name, d in DIRECTIONS.items():
            if d == delta:
                return name
        raise ValueError("Hücreler komşu değil")

    def _known_route(self, start, goals):
        """Sadece bilinen (1) kutulardan geçerek hedeflerden en yakınına giden yol."""
        prev = {start: None}
        queue = deque([start])
        found = self._bfs_until_goal(queue, prev, goals)
        route, pos = [], found
        while pos is not None and pos != start:
            route.append(pos)
            pos = prev[pos]
        return route[::-1]

    def _bfs_until_goal(self, queue, prev, goals):
        while queue:
            pos = queue.popleft()
            if pos in goals:
                return pos
            for _, n in self.maze.neighbors(pos):
                if n not in prev and (self.visited(n) or n in goals):
                    prev[n] = pos
                    queue.append(n)
        return None

    # ------------------------------------------------------------ karar
    def choose_direction(self):
        """Keşif sırasında bir sonraki hamlenin yönünü seçer (hamleyi yapmaz)."""
        pos = self.mouse.pos
        unknown = [(d, n) for d, n in self.maze.neighbors(pos)
                   if not self.visited(n) and self._allowed(n)]
        if unknown:
            return unknown[0][0], unknown[0][1], False
        if not self.stack:
            return None, None, False
        back = self.stack[-1]
        return self._direction_to(pos, back), back, True

    def _advance_phase(self):
        """Gidilebilecek bilinmeyen kutu kalmadıysa bir sonraki aşamaya geç."""
        while not self._open_frontier() and self.phase in ("explore", "corridor"):
            self.phase = "corridor" if self.phase == "explore" else "to_cheese"
            self.stack = []
        if self.phase == "to_cheese" and not self.route:
            if self.mouse.pos == self.maze.cheese:
                self.phase = "done"
            else:
                self.route = self._known_route(self.mouse.pos, {self.maze.cheese})

    def step(self):
        """Bir hamle yapar. Yapılan yönü döndürür (bittiyse None)."""
        if self.phase == "done":
            return None
        if not self.route:
            self._advance_phase()
            if self.phase == "done":
                return None

        if not self.route:
            explored = self._explore_step()
            if explored is not None or self.phase == "done":
                return explored

        return self._follow_route()

    def _explore_step(self):
        direction, _target, is_backtrack = self.choose_direction()
        if direction is None:
            # Yığın boş ama gidilecek yer var: bilinen yollardan oraya git
            targets = {n for p in self._open_frontier() for _, n in self.maze.neighbors(p)
                       if self.visited(n)}
            self.route = self._known_route(self.mouse.pos, targets)
            if not self.route:
                self.phase = "done"
            return None
        if is_backtrack:
            self.stack.pop()
        else:
            self.stack.append(self.mouse.pos)
        self.mouse.move(direction)
        self._mark(self.mouse.pos)
        return direction

    def _follow_route(self):
        nxt = self.route.pop(0)
        direction = self._direction_to(self.mouse.pos, nxt)
        self.mouse.move(direction)
        self._mark(self.mouse.pos)
        if self.phase == "to_cheese" and self.mouse.pos == self.maze.cheese:
            self.phase = "done"
        return direction

    def solve(self, max_steps=10_000):
        """Tüm labirenti gezip peynirde bitene kadar oynar. Testlerde kullanılır."""
        for _ in range(max_steps):
            if self.step() is None:
                break
        return self.done and self.mouse.found_cheese


class QLearningAgent:
    REWARD_CHEESE = 100.0
    REWARD_STEP = -1.0
    REWARD_WALL = -10.0

    def __init__(self, maze, start=None, alpha=0.5, gamma=0.9,
                 epsilon=1.0, epsilon_min=0.05, epsilon_decay=0.99, seed=None):
        self.maze = maze
        self.start = start or maze.starts[1]
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.epsilon_min = epsilon_min
        self.epsilon_decay = epsilon_decay
        # Seeded gameplay RNG, not used for cryptography.
        self.rng = random.Random(seed)  # noqa: S311
        self.q = {}                         # (konum) -> [4 eylemin değeri]
        self.episode_steps = []             # her bölümde kaç adım sürdü

    def _values(self, state):
        if state not in self.q:
            self.q[state] = [0.0] * len(DIR_NAMES)
        return self.q[state]

    def best_action(self, state):
        values = self._values(state)
        best = max(values)
        options = [i for i, v in enumerate(values) if v == best]
        return self.rng.choice(options)

    def _env_step(self, state, action):
        dr, dc = DIRECTIONS[DIR_NAMES[action]]
        nxt = (state[0] + dr, state[1] + dc)
        if not self.maze.is_open(nxt):
            return state, self.REWARD_WALL, False
        if nxt == self.maze.cheese:
            return nxt, self.REWARD_CHEESE, True
        return nxt, self.REWARD_STEP, False

    def train(self, episodes=500, max_steps=1000):
        for _ in range(episodes):
            state = self.start
            steps = 0
            for step_count in range(1, max_steps + 1):
                steps = step_count
                if self.rng.random() < self.epsilon:
                    action = self.rng.randrange(len(DIR_NAMES))
                else:
                    action = self.best_action(state)
                nxt, reward, done = self._env_step(state, action)
                target = reward if done else reward + self.gamma * max(self._values(nxt))
                values = self._values(state)
                values[action] += self.alpha * (target - values[action])
                state = nxt
                if done:
                    break
            self.episode_steps.append(steps)
            self.epsilon = max(self.epsilon_min, self.epsilon * self.epsilon_decay)
        return self.episode_steps

    def greedy_path(self, max_steps=500):
        """Eğitim sonrası öğrenilen politikayla gidilen yön listesi."""
        state = self.start
        directions = []
        for _ in range(max_steps):
            if state == self.maze.cheese:
                break
            values = self._values(state)
            action = values.index(max(values))
            directions.append(DIR_NAMES[action])
            state, _, _ = self._env_step(state, action)
        return directions
