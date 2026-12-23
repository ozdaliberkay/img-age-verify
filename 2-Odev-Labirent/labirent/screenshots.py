"""Dokümantasyon için ekran görüntülerini otomatik (ekransız) üretir.
Kullanım:  python screenshots.py   ->  screenshots/ klasörüne PNG kaydeder
"""
import os
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # pylint: disable=wrong-import-position
from game import App  # pylint: disable=wrong-import-position
from network import DEFAULT_PORT, connect  # pylint: disable=wrong-import-position

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")
os.makedirs(OUT, exist_ok=True)


def save(app, name):  # pylint: disable=redefined-outer-name
    if app.state in ("play", "won"):      # ekransız çalıştığı için süreyi hamleye göre ayarla
        app.start_time = time.time() - app.mouse.moves * app.ai_delay
        app.end_time = None if app.state == "play" else time.time()
    app.draw()
    pygame.image.save(app.screen, os.path.join(OUT, name))
    print("kaydedildi:", name)


app = App()

# 1) Menü
save(app, "01_menu.png")

# 2) Kullanıcı modu: birkaç hamle yapılmış hali
app.start_mode(0)
for d in ["RIGHT", "RIGHT", "DOWN", "DOWN", "RIGHT", "RIGHT", "UP", "UP", "RIGHT", "UP"]:
    app.facing[1] = d
    app.mouse.move(d)
save(app, "02_kullanici.png")

# 3) Hafıza (0/1) algoritması: yolun ortasında
app.start_mode(1)
for _ in range(40):
    d = app.agent.step()
    app.facing[1] = d
save(app, "03_hafiza_ara.png")
# ...peynir yolu hariç her yeri gezip peynirin yoluna gireceği an
corridor = app.maze.cheese_corridor()
while not (app.agent.phase == "corridor"
           and any(n in corridor for _, n in app.maze.neighbors(app.mouse.pos))):
    d = app.agent.step()
    app.facing[1] = d
save(app, "04a_hafiza_peynir_yolu.png")
# ...tüm kutuları gezip peynirde bittiği an
while not app.agent.done:
    d = app.agent.step()
    if d:
        app.facing[1] = d
app.update()
save(app, "04_hafiza_bulundu.png")

# 4) Q-Learning: eğitilmiş politika ile bulduğu an
app.start_mode(2)
while app.plan:
    d = app.plan.pop(0)
    app.facing[1] = d
    app.mouse.move(d)
app.update()
save(app, "05_qlearning.png")

# 5) Çoklu kullanıcı: gerçek soket bağlantısı (aynı bilgisayarda)
app.start_mode(3)
save(app, "06_cok_oyunculu_bekleme.png")
client = connect("127.0.0.1", DEFAULT_PORT)
for _ in range(50):
    app.update()
    if app.state == "net":
        break
    time.sleep(0.02)
host_moves = ["RIGHT", "RIGHT", "DOWN", "DOWN", "RIGHT", "RIGHT", "UP", "UP", "RIGHT", "RIGHT"]
client_moves = ["RIGHT", "RIGHT", "UP", "UP", "LEFT", "LEFT", "UP", "UP"]
for d in host_moves:
    app.facing[1] = d
    app.net.apply_move(1, d)
    app.conn.send(app.net.to_dict())
for d in client_moves:
    client.send({"type": "move", "dir": d})
time.sleep(0.3)
app.update()
save(app, "07_cok_oyunculu_host.png")
app.close_network()
client.close()
pygame.quit()
