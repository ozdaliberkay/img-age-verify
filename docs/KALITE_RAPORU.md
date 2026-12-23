# Yazılım Kalite Raporu

> Bu dosya `python scripts/quality_report.py` ile otomatik üretilir. SonarQube için
> `sonar-project.properties` hazırdır (`sonar-scanner`).

## Özet

| Ölçüt | Değer |
|---|---|
| Python dosyası | 25 |
| Kaynak satırı (SLOC) | 2457 |
| Sınıf / fonksiyon-metot | 25 / 174 |
| Kod tekrarı (pylint duplicate-code, ≥6 satır) | 10.00/10 |

## Kiviat grafiği

![Kiviat](img/kiviat.png)

| Ölçüt | Proje | Beklenen aralık | Durum |
|---|---|---|---|
| % Yorum | 8.99 | 8 – 20 | ✅ |
| Ort. karmaşıklık | 3.10 | 2 – 4 | ✅ |
| Maks. karmaşıklık | 8.00 | 2 – 8 | ✅ |
| Ort. blok derinliği | 1.39 | 0.9 – 2.2 | ✅ |
| Maks. blok derinliği | 5.00 | 3 – 6 | ✅ |
| Metot / sınıf | 6.96 | 4 – 16 | ✅ |
| Ort. satır / metot | 12.09 | 5 – 15 | ✅ |

## Blok histogramı

![Blok histogramı](img/complexity_histogram.png)

## En karmaşık metotlar (McCabe)

| Metot | Karmaşıklık |
|---|---|
| `MetadataAIDetector._determine_verdict` | 8 |
| `self_match` | 8 |
| `OpenCVForgeryDetector.analyze` | 8 |
| `ImageAnalysisService._people_summary` | 8 |
| `VerdictEngine.combine` | 8 |
| `VerdictEngine._statistical_verdict` | 8 |
| `AgeEstimationDetector.analyze` | 7 |
| `MetadataAIDetector._build_findings` | 7 |

## Notlar

- Tüm metotlar McCabe 8 sınırının içindedir.
- Tekrarlanan kod yok: görüntü çözme (`image_utils`), sonuç oluşturma (`BaseDetector.make_result / error_result`)
  ve CNN/LSTM çıkarımı (`TorchClassifierDetector`, Template Method) tek yerde toplanmıştır.
- Ağır modeller `ModelManager` (thread-safe Singleton) ile süreç başına bir kez yüklenir.

## Dosya bazında bakım kolaylığı (Maintainability Index, 0-100)

| Dosya | SLOC | MI | Maks. CC |
|---|---|---|---|
| `app.py` | 72 | 49.5 | 1 |
| `config.py` | 48 | 75.6 | 3 |
| `detectors\__init__.py` | 23 | 100.0 | 0 |
| `detectors\age_estimation_detector.py` | 297 | 32.5 | 7 |
| `detectors\ai_cnn_detector.py` | 10 | 100.0 | 1 |
| `detectors\ai_models.py` | 65 | 67.7 | 3 |
| `detectors\ai_secondary_detector.py` | 10 | 100.0 | 1 |
| `detectors\base.py` | 76 | 63.9 | 3 |
| `detectors\frequency_detector.py` | 137 | 50.9 | 6 |
| `detectors\image_utils.py` | 37 | 62.7 | 5 |
| `detectors\metadata_detector.py` | 207 | 36.5 | 8 |
| `detectors\mivolo_age.py` | 39 | 63.6 | 3 |
| `detectors\model_downloader.py` | 111 | 56.2 | 7 |
| `detectors\model_manager.py` | 31 | 61.7 | 3 |
| `detectors\opencv_forgery_detector.py` | 352 | 33.0 | 8 |
| `detectors\person_count_detector.py` | 144 | 44.6 | 7 |
| `detectors\torch_classifier_detector.py` | 92 | 51.8 | 7 |
| `scripts\download_models.py` | 37 | 85.2 | 7 |
| `scripts\make_forgery_samples.py` | 33 | 84.6 | 2 |
| `scripts\quality_report.py` | 207 | 39.2 | 6 |
| `scripts\train_ai_detectors.py` | 124 | 50.0 | 7 |
| `services\__init__.py` | 13 | 100.0 | 0 |
| `services\analysis_service.py` | 98 | 47.0 | 8 |
| `services\image_validator.py` | 109 | 44.4 | 6 |
| `services\verdict_engine.py` | 85 | 52.0 | 8 |
