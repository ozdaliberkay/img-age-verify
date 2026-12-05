# Görsel Doğrulama, Sahtecilik Analizi & Yaş Tahmini Platformu

Python ve Flask tabanlı, modüler mimariye sahip görsel doğrulama ve analiz web uygulaması.

## v0.1 Kapsamı (Aktif)
- **Görsel Yükleme & Doğrulama**: PNG, JPG, JPEG, GIF, WEBP, BMP, TIFF desteği; geçersiz uzantı, boş veya bozuk dosyalarda net hata mesajları.
- **Önizleme & Temel Dosya Bilgileri**: Format, dosya boyutu, çözünürlük, renk modu ve animasyon bilgisi.
- **Metadata & Yapısal AI Kontrolü (`MetadataAIDetector`)**: EXIF, XMP, PNG (`tEXt`/`iTXt`) ve C2PA/JUMBF bloklarında Stable Diffusion, Midjourney, DALL-E, ComfyUI, AUTOMATIC1111, Firefly, `Steps`, `Sampler`, `CFG scale`, `TrainedAlgorithmicMedia` gibi AI üretim izlerini tarar.
- **Modüler Dedektör Arayüzü**: `BaseDetector`, `DetectorResult` ve v0.2+ ağır modelleri için thread-safe Singleton `ModelManager` yapısı.

## v0.2 Modüller
- **Kişi Sayısı Tespiti — US-5** (`PersonCountDetector`): YOLO (`ultralytics`) ile görseldeki kişi sayısını, bounding box ve güven skorlarını üretir. Model `ModelManager` üzerinden tek sefer yüklenir; `PERSON_DETECT_MODEL` / `PERSON_DETECT_CONF` / `PERSON_DETECT_IOU` ile yapılandırılır.

## v0.2+ Yol Haritası (Mimari Hazır)
1. **OpenCV (ORB / AKAZE) Sahtecilik Analizi** (`OpenCVForgeryDetector`): Kopyala-yapıştır (copy-move) ve bölge tutarsızlığı tespiti.
2. **En Az 2 Bağımsız AI Yaklaşımı** (`AICNNDetector` + `AISecondaryDetector`): CNN + frekans/transformer tabanlı derin analiz ve `ModelManager` ile tek seferlik model yükleme.
3. **Kişi Bazlı Yaş Tahmini — US-6** (`AgeEstimationDetector`): US-5 kişi tespit çıktısını kullanarak her kişi için yaş tahmini üretme.

## Kurulum ve Çalıştırma
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Uygulama varsayılan olarak `http://127.0.0.1:5000` adresinde çalışır.

## Testleri Çalıştırma
```bash
pytest -v
```
