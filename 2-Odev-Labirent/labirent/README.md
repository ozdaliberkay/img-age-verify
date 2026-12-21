# Labirent – Fare ve Peynir

Yazılım Sınama dersi sınıf çalışması (Labirent-4).

## Kurulum ve çalıştırma

```
pip install -r requirements.txt
python game.py
```

## Modlar

| Tuş | Mod |
|---|---|
| 1 | Kullanıcı peyniri bulsun (ok tuşları / WASD) |
| 2 | Bilgisayar bulsun – Hafıza (0/1) algoritması |
| 3 | Bilgisayar bulsun – Reinforcement Learning (Q-Learning) |
| 4 | Çoklu kullanıcı – Oyun kur (host, 1. fare) |
| 5 | Çoklu kullanıcı – Oyuna bağlan (IP yaz, 2. fare) |

Oyun içi: `R` yeniden başlat, `+`/`-` bilgisayar hızı, `H` 0/1 hafızayı göster/gizle, `ESC` menü.
Hamle sayısı tüm modlarda tutulur; duvara çarpma hamle sayılmaz.

Çoklu kullanıcı: iki bilgisayar aynı ağda olmalı. Biri 4'e basar, ekrandaki IP'yi
diğerine söyler; diğeri 5'e basıp bu IP'yi yazar. Port: 5555 (güvenlik duvarında izin verilmeli).
Aynı bilgisayarda denemek için iki pencere açıp IP olarak `127.0.0.1` kullanılabilir.

## Testler

```
python -m unittest -v test_labirent.py
```

## Dosyalar

- `maze.py` – labirent ve fare (hareket, duvar kontrolü, hamle sayacı)
- `agents.py` – hafızalı (0/1) algoritma ve Q-Learning ajanı
- `network.py` – soket (TCP) ile çoklu kullanıcı
- `game.py` – pygame arayüzü ve menü
- `test_labirent.py` – test case'ler
- `screenshots.py` – dokümandaki ekran görüntülerini üretir
