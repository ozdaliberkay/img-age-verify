"""BattleShip v1.0 - Tkinter Desktop UI with AI and TCP Socket Multiplayer."""

from __future__ import annotations

import random
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, scrolledtext
from typing import Dict, Optional, Set, Tuple

from game_logic import (
    COL_LABELS,
    GRID_SIZE,
    ROW_LABELS,
    SHIP_DEFS,
    AIPlayer,
    Board,
    Coord,
    coord_to_str,
    get_area_cells,
)
from network import NetworkManager, get_local_ip

CELL_SIZE = 30
HEADER_SIZE = 24
CANVAS_DIM = HEADER_SIZE + GRID_SIZE * CELL_SIZE

WATER_COLOR = "#2f6ea8"
WATER_ALT = "#3577b3"
GRID_LINE = "#6ca0d1"
SHIP_COLOR = "#c8cfd6"
SHIP_BORDER = "#5a636e"
HIT_COLOR = "#d93838"
MISS_COLOR = "#e6eef5"
RADAR_DETECTED_COLOR = "#f5b041"
RADAR_CLEAR_COLOR = "#5dade2"
PREVIEW_OK = "#6ad17a"
PREVIEW_BAD = "#e06666"
PREVIEW_TARGET = "#f7dc6f"


class BattleshipApp(tk.Tk):
    """Main application window matching the BattleShip v1.0 layout."""

    def __init__(self) -> None:
        super().__init__()
        self.title("BattleShip v1.0")
        self.resizable(False, False)
        self.configure(bg="#ececec")

        # Game state
        self.player_board = Board()
        self.player_board.auto_place_all()

        self.enemy_shots_view: Dict[Coord, str] = {}  # "hit" | "miss"
        self.enemy_radar_view: Dict[Coord, str] = {}  # "detected" | "clear"

        self.ai_player: Optional[AIPlayer] = None
        self.game_active = False
        self.my_turn = False
        self.my_roll: Optional[int] = None
        self.enemy_roll: Optional[int] = None

        self.radar_left = 3
        self.torpedo_left = 2

        # UI control variables
        self.alloc_mode_var = tk.StringVar(value="auto")
        self.orient_var = tk.StringVar(value="H")
        self.conn_mode_var = tk.StringVar(value="ai")  # "ai", "server", "client"
        self.ip_var = tk.StringVar(value=get_local_ip())
        self.port_var = tk.StringVar(value="9090")
        self.weapon_var = tk.StringVar(value="normal")
        self.status_var = tk.StringVar(value="Ready. Place ships and choose a mode.")

        self.hover_player_cell: Optional[Coord] = None
        self.hover_enemy_cell: Optional[Coord] = None

        self.net = NetworkManager(
            on_connected=lambda peer: self.after(0, self._on_net_connected, peer),
            on_message=lambda msg: self.after(0, self._on_net_message, msg),
            on_disconnected=lambda reason: self.after(
                0, self._on_net_disconnected, reason
            ),
            on_log=lambda text: self.after(0, self.log_output, text),
        )

        self._build_ui()
        self._refresh_all()
        self.log_output("Welcome to BattleShip v1.0! Ships are auto-allocated.")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------ UI Setup
    def _build_ui(self) -> None:
        top_frame = tk.Frame(self, bg="#ececec", padx=10, pady=8)
        top_frame.pack(fill=tk.X)

        # Left: Your ships
        left_box = tk.LabelFrame(
            top_frame, text="Your ships:", bg="#ececec", padx=6, pady=6
        )
        left_box.grid(row=0, column=0, padx=(0, 8), sticky="n")

        self.player_canvas = tk.Canvas(
            left_box,
            width=CANVAS_DIM,
            height=CANVAS_DIM,
            bg="#f7f7f7",
            highlightthickness=1,
            highlightbackground="#b5b5b5",
        )
        self.player_canvas.pack()
        self.player_canvas.bind("<Motion>", self._on_player_hover)
        self.player_canvas.bind("<Leave>", lambda _e: self._clear_player_hover())
        self.player_canvas.bind("<Button-1>", self._on_player_click)

        # Middle: Your enemy
        mid_box = tk.LabelFrame(
            top_frame, text="Your enemy:", bg="#ececec", padx=6, pady=6
        )
        mid_box.grid(row=0, column=1, padx=(0, 8), sticky="n")

        self.enemy_canvas = tk.Canvas(
            mid_box,
            width=CANVAS_DIM,
            height=CANVAS_DIM,
            bg="#f7f7f7",
            highlightthickness=1,
            highlightbackground="#b5b5b5",
        )
        self.enemy_canvas.pack()
        self.enemy_canvas.bind("<Motion>", self._on_enemy_hover)
        self.enemy_canvas.bind("<Leave>", lambda _e: self._clear_enemy_hover())
        self.enemy_canvas.bind("<Button-1>", self._on_enemy_click)

        # Right: Controls & Chat
        right_panel = tk.Frame(top_frame, bg="#ececec", width=260)
        right_panel.grid(row=0, column=2, sticky="ns")

        # 1. Ships allocation
        alloc_box = tk.LabelFrame(
            right_panel, text="Ships allocation:", bg="#ececec", padx=8, pady=6
        )
        alloc_box.pack(fill=tk.X, pady=(0, 6))

        tk.Radiobutton(
            alloc_box,
            text="Manual allocation",
            variable=self.alloc_mode_var,
            value="manual",
            bg="#ececec",
            command=self._on_alloc_mode_change,
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        tk.Radiobutton(
            alloc_box,
            text="Automatic allocation",
            variable=self.alloc_mode_var,
            value="auto",
            bg="#ececec",
            command=self._on_alloc_mode_change,
        ).grid(row=1, column=0, columnspan=2, sticky="w")

        self.orient_btn = tk.Button(
            alloc_box,
            text="Orient: Horizontal",
            command=self._toggle_orientation,
            width=16,
        )
        self.orient_btn.grid(row=2, column=0, columnspan=2, pady=(4, 4), sticky="ew")

        self.next_ship_lbl = tk.Label(
            alloc_box, text="All 5 ships placed", bg="#ececec", fg="#333333", font=("TkDefaultFont", 9)
        )
        self.next_ship_lbl.grid(row=3, column=0, columnspan=2, sticky="w", pady=(0, 4))

        self.clear_btn = tk.Button(
            alloc_box, text="Clear allocation", command=self._clear_allocation, width=13
        )
        self.clear_btn.grid(row=4, column=0, padx=(0, 4), sticky="ew")

        self.new_alloc_btn = tk.Button(
            alloc_box, text="New allocation", command=self._new_allocation, width=13
        )
        self.new_alloc_btn.grid(row=4, column=1, sticky="ew")

        # 2. Connection / Mode Configuration
        conn_box = tk.LabelFrame(
            right_panel, text="Connection Configuration:", bg="#ececec", padx=8, pady=6
        )
        conn_box.pack(fill=tk.X, pady=(0, 6))

        tk.Radiobutton(
            conn_box,
            text="Play vs Computer (AI)",
            variable=self.conn_mode_var,
            value="ai",
            bg="#ececec",
            command=self._on_conn_mode_change,
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        tk.Radiobutton(
            conn_box,
            text="Play as server",
            variable=self.conn_mode_var,
            value="server",
            bg="#ececec",
            command=self._on_conn_mode_change,
        ).grid(row=1, column=0, columnspan=2, sticky="w")

        tk.Radiobutton(
            conn_box,
            text="Play as client",
            variable=self.conn_mode_var,
            value="client",
            bg="#ececec",
            command=self._on_conn_mode_change,
        ).grid(row=2, column=0, columnspan=2, sticky="w")

        self.ip_lbl = tk.Label(conn_box, text="IP Address:", bg="#ececec")
        self.ip_lbl.grid(row=3, column=0, sticky="w", pady=(4, 0))
        tk.Label(conn_box, text="Port:", bg="#ececec").grid(
            row=3, column=1, sticky="w", padx=(6, 0), pady=(4, 0)
        )

        self.ip_entry = tk.Entry(conn_box, textvariable=self.ip_var, width=15)
        self.ip_entry.grid(row=4, column=0, sticky="ew", pady=(0, 4))

        self.port_entry = tk.Entry(conn_box, textvariable=self.port_var, width=8)
        self.port_entry.grid(row=4, column=1, sticky="ew", padx=(6, 0), pady=(0, 4))

        self.start_btn = tk.Button(
            conn_box, text="Start vs AI", command=self._on_start_pressed, width=12
        )
        self.start_btn.grid(row=5, column=0, padx=(0, 4), sticky="ew")

        self.stop_btn = tk.Button(
            conn_box, text="Stop", command=self._on_stop_pressed, width=12, state=tk.DISABLED
        )
        self.stop_btn.grid(row=5, column=1, sticky="ew")

        # 3. Weapons (Normal, Radar 4x4, Torpedo 3x3)
        weapon_box = tk.LabelFrame(
            right_panel, text="Weapons (Your Turn):", bg="#ececec", padx=8, pady=4
        )
        weapon_box.pack(fill=tk.X, pady=(0, 6))

        self.normal_rb = tk.Radiobutton(
            weapon_box,
            text="Normal Shot (1x1)",
            variable=self.weapon_var,
            value="normal",
            bg="#ececec",
        )
        self.normal_rb.pack(anchor="w")

        self.radar_rb = tk.Radiobutton(
            weapon_box,
            text="Radar 4x4 (Left: 3)",
            variable=self.weapon_var,
            value="radar",
            bg="#ececec",
        )
        self.radar_rb.pack(anchor="w")

        self.torpedo_rb = tk.Radiobutton(
            weapon_box,
            text="Torpedo 3x3 (Left: 2)",
            variable=self.weapon_var,
            value="torpedo",
            bg="#ececec",
        )
        self.torpedo_rb.pack(anchor="w")

        # 4. Chat History
        chat_box = tk.LabelFrame(
            right_panel, text="Chat History:", bg="#ececec", padx=6, pady=4
        )
        chat_box.pack(fill=tk.BOTH, expand=True)

        self.chat_text = scrolledtext.ScrolledText(
            chat_box, height=5, width=28, state=tk.DISABLED, wrap=tk.WORD, font=("TkDefaultFont", 9)
        )
        self.chat_text.pack(fill=tk.BOTH, expand=True, pady=(0, 4))
        self.chat_text.tag_configure("me", foreground="#1b4f72", font=("TkDefaultFont", 9, "bold"))
        self.chat_text.tag_configure("enemy", foreground="#922b21", font=("TkDefaultFont", 9, "bold"))

        chat_input_row = tk.Frame(chat_box, bg="#ececec")
        chat_input_row.pack(fill=tk.X)
        self.chat_entry = tk.Entry(chat_input_row)
        self.chat_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.chat_entry.bind("<Return>", lambda _e: self._send_chat())
        self.send_btn = tk.Button(chat_input_row, text="Send", command=self._send_chat, width=6)
        self.send_btn.pack(side=tk.RIGHT)

        # Bottom: Output log & Status bar
        bottom_box = tk.LabelFrame(self, text="Output:", bg="#ececec", padx=6, pady=4)
        bottom_box.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))

        self.output_text = scrolledtext.ScrolledText(
            bottom_box, height=8, state=tk.DISABLED, wrap=tk.WORD, font=("Consolas", 10)
        )
        self.output_text.pack(fill=tk.BOTH, expand=True)

        status_bar = tk.Label(
            self,
            textvariable=self.status_var,
            bd=1,
            relief=tk.SUNKEN,
            anchor=tk.W,
            bg="#e2e2e2",
            padx=8,
            pady=2,
        )
        status_bar.pack(fill=tk.X)

        self._on_conn_mode_change()
        self._on_alloc_mode_change()

    # ------------------------------------------------------------------ Logging & Chat
    def log_output(self, message: str) -> None:
        ts = datetime.now().strftime("%m/%d/%Y %H:%M:%S")
        self.output_text.configure(state=tk.NORMAL)
        self.output_text.insert(tk.END, f"{ts} - {message}\n")
        self.output_text.see(tk.END)
        self.output_text.configure(state=tk.DISABLED)

    def append_chat(self, sender: str, message: str, is_me: bool) -> None:
        self.chat_text.configure(state=tk.NORMAL)
        tag = "me" if is_me else "enemy"
        self.chat_text.insert(tk.END, f"{sender}: ", tag)
        self.chat_text.insert(tk.END, f"{message}\n")
        self.chat_text.see(tk.END)
        self.chat_text.configure(state=tk.DISABLED)

    def _send_chat(self) -> None:
        text = self.chat_entry.get().strip()
        if not text:
            return
        self.chat_entry.delete(0, tk.END)
        self.append_chat("Me", text, is_me=True)
        if self.conn_mode_var.get() in ("server", "client") and self.net.is_connected:
            self.net.send({"type": "chat", "text": text})
        elif self.conn_mode_var.get() == "ai":
            self.append_chat("Computer", "Good luck! Watch out for my torpedoes.", is_me=False)

    # ------------------------------------------------------------------ Allocation Controls
    def _on_alloc_mode_change(self) -> None:
        mode = self.alloc_mode_var.get()
        if mode == "manual":
            self.orient_btn.configure(state=tk.NORMAL)
        else:
            self.orient_btn.configure(state=tk.DISABLED)
            if not self.game_active and not self.player_board.all_placed():
                self.player_board.auto_place_all()
        self._refresh_all()

    def _toggle_orientation(self) -> None:
        if self.orient_var.get() == "H":
            self.orient_var.set("V")
            self.orient_btn.configure(text="Orient: Vertical")
        else:
            self.orient_var.set("H")
            self.orient_btn.configure(text="Orient: Horizontal")
        self._draw_player_board()

    def _clear_allocation(self) -> None:
        if self.game_active or self.net.is_active:
            messagebox.showwarning("Game Running", "Stop the current game before changing ships.")
            return
        self.player_board.clear()
        self.alloc_mode_var.set("manual")
        self._on_alloc_mode_change()
        self.log_output("Ship allocation cleared. Click on 'Your ships' to place ships manually.")

    def _new_allocation(self) -> None:
        if self.game_active or self.net.is_active:
            messagebox.showwarning("Game Running", "Stop the current game before changing ships.")
            return
        self.player_board.auto_place_all()
        self.alloc_mode_var.set("auto")
        self._on_alloc_mode_change()
        self.log_output("New random ship allocation generated.")

    def _next_manual_ship(self) -> Optional[Tuple[str, int]]:
        idx = len(self.player_board.ships)
        if idx < len(SHIP_DEFS):
            return SHIP_DEFS[idx]
        return None

    # ------------------------------------------------------------------ Canvas Helpers
    @staticmethod
    def _canvas_to_cell(x: int, y: int) -> Optional[Coord]:
        c = (x - HEADER_SIZE) // CELL_SIZE
        r = (y - HEADER_SIZE) // CELL_SIZE
        if 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE:
            return (r, c)
        return None

    def _draw_grid_base(self, canvas: tk.Canvas) -> None:
        canvas.delete("all")
        for i, col_lbl in enumerate(COL_LABELS):
            cx = HEADER_SIZE + i * CELL_SIZE + CELL_SIZE // 2
            canvas.create_text(cx, HEADER_SIZE // 2, text=col_lbl, font=("TkDefaultFont", 9, "bold"))
        for i, row_lbl in enumerate(ROW_LABELS):
            cy = HEADER_SIZE + i * CELL_SIZE + CELL_SIZE // 2
            canvas.create_text(HEADER_SIZE // 2, cy, text=row_lbl, font=("TkDefaultFont", 9, "bold"))

        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                x0 = HEADER_SIZE + c * CELL_SIZE
                y0 = HEADER_SIZE + r * CELL_SIZE
                fill = WATER_COLOR if (r + c) % 2 == 0 else WATER_ALT
                canvas.create_rectangle(
                    x0, y0, x0 + CELL_SIZE, y0 + CELL_SIZE, fill=fill, outline=GRID_LINE
                )

    def _draw_player_board(self) -> None:
        self._draw_grid_base(self.player_canvas)

        # Draw placed ships
        for ship in self.player_board.ships:
            for idx, (r, c) in enumerate(ship.cells):
                x0 = HEADER_SIZE + c * CELL_SIZE + 3
                y0 = HEADER_SIZE + r * CELL_SIZE + 3
                x1 = x0 + CELL_SIZE - 6
                y1 = y0 + CELL_SIZE - 6
                self.player_canvas.create_rectangle(
                    x0, y0, x1, y1, fill=SHIP_COLOR, outline=SHIP_BORDER, width=1.5
                )
                if idx == 0:
                    self.player_canvas.create_text(
                        (x0 + x1) // 2,
                        (y0 + y1) // 2,
                        text=str(ship.size),
                        font=("TkDefaultFont", 8, "bold"),
                        fill="#222222",
                    )

        # Manual placement hover preview
        if (
            not self.game_active
            and self.alloc_mode_var.get() == "manual"
            and self.hover_player_cell is not None
        ):
            nxt = self._next_manual_ship()
            if nxt is not None:
                _name, size = nxt
                r, c = self.hover_player_cell
                orient = self.orient_var.get()
                valid_cells = self.player_board.build_ship_cells(r, c, size, orient)
                color = PREVIEW_OK if valid_cells is not None else PREVIEW_BAD
                for i in range(size):
                    rr = r + (i if orient == "V" else 0)
                    cc = c + (i if orient == "H" else 0)
                    if 0 <= rr < GRID_SIZE and 0 <= cc < GRID_SIZE:
                        x0 = HEADER_SIZE + cc * CELL_SIZE + 2
                        y0 = HEADER_SIZE + rr * CELL_SIZE + 2
                        self.player_canvas.create_rectangle(
                            x0,
                            y0,
                            x0 + CELL_SIZE - 4,
                            y0 + CELL_SIZE - 4,
                            outline=color,
                            width=2.5,
                        )

        # Draw incoming enemy hits/misses
        for (r, c), state in self.player_board.shots_received.items():
            cx = HEADER_SIZE + c * CELL_SIZE + CELL_SIZE // 2
            cy = HEADER_SIZE + r * CELL_SIZE + CELL_SIZE // 2
            if state == "hit":
                self.player_canvas.create_oval(
                    cx - 7, cy - 7, cx + 7, cy + 7, fill=HIT_COLOR, outline="#ffffff", width=1.5
                )
            else:
                self.player_canvas.create_oval(
                    cx - 4, cy - 4, cx + 4, cy + 4, fill=MISS_COLOR, outline="#666666"
                )

    def _draw_enemy_board(self) -> None:
        self._draw_grid_base(self.enemy_canvas)

        # Draw radar markers first
        for (r, c), r_state in self.enemy_radar_view.items():
            if (r, c) in self.enemy_shots_view:
                continue
            x0 = HEADER_SIZE + c * CELL_SIZE + 2
            y0 = HEADER_SIZE + r * CELL_SIZE + 2
            x1 = x0 + CELL_SIZE - 4
            y1 = y0 + CELL_SIZE - 4
            if r_state == "detected":
                self.enemy_canvas.create_rectangle(
                    x0, y0, x1, y1, fill=RADAR_DETECTED_COLOR, outline="#ffffff", width=1.5
                )
                self.enemy_canvas.create_text(
                    (x0 + x1) // 2,
                    (y0 + y1) // 2,
                    text="?",
                    font=("TkDefaultFont", 10, "bold"),
                    fill="#111111",
                )
            else:
                self.enemy_canvas.create_rectangle(
                    x0, y0, x1, y1, fill=RADAR_CLEAR_COLOR, outline=GRID_LINE
                )

        # Draw shots
        for (r, c), state in self.enemy_shots_view.items():
            cx = HEADER_SIZE + c * CELL_SIZE + CELL_SIZE // 2
            cy = HEADER_SIZE + r * CELL_SIZE + CELL_SIZE // 2
            if state == "hit":
                self.enemy_canvas.create_oval(
                    cx - 8, cy - 8, cx + 8, cy + 8, fill=HIT_COLOR, outline="#111111", width=1.5
                )
            else:
                self.enemy_canvas.create_oval(
                    cx - 4, cy - 4, cx + 4, cy + 4, fill=MISS_COLOR, outline="#444444"
                )

        # Hover targeting preview when it's player's turn
        if self.game_active and self.my_turn and self.hover_enemy_cell is not None:
            r, c = self.hover_enemy_cell
            weapon = self.weapon_var.get()
            for rr, cc in get_area_cells(r, c, weapon):
                x0 = HEADER_SIZE + cc * CELL_SIZE + 2
                y0 = HEADER_SIZE + rr * CELL_SIZE + 2
                self.enemy_canvas.create_rectangle(
                    x0,
                    y0,
                    x0 + CELL_SIZE - 4,
                    y0 + CELL_SIZE - 4,
                    outline=PREVIEW_TARGET,
                    width=2,
                )

    def _refresh_all(self) -> None:
        self._draw_player_board()
        self._draw_enemy_board()

        nxt = self._next_manual_ship()
        if nxt is None:
            self.next_ship_lbl.configure(text="All 5 ships placed (ready)")
        else:
            self.next_ship_lbl.configure(text=f"Next: {nxt[0]} ({nxt[1]} cells)")

        self.radar_rb.configure(
            text=f"Radar 4x4 (Left: {self.radar_left})",
            state=tk.NORMAL if (self.game_active and self.my_turn and self.radar_left > 0) else tk.DISABLED,
        )
        self.torpedo_rb.configure(
            text=f"Torpedo 3x3 (Left: {self.torpedo_left})",
            state=tk.NORMAL if (self.game_active and self.my_turn and self.torpedo_left > 0) else tk.DISABLED,
        )
        self.normal_rb.configure(
            state=tk.NORMAL if (self.game_active and self.my_turn) else tk.DISABLED
        )

        # Fallback to normal if selected special weapon has 0 left
        if self.weapon_var.get() == "radar" and self.radar_left <= 0:
            self.weapon_var.set("normal")
        if self.weapon_var.get() == "torpedo" and self.torpedo_left <= 0:
            self.weapon_var.set("normal")

    # ------------------------------------------------------------------ Canvas Events
    def _on_player_hover(self, event: tk.Event) -> None:
        cell = self._canvas_to_cell(event.x, event.y)
        if cell != self.hover_player_cell:
            self.hover_player_cell = cell
            if not self.game_active and self.alloc_mode_var.get() == "manual":
                self._draw_player_board()

    def _clear_player_hover(self) -> None:
        self.hover_player_cell = None
        if not self.game_active and self.alloc_mode_var.get() == "manual":
            self._draw_player_board()

    def _on_player_click(self, event: tk.Event) -> None:
        if self.game_active or self.alloc_mode_var.get() != "manual":
            return
        cell = self._canvas_to_cell(event.x, event.y)
        if cell is None:
            return
        nxt = self._next_manual_ship()
        if nxt is None:
            return
        name, size = nxt
        r, c = cell
        orient = self.orient_var.get()
        if self.player_board.place_ship(name, size, r, c, orient) is None:
            self.log_output(f"Invalid placement for {name} ({size}) at {coord_to_str(r, c)}.")
            return
        self.log_output(f"Placed {name} ({size}) at {coord_to_str(r, c)}.")
        self._refresh_all()

    def _on_enemy_hover(self, event: tk.Event) -> None:
        cell = self._canvas_to_cell(event.x, event.y)
        if cell != self.hover_enemy_cell:
            self.hover_enemy_cell = cell
            if self.game_active and self.my_turn:
                self._draw_enemy_board()

    def _clear_enemy_hover(self) -> None:
        self.hover_enemy_cell = None
        if self.game_active:
            self._draw_enemy_board()

    def _on_enemy_click(self, event: tk.Event) -> None:
        if not self.game_active or not self.my_turn:
            return
        cell = self._canvas_to_cell(event.x, event.y)
        if cell is None:
            return

        r, c = cell
        weapon = self.weapon_var.get()

        if weapon == "normal":
            if (r, c) in self.enemy_shots_view:
                self.log_output(f"Already attacked {coord_to_str(r, c)}. Choose another cell.")
                return
            self._execute_player_attack("normal", r, c)
        elif weapon == "radar":
            if self.radar_left <= 0:
                self.weapon_var.set("normal")
                self._refresh_all()
                return
            self.radar_left -= 1
            self._execute_player_attack("radar", r, c)
        elif weapon == "torpedo":
            if self.torpedo_left <= 0:
                self.weapon_var.set("normal")
                self._refresh_all()
                return
            self.torpedo_left -= 1
            self._execute_player_attack("torpedo", r, c)

    # ------------------------------------------------------------------ Mode & Connection
    def _on_conn_mode_change(self) -> None:
        mode = self.conn_mode_var.get()
        if mode == "ai":
            self.ip_lbl.configure(text="IP Address:")
            self.ip_entry.configure(state=tk.DISABLED)
            self.port_entry.configure(state=tk.DISABLED)
            self.start_btn.configure(text="Start vs AI")
        elif mode == "server":
            self.ip_lbl.configure(text="My IP Address:")
            self.ip_entry.configure(state=tk.NORMAL)
            self.port_entry.configure(state=tk.NORMAL)
            self.start_btn.configure(text="Start Server")
        else:
            self.ip_lbl.configure(text="Server IP:")
            self.ip_entry.configure(state=tk.NORMAL)
            self.port_entry.configure(state=tk.NORMAL)
            self.start_btn.configure(text="Connect")

    def _set_controls_running(self, running: bool) -> None:
        state_idle = tk.DISABLED if running else tk.NORMAL
        self.start_btn.configure(state=state_idle)
        self.stop_btn.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.clear_btn.configure(state=state_idle)
        self.new_alloc_btn.configure(state=state_idle)

    def _reset_combat(self) -> None:
        self.player_board.reset_combat_state()
        self.enemy_shots_view.clear()
        self.enemy_radar_view.clear()
        self.radar_left = 3
        self.torpedo_left = 2
        self.weapon_var.set("normal")
        self.my_turn = False
        self.my_roll = None
        self.enemy_roll = None

    def _on_start_pressed(self) -> None:
        if not self.player_board.all_placed():
            messagebox.showwarning(
                "Ships Not Ready",
                "Please place all 5 ships first (or use Automatic allocation).",
            )
            return

        mode = self.conn_mode_var.get()
        self._reset_combat()

        if mode == "ai":
            self.ai_player = AIPlayer()
            self.game_active = True
            self.my_turn = True
            self._set_controls_running(True)
            self.status_var.set("Playing vs Computer — It is your turn!")
            self.log_output("Started game vs Computer (AI). You have 3 Radars (4x4) and 2 Torpedoes (3x3).")
            self.log_output("It is your turn!")
            self._refresh_all()
            return

        host = self.ip_var.get().strip() or "127.0.0.1"
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid Port", "Please enter a valid numeric port (e.g., 9090).")
            return

        self._set_controls_running(True)
        if mode == "server":
            self.status_var.set(f"Server listening on {host}:{port}...")
            self.net.start_server(host, port)
        else:
            self.status_var.set(f"Connecting to {host}:{port}...")
            self.net.connect_client(host, port)

    def _on_stop_pressed(self) -> None:
        if self.net.is_connected:
            self.net.send({"type": "bye"})
        self.net.stop()
        self.game_active = False
        self.my_turn = False
        self.ai_player = None
        self._set_controls_running(False)
        self.status_var.set("Game stopped.")
        self._refresh_all()

    # ------------------------------------------------------------------ Player Attack & AI Turn
    def _execute_player_attack(self, weapon: str, r: int, c: int) -> None:
        self.my_turn = False
        mode = self.conn_mode_var.get()

        if mode == "ai" and self.ai_player is not None:
            if weapon == "normal":
                self.log_output(f"Your bomb goes to: {coord_to_str(r, c)}")
                res = self.ai_player.board.receive_shot(r, c)
                self._apply_player_shot_result(res)
            elif weapon == "radar":
                self.log_output(
                    f"Your Radar (4x4) scans around {coord_to_str(r, c)} (Left: {self.radar_left})"
                )
                res = self.ai_player.board.receive_radar(r, c)
                self._apply_player_radar_result(res)
            elif weapon == "torpedo":
                self.log_output(
                    f"Your Torpedo (3x3) strikes {coord_to_str(r, c)}! (Left: {self.torpedo_left})"
                )
                res = self.ai_player.board.receive_torpedo(r, c)
                self._apply_player_torpedo_result(res)

            self._refresh_all()
            if self.game_active:
                self.status_var.set("Computer is thinking...")
                self.after(550, self._run_ai_turn)
            return

        # Network mode
        if weapon == "normal":
            self.log_output(f"Your bomb goes to: {coord_to_str(r, c)}")
        elif weapon == "radar":
            self.log_output(
                f"Your Radar (4x4) scans at {coord_to_str(r, c)} (Left: {self.radar_left})"
            )
        elif weapon == "torpedo":
            self.log_output(
                f"Your Torpedo (3x3) strikes {coord_to_str(r, c)} (Left: {self.torpedo_left})"
            )

        self.status_var.set("Waiting for enemy response...")
        self.net.send({"type": "attack", "weapon": weapon, "r": r, "c": c})
        self._refresh_all()

    def _apply_player_shot_result(self, res: dict) -> None:
        coord = tuple(res["coord"])
        if res["hit"]:
            self.enemy_shots_view[coord] = "hit"
            self.log_output("Good job, you hit your enemy!")
            if res.get("sunk_ship"):
                self.log_output(f"You sunk enemy's {res['sunk_ship']}!")
        else:
            self.enemy_shots_view[coord] = "miss"
            self.log_output("You missed.")

        if res.get("game_over"):
            self._finish_game(player_won=True)

    def _apply_player_radar_result(self, res: dict) -> None:
        detected = [tuple(pt) for pt in res["detected"]]
        clear = [tuple(pt) for pt in res["clear"]]
        for pt in clear:
            if pt not in self.enemy_radar_view:
                self.enemy_radar_view[pt] = "clear"
        for pt in detected:
            self.enemy_radar_view[pt] = "detected"
        self.log_output(f"Radar report: {len(detected)} ship cell(s) detected in 4x4 area!")

    def _apply_player_torpedo_result(self, res: dict) -> None:
        for item in res["results"]:
            coord = tuple(item["coord"])
            if not item.get("already_shot"):
                self.enemy_shots_view[coord] = "hit" if item["hit"] else "miss"
        self.log_output(
            f"Torpedo impact: {res['hits']} hit(s), {res['misses']} miss(es)."
        )
        for name in res.get("sunk_ships", []):
            self.log_output(f"You sunk enemy's {name}!")
        if res.get("game_over"):
            self._finish_game(player_won=True)

    def _run_ai_turn(self) -> None:
        if not self.game_active or self.ai_player is None:
            return
        weapon, (r, c) = self.ai_player.choose_move()

        if weapon == "normal":
            self.log_output(f"Computer attacked you on: {coord_to_str(r, c)}")
            res = self.player_board.receive_shot(r, c)
            self.ai_player.record_attack_result("normal", res)
            if res["hit"]:
                self.log_output("Computer hit your ship!")
                if res["sunk_ship"]:
                    self.log_output(f"Computer sunk your {res['sunk_ship']}!")
            else:
                self.log_output("Computer missed.")
            if res["game_over"]:
                self._refresh_all()
                self._finish_game(player_won=False)
                return

        elif weapon == "radar":
            self.ai_player.radar_left -= 1
            self.log_output(f"Computer used Radar (4x4) near {coord_to_str(r, c)}!")
            res = self.player_board.receive_radar(r, c)
            self.ai_player.record_attack_result("radar", res)
            self.log_output(f"Computer's radar detected {len(res['detected'])} cell(s).")

        elif weapon == "torpedo":
            self.ai_player.torpedo_left -= 1
            self.log_output(f"Computer launched Torpedo (3x3) at {coord_to_str(r, c)}!")
            res = self.player_board.receive_torpedo(r, c)
            self.ai_player.record_attack_result("torpedo", res)
            self.log_output(
                f"Computer torpedo result: {res['hits']} hit(s), {res['misses']} miss(es)."
            )
            for name in res["sunk_ships"]:
                self.log_output(f"Computer sunk your {name}!")
            if res["game_over"]:
                self._refresh_all()
                self._finish_game(player_won=False)
                return

        self.my_turn = True
        self.status_var.set("It is your turn!")
        self.log_output("It is your turn!")
        self._refresh_all()

    # ------------------------------------------------------------------ Network Callbacks
    def _on_net_connected(self, _peer: str) -> None:
        self.my_roll = random.randint(1, 100)
        self.net.send({"type": "hello", "roll": self.my_roll})

    def _on_net_message(self, msg: dict) -> None:
        mtype = msg.get("type")

        if mtype == "hello":
            self.enemy_roll = int(msg.get("roll", 0))
            if self.my_roll is None:
                self.my_roll = random.randint(1, 100)
                self.net.send({"type": "hello", "roll": self.my_roll})

            # Tie-breaker: server wins ties
            if self.my_roll == self.enemy_roll:
                i_start = self.net.role == "server"
            else:
                i_start = self.my_roll > self.enemy_roll

            self.game_active = True
            self.my_turn = i_start
            self.log_output(
                f"You chose: {self.my_roll}, and your enemy chose: {self.enemy_roll}"
            )
            if i_start:
                self.log_output("You will start playing!")
                self.status_var.set("Connected — It is your turn!")
            else:
                self.log_output("Your enemy will start playing!")
                self.status_var.set("Connected — Enemy's turn...")
            self._refresh_all()

        elif mtype == "chat":
            self.append_chat("Enemy", msg.get("text", ""), is_me=False)

        elif mtype == "attack":
            weapon = msg.get("weapon", "normal")
            r = int(msg["r"])
            c = int(msg["c"])

            if weapon == "normal":
                self.log_output(f"Your enemy attacked you on: {coord_to_str(r, c)}")
                res = self.player_board.receive_shot(r, c)
                if res["hit"]:
                    self.log_output("Your enemy hit you!")
                    if res["sunk_ship"]:
                        self.log_output(f"Your enemy sunk your {res['sunk_ship']}!")
                else:
                    self.log_output("Your enemy missed!")
                self.net.send({"type": "attack_result", "weapon": "normal", "result": res})
                game_over = res["game_over"]

            elif weapon == "radar":
                self.log_output(f"Your enemy scanned {coord_to_str(r, c)} with Radar (4x4)!")
                res = self.player_board.receive_radar(r, c)
                self.net.send({"type": "attack_result", "weapon": "radar", "result": res})
                game_over = False

            elif weapon == "torpedo":
                self.log_output(f"Your enemy launched Torpedo (3x3) at {coord_to_str(r, c)}!")
                res = self.player_board.receive_torpedo(r, c)
                self.log_output(
                    f"Enemy torpedo hit {res['hits']} cell(s)!"
                )
                for name in res["sunk_ships"]:
                    self.log_output(f"Your enemy sunk your {name}!")
                self.net.send({"type": "attack_result", "weapon": "torpedo", "result": res})
                game_over = res["game_over"]
            else:
                game_over = False

            self._refresh_all()
            if game_over:
                self._finish_game(player_won=False)
            else:
                self.my_turn = True
                self.status_var.set("It is your turn!")
                self.log_output("It is your turn!")
                self._refresh_all()

        elif mtype == "attack_result":
            weapon = msg.get("weapon", "normal")
            res = msg.get("result", {})
            if weapon == "normal":
                self._apply_player_shot_result(res)
            elif weapon == "radar":
                self._apply_player_radar_result(res)
            elif weapon == "torpedo":
                self._apply_player_torpedo_result(res)

            if self.game_active:
                self.status_var.set("Enemy's turn...")
            self._refresh_all()

        elif mtype == "bye":
            self.log_output("Enemy left the game.")
            self._on_net_disconnected("Enemy left the game.")

    def _on_net_disconnected(self, reason: str) -> None:
        if self.game_active or self.net.is_active:
            self.net.stop(silent=True)
            self.game_active = False
            self.my_turn = False
            self._set_controls_running(False)
            self.status_var.set(f"Disconnected: {reason}")
            self._refresh_all()

    # ------------------------------------------------------------------ End Game & Cleanup
    def _finish_game(self, player_won: bool) -> None:
        self.game_active = False
        self.my_turn = False
        self._set_controls_running(False)
        if player_won:
            self.log_output("VICTORY! You sunk all enemy ships!")
            self.status_var.set("Victory! All enemy ships sunk.")
            messagebox.showinfo("Victory!", "Congratulations! You sunk all enemy ships!")
        else:
            self.log_output("DEFEAT! All your ships were sunk.")
            self.status_var.set("Defeat! All your ships were sunk.")
            messagebox.showinfo("Defeat", "All your ships were sunk!")
        self.net.stop(silent=True)
        self._refresh_all()

    def _on_close(self) -> None:
        if self.net.is_connected:
            self.net.send({"type": "bye"})
        self.net.stop(silent=True)
        self.destroy()


if __name__ == "__main__":
    app = BattleshipApp()
    app.mainloop()
