# AutonomousFlow — 5 Dakikalık Sunum Planı

> **Altın kural:** Demo sunumun yıldızıdır. Slaytlar kısa, demo akıcı olsun. Tıklamaları değil **sonuçları** anlatın.

## Roller
- **Konuşmacı:** hikâyeyi anlatır, süreyi yönetir.
- **Demo sürücüsü:** bilgisayarı kullanır (butonlar, fotoğraf yükleme, sıfırlama). Sonuç yüklenirken konuşmaz; o boşluğu konuşmacı doldurur.
- **Zaman tutucu (isteğe bağlı):** 4:00'te ve 4:30'da parmakla işaret eder.

## Zaman çizelgesi (toplam 5:00)

| Süre | Bölüm | Slayt |
|---|---|---|
| 0:00–0:30 | Giriş hikâyesi | 1 — Başlık + **₺5.360** |
| 0:30–1:00 | Problem (sahada doğrulandı) | 2 — 3 acı nokta |
| 1:00–1:30 | Çözüm | 3 — Döngü |
| 1:30–3:45 | **Canlı demo** (2:15) | Uygulamaya geç |
| 3:45–4:15 | Nasıl çalışıyor / neden biz | 4 — Mimari tek satır |
| 4:15–4:45 | İş modeli | 5 — Kendini amorti eden abonelik |
| 4:45–5:00 | Kapanış | 6 — Slogan + ekip |

---

## Konuşma metni

### 1 · Giriş (0:00–0:30) — Slayt 1
> "Mehmet Bey İstanbul'da bir toptancı. Geçen ay tedarikçisi deterjan fiyatını sessizce **%12 artırdı**, 20 koli yerine **18 koli** gönderdi, gelenlerin **2'si de kırık** çıktı.
> Mehmet Bey bunların hiçbirini fark etmedi; çünkü her şey kâğıt irsaliyede ve WhatsApp'taydı.
> Tek bir teslimatta kaybı: **5.360 lira.**"

### 2 · Problem (0:30–1:00) — Slayt 2
> "6 işletme sahibiyle sahada birebir görüştük. Üç şey duyduk:
> **Bir:** ERP'ler 300–400 bin lira ve yine de her şeyi birinin elle girmesi gerekiyor.
> **İki:** Gerçek operasyon WhatsApp mesajlarında, sesli notlarda ve kâğıt irsaliyelerde dönüyor.
> **Üç:** Satın alma, stok ve müşteri hizmetleri birbirinden habersiz."

### 3 · Çözüm (1:00–1:30) — Slayt 3
> "AutonomousFlow, WhatsApp üzerinden çalışan bir ajan: **tedarikçiye sipariş verir, gelen malı kontrol eder ve müşteriye stok hakkında doğruyu söyler.**
> Tek bir döngü: **Sipariş → Teslim alma → Kontrol → Stok → Müşteri.**
> Ve sıfır veri girişi. Gösterelim."

### 4 · Canlı demo (1:30–3:45)
Başlangıç: **sıfırlanmış** demo, tarayıcı tam ekran, panel görünür.

| # | Sürücü tıklar | Konuşmacı söyler | ~sn |
|---|---|---|---|
| 1 | Mehmet Bey → 🎤 *Ahmet Toptan'dan 20 koli deterjan iste* | "Mehmet Bey sesli not ile sipariş veriyor. Ajan, son anlaşılan fiyattan, **840 liradan** taslağı hazırlıyor." | 15 |
| 2 | Mehmet Bey → *gönder*, sonra Ahmet Toptan → *Tamam, yarın 11:00'de…* | "Tek dokunuşla tedarikçiye gidiyor. Tedarikçi onaylıyor: **yarın saat 11.**" | 15 |
| 3 | Zeynep H. → *Deterjan var mı?* → *Evet, 1 koli ayırın* | "Bir müşteri soruyor. Stok sıfır, ama ajan **yarın 11'de mal geleceğini biliyor** ve bir koli ayırıyor. Sıradan bir chatbot bunu yapamaz, çünkü tedarik tarafını görmez." | 20 |
| 4 | Mehmet Bey → 📷 **fatura.jpg** yükle (veya basılı faturanın telefon fotoğrafı) | Yüklenirken (~3 sn): "Bu gerçek bir fotoğraf, yapay zekâ canlı okuyor." Sonra: "**%12 sessiz zam yakalandı.** Üstelik daha ucuz bir tedarikçi de önerdi." | 25 |
| 5 | Mehmet Bey → 📷 **irsaliye.jpg** yükle | "İrsaliyede 20 değil **18 koli** var, yani eksik teslimat. Stok güncellendi ve bakın, **müşteriye otomatik haber gitti.**" (müşteri panelini gösterin) | 20 |
| 6 | Mehmet Bey → 🎤 *2 koli kırık geldi* | "Depodaki çalışan sesli not bırakıyor: 2 koli kırık." | 10 |
| 7 | Mehmet Bey → *gönder* | "Tek dokunuşla kibar bir mutabakat mesajı tedarikçiye gidiyor. **Tek teslimattan 5.360 lira geri kazanıldı.**" (üstteki sayacı gösterin) | 20 |
| — | yedek süre | | 10 |

**Kural:** Bir adım 8 saniyeyi geçerse konuşmacı konuşmaya devam eder. 15 saniyeyi geçerse sürücü, yorum yapmadan **📄 Örnek fatura / 📄 Örnek irsaliye** butonlarına geçer.

### 5 · Nasıl çalışıyor / neden biz (3:45–4:15) — Slayt 4
> "Sırrımız şu: **sipariş, her şeyin referansı.** Anlaşılan fiyatı, miktarı ve teslim saatini o veriyor; bu yüzden ilk teslimattan itibaren kontrol yapabiliyoruz.
> Belgeyi yapay zekâ okuyor, ama her rakamı **kurallı kontrollerle** doğruluyoruz: miktar × fiyat, ara toplam, KDV. Uydurma rakam geçemez.
> Ürün adı eşleştirici kısaltmaları öğreniyor. Bugün kâğıtla, yarın e-Fatura XML ile çalışıyor.
> Şeffaf olalım: demoda WhatsApp simüle; **yapay zekâ ve kontroller gerçek.**"

### 6 · İş modeli (4:15–4:45) — Slayt 5
> "Aylık abonelik. Fiyatı öyle belirliyoruz ki **yakalanan tek bir fazla fatura bütün ayı ödüyor.**
> Ana metriğimiz: işletme başına **geri kazanılan lira.**
> Sonraki adım: işletmeler arası anonim fiyat karşılaştırması. Ne kadar çok işletme, o kadar akıllı sistem."

### 7 · Kapanış (4:45–5:00) — Slayt 6
> "Sıfır veri girişi, ve tedarikçiye ne kadar para kaptırdığınızı kuruşu kuruşuna gösteriyor.
> **AutonomousFlow.** Teşekkürler."

→ Durun, gülümseyin, soruları bekleyin.

---

## Slaytlar (6 adet, sade)
1. **AutonomousFlow** · "Tek teslimatta ₺5.360 kayıp"
2. **Problem:** pahalı ERP + elle giriş · iş WhatsApp/ses/kâğıtta · birbirinden kopuk süreçler · *"6 işletme sahibiyle saha görüşmesi"*
3. **Döngü:** Sipariş → Teslim alma → Kontrol → Stok → Müşteri (5 kutu, okla)
4. **Nasıl çalışıyor:** Sipariş = referans · Yapay zekâ okur + kurallar doğrular · İsimleri öğrenir · Gerçek: AI ve kontroller / Simüle: WhatsApp
5. **İş modeli:** Kendini amorti eden aylık abonelik · Ana metrik: geri kazanılan ₺ · Yol haritası: gerçek WhatsApp, e-Fatura XML, fiyat karşılaştırma
6. **"Sıfır veri girişi. Kaybettiğiniz her lira görünür."** · ekip isimleri

## Yedek planlar
- **AI veya internet çökerse:** 📄 *Örnek fatura / Örnek irsaliye* butonları. Aynı sonuçları çevrimdışı verir.
- **Bilgisayar veya uygulama çökerse:** prova sırasında kaydedilen **yedek demo videosunu** oynatın (~2:15).
- **Salon gürültülüyse:** canlı mikrofon yerine 🎤 kısayol butonlarını kullanın.

## Sahneye çıkmadan önce kontrol listesi
- [ ] `python3 server.py` çalışıyor ve ekranda **`OpenAI: AÇIK`** yazıyor
- [ ] Sayfanın altında **● CANLI AI** görünüyor
- [ ] **↺ Demoyu sıfırla** basıldı
- [ ] `data/documents/fatura.jpg` ve `irsaliye.jpg` dosya seçicide kolay bulunuyor (veya basılı belgeler + telefon hazır)
- [ ] Bildirimler kapalı, diğer uygulamalar kapalı, şarj takılı
- [ ] Tarayıcı yakınlaştırması ~%90: üç panel ve sayaç arka sıradan okunabiliyor
- [ ] Yedek video masaüstünde

## Soru-cevap kopya kâğıdı
| Soru | Kısa cevap |
|---|---|
| Satışları nasıl biliyorsunuz, stok nasıl doğru kalıyor? | Gün sonu sesli özet veya POS/e-Arşiv dosyası. Her ürünün bir **güven seviyesi** var; düşükse ajan "büyük ihtimalle var, teyit edeyim" der. (Vakit varsa: *Şampuan var mı?*) |
| Yapay zekâ rakamı yanlış okursa? | Her fatura aritmetik olarak doğrulanıyor (miktar × fiyat, ara toplam, KDV), okunamayan alanlar işaretleniyor. **Tedarikçiye hiçbir şey onaysız gitmez.** |
| Paraşüt gibi araçlardan farkınız? | Onlar hâlâ elle veri girişi istiyor ve tedarik tarafını görmüyor. Biz sıfır girişle tedarikçi → stok → müşteri zincirini bağlıyoruz. |
| WhatsApp Business API kuralları? | Bot işletmeye özel (bu işletmenin siparişleri, stoğu, müşterileri); genel amaçlı asistan değil. Meta veya Twilio için kanal adaptörü hazır. |
| Kâğıt bitiyor, e-Fatura var? | Yol haritamızda XML ana giriş yolu. Kâğıt yedek yol, ama bugün hâlâ çok yaygın. |
| İşletme başına maliyet? | Belge başına birkaç kuruşluk yapay zekâ maliyeti; karşılığında yüzlerce lira geri kazanım. |
| KVKK / gizlilik? | Demoda tamamen sentetik veri. Her işletmenin verisi ayrı; işletmeler arası karşılaştırma anonim ve isteğe bağlı olacak. |
| Tedarikçi sisteme katılmazsa? | Gerek yok: teslim saatini işletme sesle girebilir. Mutabakat da zaten alışılmış cari mutabakat formatında. |

## Prova planı (~60 dk)
1. **10 dk:** Konuşmacı metni okur, 6 sade slayt hazırlanır.
2. **10 dk:** İlk tam prova, kronometreyle. Uzarsa kelime kesin, demo adımı değil.
3. **5 dk:** Demo bölümünün yedek videosunu kaydedin.
4. **10 dk:** İkinci prova + tatbikat: "4. adımda AI çöktü" → örnek belge butonlarına geçiş.
5. **5 dk:** Soru-cevap tatbikatı.
6. **Son:** Demoyu sıfırla, CANLI AI göstergesini kontrol et, diğer uygulamaları kapat.
