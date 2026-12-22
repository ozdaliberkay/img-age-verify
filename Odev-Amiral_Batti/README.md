# BattleShip v1.0 (Amiral Battı)

Python (Tkinter + TCP Socket) ile geliştirilmiş Amiral Battı oyunu.

## Özellikler
- **UI:** 10x10 `Your ships` ve `Your enemy` tahtaları, manuel/otomatik gemi yerleştirme, sohbet (`Chat History`) ve zaman damgalı log (`Output`).
- **Bilgisayara Karşı (AI):** Akıllı avlanma/takip (Hunt/Target) algoritması ve özel yetenek kullanan yapay zeka.
- **Network (TCP Soket):** Server / Client seçimi, IP ve Port üzerinden gerçek zamanlı çok oyunculu oyun ve sohbet.
- **Özel Yetenekler (Hamle sırası sizdeyken):**
  - **3 Radar (4x4):** Seçilen 4x4 alanı hasar vermeden tarar ve gemi bulunan kareleri `?` ile işaretler.
  - **2 Torpido (3x3):** Seçilen merkez etrafındaki 3x3 alandaki tüm kareleri tek hamlede vurur.

## Çalıştırma
```bash
python3 main.py
```

### Network (İki Kişi) Test Etme
Aynı bilgisayarda test etmek için iki ayrı terminalden `python3 main.py` çalıştırın:
1. İlk pencerede **Play as server** seçin, IP alanına `127.0.0.1`, Port alanına `9090` yazıp **Start Server**'a basın.
2. İkinci pencerede **Play as client** seçin, IP `127.0.0.1`, Port `9090` ile **Connect**'e basın.

## Otomatik Testler
```bash
python3 -m unittest test_game.py
```
