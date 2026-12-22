"""Automated unit and integration tests for Battleship."""

import threading
import time
import unittest

from game_logic import AIPlayer, Board, get_area_cells
from network import NetworkManager


class TestBoardAndWeapons(unittest.TestCase):
    def test_auto_place_all_ships(self) -> None:
        board = Board()
        board.auto_place_all()
        self.assertTrue(board.all_placed())
        self.assertEqual(len(board.ships), 5)
        self.assertEqual(len(board.cell_to_ship), 17)

    def test_manual_placement_overlap_and_bounds(self) -> None:
        board = Board()
        self.assertIsNotNone(board.place_ship("Carrier", 5, 0, 0, "H"))
        # Overlapping
        self.assertIsNone(board.place_ship("Battleship", 4, 0, 2, "V"))
        # Out of bounds
        self.assertIsNone(board.place_ship("Battleship", 4, 8, 8, "H"))

    def test_radar_4x4_does_not_damage_and_stays_in_bounds(self) -> None:
        board = Board()
        board.place_ship("Destroyer", 2, 0, 0, "H")
        # Even at bottom-right corner (9, 9), radar shifts to stay 4x4 (16 cells)
        area_corner = get_area_cells(9, 9, "radar")
        self.assertEqual(len(area_corner), 16)

        res = board.receive_radar(0, 0)
        self.assertEqual(len(res["area"]), 16)
        self.assertIn((0, 0), res["detected"])
        self.assertIn((0, 1), res["detected"])
        self.assertEqual(len(board.shots_received), 0)
        self.assertFalse(board.all_sunk())

    def test_torpedo_3x3_hits_and_clips_bounds(self) -> None:
        board = Board()
        board.place_ship("Destroyer", 2, 0, 0, "H")
        # Corner (0, 0) clips 3x3 to 2x2 = 4 cells
        res = board.receive_torpedo(0, 0)
        self.assertEqual(len(res["results"]), 4)
        self.assertEqual(res["hits"], 2)
        self.assertEqual(res["misses"], 2)
        self.assertIn("Destroyer", res["sunk_ships"])
        self.assertTrue(res["game_over"])


class TestAIPlayer(unittest.TestCase):
    def test_ai_never_repeats_shots_and_can_finish_game(self) -> None:
        player_board = Board()
        player_board.auto_place_all()
        ai = AIPlayer()

        turns = 0
        while not player_board.all_sunk() and turns < 120:
            weapon, (r, c) = ai.choose_move()
            if weapon == "normal":
                self.assertNotIn((r, c), ai.shot_history)
                res = player_board.receive_shot(r, c)
                ai.record_attack_result("normal", res)
            elif weapon == "radar":
                ai.radar_left -= 1
                res = player_board.receive_radar(r, c)
                ai.record_attack_result("radar", res)
            elif weapon == "torpedo":
                ai.torpedo_left -= 1
                res = player_board.receive_torpedo(r, c)
                ai.record_attack_result("torpedo", res)
            turns += 1

        self.assertTrue(player_board.all_sunk())


class TestTCPNetworking(unittest.TestCase):
    def test_server_client_exchange(self) -> None:
        server_msgs = []
        client_msgs = []
        server_connected = threading.Event()
        client_connected = threading.Event()
        client_got_msg = threading.Event()

        srv = NetworkManager(
            on_connected=lambda _p: server_connected.set(),
            on_message=lambda m: server_msgs.append(m),
            on_disconnected=lambda _r: None,
            on_log=lambda _t: None,
        )
        cli = NetworkManager(
            on_connected=lambda _p: client_connected.set(),
            on_message=lambda m: (client_msgs.append(m), client_got_msg.set()),
            on_disconnected=lambda _r: None,
            on_log=lambda _t: None,
        )

        port = 19091
        srv.start_server("127.0.0.1", port)
        time.sleep(0.15)
        cli.connect_client("127.0.0.1", port)

        self.assertTrue(server_connected.wait(timeout=3.0))
        self.assertTrue(client_connected.wait(timeout=3.0))

        self.assertTrue(srv.send({"type": "chat", "text": "hello from server"}))
        self.assertTrue(client_got_msg.wait(timeout=3.0))
        self.assertEqual(client_msgs[0]["text"], "hello from server")

        cli.stop(silent=True)
        srv.stop(silent=True)


if __name__ == "__main__":
    unittest.main()
