# SonarQube Kalite Analizi

| Alan | Değer |
|---|---|
| Proje | `img-age-verify` |
| Sürüm | 0.2.1 |
| Tarih | 19.12.2026 |
| Sunucu | SonarQube Community Build 26.12.0 |
| Quality Gate | **OK** |

## Özet metrikler

| Ölçüt | Değer |
|---|---|
| Bugs | 0 |
| Vulnerabilities | 0 |
| Code smells | 0 |
| Security hotspots | 0 |
| Reliability rating | A |
| Security rating | A |
| Maintainability rating | A |
| Coverage | 74.3% |
| Duplicated lines | 0.0% |
| Lines of code | 3204 |
| Açık issue | 0 |

## Koşum

```bash
pytest --cov=. --cov-report=xml
sonar-scanner
```

Kaynak kapsamı `sonar-project.properties` içindedir: `app.py`, `config.py`, `detectors`, `services`, `static/js`, `static/css`, `templates`. Ödev klasörleri ve `models/` analiz dışıdır.

Aynı ağacın Kiviat grafiği ve blok histogramı `docs/KALITE_RAPORU.md` içindedir.
