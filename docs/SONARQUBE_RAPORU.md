# SonarQube Kalite Analizi

| Alan | Değer |
|---|---|
| Proje | Görsel Doğrulama & Yaş Tahmini Platformu (`ozdaliberkay_img-age-verify`) |
| Sürüm | 0.2.1 |
| Analiz tarihi | 24.12.2026 12:02 |
| Sunucu | [SonarQube Cloud](https://sonarcloud.io/project/overview?id=ozdaliberkay_img-age-verify) |
| Çalıştırma | GitHub Actions – `.github/workflows/build.yml` |
| Quality Gate | **Passed** (Sonar way) |

## Özet metrikler

| Ölçüt | Değer |
|---|---|
| Açık issue | 0 |
| Security issues / rating | 0 / A |
| Reliability issues / rating | 0 / A |
| Maintainability issues / rating | 0 / A |
| Security hotspots | 0 |
| Coverage | 74.5% (1.789 satırın 457'si kapsanmıyor) |
| Duplicated lines | 0.0% |
| Lines of code | 3204 |

Testler Python kodunu kapsar. JavaScript dosyaları için otomatik test olmadığından bu dosyaların coverage değeri %0'dır ve genel oranı düşürür.

## Ekran görüntüleri

### Genel durum ve Quality Gate
![Genel durum](../SonarQube/SonarQube-1.png)

### Security hotspots
![Security hotspots](../SonarQube/SonarQube-2.png)

### Reliability
![Reliability](../SonarQube/SonarQube-3.png)

### Maintainability
![Maintainability](../SonarQube/SonarQube-4.png)

### Dosya bazında coverage
![Coverage](../SonarQube/SonarQube-5-Coverage.png)

### Açık issue listesi
![Issues](../SonarQube/SonarQube-6-Issues.png)

## Koşum

`main` dalına yapılan her push'ta ve pull request'lerde GitHub Actions şu adımları çalıştırır:

1. `pytest --cov=. --cov-report=xml` ile testler ve `coverage.xml` üretimi
2. SonarQube Scan ile sonuçların SonarQube Cloud'a gönderilmesi (`SONAR_TOKEN` GitHub Secrets içindedir)

Kaynak kapsamı `sonar-project.properties` içindedir: `app.py`, `config.py`, `detectors`, `services`, `static/js`, `static/css`, `templates`. Ödev klasörleri ve `models/` analiz dışıdır.

Aynı projenin Kiviat grafiği ve blok histogramı `docs/KALITE_RAPORU.md` içindedir.
