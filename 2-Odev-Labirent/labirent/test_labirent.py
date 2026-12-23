"""
Labirent oyunu - Test Case'ler (unittest)

Çalıştırma:  python -m unittest -v test_labirent.py
             (veya: python -m pytest -v)

Testler ekran açmaz; sadece oyun mantığını (maze, agents, network) sınar.
"""

import time
import unittest

from agents import MemoryAgent, QLearningAgent
from maze import Maze, Mouse
from network import Host, NetGame, connect

# Testlerin her seferinde aynı sonucu vermesi için küçük, bilinen bir harita
SMALL_MAP = [
    "#######",
    "#1..#C#",
    "#.#.#.#",
    "#.#...#",
    "#######",
]


class TC1_HamleVeDuvarKontrolu(unittest.TestCase):  # pylint: disable=invalid-name
    """TC-1: Kullanıcı hareketi, duvar kontrolü ve hamle sayacı (Hamle Modu)."""

    def setUp(self):
        self.maze = Maze(SMALL_MAP)
        self.mouse = Mouse(self.maze, 1)

    def test_duvara_hareket_engellenir_ve_hamle_sayilmaz(self):
        self.assertFalse(self.mouse.move("UP"))          # yukarısı duvar
        self.assertFalse(self.mouse.move("LEFT"))        # solu duvar
        self.assertEqual(self.mouse.pos, (1, 1))
        self.assertEqual(self.mouse.moves, 0)
        self.assertEqual(self.mouse.bumps, 2)

    def test_gecerli_hamleler_sayilir_ve_peynir_bulunur(self):
        for d in ["RIGHT", "RIGHT", "DOWN", "DOWN", "RIGHT", "RIGHT", "UP", "UP"]:
            self.assertTrue(self.mouse.move(d), d)
        self.assertTrue(self.mouse.found_cheese)
        self.assertEqual(self.mouse.moves, 8)
        # Peynir bulunduktan sonra yeni hamle kabul edilmez
        self.assertFalse(self.mouse.move("DOWN"))
        self.assertEqual(self.mouse.moves, 8)


class TC2_HafizaliAlgoritma(unittest.TestCase):  # pylint: disable=invalid-name
    """TC-2: Bilgisayar (kendi algoritmamız) en kısa yolu değil, labirentteki
    TÜM kutuları gezer; geçilen her yer hafızada 1 olarak tutulur, duvara
    hiç çarpılmaz; peynirin olduğu yola (koridora) EN SON girilir ve
    peynir, girilen en son kutudur."""

    def test_tum_kutular_gezilir_ve_peynir_yoluna_en_son_girilir(self):
        maze = Maze()
        mouse = Mouse(maze, 1)
        agent = MemoryAgent(maze, mouse)

        self.assertTrue(agent.solve())
        self.assertTrue(mouse.found_cheese)                # en sonda peynirde
        self.assertEqual(mouse.bumps, 0)                   # duvara hiç çarpmadı

        # Duvar olmayan her kutu 1 (gezildi), duvarlar 0 olmalı
        open_cells = [(r, c) for r in range(maze.height) for c in range(maze.width)
                      if maze.is_open((r, c))]
        for (r, c) in open_cells:
            self.assertEqual(agent.memory[r][c], 1, (r, c))
        for (r, c) in maze.walls:
            self.assertEqual(agent.memory[r][c], 0)
        self.assertEqual(set(mouse.path), set(open_cells))

        # Peynire sadece en son hamlede girildi: ondan önce peynir hariç
        # bütün kutular gezilmişti
        self.assertEqual(mouse.path.count(maze.cheese), 1)
        self.assertEqual(mouse.path[-1], maze.cheese)
        others = set(open_cells) - {maze.cheese}
        self.assertEqual(set(mouse.path[:-1]), others)
        # Peynirin olduğu yola, yol dışındaki bütün kutular gezildikten
        # sonra girildi
        corridor = maze.cheese_corridor()
        first_entry = min(i for i, p in enumerate(mouse.path) if p in corridor)
        self.assertEqual(set(mouse.path[:first_entry]), set(open_cells) - corridor)
        # Peynir yolu gezintinin ortasında fark edilmişti ama en sona bırakıldı
        self.assertIsNotNone(agent.cheese_seen_at)
        self.assertLess(agent.cheese_seen_at, first_entry)

    def test_once_bilinmeyen_hucreye_gider(self):
        maze = Maze(SMALL_MAP)
        mouse = Mouse(maze, 1)
        agent = MemoryAgent(maze, mouse)
        agent.step()                                       # (1,1) -> 0 olan bir komşu
        first = mouse.pos
        self.assertEqual(agent.memory[first[0]][first[1]], 1)
        # Hiçbir hücreye, 0 olan bir seçenek varken ikinci kez girilmez:
        # her koridordan en fazla bir gidiş bir dönüş yapılır
        agent.solve()
        self.assertTrue(mouse.found_cheese)
        self.assertEqual(mouse.path[-1], maze.cheese)
        self.assertEqual(mouse.path.count(maze.cheese), 1)


class TC3_ReinforcementLearning(unittest.TestCase):  # pylint: disable=invalid-name
    """TC-3: Q-Learning ajanı eğitimden sonra peynire en kısa yoldan gider."""

    def test_egitilen_ajan_en_kisa_yolu_bulur(self):
        maze = Maze()
        agent = QLearningAgent(maze, seed=42)
        agent.train(episodes=500)

        mouse = Mouse(maze, 1)
        for d in agent.greedy_path():
            self.assertTrue(mouse.move(d), "Öğrenilen yol duvara çarpmamalı")
        self.assertTrue(mouse.found_cheese)
        self.assertEqual(mouse.moves, maze.shortest_path_length(mouse.start))

    def test_ogrenme_ile_bolum_suresi_kisalir(self):
        agent = QLearningAgent(Maze(), seed=7)
        steps = agent.train(episodes=500)
        first = sum(steps[:20]) / 20
        last = sum(steps[-20:]) / 20
        self.assertLess(last, first / 5)


class TC4_CokluKullaniciSoket(unittest.TestCase):  # pylint: disable=invalid-name
    """Ek test: İki fare soket üzerinden aynı oyunu oynar (localhost)."""

    def test_istemci_hamlesi_sunucuda_uygulanir_ve_kazanan_belirlenir(self):
        host = Host(port=0, bind="127.0.0.1")          # 0 = boş port seç
        client = connect("127.0.0.1", host.port)
        try:
            for _ in range(100):
                if host.connection:
                    break
                time.sleep(0.01)
            self.assertIsNotNone(host.connection)

            game = NetGame(Maze(SMALL_MAP))
            game.mice[2].start = game.mice[2].pos = (3, 1)

            client.send({"type": "move", "dir": "UP"})
            msg = self._wait(host.connection)
            self.assertEqual(msg, {"type": "move", "dir": "UP"})
            self.assertTrue(game.apply_move(2, msg["dir"]))
            self.assertEqual(game.mice[2].pos, (2, 1))
            self.assertEqual(game.mice[2].moves, 1)

            # 1. fare peyniri bulur -> kazanan 1, durum istemciye gider
            for d in ["RIGHT", "RIGHT", "DOWN", "DOWN", "RIGHT", "RIGHT", "UP", "UP"]:
                game.apply_move(1, d)
            host.connection.send(game.to_dict())
            state = self._wait(client)
            mirror = NetGame(Maze(SMALL_MAP))
            mirror.load_dict(state)
            self.assertEqual(mirror.winner, 1)
            self.assertEqual(mirror.mice[1].moves, 8)
            self.assertEqual(mirror.mice[2].pos, (2, 1))
            # Kazanan belli olunca yeni hamle kabul edilmez
            self.assertFalse(game.apply_move(2, "DOWN"))
        finally:
            client.close()
            host.close()

    @staticmethod
    def _wait(conn, timeout=2.0):
        end = time.time() + timeout
        while time.time() < end:
            msgs = conn.messages()
            if msgs:
                return msgs[0]
            time.sleep(0.01)
        raise AssertionError("Mesaj gelmedi")


if __name__ == "__main__":
    unittest.main(verbosity=2)
