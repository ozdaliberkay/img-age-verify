# Snake_Game — Test Case Dokümanı

Bu doküman, hocanın verdiği orijinal **Snake_Game** projesinin (`Form1.vb` oyun mantığı; `Backup` ile aynı) manuel QA doğrulaması için **5 adet** test senaryosu içerir.

**Çözüm yolu:** `1-Odev-Snake_Game/Snake_Game.sln`  
**Proje:** `Snake_Game/Snake_Game.vbproj`  
**Çalıştırma:** Visual Studio ile çözümü açıp `Start` / `F5`  
**Kontroller (kodda tanımlı):** yalnızca `w` (yukarı), `a` (sol), `s` (aşağı), `d` (sağ) — `Form1_KeyPress`

---

## Özet Tablo

| Test ID | Test Adı | Test Tipi | Öncelik |
|---------|----------|-----------|---------|
| TC-01 | Başlangıç: yılan, yem ve hareketsiz bekleme | Pozitif | Yüksek |
| TC-02 | WASD hareketi ve yem yenince yemin taşınması | Pozitif | Yüksek |
| TC-03 | Ters yöne basınca 180° dönüşün engellenmesi | Negatif / Sınır | Yüksek |
| TC-04 | Yem yeyince yeni gövde parçasının forma eklenmesi | Pozitif | Yüksek |
| TC-05 | Kayıp sonrası oyunun durması ve yön tuşuyla devam etmemesi | Negatif / Sınır | Yüksek |

---

## TC-01 — Başlangıç: yılan, yem ve hareketsiz bekleme

| Alan | İçerik |
|------|--------|
| **Test ID** | TC-01 |
| **Test Adı** | Form yüklenince başlangıç yerleşimi |
| **Test Tipi** | Pozitif |
| **Ön Koşul** | `Snake_Game.sln` derlenip uygulama yeni başlatılmış olmalı; henüz yön tuşuna basılmamış olmalı. |

### Adımlar

1. Visual Studio’da `Snake_Game.sln` çözümünü aç ve uygulamayı çalıştır.
2. Form yüzeyini gözlemle (beyaz kareler = yılan; kırmızı kare = yem / “Mouse”).
3. Hiçbir tuşa basmadan 2–3 saniye bekle.

### Beklenen Sonuç

- Form açılır.
- `create_head` beyaz yılan kafasını oluşturur ve `Me.Controls` üzerine ekler; konum alanın ortasına yakındır.
- `Create_mouse` kırmızı yemi oluşturur, forma ekler ve `pb_Field` sınırları içinde rastgele yerleştirir.
- `left_right_mover` ve `up_down_mover` 0 olduğu için yılan yerinde kalır.

---

## TC-02 — WASD hareketi ve yem yenince yemin taşınması

| Alan | İçerik |
|------|--------|
| **Test ID** | TC-02 |
| **Test Adı** | Yön kontrolü ve yem çarpışması |
| **Test Tipi** | Pozitif |
| **Ön Koşul** | TC-01 başarılı; uygulama açık. |

### Adımlar

1. `d`, `a`, `w` veya `s` ile yılanı kırmızı yeme doğru yönlendir.
2. Kafanın (`snake(0)`) yemle kesişmesini bekle.
3. Yemin kaybolduğunu ve başka bir noktada yeniden göründüğünü kontrol et.
4. Aynı tuşlarla yönün değişmeye devam ettiğini doğrula.

### Beklenen Sonuç

- İlk `w` / `a` / `s` / `d` tuşu `tm_SnakeMover.Start()` çağırır; kafa seçilen yönde 10 px adımlarla ilerler.
- `collide_with_mouse` kesişmede yemi `pb_Field` içinde yeni bir `Left` / `Top` konumuna taşır.
- Yön tuşları yalnızca bu dört karakterdir; başka tuş yön değiştirmez.

---

## TC-03 — Ters yöne basınca 180° dönüşün engellenmesi

| Alan | İçerik |
|------|--------|
| **Test ID** | TC-03 |
| **Test Adı** | Anlık ters yön engeli |
| **Test Tipi** | Negatif / Sınır |
| **Ön Koşul** | Oyun `w`/`a`/`s`/`d` ile hareket ediyor olmalı (ör. sağa `d`). |

### Adımlar

1. Yılanı `d` ile sağa hareket ettir.
2. Hareket sürerken aniden `a` (sol / ters yön) tuşuna bas.
3. Birkaç timer adımı bekle; yılanın yönünü ve gövde çarpışmasını gözlemle.
4. Aynı denemeyi `w` giderken `s`, `a` giderken `d` için tekrarla.

### Beklenen Sonuç

- Ters (180°) yön girişi yok sayılmalı; yılan mevcut yönde ilerlemeye devam etmeli.
- Anlık ters dönüş nedeniyle kendi boynuna/gövdesine çarpma oluşmamalı.
- Yalnızca bu geçersiz giriş yüzünden kayıp (`MsgBox`) tetiklenmemeli.

### Gerçek davranış (orijinal kod)

- `Form1_KeyPress` içinde ters yön kontrolü yoktur; `left_right_mover` / `up_down_mover` doğrudan güncellenir.
- Beklenen koruma sağlanmaz → **Fail**.

---

## TC-04 — Yem yeyince yeni gövde parçasının forma eklenmesi

| Alan | İçerik |
|------|--------|
| **Test ID** | TC-04 |
| **Test Adı** | Uzama parçasının görünür olması |
| **Test Tipi** | Pozitif |
| **Ön Koşul** | Uygulama çalışıyor; kafa yeme yaklaştırılabilir. |

### Adımlar

1. `w` / `a` / `s` / `d` ile bir yem ye.
2. Yeni oluşan beyaz gövde parçasının formda görünüp görünmediğine bak.
3. İkinci bir yem daha ye; her yemden hemen sonra yeni parçanın da göründüğünü kontrol et.

### Beklenen Sonuç

- Her yem, yılanı bir parça uzatmalı.
- Yeni `PictureBox` o anda `Me.Controls` içine eklenmeli ve ekranda görünmeli.
- Parça, bir sonraki yemi beklemeden çizilmeli.

### Gerçek davranış (orijinal kod)

- `lenght_Snake` yeni parçayı `snake(lenght_of_Snake)` olarak yaratır, fakat `Me.Controls.Add(snake(lenght_of_Snake - 1))` ile bir önceki indeksi ekler.
- Az önce yaratılan parça forma eklenmez. İlk çağrı (`create_head` içinden) zaten ekli olan kafayı yeniden ekler, gövdeyi eklemez.
- Sonraki yem ancak bir önceki parçayı ekler; en son parça hiç parent edilmez. Uzama görseli bir parça geriden gelir → **Fail**.

---

## TC-05 — Kayıp sonrası oyunun durması ve yön tuşuyla devam etmemesi

| Alan | İçerik |
|------|--------|
| **Test ID** | TC-05 |
| **Test Adı** | Duvar veya gövde çarpışmasından sonra kalıcı durma |
| **Test Tipi** | Negatif / Sınır |
| **Ön Koşul** | Oyun hareket halinde. |

### Adımlar

1. `w` / `a` / `s` / `d` ile kafayı `pb_Field` sınırının dışına çıkar.
2. Açılan `MsgBox("You Lost")` kutusunu kapat.
3. Herhangi bir yön tuşuna (`w`, `a`, `s` veya `d`) tekrar bas.
4. İstersen aynı akışı gövde çarpışması (`MsgBox("You Lost Lose")`) için de tekrarla.

### Beklenen Sonuç

- Çarpışmada timer durmalı ve kayıp mesajı gelmeli.
- Mesaj kapandıktan sonra yön tuşu, kaybedilmiş oyunu aynı konumdan devam ettirmemeli.
- Kafa sınır dışında veya gövdeyle iç içe ilerlemeye devam etmemeli.

### Gerçek davranış (orijinal kod)

- `collide_With_walls` ve `collide_with_itself` yalnızca `tm_SnakeMover.Stop()` çağırır; kayıp durumu saklanmaz.
- `Form1_KeyPress` her `w`/`a`/`s`/`d` basışında koşulsuz `tm_SnakeMover.Start()` çağırır.
- Diyalog kapanınca yön tuşu timer’ı yeniden başlatır; kafa duvarın dışında veya çarpışma konumunda hareket etmeye devam eder → **Fail**.

---

## Test Sonuç Kaydı (manuel)

| Test ID | Tarih      | Sonuç (Pass/Fail) | Notlar | Test Eden |
| ------- | ---------- | ----------------- | ------ | --------- |
| TC-01 | 05.12.2026 | Pass | Açılışta beyaz kafa (`create_head`) ve kırmızı yem (`Create_mouse`) oluştu; mover değerleri 0 olduğu için tuş basılmadan yılan yerinde kaldı. | Arda Karakaya |
| TC-02 | 05.12.2026 | Pass | `w`/`a`/`s`/`d` kafayı 10 px adımlarla hareket ettirdi; yem kesişince `collide_with_mouse` kırmızı kareyi alan içinde yeni konuma taşıdı. | Arda Karakaya |
| TC-03 | 05.12.2026 | Fail | `Form1_KeyPress` ters yönü elemiyor; `d` giderken `a` (ve diğer zıt çiftler) mover’ı anında ters çeviriyor, 180° koruması yok. | Arda Karakaya |
| TC-04 | 05.12.2026 | Fail | `lenght_Snake` yeni parçayı yaratıp `Controls.Add(snake(lenght_of_Snake - 1))` ile önceki indeksi ekliyor; son parça forma alınmıyor, uzama görseli bir parça gecikiyor. | Arda Karakaya |
| TC-05 | 05.12.2026 | Fail | Duvar/gövde çarpışması yalnızca `tm_SnakeMover.Stop()` + `MsgBox` yapıyor; ardından `Form1_KeyPress` kayıp bayrağı olmadan `Start()` çağırdığı için oyun aynı yerden devam ediyor. | Arda Karakaya |
