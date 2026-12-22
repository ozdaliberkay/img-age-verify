"""Core game logic, board management, special weapons, and AI opponent for Battleship."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

GRID_SIZE = 10
ROW_LABELS = "ABCDEFGHIJ"
COL_LABELS = [str(i) for i in range(1, GRID_SIZE + 1)]

SHIP_DEFS: List[Tuple[str, int]] = [
    ("Carrier", 5),
    ("Battleship", 4),
    ("Cruiser", 3),
    ("Submarine", 3),
    ("Destroyer", 2),
]

Coord = Tuple[int, int]


def coord_to_str(r: int, c: int) -> str:
    """Format (row, col) as '1F' style coordinate (col 1-10, row A-J)."""
    return f"{c + 1}{ROW_LABELS[r]}"


def get_area_cells(r: int, c: int, weapon: str) -> List[Coord]:
    """Return valid board coordinates affected by the given weapon at (r, c).

    - normal: 1x1 at (r, c)
    - radar: 4x4 starting at (r, c), shifted inward if needed so it stays 4x4
    - torpedo: 3x3 centered at (r, c), clipped to board boundaries
    """
    if weapon == "normal":
        return [(r, c)] if 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE else []

    if weapon == "radar":
        start_r = min(max(0, r), GRID_SIZE - 4)
        start_c = min(max(0, c), GRID_SIZE - 4)
        return [
            (rr, cc)
            for rr in range(start_r, start_r + 4)
            for cc in range(start_c, start_c + 4)
        ]

    if weapon == "torpedo":
        return [
            (rr, cc)
            for rr in range(max(0, r - 1), min(GRID_SIZE, r + 2))
            for cc in range(max(0, c - 1), min(GRID_SIZE, c + 2))
        ]

    return []


@dataclass
class Ship:
    name: str
    size: int
    cells: List[Coord]
    orientation: str  # "H" or "V"
    hits: Set[Coord] = field(default_factory=set)

    @property
    def is_sunk(self) -> bool:
        return len(self.hits) >= self.size


class Board:
    """Represents a 10x10 Battleship board for one player."""

    def __init__(self) -> None:
        self.ships: List[Ship] = []
        self.cell_to_ship: Dict[Coord, Ship] = {}
        self.shots_received: Dict[Coord, str] = {}  # "hit" or "miss"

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
    ) -> Optional[List[Coord]]:
        """Return cells if ship fits inside board without overlap, else None."""
        cells: List[Coord] = []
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
    ) -> Optional[Ship]:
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
                orientation = random.choice(["H", "V"])
                r = random.randrange(GRID_SIZE)
                c = random.randrange(GRID_SIZE)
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
        sunk_ships: List[str] = []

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
        detected: List[Coord] = []
        clear: List[Coord] = []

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
        self.shot_history: Set[Coord] = set()
        self.target_queue: List[Coord] = []
        self.radar_hits: List[Coord] = []

    def reset(self) -> None:
        self.board.auto_place_all()
        self.radar_left = 3
        self.torpedo_left = 2
        self.shot_history.clear()
        self.target_queue.clear()
        self.radar_hits.clear()

    def choose_move(self) -> Tuple[str, Coord]:
        """Choose ('normal'|'radar'|'torpedo', (r, c)) against the player."""
        # Clean already-shot coordinates from queues
        self.target_queue = [
            pt for pt in self.target_queue if pt not in self.shot_history
        ]
        self.radar_hits = [
            pt for pt in self.radar_hits if pt not in self.shot_history
        ]

        # If we have a confirmed target from hit or radar, prioritize it
        if self.target_queue:
            target = self.target_queue.pop(0)
            return ("normal", target)

        if self.radar_hits:
            if self.torpedo_left > 0 and random.random() < 0.55:
                target = self.radar_hits.pop(0)
                return ("torpedo", target)
            target = self.radar_hits.pop(0)
            return ("normal", target)

        # Occasionally use Radar when hunting
        unshot = [
            (r, c)
            for r in range(GRID_SIZE)
            for c in range(GRID_SIZE)
            if (r, c) not in self.shot_history
        ]
        if not unshot:
            return ("normal", (0, 0))

        if self.radar_left > 0 and len(unshot) > 25 and random.random() < 0.18:
            r = random.randint(0, GRID_SIZE - 4)
            c = random.randint(0, GRID_SIZE - 4)
            return ("radar", (r, c))

        if self.torpedo_left > 0 and len(unshot) > 15 and random.random() < 0.14:
            target = random.choice(unshot)
            return ("torpedo", target)

        # Checkerboard parity hunting for efficiency
        parity_cells = [pt for pt in unshot if (pt[0] + pt[1]) % 2 == 0]
        target = random.choice(parity_cells if parity_cells else unshot)
        return ("normal", target)

    def record_attack_result(self, weapon: str, res: dict) -> None:
        if weapon == "normal":
            coord = res["coord"]
            self.shot_history.add(coord)
            if res["hit"] and not res["sunk_ship"]:
                self._enqueue_neighbors(coord)
        elif weapon == "torpedo":
            for item in res["results"]:
                coord = item["coord"]
                self.shot_history.add(coord)
                if item["hit"] and not item["sunk_ship"]:
                    self._enqueue_neighbors(coord)
        elif weapon == "radar":
            for coord in res["detected"]:
                if coord not in self.shot_history and coord not in self.radar_hits:
                    self.radar_hits.append(coord)

    def _enqueue_neighbors(self, coord: Coord) -> None:
        r, c = coord
        neighbors = [(r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)]
        random.shuffle(neighbors)
        for nr, nc in neighbors:
            if (
                0 <= nr < GRID_SIZE
                and 0 <= nc < GRID_SIZE
                and (nr, nc) not in self.shot_history
                and (nr, nc) not in self.target_queue
            ):
                self.target_queue.append((nr, nc))
