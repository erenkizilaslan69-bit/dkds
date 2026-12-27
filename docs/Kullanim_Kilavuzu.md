# DKDS – Ders Kitabı Denetim Sistemi: Kullanım Kılavuzu

Bu kılavuz, bilgisayar bilgisi gerektirmeden DKDS'yi kurmak ve kullanmak isteyenler içindir.

**DKDS nedir?** PDF biçimindeki bir ders kitabını okuyup üç açıdan inceler ve bulduğu sorunları, kitabın hangi sayfasında olduğunu kırmızı kutuyla göstererek listeler:

1. **Yazım ve dil hataları** (yazım yanlışı, kelime tekrarı, noktalama boşlukları, küçük harfle başlayan cümle…)
2. **Sınıf düzeyine uygunluk** (bir paragraf, kitabın sınıfındaki kitaplara göre fazla zor mu?)
3. **Kitap içi tutarlılık** (aynı kitapta bir tarih ya da sayı iki yerde farklı verilmiş mi?)

DKDS bir **yardımcı araçtır**: bulguları listeler, kararı insan verir. Her bulgunun yanında sistemin gerekçesi ve güveni yazar.

---

## 1. Kurulum

Kurulum bir kez yapılır; internet bağlantısı gerekir (birkaç dakika sürer).

1. **Python'u kurun** (bilgisayarda yoksa): <https://www.python.org/downloads/> adresinden Python 3.11 ya da daha yenisini indirin. Kurulum penceresinin en altındaki **"Add python.exe to PATH"** kutusunu işaretleyin.
2. DKDS klasörünü bilgisayara kopyalayın (örneğin masaüstüne).
3. Klasördeki **`DKDS_Kur.bat`** dosyasına çift tıklayın. Siyah bir pencere açılır ve gerekli her şeyi kendisi yükler. "Kurulum tamamlandı" yazısını görünce "Panel şimdi açılsın mı?" sorusuna **E** yazın.
4. Sonraki kullanımlarda yalnızca **`DKDS_Baslat.bat`** dosyasına çift tıklamanız yeter. Tarayıcıda panel açılır (açılmazsa adres çubuğuna `http://localhost:8501` yazın). Kapatmak için siyah pencereyi kapatın.

Kurulum sırasında hata alırsanız pencerede ne yapılacağı Türkçe yazar. En sık görülenler:

| Mesaj | Çözüm |
|---|---|
| "Bilgisayarda Python bulunamadı" | 1. adımdaki gibi Python'u kurun, `DKDS_Kur.bat`'ı yeniden çalıştırın. |
| "Gereksinimler yüklenemedi" | İnternet yok ya da kurum ağı engelliyor. BT birimine `pypi.org` ve `files.pythonhosted.org` adreslerine erişim gerektiğini söyleyin. |

---

## 2. Yeni kitap yükleme ve sınıf seçimi

Panelin sol tarafındaki **Kitap kaynağı** bölümünde iki seçenek vardır:

- **Hazır analiz:** Daha önce analiz edilmiş kitaplar (varsa) listeden seçilir.
- **Yeni PDF yükle:** Kendi kitabınızı inceletirsiniz.

![Yeni PDF yükle](img/yeni_pdf_yukle.png)

Adımlar:

1. **Yeni PDF yükle**yi seçin ve ders kitabının PDF dosyasını sürükleyin ya da seçin.
2. **Kitabın sınıf düzeyi** kutusundan kitabın sınıfını seçin. Dosya adında sınıf varsa (örneğin `fen5.pdf`) sistem tahmin eder; yine de kontrol edin. Sınıf, "bu paragraf fazla zor mu?" sorusunun cevabını belirler, bu yüzden doğru seçilmelidir.
3. **Analiz et** düğmesine basın. Büyük bir kitap için 20-60 saniye sürer; ilerleme çubuğu görünür.
4. Bitince sekmelerde (aşağıda) o kitabın sonuçları görünür.

> Yüklenen kitap yalnızca açık oturum boyunca saklanır; paneli kapatınca yeniden yüklemeniz gerekir.

---

## 3. Sekmeler

### 🏠 Genel Bakış
Açılış ekranıdır; tek bir kitaba değil, **hazır analizlerin tamamına** bakar: kaç kitap ve sayfa incelendi, toplam kaç bulgu var, bulguların kriterlere dağılımı. "Başarı ölçümü" çubukları, sistemin **yapay olarak yerleştirilmiş hataların** yüzde kaçını bulduğunu gösterir (test ölçümü). Doğrulama sekmesinde işaret yaptıysanız "Gerçek kitaplarda doğruluk" kartı da burada görünür.

![Genel Bakış](img/genel_bakis.png)

### 📊 Özet
Seçili kitabın özeti: kaç bulgu var, kriter ve türe göre dağılım, okunabilirlik sonucu. **PDF raporu** da buradan alınır (bkz. bölüm 5).

![Özet](img/ozet.png)

### 🔎 Bulgular
Seçili kitabın bulgu tablosu. Üstteki araçlarla **kriter**, **bulgu türü** ve **en düşük güven** süzülür. Tablodan bir satırı seçince altında o bulgunun bulunduğu **kitap sayfası kırmızı kutuyla** açılır. Tabloyu **CSV** ya da **Excel** olarak indirebilirsiniz.

![Bulgular](img/bulgular.png)

Varsayılan olarak yalnızca güvenilir bulgular görünür; "Tüm bulguları göster" kutusu düşük güvenli ve olası metin çıkarma sorunlarını da açar.

### ⭐ Öne çıkan bulgular
Elle doğrulanmış altı örnek (yazım, uzun cümle, Çatalhöyük tarih çelişkisi…). Birine tıklayınca ilgili sayfa açılır. Sunum ve ilk tanışma için en hızlı yoldur.

![Öne çıkan bulgular](img/one_cikan.png)

### 🎯 Canlı Meydan Okuma
Sistemi **canlı** sınamak içindir. Bir kitaptan paragraf getirir (ya da kendi metninizi yazarsınız), metne hata koyarsınız (harf silin, tarihi değiştirin, bir kelimeyi iki kez yazın) ve **Denetle**'ye basarsınız; sistem saniyeler içinde bulduklarını renkli vurgularla gösterir. **Rastgele hata yerleştir** düğmesi hataları sizin yerinize koyar ve kaç tanesinin bulunduğunu puanlar.

Bilmeniz gerekenler:
- Yalnızca **sizin yazdığınız ya da değiştirdiğiniz** kelimeler denetlenir.
- Bulunan yazım hatası için mümkünse **düzeltme önerisi** de çıkar.
- "Belirsiz adaylar" bölümü, sistemin karar veremediği ve **bulgu saymadığı** durumları gösterir.

![Canlı Meydan Okuma](img/canli_meydan_okuma.png)

### ✅ Doğrulama
Sistemin gerçek kitaplarda **ne kadar haklı çıktığını** ölçmek içindir. Altı kitabın bulgularından rastgele (ama herkes için aynı) **100 bulgu** seçilir. Her biri için kitap sayfası (kırmızı kutulu), bağlam cümlesi ve sistemin açıklaması görünür; siz üç düğmeden birini seçersiniz:

- **1 · Gerçek hata**: sayfaya bakınca gerçekten hata.
- **2 · Yanlış alarm**: hata değil.
- **3 · Emin değilim**.

Klavyeden **1, 2, 3** tuşları da aynı işi görür. (Bu sekme hazır analizi olan kitaplarla çalışır; yeni yüklenen tek bir kitabı kapsamaz.) İşaretleriniz kaydedilir; paneli kapatıp açınca kaldığınız yerden devam edersiniz.

![Doğrulama](img/dogrulama_isaretleme.png)

Sayfanın altında **sonuçlar** görünür: genel doğruluk oranı, kritere ve kitaba göre oran, %95 güven aralığı ve yanlış alarmların **türe göre** dağılımı (hangi kuralın düzeltilmesi gerektiğini gösterir). Az sayıda işaretle aralık geniş çıkar; işaret arttıkça daralır.

![Doğrulama sonucu](img/dogrulama_sonuc.png)

---

## 4. Bir bulgu nasıl okunur

Her bulguda şunlar yazar:

- **Kriter ve tür:** Örneğin "Yazım · Bilinmeyen kelime". Başlıca türler: *Bilinmeyen kelime* (sözlükte ve kök-ek analizinde bulunamadı), *Kelime tekrarı* ("ve ve"), *Noktalama öncesi boşluk*, *Cümle küçük harfle başlıyor*, *Sınıf düzeyinin üstünde* (paragraf zor), *Tarih çelişkisi* / *Sayısal çelişki* (kitabın iki yerinde farklı değer).
- **Sayfa ve paragraf:** Kitaptaki yer; sayfa görüntüsünde kırmızı kutuyla işaretlenir.
- **Sorunlu metin:** Sistemin işaret ettiği ifade.
- **Açıklama:** Neden bulgu sayıldığı.
- **Öneri:** Varsa önerilen düzeltme. Öneri yalnızca bir fikirdir; her zaman doğru değildir.
- **Güven (0-1):** Sistemin kendinden ne kadar emin olduğu. **0,9** neredeyse kesin, **0,5** "bakmaya değer" demektir. Düşük güvenli bulgular varsayılan olarak gizlidir.

**İpucu:** "Bilinmeyen kelime" bulguları gerçek yazım hatası olabileceği gibi, yabancı bir ad ya da alan terimi de olabilir. Kitapta **üç ya da daha fazla kez** geçen bilinmeyen kelime terim sayılır ve gizlenir. Karar vermeden önce basılı sayfaya bakın.

---

## 5. PDF raporu alma

1. Soldan kitabı seçin (ya da yükleyin).
2. **Özet** sekmesinde **PDF raporu hazırla** düğmesine basın (birkaç saniye sürer).
3. Beliren **Raporu PDF olarak indir** düğmesine basın.

Rapor; kapak, özet, her kriter için bulgular (sayfadan kırpılmış, kırmızı kutulu görüntülerle), yöntem ve sınırlamalar bölümlerinden oluşur. Rapora panelin varsayılan süzgecindeki bulgular girer; her kriterden en çok 50 bulgu gösterilir.

### 🤖 Yapay zekâ desteği (isteğe bağlı)
Kenar çubuğundaki **«Yapay zekâ desteği»** anahtarı varsayılan olarak **kapalıdır**. Açıldığında panel, bilgisayarınızda çalışan [Ollama](https://ollama.com) üzerindeki yerel bir modele (`qwen2.5:7b`) soru sorar. İnternet gerekmez, veri bilgisayardan çıkmaz.

**Kurulum (bir kez):** Ollama'yı kurun, sonra modelleri indirin: `ollama pull gemma2:9b` (≈ 5,4 GB), `ollama pull qwen2.5:14b` (≈ 9 GB) ve yedek olarak `ollama pull qwen2.5:7b` (≈ 4,7 GB). Ollama kurulu değilse ya da kapalıysa panel hata vermez; kenar çubuğunda «Yapay zekâ desteği kullanılamıyor» yazar ve sistem yapay zekâ olmadan normal çalışır.

**Hangi görev hangi modeli kullanır?** Ölçüme göre (bkz. `rapor/llm_olcum/sonuc.md`) görev başına en uygun model seçilir: **kelime görüşü → gemma2:9b**, **«Yapay zekâya sor» (paragraf tarama) ve belirsiz tutarlılık değerlendirmesi → qwen2.5:14b**. Bir model yüklü değilse otomatik olarak **qwen2.5:7b**'ye düşülür; hangi modelin kullanıldığı kenar çubuğunda ve her görüşün altında («Model: …») yazar. Değiştirmek için ortam değişkenleri: `DKDS_LLM_MODEL` (hepsi için), ya da göreve özel `DKDS_LLM_MODEL_KELIME`, `DKDS_LLM_MODEL_TARAMA`, `DKDS_LLM_MODEL_CELISKI` (örn. PowerShell'de `$env:DKDS_LLM_MODEL = "qwen2.5:7b"`, sonra paneli başlatın). 8 GB ekran kartında 14B model kısmen işlemciye taşar: soru başına ≈ 8-16 sn sürer, model değişince ilk soruda 10-30 sn yükleme olur; bekleme sırasında ilerleme çubuğu görünür.

**Ne yapar?**
- **Bulgular sekmesi:** «İnceleme gerekiyor» katmanındaki (düzeltme önerisi olmayan «bilinmeyen kelime») bulgular için **«Yapay zekâ görüşü»** gösterir: terim mi, özel ad mı, yabancı kelime mi, eski yazım mı, yoksa yazım hatası mı (hata ise doğrusu). **«Yapay zekâ görüşlerini getir»** düğmesi tabloda hepsini doldurur (kelime başına ≈ 4 sn; çubukta kalan süre görünür); bulgu seçilince görüş de görünür.
- **Canlı Meydan Okuma:** **«🤖 Yapay zekâya sor»** düğmesi, yazdığınız metinde kural tabanlı denetimin kaçırdığı kelime hatalarını sorar (≈ 7-30 sn).
- **Belirsiz tutarlılık adayları** (Özet sekmesi ve Meydan Okuma): **«Yapay zekâ ile değerlendir»** düğmesi iki cümlenin çelişip çelişmediğine görüş verir.

**Neye dikkat edin:**
- Yapay zekâ görüşü **model tahminidir, yanılabilir**; ayrıca **hiçbir bulguyu silmez, gizlemez ve bulgu sayılarını, doğruluk ve test seti oranlarını değiştirmez**. Ana kitap analizi yapay zekâsızdır.
- Sonuçlar belirlenimcidir (sıcaklık 0, sabit tohum) ve `cikti\llm_onbellek.json` dosyasına kaydedilir; aynı soru ikinci kez sorulmaz.
- Başarım sınırlıdır: yapay zekâ gerçek hataları yakalamakta da, terimleri elemekte de kusursuz değildir (ölçüm: `rapor/llm_olcum/sonuc.md`). Özellikle **geçerli kelimeye dönüşen hataların yalnızca küçük bir kısmını** bulur.

---

## 6. Sistemin sınırları

Sistemi doğru yorumlamak için şunları bilin:

- **Geçerli kelimeye dönüşen hatalar bulunamaz** (isteğe bağlı yapay zekâ desteği bunların yalnızca küçük bir kısmını yakalar). "kutularının" yerine "kutlarının" yazılması gibi hata, çıkan kelime Türkçede geçerli olduğu için yakalanmaz. Sistem anlama değil, sözlük ve kurallara dayanır.
- **Taranmış (resim) PDF'ler.** PDF'te metin katmanı yoksa (sayfa fotoğraf gibiyse) sistem metni okuyamaz; o sayfalar için uyarı verir ve denetleyemez. Kapak ve iç kapak gibi görsel sayfalarda bu normaldir.
- **Bozuk metin katmanı.** Bazı sayfalarda (harita, süslü yazı tipi, eski yazı tipli İstiklal Marşı) harfler yanlış kodlanmıştır. Bu çoğu zaman kitabın hatası değil, PDF'ten metin çıkarma sorunudur; böyle bulgular "olası metin çıkarma sorunu" olarak ayrılır ve gizlenir. Şüphede basılı sayfaya bakın.
- **Belirsiz adaylar.** Tutarlılık denetimi iki yerdeki sayının gerçekten aynı şeyi anlatıp anlatmadığından emin olamazsa ("Ay 27 gün" ile "Ay 30 gün gözlem") bunu bulgu saymaz, "belirsiz" olarak ayırır. Yani bazı gerçek çelişkiler kaçabilir; sistem yanlış alarm üretmemeyi tercih eder.
- **Okunabilirlik, "zor" demektir, "yanlış" demek değildir.** Sınıfının üstünde işaretlenen bir paragraf, çoğu zaman bilerek yazılmış zor bir metindir (haber alıntısı, tanım). İşaret, editörün bakması içindir.
- **Tutarlılık yalnızca tarih ve sayıları** (zaman, uzunluk, sıcaklık, kütle, kuvvet, yüzde) kapsar; anlatımdaki mantık çelişkilerini yakalamaz.
- **Gerçek dünya doğrulanmaz.** Sistem bir bilginin doğru olup olmadığına değil, kitabın **kendi içinde** çelişip çelişmediğine bakar.
- **Her bulgu yardımcı bilgidir.** Son karar editöre aittir.

---

## 7. Sık sorulan sorular

**Panel açılmıyor.** Siyah pencerenin açık olduğundan emin olun. Tarayıcıda `http://localhost:8501` adresine gidin. Yine olmazsa `DKDS_Kur.bat`'ı yeniden çalıştırın.

**"Kurulum yapılmamış" yazıyor.** Önce `DKDS_Kur.bat` çalıştırılmalıdır.

**Sol listede hiç kitap yok.** Hazır analiz yoktur; **Yeni PDF yükle** ile kitap yükleyin. (Hazır analiz üretmek geliştirici işidir.)

**Analiz çok uzun sürüyor.** Çok sayfalı, resim ağırlıklı PDF'ler bir dakikayı bulabilir. Pencereyi kapatmadan bekleyin.

**Bazı sayfalar hiç incelenmedi.** O sayfalar resimdir (taranmış ya da görsel sayfa); DKDS resimdeki yazıyı okumaz.

**Sınıfı yanlış seçtim.** Kitabı yeniden yükleyip doğru sınıfla analiz edin; okunabilirlik sonuçları sınıfa bağlıdır.

**Bir bulgu yanlış görünüyor.** Olabilir; Doğrulama sekmesinde "Yanlış alarm" diye işaretleyin, hangi türün sorunlu olduğu orada görünür.

**Bulgular sadece yazım ağırlıklı, neden?** Yazım hatası kitaplarda en sık görülen sorundur; tutarlılık çelişkileri nadirdir.

**Verilerim bir yere gönderiliyor mu?** Hayır. Analiz bilgisayarınızda yapılır; kitap internete yüklenmez. İnternet yalnızca kurulumda gerekir.

**Rapor Türkçe karakterleri bozuk çıkıyor.** Rapor Windows'un Segoe UI yazı tipini kullanır; Windows dışında bu yazı tipi bulunamayabilir.

## Alıntı / eski metin katmanı

Edebiyat gibi alıntı dolu kitaplarda (yazıt, eski imla, şiir, roman parçası) yazım bulguları «Alıntı metin – özgün yazım olabilir» katmanında, tablonun en sonunda görünür.
Bulgu silinmez; kitap bu yazımı bilerek basmış olabilir, basılı sayfaya bakın. Bulgular sekmesindeki «Alıntı / eski metin katmanını ayır» kutusuyla kapatılabilir.
Yapay zekâ desteği açıksa «Yapay zekâ ile alıntıları ayıkla» düğmesi kuralın kaçırdığı paragrafları ayrıca işaretler.
