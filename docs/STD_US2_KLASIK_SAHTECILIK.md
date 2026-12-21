# STD – Yazılım Test Dokümanı
## US-2: Klasik Yöntemlerle Görüntü Sahteciliği Tespiti (SIFT / ORB / AKAZE)

| Alan | Bilgi |
|---|---|
| Proje | Görsel Doğrulama, Sahtecilik Analizi & Yaş Tahmini Platformu (`img-age-verify`) |
| Sürüm | 0.2.0 |
| Test edilen modül | `detectors/opencv_forgery_detector.py` → `OpenCVForgeryDetector` |
| İlgili dosyalar | `services/verdict_engine.py`, `config.py`, `static/js/ui/render.js`, `static/js/ui/overlay.js`, `templates/index.html` |
| Otomatik testler | `tests/test_opencv_forgery_detector.py`, `tests/test_verdict_engine.py`, `tests/test_app.py` |
| Hazırlayan | [Osman Avcı – 242802032] |
| Tarih | 19.12.2026 |

---

## 1. Giriş

### 1.1 Amaç
Bu doküman, User Story-2 kapsamında geliştirilen **klasik (yapay zekâ kullanmayan) sahtecilik tespiti** modülünün
doğrulanması için hazırlanan test senaryolarını, test ortamını ve test sonuçlarını içerir.

### 1.2 Test edilen özellik
**Kopyala-yapıştır (copy-move) sahteciliği:** görüntünün bir bölgesinin kopyalanıp aynı görüntünün başka bir yerine
yapıştırılması (ör. bir nesneyi gizlemek veya bir kişiyi çoğaltmak). Modül üç anahtar nokta algoritmasını bağımsız olarak çalıştırır:

| Adım | Açıklama |
|---|---|
| 1. Anahtar nokta çıkarımı | **SIFT**, **ORB** ve **AKAZE** ile anahtar noktalar ve tanımlayıcılar (descriptor) çıkarılır. Görsel en uzun kenarı 1024 px olacak şekilde küçültülür. |
| 2. Kendi kendine eşleştirme | Tanımlayıcılar kendi kümesiyle k-NN (k=3) ile eşleştirilir. Noktanın kendisi atlanır; **Lowe 2NN oran testi** (0,6) belirsiz eşleşmeleri eler. Tekrarlı dokular (tuğla, fayans) bu adımda bastırılır. |
| 3. Mesafe filtresi | Birbirine 20 px'ten yakın nokta çiftleri komşu nokta sayılıp atılır. |
| 4. RANSAC doğrulama | Kalan çiftlere benzerlik dönüşümü (kayma + dönme + ölçek) uydurulur. Aynı dönüşüme uyan en az **10** çift bir “kopya bölge” sayılır. En fazla 3 bağımsız kopya işlemi çıkarılır. |
| 5. Yön (kaynak / kopya) | İki bölgedeki noktalar birebir aynı olduğundan hangisinin kopya olduğu eşleşmeden anlaşılamaz. Yapıştırılan parçanın sınırında görüntü aniden değişir (dikiş izi); orijinal bölgenin sınırı ise çevresiyle kesintisiz devam eder. İki sınırdaki gradyan karşılaştırılır, dikişi güçlü olan bölge **kopya** kabul edilir. Fark %15'ten azsa yön “belirsiz” raporlanır, tahmin yapılmaz. |
| 6. Skor | En büyük küme ve onaylayan algoritma sayısı lojistik fonksiyonla 0–1 arası sahtecilik olasılığına çevrilir. Skor `VerdictEngine` ağırlıklı oylamasına **0,20** ağırlıkla katılır. |

### 1.3 Kapsam dışı
- Yapay zekâ ile üretilmiş görsel tespiti (US-3), metadata incelemesi (US-4), kişi/yaş tespiti (US-5/US-6).
- Splicing (başka bir görselden parça eklenmesi): klasik kendi kendine eşleştirme yöntemiyle tespit edilemez.

---

## 2. Test Ortamı

| Bileşen | Değer |
|---|---|
| İşletim sistemi | Linux / Windows 10+ / macOS |
| Python | 3.10 – 3.13 |
| Kütüphaneler | `opencv-python 4.x` (requirements.txt: `>=4.9,<5`), NumPy, Pillow, Flask, pytest |
| Tarayıcı (UI testleri) | Chrome / Edge / Firefox güncel sürüm |
| Test verisi | `python scripts/make_forgery_samples.py` → `samples/us2/` (sabit seed ile üretilen sentetik görseller; telif sorunu yok, herkes aynı dosyaları elde eder) |

**Otomatik testleri çalıştırma**
```bash
pytest -v tests/test_opencv_forgery_detector.py tests/test_verdict_engine.py tests/test_app.py
```

**Manuel testler için uygulamayı başlatma**
```bash
python scripts/make_forgery_samples.py
python app.py          # http://127.0.0.1:5000
```

### 2.1 Test verisi

| Dosya | İçerik | Gerçek değer |
|---|---|---|
| `tc201_temiz.png` | Dokulu, kopya içermeyen görsel (512×512) | Sahtecilik yok |
| `tc202_kopya.png` | 110×110 blok (80,60) → (320,300) konumuna kopyalanmış | Kayma (+240, +240) |
| `tc202b_sola_kopya.png` | Ters yön: blok (320,300) → (80,60) konumuna, yani sol üste kopyalanmış | Kayma (−240, −240) |
| `tc203_kopya_jpeg85.jpg` | Aynı işlem, ardından JPEG kalite 85 ile kaydedilmiş | Kayma (+240, +240) |
| `tc204_dondurulmus_kopya.png` | Yuvarlak bölge 30° döndürülüp yapıştırılmış | Dönme ≈ −30° |
| `tc205_duz_renk.png` | Tek renkli 320×240 görsel | Değerlendirilemez |
| `tc206_bozuk.png` | `.png` uzantılı metin dosyası | Geçersiz dosya |

---

## 3. Test Senaryoları – Özet

| Test ID | Test adı | Tip | Öncelik | Durum |
|---|---|---|---|---|
| TC-201 | Kopya içermeyen görselde yanlış alarm verilmemesi | Negatif | Yüksek | ✅ Geçti |
| TC-202 | Kopyala-yapıştır bölgesinin tespiti, konumu ve kaynak/kopya yönü | Pozitif | Yüksek | ✅ Geçti |
| TC-203 | JPEG sıkıştırmasından sonra tespitin sürmesi | Dayanıklılık | Orta | ✅ Geçti |
| TC-204 | Döndürülerek yapıştırılan bölgenin tespiti | Dayanıklılık | Orta | ✅ Geçti |
| TC-205 | Düz / dokusuz görselde kontrollü sonuç | Sınır değer | Orta | ✅ Geçti |
| TC-206 | Bozuk, geçersiz veya çok küçük dosya | Negatif | Yüksek | ✅ Geçti |
| TC-207 | Kopya bulgusunun genel karara yansıması | Entegrasyon | Yüksek | ✅ Geçti |
| TC-208 | Arayüz: “Klasik sahtecilik” sekmesi ve kopya bölge katmanı | UI / Kabul | Orta | ✅ Geçti |

---

## 4. Test Senaryoları – Ayrıntı

### TC-201 — Kopya içermeyen görselde yanlış alarm verilmemesi

| Alan | İçerik |
|---|---|
| **User Story** | US-2 |
| **Test tipi** | Negatif (sahtecilik olmayan girdi) |
| **Ön koşul** | Uygulama çalışıyor, `samples/us2/` üretilmiş. |
| **Test verisi** | `tc201_temiz.png` |
| **Adımlar** | 1. Ana sayfada dosyayı sürükle-bırak ile yükle.<br>2. Sonuç ekranında **Klasik sahtecilik** sekmesini aç.<br>3. Algoritma tablosunu ve görsel üzerindeki katmanı incele. |
| **Beklenen sonuç** | • Modül rozeti **“İz yok”**.<br>• Sahtecilik olasılığı < %50.<br>• SIFT, ORB ve AKAZE satırlarının hepsi “temiz”, en büyük küme < 10.<br>• “Kopya bölge bulunamadı” boş durum mesajı; görsel üzerinde kırmızı çerçeve yok. |
| **Gerçekleşen sonuç** | Olasılık %7,6. En büyük kümeler SIFT 0, ORB 0, AKAZE 0. Bölge listesi boş. Süre ≈ 160 ms. |
| **Durum** | ✅ Geçti |
| **Otomatik test** | `test_clean_image_has_no_copy_regions` |

### TC-202 — Kopyala-yapıştır bölgesinin tespiti, konumu ve kaynak/kopya yönü

| Alan | İçerik |
|---|---|
| **User Story** | US-2 |
| **Test tipi** | Pozitif |
| **Ön koşul** | TC-201 ile aynı. |
| **Test verisi** | a) `tc202_kopya.png`: 110×110 blok (80,60) → (320,300), sağ alta yapıştırma<br>b) `tc202b_sola_kopya.png`: aynı blok (320,300) → (80,60), sol üste yapıştırma |
| **Adımlar** | 1. (a) dosyasını yükle.<br>2. **Klasik sahtecilik** sekmesini aç.<br>3. Bölge listesindeki yön, kayma, dönme ve ölçek değerlerini oku.<br>4. Görsel üzerindeki “Kaynak #1” (kesikli) ve “Kopya #1” (düz) çerçevelerinin konumunu kontrol et.<br>5. **Yeni görsel** ile (b) dosyasını yükleyip 2–4. adımları tekrarla. |
| **Beklenen sonuç** | • İki dosyada da rozet **“Kopya bölge var”**, olasılık ≥ %70, en az 2 algoritma “kopya var”.<br>• Yön “kaynak → kopya” (belirsiz değil). Dönme ≈ 0°, ölçek ≈ 1,00.<br>• (a): **Kaynak** çerçeve (80,60) bloğunda, **Kopya** çerçeve (320,300) bloğunda (±12 px), kayma ≈ (+240, +240) px (±4).<br>• (b): **Kaynak** çerçeve (320,300) bloğunda, **Kopya** çerçeve (80,60) bloğunda, kayma ≈ (**−240, −240**) px. Kutular yer değiştirmez ve kayma işareti gerçek yönü gösterir.<br>• Eşleşen noktalar arasında çizgiler görünür. |
| **Gerçekleşen sonuç** | (a) Olasılık %98. SIFT 19, ORB 25, AKAZE 71 inlier (3/3 onay). Kaynak [89,66–183,154], Kopya [329,306–423,394]. Kayma (+240, +240), dönme 0°, ölçek ×1,00.<br>(b) Olasılık %98. SIFT 12, ORB 19, AKAZE 59 inlier (3/3 onay). Kaynak [322,309–417,395], Kopya [82,69–177,155]. Kayma (−240, −240), yön “kaynak → kopya”. |
| **Durum** | ✅ Geçti |
| **Otomatik test** | `test_copy_move_is_detected_and_localised[0]`, `[2]`; `test_copy_pasted_to_the_left_keeps_true_source_and_direction` (2 görsel × PNG/JPEG = 4 durum); `test_orient_cluster_flips_pairs_when_copy_is_on_the_source_side` |

### TC-203 — JPEG sıkıştırmasından sonra tespitin sürmesi

| Alan | İçerik |
|---|---|
| **User Story** | US-1, US-2 |
| **Test tipi** | Dayanıklılık (robustness) |
| **Ön koşul** | TC-201 ile aynı. |
| **Test verisi** | `tc203_kopya_jpeg85.jpg` |
| **Adımlar** | 1. JPEG dosyasını yükle.<br>2. **Klasik sahtecilik** sekmesini aç. |
| **Beklenen sonuç** | JPEG kayıplı sıkıştırmasına rağmen en az 1 kopya bölge bulunur, rozet “Kopya bölge var”. |
| **Gerçekleşen sonuç** | Olasılık %98. ORB 16, AKAZE 60 inlier. SIFT sıkıştırmadan etkilenip eşiğin altında kaldı (diğer iki algoritma telafi etti). Kayma (+240, +240). |
| **Durum** | ✅ Geçti |
| **Otomatik test** | `test_copy_move_survives_jpeg_compression` |

### TC-204 — Döndürülerek yapıştırılan bölgenin tespiti

| Alan | İçerik |
|---|---|
| **User Story** | US-2 |
| **Test tipi** | Dayanıklılık |
| **Ön koşul** | TC-201 ile aynı. |
| **Test verisi** | `tc204_dondurulmus_kopya.png` (30° döndürülmüş kopya) |
| **Adımlar** | 1. Dosyayı yükle.<br>2. Bölge listesindeki dönme açısını oku. |
| **Beklenen sonuç** | En az bir algoritma (dönmeye dayanıklı AKAZE/SIFT) bölgeyi bulur; rozet “Şüpheli” veya “Kopya bölge var”; dönme ≈ −30° (±5°; görüntü koordinatlarında y ekseni aşağı baktığı için işaret ters). |
| **Gerçekleşen sonuç** | Olasılık %98. SIFT 11, ORB 11, AKAZE 30 inlier. Dönme −30°, ölçek ×1,00. Kayma (+224, +240): iki bölgenin merkezleri arasındaki fark, gerçek değer (+220, +240). Ters yönde (sol üste) döndürülerek yapıştırılan kopyada da kaynak ve kopya doğru bulundu, kayma negatif. |
| **Durum** | ✅ Geçti |
| **Otomatik test** | `test_rotated_copy_is_found_by_akaze`, `test_rotated_copy_pasted_to_the_left_points_back_to_original` |

### TC-205 — Düz / dokusuz görselde kontrollü sonuç

| Alan | İçerik |
|---|---|
| **User Story** | US-2 |
| **Test tipi** | Sınır değer |
| **Ön koşul** | TC-201 ile aynı. |
| **Test verisi** | `tc205_duz_renk.png` |
| **Adımlar** | 1. Dosyayı yükle.<br>2. **Klasik sahtecilik** ve **AI sahtecilik** sekmelerini incele. |
| **Beklenen sonuç** | • Modül hata vermez, durum “Tamamlandı”.<br>• Özet: “yeterli anahtar nokta yok… değerlendirilemedi”.<br>• Skor boş (`null`): modül ağırlıklı oylamaya **katılmaz**, genel kararı “temiz” yönüne çekmez. |
| **Gerçekleşen sonuç** | Anahtar nokta sayısı 0. Skor `null`. “Ağırlıklı oylama” listesinde bu modül yok. Süre ≈ 14 ms. |
| **Durum** | ✅ Geçti |
| **Otomatik test** | `test_flat_image_is_not_evaluated_and_does_not_vote` |

### TC-206 — Bozuk, geçersiz veya çok küçük dosya

| Alan | İçerik |
|---|---|
| **User Story** | US-1, US-2 |
| **Test tipi** | Negatif |
| **Ön koşul** | TC-201 ile aynı. |
| **Test verisi** | `tc206_bozuk.png`; 20×20 px görsel; yapılandırmada bilinmeyen algoritma adı (`FORGERY_ALGORITHMS=SURF_X`) |
| **Adımlar** | 1. `tc206_bozuk.png` dosyasını yükle.<br>2. 20×20 px bir görseli yükle.<br>3. (Geliştirici) Dedektörü `algorithms=["SURF_X"]` ile çalıştır. |
| **Beklenen sonuç** | 1. Arayüzde anlaşılır hata bildirimi, sayfa çökmez (HTTP 400).<br>2. Modül “Hata” durumunda, mesaj “çok küçük”. Diğer modüller çalışmaya devam eder.<br>3. Modül “Bilinmeyen anahtar nokta algoritması: SURF_X” hatası döner. |
| **Gerçekleşen sonuç** | 1. HTTP 400, “Dosya bozuk veya geçerli bir görsel formatında değil.”<br>2. ve 3. Kontrollü hata mesajları döndü. |
| **Durum** | ✅ Geçti |
| **Otomatik test** | `test_invalid_or_tiny_image_returns_controlled_error` (2 durum), `test_unknown_algorithm_name_is_reported`, `test_analyze_invalid_file_returns_400` |

> **Not:** SURF, patentli olduğu için standart OpenCV paketlerinde bulunmaz. Bu yüzden isterlerdeki dört algoritmadan SIFT, ORB ve AKAZE kullanılmıştır.

### TC-207 — Kopya bulgusunun genel karara yansıması

| Alan | İçerik |
|---|---|
| **User Story** | US-2, US-3 |
| **Test tipi** | Entegrasyon |
| **Ön koşul** | AI modelleri (CNN/LSTM) görseli “gerçek” olarak değerlendiriyor (düşük skor). |
| **Test verisi** | `tc202_kopya.png` veya birim testte sahte sonuç nesneleri |
| **Adımlar** | 1. Dosyayı yükle.<br>2. Üstteki genel karar kartını oku. |
| **Beklenen sonuç** | AI modelleri düşük skor verse bile, klasik modül kopya bulduğunda genel karar **en az “Şüpheli Bulgular Var”** olur, “Gerçek Görünüyor” olmaz. Kopya bulunmadığında genel karar değişmez. |
| **Gerçekleşen sonuç** | Genel karar “Şüpheli Bulgular Var”. Ağırlıklı oylamada OpenCV modülü 0,98 skorla, 0,20 ağırlıkla yer aldı. Temiz görselde karar “Gerçek Görünüyor”. |
| **Durum** | ✅ Geçti |
| **Otomatik test** | `test_copy_move_evidence_lifts_clean_average_to_suspicious`, `test_clean_forensics_result_does_not_change_verdict`, `test_analyze_valid_ai_png` |

### TC-208 — Arayüz: “Klasik sahtecilik” sekmesi ve kopya bölge katmanı

| Alan | İçerik |
|---|---|
| **User Story** | US-2 (UI/UX) |
| **Test tipi** | Kullanıcı arayüzü / kabul (manuel) |
| **Ön koşul** | TC-202 sonuç ekranı açık. |
| **Adımlar** | 1. Analiz sırasında yükleme adımlarında “SIFT / ORB / AKAZE kopya analizi” adımının göründüğünü kontrol et.<br>2. Sekmeler arasında klavyeyle (Tab, ←/→) gezin, **Klasik sahtecilik** sekmesine geç.<br>3. Görselin altındaki **Kopya bölgeler** çipine tıkla.<br>4. Tekrar tıkla.<br>5. **JSON rapor** düğmesine bas.<br>6. Açık/koyu tema düğmesine bas. |
| **Beklenen sonuç** | 1. Adım listede görünür.<br>2. Sekme ok tuşlarıyla seçilebilir, içerik: modül kartı, olasılık çubuğu, algoritma tablosu, bölge listesi.<br>3. Kırmızı çerçeveler ve eşleşme çizgileri gizlenir.<br>4. Yeniden görünür.<br>5. İndirilen JSON'da `opencv_forgery_detector.details.regions` bulunur.<br>6. Çerçeve rengi temaya uyar, tarayıcı konsolunda hata yok. |
| **Gerçekleşen sonuç** | Tüm adımlar beklendiği gibi çalıştı. Tarayıcı konsolunda hata yok. |
| **Durum** | ✅ Geçti |
| **Otomatik test** | – (manuel) |

---

## 5. Otomatik (White-Box) Testler

`tests/test_opencv_forgery_detector.py` dosyasındaki testler, modülün iç fonksiyonlarını tek tek doğrular:

| Test fonksiyonu | Doğrulanan iç mantık |
|---|---|
| `test_ratio_test_rejects_ambiguous_repeated_descriptors` | `self_match`: 3 kez tekrar eden tanımlayıcı reddedilir, tek kopya çifti kabul edilir (oran testi, 0/0 durumu dahil). |
| `test_min_shift_discards_neighbouring_keypoints` | `self_match`: 20 px'ten yakın çiftler atılır. |
| `test_ransac_separates_consistent_copy_from_random_pairs` | `find_clusters`: 25 tutarlı çift + 15 rastgele çiftten yalnızca kopya kümesi çıkar, kayma (150, 40). |
| `test_dedupe_keeps_strongest_keypoint_per_location` | `dedupe_keypoints`: aynı pikseldeki yinelenen noktalardan en güçlüsü kalır. |
| `test_orient_cluster_flips_pairs_when_copy_is_on_the_source_side` | `estimate_copy_direction` / `orient_cluster`: geçici “soldaki önce” sırası yanlış olduğunda (kopya solda) dikiş izine bakılarak çift ters çevrilir, kayma −240 olur. |
| `test_direction_is_unknown_when_no_pasted_area_is_found` | Dikiş kanıtı yoksa yön tahmin edilmez (`direction_known = False`), küme değiştirilmez. |
| `test_forgery_score_is_monotonic_and_bounded` | `forgery_score`: eşikte 0,5; inlier ve onaylayan algoritma arttıkça artar; [0,02 – 0,98] aralığında kalır. |

**Sonuç:** `pytest` → US-2 için 23 yeni test dahil tüm paket **başarılı**. Testler hem OpenCV 4.14 hem OpenCV 5.0 ile çalıştırıldı.

---

## 6. İzlenebilirlik Matrisi

| Gereksinim | TC-201 | TC-202 | TC-203 | TC-204 | TC-205 | TC-206 | TC-207 | TC-208 |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| US-2: SIFT/ORB/AKAZE ile sahtecilik tespiti | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| US-1: Farklı formatlar (PNG/JPEG) ve hatalı dosya | | ✔ | ✔ | | | ✔ | | |
| Genel karar (VerdictEngine) | | | | | ✔ | | ✔ | |
| UI/UX | | | | | | | | ✔ |

---

## 7. Bilinen Sınırlamalar

| # | Durum | Etki | Açıklama |
|---|---|---|---|
| 1 | Tamamen periyodik desenler (tüm görsel aynı karonun tekrarı) | Yanlış pozitif olabilir (özellikle ORB) | Oran testi 3+ birebir kopyayı eler, ancak ORB piramidi kopyalar arasında küçük farklar ürettiğinden bazı tekrarlar ayırt edilebilir kalır. |
| 2 | Düz bölgenin kopyalanması (gökyüzü, duvar) | Yanlış negatif | Dokusuz bölgede anahtar nokta oluşmaz (TC-205 ile aynı neden). |
| 3 | Gerçekte iki benzer nesne (ör. aynı model iki pencere) | Yanlış pozitif olabilir | Bu yüzden skor tek başına “sahte” kararı vermez; genel karar en fazla “Şüpheli”ye yükselir (TC-207). |
| 4 | Başka bir görselden parça ekleme (splicing) | Tespit edilmez | Kapsam dışı (bkz. 1.3). |
| 5 | Kenarları yumuşatılarak (feather/blend) yapıştırılmış kopya | Yön “belirsiz” çıkabilir | Dikiş izi zayıflar. Kopya yine bulunur; yalnızca kaynak/kopya ayrımı yapılmaz ve iki bölge de kesikli çizilir. |

Tüm eşikler `config.py` içinde (`FORGERY_*`) ve ortam değişkenleriyle değiştirilebilir.
