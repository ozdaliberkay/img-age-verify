# Yazılım Kalite Raporu

> Bu dosya `python scripts/quality_report.py` ile otomatik üretilir. SonarQube için
> `sonar-project.properties` hazırdır (`sonar-scanner`).

## Özet

| Ölçüt | Değer |
|---|---|
| Python dosyası | 24 |
| Kaynak satırı (SLOC) | 2138 |
| Sınıf / fonksiyon-metot | 24 / 140 |
| Kod tekrarı (pylint duplicate-code, ≥6 satır) | 10.00/10 |

## Kiviat grafiği

![Kiviat](img/kiviat.png)

| Ölçüt | Proje | Beklenen aralık | Durum |
|---|---|---|---|
| % Yorum | 8.89 | 8 – 20 | ✅ |
| Ort. karmaşıklık | 3.36 | 2 – 4 | ✅ |
| Maks. karmaşıklık | 28.00 | 2 – 8 | ⚠️ |
| Ort. blok derinliği | 1.45 | 0.9 – 2.2 | ✅ |
| Maks. blok derinliği | 7.00 | 3 – 6 | ⚠️ |
| Metot / sınıf | 5.83 | 4 – 16 | ✅ |
| Ort. satır / metot | 13.07 | 5 – 15 | ✅ |

## Blok histogramı

![Blok histogramı](img/complexity_histogram.png)

## En karmaşık metotlar (McCabe)

| Metot | Karmaşıklık |
|---|---|
| `MetadataAIDetector.analyze` | 28 |
| `validate_and_extract_image_info` | 14 |
| `collect` | 11 |
| `OpenCVForgeryDetector._build_result` | 10 |
| `PersonCountDetector._run_detection` | 10 |
| `AgeEstimationDetector.analyze` | 9 |
| `ImageAnalysisService._build_overall_summary` | 9 |
| `self_match` | 8 |

## Notlar

- Sınırı aşan iki metot (`MetadataAIDetector.analyze`, `validate_and_extract_image_info`) v0.1 kapsamındaki
  US-1 / US-4 koduna aittir; v0.2'de eklenen modüllerin tamamı McCabe ≤ 10 (A/B) seviyesindedir.
- Tekrarlanan kod yok: görüntü çözme (`image_utils`), sonuç oluşturma (`BaseDetector.make_result / error_result`)
  ve CNN/LSTM çıkarımı (`TorchClassifierDetector`, Template Method) tek yerde toplanmıştır.
- Ağır modeller `ModelManager` (thread-safe Singleton) ile süreç başına bir kez yüklenir.

## Dosya bazında bakım kolaylığı (Maintainability Index, 0-100)

| Dosya | SLOC | MI | Maks. CC |
|---|---|---|---|
| `app.py` | 61 | 51.8 | 1 |
| `config.py` | 41 | 83.3 | 1 |
| `detectors/__init__.py` | 23 | 100.0 | 0 |
| `detectors/age_estimation_detector.py` | 190 | 38.1 | 9 |
| `detectors/ai_cnn_detector.py` | 10 | 100.0 | 1 |
| `detectors/ai_models.py` | 65 | 68.4 | 3 |
| `detectors/ai_secondary_detector.py` | 10 | 100.0 | 1 |
| `detectors/base.py` | 68 | 100.0 | 1 |
| `detectors/frequency_detector.py` | 138 | 50.7 | 6 |
| `detectors/image_utils.py` | 38 | 55.8 | 5 |
| `detectors/metadata_detector.py` | 175 | 41.2 | 28 |
| `detectors/model_downloader.py` | 67 | 67.4 | 7 |
| `detectors/model_manager.py` | 30 | 51.3 | 3 |
| `detectors/opencv_forgery_detector.py` | 335 | 33.5 | 10 |
| `detectors/person_count_detector.py` | 147 | 41.0 | 10 |
| `detectors/torch_classifier_detector.py` | 99 | 49.8 | 7 |
| `scripts/download_models.py` | 23 | 91.1 | 5 |
| `scripts/make_forgery_samples.py` | 27 | 86.2 | 2 |
| `scripts/quality_report.py` | 189 | 40.7 | 11 |
| `scripts/train_ai_detectors.py` | 125 | 49.9 | 7 |
| `services/__init__.py` | 9 | 100.0 | 0 |
| `services/analysis_service.py` | 92 | 46.7 | 9 |
| `services/image_validator.py` | 93 | 50.6 | 14 |
| `services/verdict_engine.py` | 83 | 52.3 | 8 |
