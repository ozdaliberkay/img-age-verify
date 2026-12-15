# Görsel Doğrulama, Sahtecilik Analizi & Yaş Tahmini Platformu

Python ve Flask tabanlı, modüler mimariye sahip görsel doğrulama ve analiz web uygulaması.

## v0.1 Kapsamı (Aktif)
- **Görsel Yükleme & Doğrulama**: PNG, JPG, JPEG, GIF, WEBP, BMP, TIFF desteği; geçersiz uzantı, boş veya bozuk dosyalarda net hata mesajları.
- **Önizleme & Temel Dosya Bilgileri**: Format, dosya boyutu, çözünürlük, renk modu ve animasyon bilgisi.
- **Metadata & Yapısal AI Kontrolü (`MetadataAIDetector`)**: EXIF, XMP, PNG (`tEXt`/`iTXt`) ve C2PA/JUMBF bloklarında Stable Diffusion, Midjourney, DALL-E, ComfyUI, AUTOMATIC1111, Firefly, `Steps`, `Sampler`, `CFG scale`, `TrainedAlgorithmicMedia` gibi AI üretim izlerini tarar.
- **Modüler Dedektör Arayüzü**: `BaseDetector`, `DetectorResult` ve v0.2+ ağır modelleri için thread-safe Singleton `ModelManager` yapısı.

## v0.2 Modüller
- **Kişi Sayısı Tespiti — US-5** (`PersonCountDetector`): YOLO (`ultralytics`) ile görseldeki kişi sayısını, bounding box ve güven skorlarını üretir. Model `ModelManager` üzerinden tek sefer yüklenir; `PERSON_DETECT_MODEL` / `PERSON_DETECT_CONF` / `PERSON_DETECT_IOU` ile yapılandırılır.

## v0.2 Modüller (devam)

### AI ile Görüntü Sahteciliği Tespiti — US-3 (3 bağımsız yaklaşım)
| Modül | Algoritma | Model gerekir mi? |
|---|---|---|
| `AICNNDetector` | VGG tipi CNN (3 konvolüsyon bloğu + GAP) | Evet: `models/ai_cnn.pt` |
| `AISecondaryDetector` | Çift yönlü 2 katmanlı **LSTM** (görsel satır satır dizi olarak okunur) | Evet: `models/ai_lstm.pt` |
| `FrequencyAIDetector` | 2D FFT: periyodik spektral tepeler + güç yasası sapması | Hayır |

Her iki sinir ağı da aynı ön işleme (`detectors/ai_models.py`) ile eğitilir ve çalıştırılır. Tahminde 3 görünüm
(tam kare, ayna, merkez kırpma) ortalanır. Sonuçlar `VerdictEngine` içinde ağırlıklı oylamayla birleşir; dosyada AI etiketi
(US-4) bulunursa karar doğrudan “AI üretimi” olur.

**Modelleri eğitme** ([CIFAKE](https://www.kaggle.com/datasets/birdy654/cifake-real-and-ai-generated-synthetic-images) veri seti, `train/REAL`, `train/FAKE`, `test/REAL`, `test/FAKE`):
```bash
python scripts/train_ai_detectors.py --data ~/datasets/cifake            # CNN + LSTM, 6 epoch
python scripts/train_ai_detectors.py --data ~/datasets/cifake --limit 10000 --epochs 3   # hızlı deneme
```
Ağırlıklar `models/` klasörüne, metrikler (doğruluk, precision, recall, F1, karmaşıklık matrisi) `models/training_report.json` dosyasına yazılır.
Ağırlık yoksa ilgili kart “Model yok” durumunda görünür, uygulama çalışmaya devam eder.

### Kişi Bazlı Yaş Tahmini — US-6 (`AgeEstimationDetector`)
1. OpenCV DNN ResNet-10 SSD ile yüz tespiti (tüm görüntüde ve US-5'in her kişi kutusunun içinde, NMS ile birleştirilir).
2. Levi & Hassner yaş CNN'i (Adience, 8 yaş grubu); olasılıkların beklenen değeri = tahmini yaş.
3. Her yüz, merkezini içeren kişi kutusuyla eşleştirilir; yüzü görünmeyen kişiler ayrıca raporlanır; 18 yaş altı sayılır.

Model dosyaları ilk kullanımda indirilir ve SHA-256 ile doğrulanır. Önceden indirmek için: `python scripts/download_models.py`.

### Kalan Yol Haritası
- **US-2 — OpenCV (ORB / AKAZE) Sahtecilik Analizi** (`OpenCVForgeryDetector`): kopyala-yapıştır tespiti (planlı).

## Mimari
```
templates/ + static/js (Sunum katmanı: api.js → ui/render.js, ui/overlay.js)
        │  REST /api/analyze, /api/health
app.py (Flask controller)
        │
services/ (İş katmanı)  ImageAnalysisService → VerdictEngine (ağırlıklı oylama)
        │                image_validator (US-1)
detectors/ (Analiz katmanı)  BaseDetector ← her dedektör (Strategy)
        │   TorchClassifierDetector ← CNN / LSTM (Template Method)
        │   ModelManager (thread-safe Singleton), model_downloader (SHA-256)
models/ (indirilen / eğitilen ağırlıklar, git'e eklenmez)
```
- **N katmanlı mimari**, **Singleton** (`ModelManager`), **Strategy** (dedektörler), **Template Method** (`TorchClassifierDetector`).
- Dedektörler birbirine `publish()` ile bağlam aktarır (US-5 → US-6); yeni modül eklemek için pipeline kodu değişmez.
- Tüm eşik ve ağırlıklar `config.py` içinde, ortam değişkenleriyle değiştirilebilir.

## Arayüz (UI/UX)
- **Google Material Design 3** renk/şekil/tipografi token'ları, açık/koyu tema, Material Symbols ikonları.
  Fontlar `static/vendor/fonts` içinde yerel olarak sunulur (internet olmadan da çalışır).
- Sürükle-bırak, dosya seçme ve **Ctrl+V ile yapıştırma**; analiz sırasında adım adım ilerleme göstergesi.
- Görsel üzerinde kişi kutuları ve yaş etiketli yüz kutuları (aç/kapa çipleri, kart üzerine gelince vurgulama).
- AI olasılığı halka göstergesi, modül bazında skor çubukları, FFT spektrum görseli, yaş dağılımı histogramı.
- Sekmeler: Kişiler & yaş · AI sahtecilik · Metadata · Tüm modüller (işlem süreleriyle). JSON rapor indirme.
- Erişilebilirlik: klavye ile tam kullanım, ARIA sekme deseni, “içeriğe geç” bağlantısı, `prefers-reduced-motion`.

## Yazılım Kalitesi
- `python scripts/quality_report.py` → `docs/KALITE_RAPORU.md` (Kiviat grafiği, blok histogramı, McCabe, bakım indeksi, kod tekrarı).
- SonarQube: `sonar-project.properties` hazır (`pytest --cov=. --cov-report=xml && sonar-scanner`).
- Test senaryoları: `docs/TEST_CASES_US3_US6.md`.

## Kurulum ve Çalıştırma
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Uygulama varsayılan olarak `http://127.0.0.1:5000` adresinde çalışır.

İlk analizde YOLO ve yaş modelleri otomatik indirilir (~50 MB).

## Testleri Çalıştırma
```bash
pytest -v                      # 49 white-box test (modeller sahte nesnelerle test edilir, internet gerekmez*)
pytest --cov=detectors --cov=services --cov=app
```
\* `tests/test_app.py` gerçek pipeline'ı çalıştırdığı için modeller yoksa ilk çalıştırmada indirir.
