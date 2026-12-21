# STD – Test Senaryoları (US-3, US-6, UI/UX)

Otomatik white-box testleri `pytest -v` ile çalışır (72 test). US-2 senaryoları: `STD_US2_KLASIK_SAHTECILIK.md`. Aşağıdaki senaryolar manuel/kabul testleridir;
her biri ilgili otomatik testle eşleştirilmiştir.

| ID | User Story | Senaryo | Ön koşul | Adımlar | Beklenen sonuç | Otomatik test |
|---|---|---|---|---|---|---|
| TC-301 | US-3 | Model ağırlığı yokken CNN/LSTM | `models/ai_cnn.pt` yok | Herhangi bir görsel yükle | CNN ve Bi-LSTM kartı “Model yok”, eğitim komutu gösterilir; uygulama çökmez | `test_missing_weights_returns_not_ready_with_training_hint` |
| TC-302 | US-3 | Eğitilmiş CNN ile tahmin | `scripts/train_ai_detectors.py` çalıştırıldı | Görsel yükle | “AI sahtecilik” sekmesinde CNN için 0-100 arası olasılık ve 3 görünüm (TTA) skoru | `test_trained_model_returns_probability[cnn]` |
| TC-303 | US-3 | Eğitilmiş Bi-LSTM ile tahmin | Aynı | Görsel yükle | Bi-LSTM için olasılık; ağırlıklı oylamada iki model ayrı ayrı görünür | `test_trained_model_returns_probability[lstm]` |
| TC-304 | US-3 | Üretici parmak izi (FFT) | – | Periyodik ızgara deseni eklenmiş görsel yükle | Frekans spektrumunda tepe sayısı artar, skor temiz görselden yüksek | `test_periodic_generator_fingerprint_produces_spectral_peaks` |
| TC-305 | US-3 | JPEG blok ızgarası yanlış pozitif vermez | – | Normal JPEG fotoğraf yükle | 8×8 harmonikleri yok sayılır, sonuç “Gerçek Görünüyor” | `test_jpeg_block_grid_is_ignored_for_jpeg_files` |
| TC-306 | US-3/4 | Metadata kanıtı kararı belirler | – | `Software=Midjourney` etiketli PNG yükle | Genel karar “Yapay Zekâ Üretimi”, CNN skoru düşük olsa bile | `test_metadata_evidence_overrides_low_scores`, `test_analyze_valid_ai_png` |
| TC-601 | US-6 | Tek yüz yaş tahmini | – | Tek kişilik portre yükle | 1 yüz, yaklaşık yaş + aralık + güven, yaş dağılımı grafiği | `test_single_face_without_person_boxes` |
| TC-602 | US-5/6 | Kişi–yüz eşleştirme | – | Kalabalık fotoğraf (ör. 4 kişi) yükle | Her yüz “Kişi #n” ile eşleşir; yüzü görünmeyenler ayrıca listelenir; aynı yüz iki kez sayılmaz | `test_faces_are_linked_to_person_boxes_and_missing_faces_reported` |
| TC-603 | US-6 | 18 yaş altı uyarısı | – | Çocuk fotoğrafı yükle | “18 yaş altı” sayacı artar, özet cümlesinde belirtilir | `test_minor_is_counted` |
| TC-604 | US-6 | Yüz yok | – | Manzara fotoğrafı yükle | “Yüz bulunamadı” boş durumu, hata yok | `test_no_face_found` |
| TC-605 | US-6 | Model indirilemedi | İnternet yok, `models/` boş | Görsel yükle | Yaş modülü kontrollü hata verir, diğer modüller çalışmaya devam eder | `test_model_load_failure_is_controlled` |
| TC-701 | UI/UX | Sürükle-bırak / yapıştır | – | Görseli sürükle veya Ctrl+V | Yükleme adımları animasyonu, ardından sonuç ekranı | – (manuel) |
| TC-702 | UI/UX | Katman aç/kapa ve vurgulama | Sonuç ekranı | “Kişi kutuları”/“Yüzler” çipine tıkla, kişi kartının üzerine gel | Kutular gizlenir/gösterilir; ilgili yüz görselde kalın çizilir | – (manuel) |
| TC-703 | UI/UX | Klavye erişilebilirliği | – | Tab ile gez, sekmelerde ←/→ | Tüm kontroller odaklanabilir, sekmeler ok tuşlarıyla değişir | – (manuel) |
| TC-704 | UI/UX | Bozuk dosya | – | `.png` uzantılı metin dosyası yükle | Alt bildirimde anlaşılır hata, sayfa çökmez | `test_analyze_invalid_file_returns_400` |
