"""Core game logic, board management, special weapons, and AI opponent for Battleship."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

_RNG = random.SystemRandom()

GRID_SIZE = 10
ROW_LABELS = "ABCDEFGHIJ"
COL_LABELS = [str(i) for i in range(1, GRID_SIZE + 1)]

SHIP_DEFS: list[tuple[str, int]] = [
    ("Carrier", 5),
    ("Battleship", 4),
    ("Cruiser", 3),
    ("Submarine", 3),
    ("Destroyer", 2),
]

Coord = tuple[int, int]


def coord_to_str(r: int, c: int) -> str:
    """Format (row, col) as '1F' style coordinate (col 1-10, row A-J)."""
    return f"{c + 1}{ROW_LABELS[r]}"


def get_area_cells(r: int, c: int, weapon: str) -> list[Coord]:
    """Return valid board coordinates affected by the given weapon at (r, c).

    - normal: 1x1 at (r, c)
    - radar: 4x4 starting at (r, c), shifted inward if needed so it stays 4x4
    - torpedo: 3x3 centered at (r, c), clipped to board boundaries
    """
    if weapon == "normal":
        return _normal_cells(r, c)
    if weapon == "radar":
        return _radar_cells(r, c)
    if weapon == "torpedo":
        return _torpedo_cells(r, c)
    return []


def _on_board(r: int, c: int) -> bool:
    return 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE


def _normal_cells(r: int, c: int) -> list[Coord]:
    return [(r, c)] if _on_board(r, c) else []


def _radar_cells(r: int, c: int) -> list[Coord]:
    start_r = max(0, min(r, GRID_SIZE - 4))
    start_c = max(0, min(c, GRID_SIZE - 4))
    return [(rr, cc) for rr in range(start_r, start_r + 4) for cc in range(start_c, start_c + 4)]


def _torpedo_cells(r: int, c: int) -> list[Coord]:
    return [
        (rr, cc)
        for rr in range(max(0, r - 1), min(GRID_SIZE, r + 2))
        for cc in range(max(0, c - 1), min(GRID_SIZE, c + 2))
    ]


@dataclass
class Ship:
    name: str
    size: int
    cells: list[Coord]
    orientation: str  # "H" or "V"
    hits: set[Coord] = field(default_factory=set)

    @property
    def is_sunk(self) -> bool:
        return len(self.hits) >= self.size


class Board:
    """Represents a 10x10 Battleship board for one player."""

    def __init__(self) -> None:
        self.ships: list[Ship] = []
        self.cell_to_ship: dict[Coord, Ship] = {}
        self.shots_received: dict[Coord, str] = {}  # "hit" or "miss"

    def clear(self) -> None:
        self.ships.clear()
        self.cell_to_ship.clear()
        self.shots_received.clear()

    def reset_combat_state(self) -> None:
        """Keep ship placements but clear hits and received shots."""
        self.shots_received.clear()
        for ship in self.ships:
            ship.hits.clear()

    def all_placed(self) -> bool:
        return len(self.ships) == len(SHIP_DEFS)

    def all_sunk(self) -> bool:
        return bool(self.ships) and all(ship.is_sunk for ship in self.ships)

    def build_ship_cells(
        self, r: int, c: int, size: int, orientation: str
    ) -> list[Coord] | None:
        """Return cells if ship fits inside board without overlap, else None."""
        cells: list[Coord] = []
        for i in range(size):
            rr = r + (i if orientation == "V" else 0)
            cc = c + (i if orientation == "H" else 0)
            if not (0 <= rr < GRID_SIZE and 0 <= cc < GRID_SIZE):
                return None
            if (rr, cc) in self.cell_to_ship:
                return None
            cells.append((rr, cc))
        return cells

    def place_ship(
        self, name: str, size: int, r: int, c: int, orientation: str
    ) -> Ship | None:
        cells = self.build_ship_cells(r, c, size, orientation)
        if cells is None:
            return None
        ship = Ship(name=name, size=size, cells=cells, orientation=orientation)
        self.ships.append(ship)
        for cell in cells:
            self.cell_to_ship[cell] = ship
        return ship

    def auto_place_all(self) -> None:
        self.clear()
        for name, size in SHIP_DEFS:
            placed = False
            for _ in range(500):
                orientation = _RNG.choice(["H", "V"])
                r = _RNG.randrange(GRID_SIZE)
                c = _RNG.randrange(GRID_SIZE)
                if self.place_ship(name, size, r, c, orientation) is not None:
                    placed = True
                    break
            if not placed:
                # Fallback deterministic retry by restarting
                self.auto_place_all()
                return

    def receive_shot(self, r: int, c: int) -> dict:
        """Process a single 1x1 attack at (r, c)."""
        coord = (r, c)
        if coord in self.shots_received:
            return {
                "coord": coord,
                "already_shot": True,
                "hit": self.shots_received[coord] == "hit",
                "sunk_ship": None,
                "game_over": self.all_sunk(),
            }

        ship = self.cell_to_ship.get(coord)
        if ship is not None:
            self.shots_received[coord] = "hit"
            ship.hits.add(coord)
            sunk_name = ship.name if ship.is_sunk else None
            return {
                "coord": coord,
                "already_shot": False,
                "hit": True,
                "sunk_ship": sunk_name,
                "game_over": self.all_sunk(),
            }

        self.shots_received[coord] = "miss"
        return {
            "coord": coord,
            "already_shot": False,
            "hit": False,
            "sunk_ship": None,
            "game_over": False,
        }

    def receive_torpedo(self, r: int, c: int) -> dict:
        """Process a 3x3 torpedo strike centered at (r, c)."""
        area = get_area_cells(r, c, "torpedo")
        results = []
        hits = 0
        misses = 0
        sunk_ships: list[str] = []

        for rr, cc in area:
            res = self.receive_shot(rr, cc)
            if not res["already_shot"]:
                if res["hit"]:
                    hits += 1
                else:
                    misses += 1
                if res["sunk_ship"] and res["sunk_ship"] not in sunk_ships:
                    sunk_ships.append(res["sunk_ship"])
            results.append(res)

        return {
            "center": (r, c),
            "results": results,
            "hits": hits,
            "misses": misses,
            "sunk_ships": sunk_ships,
            "game_over": self.all_sunk(),
        }

    def receive_radar(self, r: int, c: int) -> dict:
        """Scan a 4x4 area without damaging ships."""
        area = get_area_cells(r, c, "radar")
        detected: list[Coord] = []
        clear: list[Coord] = []

        for coord in area:
            # Reveal unhit ship cells; already-hit cells are already known
            if coord in self.cell_to_ship and self.shots_received.get(coord) != "hit":
                detected.append(coord)
            elif coord not in self.shots_received:
                clear.append(coord)

        return {
            "origin": (r, c),
            "area": area,
            "detected": detected,
            "clear": clear,
        }


class AIPlayer:
    """Computer opponent with Hunt/Target logic and Radar/Torpedo abilities."""

    def __init__(self) -> None:
        self.board = Board()
        self.board.auto_place_all()
        self.radar_left = 3
        self.torpedo_left = 2
        self.shot_history: set[Coord] = set()
        self.target_queue: list[Coord] = []
        self.radar_hits: list[Coord] = []

    def reset(self) -> None:
        self.board.auto_place_all()
        self.radar_left = 3
        self.torpedo_left = 2
        self.shot_history.clear()
        self.target_queue.clear()
        self.radar_hits.clear()

    def choose_move(self) -> tuple[str, Coord]:
        """Choose ('normal'|'radar'|'torpedo', (r, c)) against the player."""
        self._drop_finished_targets()
        queued = self._queued_target_move()
        if queued is not None:
            return queued
        radar_followup = self._radar_followup_move()
        if radar_followup is not None:
            return radar_followup
        return self._hunt_move()

    def _drop_finished_targets(self) -> None:
        self.target_queue = [pt for pt in self.target_queue if pt not in self.shot_history]
        self.radar_hits = [pt for pt in self.radar_hits if pt not in self.shot_history]

    def _queued_target_move(self) -> tuple[str, Coord] | None:
        if not self.target_queue:
            return None
        return ("normal", self.target_queue.pop(0))

    def _radar_followup_move(self) -> tuple[str, Coord] | None:
        if not self.radar_hits:
            return None
        target = self.radar_hits.pop(0)
        if self.torpedo_left > 0 and _RNG.random() < 0.55:
            return ("torpedo", target)
        return ("normal", target)

    def _unshot_cells(self) -> list[Coord]:
        return [(r, c) for r in range(GRID_SIZE) for c in range(GRID_SIZE) if (r, c) not in self.shot_history]

    def _hunt_move(self) -> tuple[str, Coord]:
        unshot = self._unshot_cells()
        if not unshot:
            return ("normal", (0, 0))
        special = self._special_hunt_move(unshot)
        if special is not None:
            return special
        parity_cells = [pt for pt in unshot if (pt[0] + pt[1]) % 2 == 0]
        return ("normal", _RNG.choice(parity_cells if parity_cells else unshot))

    def _special_hunt_move(self, unshot: list[Coord]) -> tuple[str, Coord] | None:
        if self._should_hunt_with("radar", self.radar_left, len(unshot), 25, 0.18):
            return ("radar", (_RNG.randint(0, GRID_SIZE - 4), _RNG.randint(0, GRID_SIZE - 4)))
        if self._should_hunt_with("torpedo", self.torpedo_left, len(unshot), 15, 0.14):
            return ("torpedo", _RNG.choice(unshot))
        return None

    @staticmethod
    def _should_hunt_with(weapon: str, remaining: int, unshot_count: int, min_unshot: int, chance: float) -> bool:
        del weapon
        return remaining > 0 and unshot_count > min_unshot and _RNG.random() < chance

    def record_attack_result(self, weapon: str, res: dict) -> None:
        if weapon == "normal":
            self._record_normal_result(res)
        elif weapon == "torpedo":
            self._record_torpedo_result(res)
        elif weapon == "radar":
            self._record_radar_result(res)

    def _record_hit_or_miss(self, coord: Coord, hit: bool, sunk_ship: str | None) -> None:
        self.shot_history.add(coord)
        if hit and not sunk_ship:
            self._enqueue_neighbors(coord)

    def _record_normal_result(self, res: dict) -> None:
        self._record_hit_or_miss(res["coord"], res["hit"], res["sunk_ship"])

    def _record_torpedo_result(self, res: dict) -> None:
        for item in res["results"]:
            self._record_hit_or_miss(item["coord"], item["hit"], item["sunk_ship"])

    def _record_radar_result(self, res: dict) -> None:
        for coord in res["detected"]:
            if coord not in self.shot_history and coord not in self.radar_hits:
                self.radar_hits.append(coord)

    def _enqueue_neighbors(self, coord: Coord) -> None:
        r, c = coord
        neighbors = [(r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)]
        _RNG.shuffle(neighbors)
        for nr, nc in neighbors:
            if (
                0 <= nr < GRID_SIZE
                and 0 <= nc < GRID_SIZE
                and (nr, nc) not in self.shot_history
                and (nr, nc) not in self.target_queue
            ):
                self.target_queue.append((nr, nc))
