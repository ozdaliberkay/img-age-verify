# Görsel Doğrulama, Sahtecilik Analizi & Yaş Tahmini Platformu

Python ve Flask tabanlı, modüler mimariye sahip görsel doğrulama ve analiz web uygulaması.

**Scrum panosu:** [Trello — img-age-verify Scrum Board](https://trello.com/b/1FNybbbx/img-age-verify-scrum-board)

**Sürüm: 0.2.1** — CNN ve Bi-LSTM ağırlıkları repoya eklendi; yaş tahmini MiVOLO v2 ile yapılır ve `baslat.bat` model dosyalarını uygulama açılmadan indirir.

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
CIFAKE üzerinde eğitilmiş `models/ai_cnn.pt` ve `models/ai_lstm.pt` repoya dahildir; klonlanan projede ayrıca eğitim gerekmez.
Ağırlık yoksa ilgili kart “Model yok” durumunda görünür, uygulama çalışmaya devam eder.

### Kişi Bazlı Yaş Tahmini — US-6 (`AgeEstimationDetector`)
1. OpenCV DNN ResNet-10 SSD ile yüz tespiti (tüm görüntüde ve US-5'in her kişi kutusunun içinde, NMS ile birleştirilir).
2. MiVOLO v2 yaş regresyonu yaşı doğrudan yıl olarak tahmin eder; yüz kırpması ve ayna görüntüsünün tahminleri ortalanır, eşleşen kişi kutusu gövde girdisi olarak kullanılır. MiVOLO yüklenemezse Levi & Hassner yaş CNN'i (Adience, 8 yaş grubu) kullanılır.
3. En-boy oranı yüz için uygun olmayan tespitler elenir. Her yüz, merkezini içeren ve yüzün üst bölgesinde kaldığı kişi kutusuyla eşleştirilir; yüzü görünmeyen kişiler ayrıca raporlanır; 18 yaş altı sayılır.
4. Görüntüler EXIF yön bilgisine göre düzeltilerek analiz edilir; böylece tarayıcıdaki önizlemeyle aynı yönde işlenir.

MiVOLO v2 dosyası `models/mivolo_v2_age.onnx` yaklaşık 118 MB olduğu için GitHub'ın 100 MB dosya sınırını aşar ve repoya eklenmez. **Bu dosyanın ve repoda bulunmayan diğer modellerin ilk indirilmesi için internet bağlantısı gerekir.** Dosyalar bir kez indirildikten sonra yaş tahmini internet olmadan MiVOLO ile çalışır. İnternet yoksa ve MiVOLO daha önce indirilmemişse yaş tahmini eski Levi & Hassner modeline döner; bu modelin tahminleri daha az güvenilirdir. Windows'ta `baslat.bat`, uygulama açılmadan önce bu dosyayı, yüz tespiti ve yedek yaş modeli dosyalarını indirir. Elle kurulumda aynı işlem için `python scripts/download_models.py` çalıştırılır. İndirilen dosyalar ve diskte zaten bulunan model dosyaları SHA-256 ile doğrulanır; bozuk dosya yeniden indirilir. Model uygulama açılırken indirilemezse ilk analizde yeniden denenir. MiVOLO yine yüklenemezse yaş tahmini eski Levi & Hassner modeliyle sürer.

### Klasik Yöntemlerle Sahtecilik Tespiti — US-2 (`OpenCVForgeryDetector`)
Yapay zekâ kullanmadan **kopyala-yapıştır (copy-move)** sahteciliğini bulur: görselin bir bölgesi kopyalanıp aynı görselde başka yere yapıştırılmış mı?

| Adım | Yöntem |
|---|---|
| 1. Anahtar nokta | **SIFT**, **ORB** ve **AKAZE** ayrı ayrı çalışır (Strategy: `FEATURE_ALGORITHMS`). Görsel en fazla 1024 px'e küçültülür. |
| 2. Kendi kendine eşleştirme | Tanımlayıcılar kendi kümesiyle k-NN eşleştirilir; Lowe 2NN oran testi tekrarlı dokuları eler, 20 px'ten yakın çiftler atılır. |
| 3. RANSAC | Çiftlere benzerlik dönüşümü (kayma + dönme + ölçek) uydurulur; aynı dönüşüme uyan ≥ 10 çift = kopya bölge (en fazla 3 bölge). |
| 4. Yön | Yapıştırılan parçanın sınırındaki dikiş izinden hangi bölgenin kopya olduğu bulunur; kayma gerçek yönü gösterir (sola yapıştırmada negatif). Fark belirsizse yön “belirsiz” yazılır. |
| 5. Skor | En büyük küme + onaylayan algoritma sayısı → sahtecilik olasılığı; `VerdictEngine`'e 0,20 ağırlıkla katılır. Kopya bulunursa genel karar en az “Şüpheli” olur. |

- Döndürülmüş ve JPEG ile yeniden kaydedilmiş kopyaları da yakalar; dokusuz görsellerde oylamaya katılmaz (skor `null`).
- Arayüzde **Klasik sahtecilik** sekmesi (algoritma tablosu, bölge listesi) ve görsel üzerinde **Kopya bölgeler** katmanı (kaynak kesikli, kopya düz çerçeve + eşleşme çizgileri).
- Tüm eşikler `config.py` içinde `FORGERY_*` (ör. `FORGERY_ALGORITHMS=SIFT,ORB,AKAZE`, `FORGERY_MIN_INLIERS=10`).
- SURF patentli olduğu için standart OpenCV paketlerinde yoktur; isterlerdeki diğer üç algoritma kullanılmıştır.
- Manuel test görselleri: `python scripts/make_forgery_samples.py` → `samples/us2/`.

## Mimari
```
templates/ + static/js (Sunum katmanı: api.js → ui/render.js, ui/overlay.js)
        │  REST /api/analyze, /api/health
app.py (Flask controller)
        │
services/ (İş katmanı)  ImageAnalysisService → VerdictEngine (ağırlıklı oylama + kopya kanıtı)
        │                image_validator (US-1)
detectors/ (Analiz katmanı)  BaseDetector ← her dedektör (Strategy)
        │   TorchClassifierDetector ← CNN / LSTM (Template Method)
        │   ModelManager (thread-safe Singleton), model_downloader (SHA-256)
models/ (CNN ve Bi-LSTM ağırlıkları repoda; MiVOLO ve diğer indirilen modeller git'e eklenmez)
```
- **N katmanlı mimari**, **Singleton** (`ModelManager`), **Strategy** (dedektörler), **Template Method** (`TorchClassifierDetector`).
- Dedektörler birbirine `publish()` ile bağlam aktarır (US-5 → US-6); yeni modül eklemek için pipeline kodu değişmez.
- Tüm eşik ve ağırlıklar `config.py` içinde, ortam değişkenleriyle değiştirilebilir.

## Arayüz (UI/UX)
- **Google Material Design 3** renk/şekil/tipografi token'ları, açık/koyu tema, Material Symbols ikonları.
  Fontlar `static/vendor/fonts` içinde yerel olarak sunulur (internet olmadan da çalışır).
- Sürükle-bırak, dosya seçme ve **Ctrl+V ile yapıştırma**; analiz sırasında adım adım ilerleme göstergesi.
- Görsel üzerinde kişi kutuları, yaş etiketli yüz kutuları ve kopyalanmış bölgeler (aç/kapa çipleri, kart üzerine gelince vurgulama).
- AI olasılığı halka göstergesi, modül bazında skor çubukları, FFT spektrum görseli, yaş dağılımı histogramı.
- Sekmeler: Kişiler & yaş · AI sahtecilik · Klasik sahtecilik · Metadata · Tüm modüller (işlem süreleriyle). JSON rapor indirme.
- Erişilebilirlik: klavye ile tam kullanım, ARIA sekme deseni, “içeriğe geç” bağlantısı, `prefers-reduced-motion`.

## Yazılım Kalitesi
- `python scripts/quality_report.py` → `docs/KALITE_RAPORU.md` (Kiviat grafiği, blok histogramı, McCabe, bakım indeksi, kod tekrarı).
- Pylint: `python -m pylint app.py config.py detectors services scripts tests` (`.pylintrc`, hedef 10/10).
- SonarQube Cloud: her push'ta GitHub Actions (`.github/workflows/build.yml`) testleri coverage ile çalıştırır ve analizi gönderir. 24.12.2026 analizi: Quality Gate **Passed**, 0 açık issue, coverage %74,5, tekrar %0,0. Ayrıntı: `docs/SONARQUBE_RAPORU.md`, ekran görüntüleri: `SonarQube/`.
- Test senaryoları: `docs/TEST_CASES_US3_US6.md`, `docs/STD_US2_KLASIK_SAHTECILIK.md` (US-2 STD, 8 test case).
- Süreç takibi: [Trello Scrum Board](https://trello.com/b/1FNybbbx/img-age-verify-scrum-board).

## Kurulum ve Çalıştırma

> **İlk kurulum için internet bağlantısı gerekir.** Python kütüphaneleri (`pip install`) ve repoda bulunmayan model dosyaları internet üzerinden indirilir. İndirilen modeller yaklaşık 170 MB'tır; bunun yaklaşık 118 MB'ı MiVOLO v2 yaş modelidir. Kurulum ve indirme tamamlandıktan sonra uygulama internet bağlantısı olmadan çalışır.

### Windows – hızlı başlangıç
1. Zip'i açın ve `app.py` dosyasının bulunduğu klasörde **`baslat.bat`** dosyasına çift tıklayın.
   İlk çalıştırmada bu klasörde `.venv` oluşturulur ve kütüphaneler kurulur (birkaç dakika). Ardından MiVOLO yaş modeli ve diğer model dosyaları kontrol edilir; eksik olanlar indirilir (ilk seferde yaklaşık 170 MB). Sonraki açılışlarda kurulum ve indirme atlanır.
   Tarayıcı `http://127.0.0.1:5000` adresinde kendiliğinden açılır.
2. Testler için **`testleri_calistir.bat`** dosyasına çift tıklayın.
3. **VS Code:** *File → Open Folder* ile bu klasörü açın; F5 her zaman `app.py`'yi bu klasördeki `.venv` ile başlatır
   (`.vscode/launch.json`). Önce bir kez `baslat.bat` çalıştırılmış olmalıdır.

> `No module named 'flask'` hatası: uygulama kütüphanelerin kurulu olmadığı bir Python ile başlatılmıştır
> (genellikle zip yeni bir klasöre açıldığında). `baslat.bat` dosyasını çalıştırmanız yeterlidir.

### Elle kurulum (Linux / macOS / Windows)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py
python app.py
```
Uygulama varsayılan olarak `http://127.0.0.1:5000` adresinde çalışır.

Model indirme adımı atlanırsa YOLO ve yaş modelleri ilk analizde otomatik indirilir. Toplam boyut yaklaşık 170 MB'tır; bunun yaklaşık 118 MB'ı MiVOLO v2 modelidir.

## Testleri Çalıştırma
```bash
pytest -v                      # 83 white-box test (modeller sahte nesnelerle test edilir, internet gerekmez*)
pytest --cov=detectors --cov=services --cov=app
```
\* `tests/test_app.py` gerçek pipeline'ı çalıştırdığı için modeller yoksa ilk çalıştırmada indirir.
