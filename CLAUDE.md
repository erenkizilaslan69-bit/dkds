# DKDS – Ders Kitabı Denetim Sistemi

Eren'in (OMÜ Yazılım Geliştirme) Yazılım Geliştirme I dersi için tek başına geliştirdiği dönem projesi.
Dönem sonunda (Aralık sonu) Milli Eğitim Bakanlığı'na sunulacak. Her hafta hocaya Word formatında
gelişim raporu teslim ediliyor; raporda commit'ler, karşılaşılan problemler ve yapay zekâ kullanımı soruluyor.

## Proje tanımı (hocanın verdiği)

PDF formatındaki ders kitaplarını inceleyen bir sistem: PDF'ten metin çıkarma, seçilen üç kritere göre
hata tespiti, hatanın açıklanması ve hatanın bulunduğu sayfa/paragrafın gösterilmesi.

## Seçilen kriterler

1. **Yazım ve dil hataları** – kural tabanlı + morfolojik analiz (Zeyrek / Zemberek)
2. **Yaş / sınıf seviyesine uygunluk** – Ateşman ve Bezirci-Yılmaz formülleri; sabit eşik yerine
   MEB kitaplarından her sınıf için referans puan dağılımı çıkarılıp paragraflar kendi sınıf düzeyiyle karşılaştırılacak
3. **Kitap içi bilgi tutarsızlığı** – LLM destekli; gerçek dünyaya göre doğruluk değil, kitabın kendi içindeki
   çelişkiler. Yanlış alarm çok çıkarsa yedek kriter: terim tutarlılığı

## Yol haritası

- Hafta 2–3: PDF metin çıkarma + temizleme (`dkds/cikarim.py`, `duzen.py`, `temizleme.py`) — kod yazıldı, gerçek MEB PDF'leriyle test edilecek
- Hafta 4–5: Yazım analizörü → ilk uçtan uca demo
- Hafta 6–7: Okunabilirlik analizörü
- Hafta 8–9: Tutarsızlık analizörü (LLM seçimi: ücretsiz katmanlı API / Claude API / Ollama — maliyet hesabı yapılacak)
- Hafta 10–11: Arayüz (Streamlit) ve raporlama; hataları PDF üzerinde koordinatla vurgulama
- Hafta 12: Hata yerleştirilmiş test seti ile precision / recall ölçümü — `python -m dkds degerlendir` (ilk ölçüm 1.12.2026)
- Hafta 13–14: Sunum, dokümantasyon, tampon

## Mimari kurallar

- Tüm analizörler `dkds/models.py` içindeki **`Bulgu`** formatında sonuç döndürür
  (sayfa, paragraf, kriter, sorunlu_metin, aciklama, guven, oneri, konum).
- PyMuPDF'e bağlı tek modül `cikarim.py`. Düzen ve temizleme mantığı kütüphaneden bağımsız kalmalı.
- `TEXT_DEHYPHENATE` bayrağı bilerek kullanılmıyor (gerçek tireleri siliyor); tireleme `temizleme.py`'de çözülüyor.
- Kod, değişken ve fonksiyon adları **Türkçe**, ASCII olmayan harfler olmadan (`paragraflari_birlestir`, `pdf_oku`).
- Testler `unittest` ile (`python -m unittest -v`); her yeni modül testleriyle birlikte yazılır.
- Ders kitabı PDF'leri `veri/`, çıktılar `cikti/` klasöründe; ikisi de git'e eklenmez.

## Test kitabı: `veri/fen5.pdf` (5. Sınıf Fen Bilimleri, 152 sayfa, 98 MB)

Ön inceleme (poppler ile, PyMuPDF'ten önce) bulguları:
- Metin katmanı var, Türkçe karakterler sağlam; bozuk kodlama beklenmiyor.
- Satır sonu tirelemesi yok denecek kadar az.
- Metinsiz (görsel) sayfalar: 1, 2, 7, 8, 148–151 (kapak, iç kapak vb.) → OCR uyarısı vermeleri normal.
- Alt bilgi örnekleri: "10 5. SINIF / FEN BİLİMLERİ", "58 2. ÜNİTE / KUVVETİ TANIYALIM" → temizlenmeli.
- Etkinlik sayfalarında "......" cevap satırları çok fazla → `dolgu_mu` ile atılıyor.
- "BİLGİ İSTASYONU", "ÖN DEĞERLENDİRME İSTASYONU" gibi kutu başlıkları ayrı paragraf olarak gelir;
  `siniflandirma.py` her paragrafa tür atar (baslik / govde / soru / liste / etiket).
- s.146–147 haritadır (yüzlerce etiket); sayfa bağlamı kuralıyla tamamı etiket sayılır.
- Bilinen sınırlama: font bilgisi kullanılmadığı için "Temel Kabuller" gibi ilk harfi büyük
  alt başlıklar etiket olarak sınıflanır.
- s.5–6 (İstiklal Marşı, Gençliğe Hitabe) eski bir yazı tipiyle basılmış; ön incelemedeki "bozuk
  kodlama beklenmiyor" notu bu sayfalar için geçerli değil. `temizleme.kodlamayi_onar` onarıyor.
- Düzyazı örnek sayfası: s.35 (Ay'ın yüzeyi). Paragraf ayrımını burada kontrol et.

## İkinci test kitabı: `veri/sosyalbilgiler5.pdf` (5. Sınıf Sosyal Bilgiler, 154 sayfa)

Kurallar iki kitapta da denenmeli; tek kitaba göre eşik ayarlanmamalı.
- Satır aralığı fen5'ten sıkı: satır kutuları üst üste biniyor (birleştirme toleransı buna göre).
- Haritalar: s.54 (1289 paragraf), 55, 90, 94, 111, 153, 154. Harita simgeleri ESRI yazı
  tiplerinden "Ä!", "!p" gibi anlamsız karakterler olarak geliyor.
- Bazı başlıklarda İ harfi metin katmanında I olarak kodlanmış ("ÖĞRENELIM", "TÜRKIYE");
  basılı halde doğru. Yazım analizöründe yanlış alarm üretebilir.
- s.142'de aynı cümleler iki farklı yazımla iki kez çıkıyor (gizli/üst üste metin katmanı).
  `duzen.tekrarli_metni_temizle` büyük kısmını temizliyor, yazımı farklı parçalı kutular kısmen kalıyor.
- Madde imi az kullanılmış; liste türünün düşük çıkması (%1) kural hatası değil.
- s.3–4 (İstiklal Marşı, Gençliğe Hitabe) eski Türkçe yazı tipi: ş, ı, ğ, İ, Ş harfleri Unicode'a
  eşlenmemiş kodlarla saklanıyor (ú→ş, Õ→ı, ÷→ğ, ø→İ, ù→Ş; büyük harfli kelimedeki ö→Ğ).
  PyMuPDF'in varsayılan bayrağıyla (TEXT_CID_FOR_UNKNOWN_UNICODE) bu kodlar gelir; bu bayrak
  olmadan "�" olur ve bilgi kaybedilir. Onarım sayfa başına yapılır ve uyarıyla bildirilir.
  Harita sayfaları (ESRI simge yazı tipleri) bu eşlemeyle onarılamaz, eski davranışta kalır.

## Tutarsızlık kriteri test örnekleri (sosyalbilgiler5)

Alıntılar çıkarılan metinden doğrulandı (28.10.2026). Bu kitapta PDF sayfa numarası basılı
sayfa numarasıyla aynıdır. Kitap kendi sayma kuralını s.112'de verir: "2000'li yıllarda olduğumuz
düşünüldüğünde" yani günümüzden kaç yıl önce = MÖ yıl + 2000.

Çelişki adayı (analizör yakalamalı):
- Çatalhöyük: s.112 "Çatalhöyük (MÖ 7500)" → 9.500 yıl önce; s.147 "Bundan 9 500 yıl önce
  Çatalhöyük sakinleri…" bununla tutarlı; s.118 "Çatalhöyük, yaklaşık 9000 yıl önce kurulmuştur"
  ise 500 yıl farklı. "yaklaşık" yuvarlama savunması olabilir, güven orta tutulmalı.

Tutarlı örnek (yanlış alarm üretmemeli):
- Göbeklitepe: s.112 "MÖ 10000 yıllarında inşa edilmiştir" = "günümüzden 12.000 yıl önce"; s.114
  "Günümüzden yaklaşık 12 bin yıl önce" (aynı değer, farklı yazım: "12.000" / "12 bin").
  Not: s.128'deki "11.500-12.000 yıl önce" Karahantepe için, Göbeklitepe için değil.

## Okunabilirlik analizörü notları

- Bezirci-Yılmaz formülünde karekök TÜM çarpımın üzerindedir: √(OKS × (H3×0,84 + H4×1,5 + H5×3,5 +
  H6×26,25)). Orijinal makaleden (Bezirci ve Yılmaz 2010, DEÜ Fen ve Müh. Dergisi 12(3), Çizelge 8-9)
  doğrulandı; `tests/test_okunabilirlik.py` makaledeki 9 değeri yeniden üretir.
- **Kural (referans tabanlı):** birimin Ateşman puanı, kitabın sınıfındaki referans dağılımın %10
  diliminin altındaysa bulgu (`dkds/analiz/referans.json`: sınıf → ortanca, %10, %90; Ateşman ve
  Bezirci-Yılmaz). Referansta olmayan sınıflarda (1-2, 10-12) kitabın kendi %10 dilimi kullanılır ve
  açıklama bunu söyler. Ateşman'ın puan → sınıf tablosu yalnızca bilgi olarak gösterilir.
  Birim: gövde paragrafı; 40 kelimeden kısalar aynı sayfadaki komşu gövde paragraflarıyla birleştirilir.
- **Neden referans:** Ateşman tablosu Türkçe ders kitabı metnini sistematik olarak çok zor gösterir.
  İlk sürümdeki sabit kural ("kitabın sınıfının ≥2 kademe üstü") fen5'te birimlerin %88'ini, sosyal5'te
  %93'ünü işaretliyordu (ortanca birim puanı 54,9 / 47,2 = "11-12. sınıf / lisans").
- **Referans kitapları** (`python -m dkds referans -k SINIF PDF ...` ile üretilir): fen3 (160 sayfa,
  serinin 1. kitabı), fen5 (152) ve sosyalbilgiler5 (154) → 5. sınıf (392 birim), fen7 (153 sayfa,
  1. kitap; sözlük ve kaynakçayla bittiği için eksik değil), biyoloji9 (184). Ara sınıflar (4, 6, 8)
  komşulardan doğrusal ara değerdir. Birim bazında Ateşman (düşük = zor), ölçüm sürümü 6 (sürüm 3'e göre: satır sonu
  yumuşak tire birleştirmesi (4), ulusal metin sayfaları ölçüm dışı (5), negatif puan kuralı + sözlükçe/ad listesi atlama (6);
  sürüm 7 (26.12.2026) yalnızca ortancaları 0,0-0,1 oynattı, %10 sınırları aynı kaldı; tablo sürüm 7'dir):

  | sınıf | birim | %10 | ortanca | %90 | B-Y ortanca |
  |---|---|---|---|---|---|
  | 3 | 131 | 38,3 | 55,8 | 77,4 | 11,3 |
  | 4 | ara | 34,9 | 52,5 | 71,8 | 13,0 |
  | 5 | 387 | 31,6 | 49,2 | 66,3 | 14,7 |
  | 6 | ara | 29,4 | 47,1 | 64,3 | 15,4 |
  | 7 | 208 | 27,2 | 45,0 | 62,3 | 16,0 |
  | 8 | ara | 25,3 | 43,1 | 60,3 | 17,4 |
  | 9 | 338 | 23,4 | 41,1 | 58,3 | 18,9 |

- **Sınıf eğilimi gerçek ama zayıf ve eşit adımlı değil** (ölçüm sürümü 3 değerleri; sürüm 4'te biyoloji9 ortancası -2,7 düştü
  ve bu aralıklar yeniden hesaplanmadı, fen7→biyoloji9 farkı büyümüş olmalı; bootstrap %95 aralığı):
  fen3→fen5 Ateşman ortanca farkı -1,2 [-6,3; +2,7] gürültü (B-Y +1,5 gerçek), fen5→fen7 -9,5 [-12,2; -6,5]
  gerçek, fen7→biyoloji9 -1,1 [-3,5; +1,6] gürültü (B-Y +2,8 gerçek), fen3→biyoloji9 -11,8 gerçek;
  Spearman (n=836) Ateşman -0,30, Bezirci-Yılmaz +0,44. **Ders etkisi bir sınıf adımı kadar büyük:**
  fen5→sosyal5 -7,7 [-10,7; -5,0]. Bu yüzden 5. sınıf referansı iki dersi birleştirir; diğer sınıflar
  tek kitaptan (fen/biyoloji) gelir. (Kopya metin temizliği öncesi, sürüm 1'de Spearman -0,26 / +0,40 idi.)
- **Referansın duyarlılığı** (işaretlenen birim oranı; * = kitabın kendi sınıfı; beklenen ≈ %10, turkce5
  referansta yok):

  | kitap | 3. sınıf ref. | 5. sınıf ref. | 7. sınıf ref. | 9. sınıf ref. |
  |---|---|---|---|---|
  | fen3 | %9,9* | %5,3 | %3,1 | %2,3 |
  | fen5 | %15,0 | %5,0* | %3,6 | %1,4 |
  | sosyalbilgiler5 | %27,1 | %13,0* | %6,9 | %4,9 |
  | fen7 | %31,2 | %16,8 | %10,1* | %5,8 |
  | biyoloji9 | %43,5 | %25,1 | %15,7 | %10,1* |
  | turkce5 | %18,2 | %7,4 | %3,7 | %2,2 |

  (Ölçüm sürümü 6, 1.12.2026. Sürüm 3'te biyoloji9 satırı %35,6 / %17,5 / %12,1 / %10,1* idi: 952 birleşmemiş satır sonu yumuşak
  tiresi sahte kısa kelime parçaları üretip metni olduğundan kolay gösteriyordu.)   Kopya metin temizliğinden sonra eğilim eskisinden net: 5. sınıf referansında fen3 %6,0 < fen5 %6,3 <
  sosyal5 %13,0 < fen7 %16,8 < biyoloji9 %25,1 (sürüm 6; sürüm 3'te fen7 ≈ biyoloji9 idi; öncekinde fen3 %12,3 ile sosyal5 %12,8 aynıydı; fen3'ün
  eski çıkarımında birimlerin %26'sı kopya metinli olduğu için yapay zordu). Ders etkisi sürüyor
  (sosyal5 fen5'in iki katı). Çok sayıda kitap ve ders eklenince iyileşir.
- **Referans ölçüme bağlıdır:** cümle ayırma, birim oluşturma, atlama kuralları ya da formüller
  değişirse `okunabilirlik.OLCUM_SURUMU` artırılır ve referans yeniden üretilir
  (`tests/test_referans_dosyasi.py` uyuşmazlığı yakalar, analizör uyarı verir). Metin çıkarma
  değişikliği de ölçümü değiştirir (sürüm 3 kopya metin temizliğiyle birlikte geldi). Üretim komutu:
  `python -m dkds referans -k 3 veri\fen3.pdf -k 5 veri\fen5.pdf -k 5 veri\sosyalbilgiler5.pdf
  -k 7 veri\fen7.pdf -k 9 veri\biyoloji9.pdf`
- **Kopya metin katmanı** (`duzen.tekrarli_metni_temizle`, çıkarımda çalışır): bazı sayfalarda aynı metin
  PDF'e iki kez konmuş ve çıkarımda iç içe geçiyordu (turkce5 s.68/122 döndürülmüş "Bu temada" kutuları,
  biyoloji9 s.18 zaman çizelgesi, sosyal5 s.142 şeması, fen3'ün birçok sayfası). Art arda gelen benzer
  satırlar (≥ %85) tek satıra iner; başka bir bloğun aynı yerinde duran, metni ≥ %80 benzeyen blok
  silinir; temizlenen sayfalar uyarıyla bildirilir. Paragraf sayısı: turkce5 3813→3362, biyoloji9
  3822→3787, sosyal5 4182→4173, fen5 2164→2163, fen3/fen7 aynı (fen3'te satır içi temizlik: tekrarlı
  birim 35→8). Yazımı farklı kopyalar (sosyal5 s.142 "Anadolu'ya"/"Anadoluya" gibi parçalı kutular)
  kısmen kalır. Tek harfli döndürülmüş başlık parçaları ("s", "a", "ı"…) hâlâ ayrı etiket olarak çıkıyor.
- **Ulusal metin sayfaları** (`dkds/analiz/ulusal_metin.py`): İstiklal Marşı, Gençliğe Hitabe, Öğrenci Andı yazım ve okunabilirlik
  analizi dışıdır (arkaik «serhaddim», «vecd», «hürriyyet» yazım hatası olarak en üstte görünüyordu). Sayfa; başlık/etiket
  paragrafı «İSTİKLÂL MARŞI», «GENÇLİĞE HİTABE», «ÖĞRENCİ ANDI» ya da «ANDIMIZ» (fen3 s.5) ise, ya da ilk paragrafı marşın ilk
  dizesiyle ("Korkma, sönmez bu şafaklarda…") başlıyorsa ulusal metin sayfasıdır. Marşın başlığı görsel olduğundan metin
  katmanında yok; bu yüzden sayfa ilk dizeden tanınır (fen5 s.5-6, fen7 s.4-5, biyoloji9 ve sosyal5 s.3-4, turkce5 s.4-5, fen3 s.5).
  sosyal5 s.82'deki marş alıntısı (tırnaklı, ilk paragraf değil) dışarıda kalmaz. Tutarlılık analizi etkilenmez. Beş kitapta 3'er
  (fen3'te 0) ölçüm birimi çıktığı için `OLCUM_SURUMU` 5, referans yeniden üretildi (5. sınıf 392 → 386 birim).
- **Satır sonu tirelemesi** (`temizleme.temizle`): biyoloji9'da 952, turkce5'te 37 satır sonu yumuşak tire (U+00AD) ile bitiyor
  (PDF'te görünen tire; kitaplar "kaynakla-
rından" diye bölünmüş). Eskiden U+00AD silinip satır sonu boşluğa çevrildiği için
  "sindi rerek", "ola rak", "hüc reli", "ndaki" gibi sahte parçalar çıkıyordu (biyoloji9 yazım bulgusu 1353 → 697). Artık satır
  sonu U+00AD sonraki satırla boşluksuz birleşir (büyük harf olsa da: yumuşak tire hep görünmezdir); U+2010 ve U+2011 de ASCII tire
  gibi tireleme sayılır (kitaplarda satır sonunda yok, testle korunuyor); U+2212 (eksi) ve U+2013 (kısa çizgi) tablo hücresi
  işaretidir, birleştirilmez. U+F0F5 (özel kullanım alanı) eski yazı tipinde ı'dır (fen3 s.5 Öğrenci Andı, biyoloji9 s.3-4 İstiklal
  Marşı; 81 sözcüğün 78'i dönüşümden sonra geçerli) ve ı'ya çevrilir. Karşılaştırma (eski/yeni `temizle`, aynı bloklar): fen5, fen7,
  sosyalbilgiler5'te paragraf metni birebir aynı; fen3'te yalnızca s.5; biyoloji9'da 507, turkce5'te 25 paragraf değişti; tüm
  kitaplarda ASCII tire sayısı değişmedi (gerçek tireler bozulmadı). Çıkarım değiştiği için `OLCUM_SURUMU` 4, referans yeniden üretildi.
- **Çıkarım şüphesi kuralı** (okunabilirlik, sürüm 6): birim ölçüme (dağılım, oran, referans) girmez ve okunabilirlik
  bulgusu yerine `tur="cikarim_sorunu"` ("olası metin çıkarma sorunu", güven 0,3) olarak raporlanır, eğer (1) Ateşman ≥ 0 iken
  metinde aynı 10 kelimelik dizi örtüşmeden iki kez geçiyorsa ("tekrar"), ya da (2) Ateşman < 0 iken tekrarlı metin kanıtı varsa:
  sayfada kopya metin katmanı temizlenmiş ("kopya_katman"; `CikarimSonucu.kopya_katman_sayfalari`) ya da aynı **12** kelimelik
  dizi iki kez geçiyor. **Ateşman < 0 tek başına artık çıkarım sorunu değil** (sürüm 5'e kadardı): gerçek aşırı uzun cümle de
  negatif puan alır. Negatif puanlı birimde 10 yerine 12 kelime aranmasının nedeni sosyal5 s.125: gerçek görev metni aynı 10
  kelimelik ifadeyi ("ilk yerleşmelerde yaşayan toplumların beslenme barınma ve temel geçim faaliyetlerini") iki cümlede yineler.
  Hata yerleştirme ölçümünde birleştirilmiş uzun cümlelerin 23/48'i bu yüzden kaçıyordu. Değişiklikle negatif puanlı ama kanıtsız
  6 birim gerçek bulgu oldu ve hepsi gerçek uzun düzyazı (sosyal5 s.125 ve s.128 haber/görev metni, fen7 s.33, biyoloji9 s.19, 39,
  148); kopya katmanlı turkce5 s.68, 88, 98, fen7 s.87, biyoloji9 s.18 çıkarım sorunu kaldı (turkce5 s.122 kopya temizliğinden
  sonra artık birim bile oluşturmuyor). İlk denemede sözlük sayfaları (fen3 s.152, biyoloji9 s.159-160: 11 birim) ve fen3 s.3 yazar
  kurulu da bulguya dönüyordu: tek maddelik sözlükçe paragrafı ("arşiv : Belge…", "anaerobik: …", ": Bilişim…") ve ad listesi
  (≥ 12 kelime, %75'i büyük harfle başlayan; %60 eşiği fen7 s.29 biyografisi, sosyal5 s.24 haberi gibi özel isim yoğun düzyazıyı da
  atlıyordu) artık ölçüm dışı. Gerçek kitaplarda yeni yanlış alarm: 0. Şablon tekrarı (turkce5 s.65, 171) ve kaynakça/harita
  birimleri tekrar kuralıyla eskisi gibi ayrılır.
- Ölçüme girmeyenler: cümle sonu işareti olmayan paragraflar (kavram listesi, haber başlığı, tablo
  hücresi), sözlükçe paragrafları (tek maddelik olanlar dahil), ad listeleri, form/etkinlik künyeleri ("Adı : … Amacı : … Süre :"; ≥3 alan),
  sayfada 40 kelimelik gövde metni olmayan paragraflar, çıkarım şüphesi birimleri. Sayıdaki nokta
  ("4.000") cümle sonu sayılmaz. Şık işaretleri ("a.", "A)") cümleye katılmaz.
- fen5'te %5 (7/140), sosyal5'te %13 (32/247) birim işaretlenir (sürüm 6). En zor 10 paragraf basılı sayfayla
  kontrol edildi (kopya temizliği öncesi): gerçek ve gerçekten zor düzyazı (sosyal5'te haber alıntıları
  s.106, 115, 128; fen5 s.17 mühendislik tasarım döngüsü kutu metni; s.13 güvenlik sembolü kartları).
  Temizlikten sonra fen5'in en zor 10'u aynı kaldı; sosyal5'te s.125 ve s.128 (biri) çıkarım şüphesine
  geçti, listeye s.128'in ikinci parçası ve s.37 girdi.
- **Bağımsız doğrulama: turkce5.pdf** (5. sınıf Türkçe, 178 sayfa; referansta YOK, referans eklenmeden
  `--sinif 5`, 28.10.2026). İlk çalıştırma (kopya temizliği ve çıkarım şüphesi kuralından önce, eski
  referansla): 335 birimde 28 işaretlendi = **%8,4**. En zor 10'dan 4'ü basılı sayfayla kontrol edildi:
  s.122 ve s.68 çıkarım sorunu (döndürülmüş kutularda satırlar üst üste binmiş; sahte 60 kelimelik cümle,
  Ateşman -129 / -42), s.98 form örneği, s.35 gerçek (kitabın "uzun cümleyi böl" etkinliği). En zor
  listenin ilk dördü çıkarım artığı veya form metniydi.
  Temizlik ve kuraldan sonra (referans sürüm 3, turkce5 hâlâ referansta değil): **25 / 329 birim = %7,6**
  (beklenen ≈ %10; standart hata ≈ %1,7, yani tutarlı); kitap ortancası 55,0, referans ortancasından
  (49,5) +5,5 puan kolay. Çıkarım şüphesi 5 birim. Yeni en zor 10 (s.45, 35, 16, 112, 12, 162, 112, 125,
  72, 160) metin olarak okundu: hepsi gerçek, etkinlik yönergesi/tanım/ödev metni; s.35 ve s.45 önceden
  basılı sayfayla doğrulanmıştı, kalan 8'i basılı sayfayla yeniden karşılaştırılmadı. Tek kitap ve
  referansın oranı iki yönde de oynatmamış olması şans da olabilir; Türkçe dersi dil kitabı olduğundan
  ders etkisi beklenir. fen5/sosyal5 oranları referansın içinde olduğu için bağımsız sınav sayılmaz.
- Bilinen sınırlamalar: referans kitap sayısı az (sınıf başına 1-2) ve dersler karışık; kitabın
  yöntem/tanıtım metinleri (s.17 gibi) ile öğrencinin okuması beklenen metinler ayırt edilmiyor;
  tablo/kart düzenindeki cümleler (s.13) okuma sırasına göre birleşebiliyor; etkinlik yönergeleri
  ("ETKİNLİK a.a. …" etiketleri dahil) ile öğrenci örnek metinleri ölçüme giriyor; kopya katman
  temizliği yalnızca aynı yerde duran ve benzer metinleri yakalar.

## Tutarlılık analizörü notları (kriter 3, kural tabanlı: tarih ve birimli sayısal olgular)

- `dkds/analiz/tutarlilik.py` + `sayilar.py`, `python -m dkds analiz` içinde her çalıştırmada koşar (sınıf
  gerekmez). Bulgu `kriter="tutarlilik"`, `tur="tarih_celiskisi"` / `"sayisal_celiski"`; `Bulgu`da isteğe
  bağlı `ilgili_sayfa`, `ilgili_paragraf`, `ilgili_konum` (çelişen diğer yer). JSON'da `tutarlilik_ozeti` ve
  `tutarlilik_belirsiz` (LLM'e gidecek çiftler). LLM henüz yok.
- **Tarih olgusu:** "MÖ 7500", "M.Ö. 7500", "MS 1071", "MÖ 10000 yıllarında", "9 500 yıl önce", "12.000 yıl önce",
  "yaklaşık 12 bin yıl önce", "on bin yıl önce", aralık. Yaklaşık: "yaklaşık", "civarında", "yıllarında",
  "MÖ 5000'lerde". Günümüzden-yıl-önce: MÖ yıl + referans yıl (varsayılan 2000, kitabın s.112 kuralı),
  MS için referans yıl - yıl. Yüzyıl ve 100'den küçük "yıl önce" olgu değil.
- **Sayısal olgu** (`sayilar.py`): zaman (saniye/dakika/saat/gün/hafta/yıl; "365 gün 6 saat" bileşik, yıl=365,25
  gün), uzunluk (mm/cm/m/km, "384.000 km", "1 milyon km"), sıcaklık (°C/⁰C/ºC, "-174 ⁰C"), kütle (g/kg/ton),
  kuvvet (N), yüzde ("%71", "yüzde 71"). Hepsi ortak tabana (saniye, metre, gram, N, °C, %) çevrilir.
  Yazıyla sayılar ("yirmi dört saat", "on bin yıl") rakama çevrilir (tek başına "bir" sayı değil; "12 bin"deki
  "bin" çarpan). Ölçü değil: "15 Nisan", "2024 günü", "100 km/saat", "50 m²", "45 derece açı". Tolerans: tüm
  ölçülerde %1 (384.000 ~ 384.400 yuvarlama farkı çelişki değil), yaklaşık olanda yuvarlama basamağının yarısı
  eklenir; tarihte yaklaşık değer ±(yuvarlama birimi/2) (9000 → ±500; "MÖ 10000 yıllarında" en çok ±500), kesinde 0.
- **Varlık:** aynı cümledeki en yakın özel isim (en çok 80 karakter; ölçülerde en yakın iki isim, tarihte tek).
  Kesme eki atılır; yan yana büyük harfli sözcükler öbek ("Karain Mağarası") ve öbek son sözcüğüyle de eşleşir
  ("Sümer Kralı Urukagina" ~ "Urukagina"; son sözcük genel adsa mağarası/höyüğü/kralı... eşleşmez). Cümle başındaki
  büyük harfli sıradan sözcük ("Çemberimsi", "Bundan") isim değil: kesme eki, virgül/noktalı virgül/parantez,
  öbek, kitapta cümle ortasında da büyük harfle geçme ya da kısa etiket gerekir. "Ay" iki harfli ama varlık.
  Ay/gün adları, form etiketleri ("Süre : 40 dk"), BÜYÜK HARFLİ başlık sözcükleri isim değil; Dünya/Türkiye/
  Anadolu gibi genel adlar yalnızca tarihte elenir. Harita/şema etiket paragrafları ve etkinlik künyeleri
  ("Adı … Amaç … Süre 80 dk") ölçü olgusu sayılmaz.
- **Alıştırma/değerlendirme içeriği olgu değil:** iki kademe. *Güçlü yönerge* ("doğru ise", "yanlış ise", "doğru ya da yanlış",
  "D/Y", "boşlukları doldurunuz"; ≤ 40 kelimelik paragraf) altındaki maddeleri, ilk gerçek başlığa, ilk uzun gövde paragrafına
  (> 30 kelime: anlatım/okuma metni) ya da sayfa sonuna kadar olgu dışı bırakır ("D Y" gibi sütun etiketleri başlık değil).
  *Zayıf yönerge* ("cevaplayınız", "işaretleyiniz", "eşleştiriniz": etkinlik yönergesi de olabilir) yalnızca kendisini ve hemen
  altındaki soru/liste/"(……)" maddelerini kapsar. `soru` türündeki paragraflar her zaman dışarıda
  (`TutarlilikAnalizoru.alistirma_paragraflari`). Neden: fen5 s.50 Pekiştirme İstasyonu'nda "5. Dünya, dolanma hareketini 24
  saatte tamamlar" bilerek yanlış yazılmış doğru/yanlış maddesidir, kitap hatası değil (s.49-s.50 testi). İlk sürüm blok
  sayfa sonuna kadar sürüyor ve anlatımı da düşürüyordu (fen7 s.120 "3-4 saniye nefes", s.140 diyaliz); biyoloji9 s.157
  "tahıl tarımı yaklaşık 10 000 yıl önce" basılı sayfayla kontrol edildi: 20. sorunun "Boş bırakılan bölümleri işaretleyiniz"
  maddesi, yani gerçekten soru bağlamı; olgu dışı kalması doğru.
- **Zamir çözümleme (varlık devralma):** cümlede özel isim yoksa (1) cümle zamir/gösterme sözcüğüyle başlıyorsa ("Bu dolanma
  hareketi…", "Bunun…", "O…", "Söz konusu…", "Aynı…") varlık aynı paragraftaki en çok iki önceki cümleden (en yakından, cümlenin
  ilk özel ismi) alınır; paragraf sınırı aşılmaz; (2) cümle başı çoğul isimse ("Yılanlar 10 ila 15 yıl yaşar") o isim varlıktır
  ("Bunlar", "Onlar" hariç). `Olgu.varlik_kaynagi` = "cumle" / "onceki" / "cogul"; bulgu güveni önceki için ×0,8, çoğul için ×0,9
  (iki olgudan düşük olan). Bağlaçla başlayan cümleler ("Ardından…", "Sonra…") denendi, yanlış varlık getirdi (turkce5 s.111
  "Ardından … 2-3 dakikalık konuşma" → "Cumhuriyet"), kapsam dışı.
- **Olgu anahtarı = varlık + nicelik türü + ayırıcı + bağlam.** Tür: sıcaklık/kütle/kuvvet/oran sabit; uzunlukta
  çap, yarıçap, uzaklık, yükseklik, derinlik, uzunluk...; zamanda dönme, dolanma, ömür, süre (en yakın sözcük).
  Ayırıcı: gece, gündüz, ortalama, kış, kutup, ekvator, yüzey, en yüksek/en düşük... (değerden önce geldiği için
  izleyen ilk ölçüye bağlanır: "gece -174 ⁰C, gündüz ise 125 ⁰C"). Bağlam: çevredeki içerik sözcüklerinin ilk 5
  harfi (Jaccard ≥ 0,1). Koşul ölçüsü: aynı cümledeki diğer boyuttaki ölçüler ("60 kg kütleli cismin ağırlığı
  100 N"); yalnızca birinde varsa ya da farklıysa çift belirsiz.
- **Karşılaştırma:** aynı varlık ve boyutta, değerleri toleransı aşan, farklı sayfalardaki iki olgu:
  tür ya da ayırıcı farklı → farklı nicelik (sayılmaz); tür aynı + ayırıcı aynı + koşullar uyumlu + bağlam benzer
  → **aday çelişki**; emin olunamıyorsa → **belirsiz** (tür belli değil, ayırıcı yalnızca birinde, koşul farklı,
  bağlam benzemiyor; ayrıca varlığı bulunamayan ama bağlamı benzeyen çiftler: güçlü = Jaccard ≥ 0,25 ve ≥ 2 ortak
  kök, zayıf = ≥ 0,15 ve ≥ 1). Tarihte varlık yeterli; olay türü (başlangıç: kuruldu/inşa / bitiş: terk edildi)
  ikisinde de belli ve farklıysa ayrı olay. Güven: fark/tolerans 1'de 0,45, 4'te 0,75; ölçüde bağlam benzerliğiyle
  hafif azalır.
- **Sonuç (6 kitap, 11.11.2026, alıştırma filtresi sınırı ve zamir çözümlemeden sonra):**

  | kitap | olgu (tarih+sayısal) | varlıkla eşleşen | aday çelişki | belirsiz (zayıf) | farklı nicelik |
  |---|---|---|---|---|---|
  | fen3 | 14 (0+14) | 6 | 0 | 0 | 0 |
  | fen5 | 36 (0+36) | 23 | 0 | 4 (0) | 1 |
  | fen7 | 25 (0+25) | 8 | 0 | 0 | 0 |
  | biyoloji9 | 58 (0+58) | 11 | 0 | 0 | 0 |
  | sosyalbilgiler5 | 43 (18+25) | 29 | 1 | 0 | 0 |
  | turkce5 | 7 (0+7) | 0 | 0 | 0 | 0 |

  Varlıkla eşleşen oran %36,6 (67/183) → %42,1 (77/183); 10 olgunun varlığı zamir/çoğul özneden geldi (fen3 3 çoğul,
  fen5 2 + 1 önceki cümle, biyoloji9 3 çoğul, sosyal5 1). Filtre sınırı olgu sayısını 161 → 183 yaptı (fen7 21 → 25,
  biyoloji9 40 → 58 olgu geri geldi). Belirsiz 6 → 4: fen3 yılan/kaplumbağa çifti artık farklı varlık, fen5 s.49 dönme (24 saat)
  ve dolanma (365 gün 6 saat) aynı varlıkta (Dünya) "farklı nicelik". Aday çelişki değişmedi (yalnızca Çatalhöyük).
  Tarih olgusu çıkmayan fen/Türkçe kitaplarında sayısal olgu çıktı.
- **Aday kontrolü (basılı sayfayla):** tek aday gerçek çelişki ve eşleştirme doğru: Çatalhöyük s.118 "yaklaşık
  9000 yıl önce" ↔ s.112 "MÖ 7500" (=9.500) ve s.147 "9 500 yıl önce"; üçü de kuruluş/ilk yerleşme, güven 0,45
  (fark 500 yıl, yuvarlamanın tam sınırı; s.118 tırnak içi dış kaynak alıntısı). Göbeklitepe (s.112, 114) ve
  Karahantepe bulgu üretmedi.
- **En sık hata nedenleri (geliştirme sırasında çıkan 7 farklı aday: 1 gerçek, 6 sahte):** (1) **eşleştirme
  hatası, etkinlik künyesi:** "Adı … Amaç Çevresindeki … Süre 80 dk" ve "Süre : 40 dk" cümlelerinde "Süre"/"Çevresindeki"
  varlık sanıldı → 4 sahte aday (biyoloji9); çözüm: künye/etiket paragrafları ölçü dışı, form etiketi varlık değil.
  (2) **farklı nesne:** fen5 s.76 "60 kg'lık cismin ağırlığı Ay'da 100 N" ile s.93 başka cismin "Ay'da 60 N"si →
  koşul ölçüsü kuralıyla belirsiz. (3) **kod hatası:** "12 bin yıl önce"deki "bin" yazıyla sayı sanılıp Göbeklitepe
  için sahte 11.000 yıllık fark üretti; giderildi (test var). (4) ayırıcı yanlış bağlama: "gece -174, gündüz ise 125"
  cümlesinde "gündüz" -174'e atanıyordu; izleyen ilk ölçüye bağlanarak düzeltildi.
- **Belirsiz (JSON `tutarlilik_belirsiz`; toplam 4):** fen5 s.20 "Ay'ı 30 gün boyunca gözleyin" ↔ s.35 "yedi yılda" ve
  s.49 "27 gün 8 saatte" (tür belli değil; farklı nicelik; 3 çift); fen5 s.67 "10 N'lık" ↔ s.97 "20 N'dı" (dinamometre; s.97
  "Bu arada…" cümlesi varlığı yanlış olarak önceki cümlenin başındaki "Arkadaşımız"dan aldı).
  Filtreden önce 16 çiftin 10'u fen5'teydi: s.49 "365 gün 6 saat" ↔ s.50 "24 saatte" (bilerek yanlış D/Y maddesi) ve
  s.66-67-70 dinamometre soruları (filtreyle çıktı). Filtre aşırı kapsayabilir: yönergeden sonra sayfa sonuna kadar
  süren blokta anlatım da düşüyordu; blok sınırı sıkılaştırıldı (yukarıda).
- **Bilinen sınırlar:** (1) Zamir çözümleme kaba: önceki cümlenin ilk özel ismi alınır (yanlış isim gelebilir: "Arkadaşımız"), bağlaçla başlayan
  ya da öznesi hiç olmayan cümleler ("Ardından…") çözülmüyor; çoğul özne olmayan sıradan özneli cümleler ("Bir tur…") varlıksız. (2) Cümlede birden çok varlık varsa ("Dünya ve Ay, Güneş etrafındaki…") yalnızca en yakın
  (ölçüde en yakın iki) isim alınır. (3) Tür sözlüğü küçük (zaman ve uzunlukta 12 tür); tür bulunamazsa çift
  belirsiz olur. (4) Aynı varlığın farklı olayları yalnızca başlangıç/bitiş ayrımıyla ayrılıyor. (5) s.114
  "Çemberimsi anıtsal yapılar, MÖ 8000 civarında…" artık varlıksız kalıyor (doğrusu Göbeklitepe yapıları).
  (6) MS için referans yıl 2000 ("MS 1071" = 929 yıl önce, gerçek 954). (7) Yalnızca tek aday bulunduğundan
  kesinlik (precision) ve duyarlılık (recall) ölçülemez; hata yerleştirilmiş test seti (hafta 12) gerekir.

## Üçüncü test kitabı sınıfı: `veri/matematik5.pdf` (5. Sınıf Matematik, 171 sayfa; 26.12.2026)

- İlk analiz: görünen 21 bulgunun yalnızca **6'sı gerçek** (karşılatırarak s.46, keşistiği s.47, öçüsü s.47, açılarlardan s.56,
  uygularak s.113 ve s.122), 15'i yanlış alarm (doğruluk %29). Yanlış alarm nedenleri ve alınan önlemler:
  harita/tablo kısa etiketi ("Elâzığ !", "5. Dağ ?" → ≤ 4 kelimelik paragrafta `?`/`!` öncesi boşluk bulgu değil; bu "Elâzığ !"
  fen3, fen5, fen7, biyoloji9, sosyal5, turkce5'te de vardı), geometri simgesi artığı ("AW ,", `\\\\`, ", , ," → o paragrafta
  noktalama öncesi boşluk bulgusu yok), sözlük harf başlığı ("- B - birimkare" boşluklu tire sayılmaz), kapak yazı tipi
  ("Mate atematik matik": 10 sayfadan uzun kitapta 1-2. sayfa yazımda denetlenmez), kaynakça ("KAYNAKÇA�" başlığındaki artık
  tanınır; başlığı tanınmasa da ≥ 3 yazar-yıl künyeli sayfa kaynakçadır), ulusal metin (iki sütunlu marş sayfasında ilk dize
  ikinci paragrafa kayıyordu: ilk 3 paragraf aranır; ilk dizeden önceki paragraflar marş dörtlüğü, sonraki tırnaksız olmalı).
  Sonra 21 → 9 (6 gerçek hepsi duruyor; kalanlar "çarçube" Farsça sözcük, s.99 okunabilirlik yönergesi, s.158 tutarlılık).
  Diğer altı kitapta yalnızca "Elâzığ !" bulguları kalktı (6 tane).
- **Belirlenimcilik (26.12.2026):** zeyrek "tıbbın" gibi sözcüklerde çalıştırmadan çalıştırmaya farklı karar veriyordu (PYTHONHASHSEED
  0, 3, 4, 5'te geçerli; 1, 2, 6, 7'de geçersiz). Kök neden: `morphotactics.generate_modified_root_nodes` sözlük maddesinin
  özniteliklerini küme sırasıyla uyguluyor; "tıp" hem Voicing (p→b) hem Doubling taşır, önce Voicing "tıbb" (doğru), önce Doubling
  "tıpb" (yanlış) verir. `morfoloji.py` yaması öznitelikleri enum tanım sırasıyla (Zemberek'in EnumSet sırası: Voicing, Doubling'den
  önce) uygulatır. İkinci kaynak yazım analizörünün alan terimi açıklamasındaki aile örnekleriydi (küme sırası) → (geçiş, ad)
  sırasıyla. Doğrulama: biyoloji9 ve matematik5 ayrı süreçlerde 3 kez, yedi kitap 2 kez, `degerlendir` 2 kez: çıktılar bayt bayt
  aynı (PYTHONHASHSEED sabitlemeye gerek kalmadı); yedi kitabın bulgu sayıları ve test seti oranları yeniden üretimde değişmedi.
- Kitap özellikleri: problem cümlelerindeki sayılar tutarlılıkta çok olgu üretir (94 olgu, 52 belirsiz çift); rakamlar ve
  semboller kelime sayılmadığı için sayı yoğun birimler Ateşman'da kolay görünür.

## Yazım analizörü notları

- zeyrek 0.1.3'te durum bozulması hatası var (lru_cache'li küme değiştiriliyor); `morfoloji.py`
  çalışma anında yamalıyor. Yama kaldırılırsa sonuçlar çalıştırmadan çalıştırmaya değişir (yamanın üç parçası: durum bozulması, kopya, kök sırası).
  Yama bu sürümün iç yapısına bağlı: requirements.txt'de `zeyrek==0.1.3` sabit, yükseltme yapılırsa
  yamanın hâlâ işe yaradığı `tests/test_morfoloji.py` ile kontrol edilmeli.
- fen5 s.56–57, 96–97: dekoratif Jokerman yazı tipi ş/ğ'yi s/g kodluyor; basılı hali doğru
  ("Günes", "kaynagı") → `karakter_kaybi` (çıkarım sorunu), yazım hatası değil.
- Bulgu değerlendirmesi metin katmanına değil, PDF'in basılı görüntüsüne bakılarak yapılır.
- Bulunan gerçek hatalar: fen5 "hedeflenmektedi ." (s.31), "nesile" (s.111), "sınıflandırılı ."
  (s.124, 129), boşluklu tire (s.31, 118); sosyal5 "anektod" (s.37), "öğretmlerimiz" (s.79),
  "nakışı" (s.23), "fotoğraf,gazete" (s.62), kaynakça "Özyürek,A" (s.21).
- **Kelime tekrarı:** bağlaç/zamir tekrarı (`TEKRARLANAMAZ`) güven 0,9; ayrıca **yüklem eki taşıyan** sözcüğün tekrarı (-dır/-tır,
  -mış, -yor, -acak/-ecek, -dı/-tı, -malı/-meli, ardından kişi/çokluk eki; `yuklem_ekli_mi`) güven 0,8 ile bulgu: ikilemeler
  ("yavaş yavaş", "koşa koşa", "kıpır kıpır") bu ekleri taşımaz. -dır/-tır ekinden önce en az 3 harf, öbür eklerden önce en az 2
  harf kök aranır ("çıtır çıtır" -tır gibi bitiyordu; ilk denemede turkce5 s.25'te tek yanlış alarm buydu). Altı kitabın özgün
  metnindeki 103 art arda tekrarda yeni kural 0 yanlış alarm üretir. Yüklem eki taşımayan içerik sözcüğü tekrarı ("bulunan
  bulunan", "hücre hücre") ikilemeden ayırt edilemediği için bulgu değil.
- Kalan yanlış alarmların çoğu yabancı/yöresel kelimeler ("kukeri", "resfebe") ve zeyrek'in
  tanımadığı biçimler ("bulmalıyız", "sahipti"). `ek_sozluk.txt`'ye yalnızca TDK'da olan sözcük eklenir.
- İstiklal Marşı, Gençliğe Hitabe ve Öğrenci Andı sayfaları yazım ve okunabilirlik analizinden çıkarılır (`ulusal_metin.py`);
  eskiden arkaik sözcükleri ("serhaddim", "vecd", "hürriyyet") yanlış alarm üretiyordu.

## Değerlendirme: hata yerleştirilmiş test seti (`dkds/degerlendirme.py`, `python -m dkds degerlendir`)

- fen5, sosyalbilgiler5, turkce5'in çıkarılmış paragraflarının **kopyasına** (PDF değişmez) sabit tohumla (2026; kitap ve senaryo
  başına ayrı üreteç) bilinen yerlere hata yerleştirilir; analizörler özgün ve değiştirilmiş metinde çalışır. Duyarlılık =
  bulunan / yerleştirilen; «görünür» = panelin varsayılan süzgecinde de görünen (güven ≥ 0,5, çıkarım türü değil). Yanlış alarm =
  değiştirilmiş metinde çıkıp özgünde olmayan ve hiçbir yerleştirmeye denk gelmeyen bulgu (konum + tür + metin, çoklu sayım).
  Üç senaryo ayrı (yazım / tutarlılık / okunabilirlik); paragraf başına en çok bir yerleştirme. Sonuç `cikti\degerlendirme.json`.
- **Yerleştirme:** yazımda yalnızca özgünde bulgusu olmayan, denetlenen (`yazim.denetlenen_paragraflar`), ≥ 15 kelimelik gövde
  paragrafları; harf işlemlerinde özgün sözcük zeyrek'e göre geçerli, ilk harfe dokunulmaz, hatalı biçim de geçerliyse «geçerli
  kelime oldu» notu düşülür. Tutarlılıkta cümlesinde özel ismi olan tek değerli gerçek olgunun cümlesi, sayısı %20 değiştirilerek
  başka bir sayfanın başına yeni paragraf olarak eklenir (%20 fark iki olgunun yuvarlama toleransı içinde kalıyorsa olgu atlanır:
  "yaklaşık 4 cm" ~ "yaklaşık 5 cm" çelişki değildir). Tolerans içi: değer toleransın yarısı kadar değişir (yeni değer aynı
  varlık/boyuttaki bütün olgularla tolerans içinde kalmalı; ilk denemede "yaklaşık 600 N" → 628 N başka sayfadaki kesin "600 N"
  ile çelişti) ya da yalnızca yazım değişir ("4.000" → "4000", önüne "yaklaşık"). Okunabilirlikte ≥ 40 kelime, ≥ 4 cümleli,
  özgünde işaretlenmemiş sayfadaki paragrafın cümleleri virgülle birleştirilir: hepsi tek cümle (`uzun_cumle_tek`, aşırı) ya da
  üçerli (`uzun_cumle_uclu`, gerçekçi).
- **Sonuç (1.12.2026, tohum 2026; önce = ilk ölçüm, sonra = negatif puan kuralı + yüklem eki tekrarı):**

  | kriter | hata türü | yerleştirilen | bulunan önce → sonra | duyarlılık önce → sonra | görünür (sonra) |
  |---|---|---|---|---|---|
  | yazım | harf silme | 36 | 32 → 32 | %89 → %89 | %89 |
  | yazım | harf değiştirme | 36 | 34 → 34 | %94 → %94 | %89 |
  | yazım | iki harfin yeri | 36 | 35 → 35 | %97 → %97 | %94 |
  | yazım | kelime tekrarı | 36 | 3 → 6 | %8 → %17 | %17 |
  | yazım | noktalamadan önce boşluk | 36 | 36 → 36 | %100 → %100 | %100 |
  | yazım | küçük harfle cümle | 36 | 36 → 36 | %100 → %100 | %100 |
  | tutarlılık | çelişki (%20) | 22 | 14 → 17 (tür sözlüğü) | %64 → %77 | %77 |
  | okunabilirlik | uzun cümle (hepsi tek) | 24 | 3 → 16 | %12 → %67 | %58 |
  | okunabilirlik | uzun cümle (üçerli) | 24 | 10 → 14 | %42 → %58 | %46 |

  **Yanlış alarm:** önce ve sonra üç kriterde de 0 (değiştirilmiş metinde); toleransın içindeki 3 tutarlılık değişikliği bulgu
  üretmedi. Gerçek kitaplarda: negatif puan kuralı 6 yeni okunabilirlik bulgusu (hepsi gerçek uzun düzyazı), yüklem eki kuralı 0
  yeni tekrar bulgusu. Okunabilirlik yerleştirmeleri özgün metinde işaretsiz sayfalardan seçildiği için yeni kuralla seçilen sayfalar
  biraz değişti. Referans değiştiği için sınıf üstü bulgu sayıları da kaydı (fen5 9 → 7, sosyal5 30 → 32).
- **En çok kaçırılanlar ve nedenleri (ilk ölçüm; sonraki durum yukarıda):** (1) **Kelime tekrarı %8 (sonra %17):** yalnızca bağlaç/zamir tekrarı (`TEKRARLANAMAZ`: ve, ile, bir,
  bu...) denetleniyordu; kaçan 33'ün hepsi içerik sözcüğü ("tutulmalıdır tutulmalıdır", "Ali Ali"). Bilinçli: altı kitabın özgün
  metninde 103 art arda tekrar var ve çoğu ikileme ("yavaş yavaş" 10, "ayrı ayrı", "hemen hemen", "adım adım", "kıpır kıpır");
  hepsini işaretlemek bunları yanlış alarm yapar. Kolay düzeltme yok; çekim ekli tekrarları (zeyrek çözümlemesiyle) işaretlemek
  sonraki adım. (2) **Uzun cümle:** 23 / 48 yerleştirme Ateşman 0'ın altına indiği için «çıkarım şüphesi» (`cikarim_sorunu`, 0,3,
  varsayılan gizli) diye ayrıldı; kural döndürülmüş kutuların sahte uzun cümleleri için konmuştu ve gerçek aşırı uzun cümleyi de
  ayırıyor (sosyal5 s.125/128'deki gibi). 12'si ise eşiğin altına düşmedi (birim komşu paragraflarla birleşiyor ya da metin zaten
  kolaydı). Düzeltmesi referansı değiştirir, ayrıca karar gerekir. (3) **Harf işlemleri:** kaçan 7'nin 6'sı hatalı biçimin geçerli
  Türkçe kelime olması ("kutularının" → "kutlarının", "bırakılmış" → "bırakılış", "belirli" → "belitli"); sözlük tabanlı denetim bunu
  yakalayamaz (bağlam gerekir). 1'i (turkce5 s.129 "anyamı") açıklanamadı. (4) **Tutarlılık:** kalan 5 kaçırmanın hepsi
  «belirsiz» (LLM'e gidecek): türü sözlükte olmayan nicelik ("7 yılda", "4.000 yıllık", "351 kilometrelik"), performans görevi,
  koşul ölçüsü farklı tablo satırı.
- **Yapılan düzeltme (önce/sonra):** tutarlılıkta kaçan çelişkilerin çoğu "km kuzeydoğusundaki", "km. güneybatısında", "deniz
  seviyesinden 940 m" cümleleriydi: tür bulunamadığı için çift belirsiz kalıyordu. Uzaklık türüne yön sözcükleri (kuzey, güney,
  doğu, batı ve bileşikleri), yükseklik türüne "seviye", "rakım" eklendi. Çelişki duyarlılığı %64 → %77; yanlış alarm 0 kaldı; altı
  kitabın gerçek sonucu değişmedi (aday 1, belirsiz 4).
- Sınırlar: ölçüm yapay hatalarla yapılır (gerçek hata dağılımını temsil etmez); kesinlik yalnızca «yeni yanlış alarm» olarak
  ölçülür, özgün metindeki bulguların doğruluğu bu ölçümün kapsamında değildir; tutarlılıkta yerleştirilen cümle kitaptaki bir
  cümlenin kopyasıdır (bağlam birebir aynı), gerçek çelişkilerde bağlam farklı olur ve duyarlılık daha düşük olabilir.

## Demo paneli (`app.py`, Streamlit)

- Başlatma: `DKDS_Baslat.bat` ya da `streamlit run app.py` (panel `fen5` hazır analiziyle açılır; yoksa listenin ilki); önce `python -m dkds on_hesapla` (altı kitap ≈ 2,5 dk, sonuç
  `cikti\<kitap>_bulgular.json`). Mantık `dkds/panel.py` (süzme, sayfa işaretleme, CSV/Excel), analiz akışı `dkds/is_akisi.py`,
  sunum örnekleri `dkds/one_cikan.py` (altı doğrulanmış örnek; `tests/test_panel.py` gerçek kitaplarda sayfa ve kutuyu doğrular).
- **Varsayılan güven süzgeci 0,5** (`panel.VARSAYILAN_EN_DUSUK_GUVEN`, ≥ dahil). Eşik yerine ayrım yazım analizöründe: kitapta
  **3 ya da daha fazla kez geçen «bilinmeyen kelime»** alan terimi sayılır (güven 0,3, açıklamada «kitapta N kez geçiyor, alan
  terimi olabilir»; `ALAN_TERIMI_EN_AZ_GECIS`); 1-2 kez geçen 0,5'te kalır ve görünür («öğretmlerimiz», «anektod», «hedeflenmektedi»,
  «sınıflandırılı» varsayılan tabloda görünür; test var). **Sayım kök ailesi başınadır:** ortak ilk 6 harfi paylaşan bilinmeyen
  biçimler birleşir ("ökaryot/ökaryotik/ökaryotlar"; `KOK_ONEKI_UZUNLUGU`), yalnızca bilinmeyen (bulgu üretilen) biçimler sayılır —
  bu yüzden kitapta çok geçen geçerli "öğretmen", gerçek hata "öğretmlerimiz"i gizlemez (test var). Sınır: sayım biçimin kitaptaki
  tüm geçişlerini sayar (büyük harfli "Van" da "van" olur), bu yüzden bazen geçerli sözcük de 0,3'e düşer. «Tüm bulguları göster»
  düşük güvenli ve çıkarım türlerini de açar. İlk deneme (sabit 0,55 eşik) gerçek hataları da gizlediği için bırakıldı.
- **Kaynakça:** tür `baslik`/`etiket` olan «KAYNAKÇA»/«KAYNAKLAR» paragrafından sonraki paragraflar, sonraki başlık/etiket
  ("Görsel ve genel ağ kaynakçası" gibi «kaynakça» geçenler hariç) gelene kadar yazım denetimi dışıdır (fen3 kaynakçası: yabancı
  yazar ve İngilizce başlıklar). Sınır: başlık/etiketten sonra kaynak listesi olmayan «Kaynaklar» etiketleri (biyoloji9 s.20, 52
  etkinlik kutuları) sonraki başlık/etikete kadar denetlenmez.
- Varsayılan süzgeçle görünen bulgu (12.11.2026; ulusal metin sayfaları çıkarıldıktan sonra): biyoloji9 177 (toplam 692),
  fen3 38 (56), fen5 25 (43), fen7 37 (71), sosyalbilgiler5 47 (78), turkce5 60 (86). Tireleme ve kök ailesinden sonra, ulusal metinden
  önce: 179 / 39 / 27 / 39 / 49 / 62. Önceki durum (yalnızca tekrar sayımı): 752 / 41 /
  28 / 46 / 53 / 93; sabit 0,55 eşiği: 60 / 29 / 10 / 20 / 15 / 25. biyoloji9'da görünen 116 bilinmeyen kelimenin çoğu kitapta 1-2 kez
  geçen terim ("notatum", "katabolik", "kovalent"...); 197 alan terimi ailesi (477 bulgu) 0,3 ile gizli.
- **Denetim raporu (PDF)** (`dkds/rapor.py`, `python -m dkds rapor <pdf> --sinif 5 [--hazir]`, panelde «PDF raporu hazırla»):
  PyMuPDF Story (HTML → PDF); her bölüm (kapak, özet, kriter başına bulgular, yöntem/sınırlamalar) yeni sayfada başlar —
  Story'de sayfanın ilk öğesine konan `page-break-before` sonsuz döngüye giriyordu, bu yüzden bölümler ayrı Story. Kurum logosu ya
  da resmî görünüm yok. Bulgular panelin varsayılan süzgecinden (kriter başına en çok 50, fazlası notla); kırpıntı JPEG, en çok
  320 pt yükseklik. **Yazı tipi:** Windows'ta önce Segoe UI: Arial'da ";" ve "·" glifleri başka kod noktalarına da eşli olduğu
  için rapordan geri okunan metinde U+037E / U+A78F çıkıyordu; ASCII tire her iki yazı tipinde de U+00AD (yumuşak tire) olarak
  geri okunduğu için rapor metninde U+2010'a çevrilir; Segoe UI Bold "(" glifini U+FD3E'ye eşlediğinden kalın başlıklarda parantez
  yok. Testler (`tests/test_rapor.py`) metni geri okuyup Türkçe harfleri ve gömülü TTF'yi doğrular. fen5 raporu 17, sosyal5 30 sayfa.
- **Tutarlılık eşikten muaf** (`panel.ESIKTEN_MUAF_KRITERLER`): Çatalhöyük çelişkisinin güveni 0,45 (yuvarlama sınırı) olduğu için
  varsayılan 0,5 süzgecinde tabloda, özette ve raporda gizli kalıyordu. Tutarlılık aday çelişkileri varsayılan ya da daha düşük
  eşikte güvenden bağımsız görünür; kullanıcı eşiği yükseltirse onlara da uygulanır.
- **Canlı meydan okuma** (`dkds/meydan_okuma.py`, panelde 4. sekme): sunumda hocanın yazdığı hataları canlı bulmak için. Kitap
  bağlamı bir kez kurulur (paragraflar `cikti\<kitap>_meydan.json` önbelleğinden, yoksa PDF'ten; kopya katman sayfaları, kitap
  kelime sıklıkları, tutarlılık olguları): fen5 ve sosyal5'te 0,2-3,4 sn. Denetim (0,1-0,25 sn): yazım `paragraf_incele` +
  alan terimi kuralı (güven ≥ 0,5, çıkarım türü yok); okunabilirlik metni tek birim sayar (Ateşman, sınıf referansı %10 sınırı;
  < 40 kelime ise «kısa metin» notu); tutarlılık düzenlenmiş paragrafı kitabın yerine koyup `TutarlilikAnalizoru.incele`'yi
  yeniden çalıştırır ve yalnızca paragrafa değen, özgün kitapta olmayan bulguları gösterir (Bulgu'ya `ifade`/`ilgili_ifade`
  eklendi: «Kitabın X. sayfasında «…» yazıyor»). **Yalın yıllar** ("1453 yılında", "1881'de"; 1000-2029, MS sayılır)
  `TutarlilikAnalizoru(yalin_yillar=True)` ile açılır, ana analizde KAPALI: açıkken altı kitapta 2 yeni sahte aday çıkıyor (fen7
  "Türksat" 2024 ↔ 1994: farklı uydular; sosyal5 "Hattuşa" 2001 ↔ 1986: UNESCO listesi ↔ kazı) çünkü aynı varlığın birçok
  olayı oluyor; canlı sayfada özgün kitaptaki bu çelişkiler zaten «mevcut» sayıldığı için gösterilmez. Sınır: dört haneli sayı
  1000-2029 dışına çıkarsa (2023 → 2203) yıl sayılmaz, bulgu da çıkmaz. Rastgele hata yerleştirme `degerlendirme.py` işlevlerini
  kullanır (3-5 hata: 6 yazım türü, tarih/sayı %20, ≥ 4 cümleli paragrafta üçerli cümle birleştirme; birleştirme varsa
  «küçük harfle cümle» atlanır); skor yerleştirmelerin bulunup bulunmadığını eşleştirir.
- **Genel Bakış (açılış sekmesi)**: büyük sayılar (kitap, sayfa, görünen bulgu, yanlış alarm oranı), hata türüne göre bulunma
  çubukları, kriter dağılımı, 4 adımlı akış ve Canlı Meydan Okuma'ya yönlendiren kutu. Başarı verisi `cikti\degerlendirme.json`
  dosyasından okunur (`panel.degerlendirme_ozeti`; panel yeniden hesaplamaz, `python -m dkds degerlendir` dosyayı yazar, artık
  `tarih` de kaydeder). Yanlış alarm oranı = yanlış alarm / (bulunan hata + yanlış alarm); tolerans içi değişikliklerin ürettiği
  bulgular da yanlış alarm sayılır. Yönlendirme düğmesi Streamlit sekmeyi koddan seçemediği için `st.iframe` içinde ilgili
  sekme düğmesine tıklatır.
- **Canlı sayfada sessiz kalmama**: tarih/sayı değişti ama bulgu çıkmadıysa bilgi kutusu nedeni söyler (kitapta başka yerde
  geçmiyor / belirsiz (LLM'e gidecek) / tolerans içinde tutarlı / artık tarih sayılmıyor, ör. 2203). Skor tablosunda kaçan
  yazım hatası geçerli bir kelime olduysa «Kaçtı – geçerli bir kelime oluştu» yazar (`meydan_okuma.kacma_nedeni`).
- **Elle denemeden sonra (21.12.2026):** (1) Belirsiz tutarlılık çiftleri canlı sayfada bulgu sayılmaz; kapalı «Belirsiz adaylar»
  bölümündedir. «son yedi yılda» gibi geriye dönük süreler artık zaman olgusu değil (`_GECEN_SURE`); fen5 belirsiz çift 4 → 2.
  (2) Türkçe karakteri eksik yazılan kelime («oldukca») yalnızca canlı sayfada ve yalnızca kullanıcının yazdığı/değiştirdiği
  kelimede `turkce_karakter` bulgusudur; kitap analizinde `karakter_kaybi` (gizli) kalır, çünkü altı kitaptaki örneklerde yazı
  tipi kaynaklı, dosya adı ve Latince ad yanlış alarmları var. Aynı listede basılıda da hatalı görünenler: biyoloji9 s.113
  («secici gecirgen», «yuksek»), fen7 s.146 («sagılanan»). (3) `nokta_eksik`: yüklem (-mıştır/-maktadır ya da yalnızca yüklem
  okunabilen -dır) + özel isim olamayacak büyük harfli kelime. Geniş «-dır + büyük harf» kuralı kitaplarda 7/7 yanlış alarm
  verdi (silindir, noktalı tayin anahtarı, devrik cümle); daraltılmış kural altı kitapta 0 bulgu, test seti oranları aynı.
- **Cümle başı ve öneri (yalnızca canlı sayfa, yalnızca yazılan/değiştirilen kelime):** cümle başındaki büyük harfli çözümsüz
  kelime «bilinmeyen kelime»dir ("Arıdndan"); `analiz/oneri.py` tek işlemlik öneri üretir (karışan harf > yer değişimi >
  silme/ekleme; aynı kademede tek aday ya da kitapta baskın aday). Kitap analizine alınmadı: altı kitapta cümle başı kuralı
  yabancı adlar ve terimlerde yanlış alarm (biyoloji9 137), öneri ise geçerli kelimelere saçma aday veriyor ("internet"→"interne").
- **Doğrulama sekmesi** (`dkds/dogrulama.py`, panelde 6. sekme): gerçek kitaplardaki bulguların doğruluğunu (precision) elle ölçer.
  Altı kitabın varsayılan süzgeçte görünen bulgularından (390) tohum 2026 ile tabakalı örneklem (≈100; tabaka = kitap × kriter,
  orantılı, boş olmayan her tabakadan en az 1; sıra karıştırılmış). Bulgunun sayfası kırmızı kutulu, bağlam cümlesi
  (`<kitap>_meydan.json` önbelleğinden) ve açıklaması görünür; «Gerçek hata» / «Yanlış alarm» / «Emin değilim» düğmeleri ya da
  1 / 2 / 3 tuşları (tarayıcıda parent belgeye dinleyici; gizli sekmelerin düğmelerine dokunmaz). İşaretler `cikti\dogrulama.json`
  (git'e girmez), bulgu kimliği = kitap|sayfa|paragraf|kriter|tür|metin; panel açılınca ilk işaretsizden devam eder. Doğruluk =
  Gerçek / (Gerçek + Yanlış), «Emin değilim» paydaya girmez; genel, kritere ve kitaba göre %95 Wilson aralığıyla; yanlış alarmlar
  (kriter, tür) bazında gruplanır. Genel Bakış'ta «Gerçek kitaplarda doğruluk» kartı kesin karar (Gerçek/Yanlış) varsa görünür.
  Sınır: örneklem yazım ağırlıklı (biyoloji9 yazım ≈ %40), tutarlılık tek bulgu; kriter başına aralıklar geniş olur.
- Süzgeç araçlarının anahtarı kitaba özeldir (`f_tur_<kitap>`): aynı anahtarla kitap değişince tarayıcı önceki kitabın seçili
  türlerini gösteriyordu.
- Yazım «bilinmeyen kelime» ek sözlüğü: TDK (sozluk.gov.tr/gts?ara=SÖZCÜK, istemci `User-Agent` ister, ara sıra boş yanıt döner;
  tekrar denenmeli) kontrolüyle `ozmoz`, `karbohidrat`, `yakantop`, `infografik` eklendi. TDK'da olmayan ama gerçek biyoloji terimi
  olan `ökaryot`, `prokaryot`, `substrat`, `katalaz`, `ökaryotik`, `hipertonik`, `histon`, `adezyon`, `dehidrasyon`,
  `retikulum`, `endoplazmik`, `denatürasyon` kural gereği (yalnızca TDK'dakiler) eklenmedi. `gözlemevi` TDK'da var ama zeyrek'te
  zaten var (eklenince yinelenen kayıt uyarısı verir); `gözlemevlerinin` gibi biçimlerin çözümlenememesi zeyrek sınırıdır.

## Çalışma şekli

- Eren her modülün ne yaptığını hocaya ve Bakanlık sunumunda açıklayabilmeli: kod yazarken
  neyin neden yapıldığını kısaca anlat, karmaşık çözümler yerine anlaşılır olanı tercih et.
- Haftalık rapor için: her haftanın sonunda yapılanları, karşılaşılan problemleri ve kullanılan önemli
  promptları özetlemeye yardım et. Rapordaki bilgiler gerçekte yapılanlarla birebir uyuşmalı.
- İletişim dili Türkçe.

## Dil tanıma ve İngilizce kitaplar (`dkds/analiz/dil.py`, `ingilizce_yazim.py`; 26.12.2026)

- **Amaç:** İngilizce ders kitabında her İngilizce kelime «bilinmeyen kelime», her İngilizce paragraf «sınıf düzeyinin üstünde»
  olurdu. Çevrimdışı sezgisel kural (ek kütüphane yok): İngilizce işlev sözcükleri (the, is, you, my...; Türkçede de anlamlı olan
  on/at/an/do listede yok) ve Türkçe işaretler (ç ğ ı ö ş ü harfli küçük harfli kelimeler, ve/bir/için/bu...). < 4 kelimelik birim
  (başlık, kelime listesi, madde) «belirsiz»: sayfadaki kesin paragrafların ≥ %70'i İngilizceyse İngilizce, sayfada hiç kesin yoksa
  kitap İngilizce ağırlıklıysa İngilizce, aksi hâlde Türkçe (eski davranış). Cümleleri iki dilde güvenle ayrışan paragraf «karışık»:
  İngilizce cümleler boşlukla maskelenir (konumlar bozulmaz), Türkçe kısım denetlenir.
- **Kapı:** paragrafların < %3'ü İngilizce/karışıksa (`KITAP_EN_ESIGI`) hiçbir şey ayrılmaz; Türkçe kitaplarda sonuçlar dil
  tanımasından etkilenmez. Yedi kitapta İngilizce/karışık: fen3 3+2 (kaynakça başlıkları), sosyal5 0+1 (kaynakça), diğerleri 0
  (hepsi %0,3'ün altı); yani Türkçe paragraflardan yanlışlıkla İngilizce sayılan 0. Yedi kitabın `*_bulgular.json` dosyaları ve
  `degerlendirme.json` yeniden üretimde bayt bayt aynı.
- **İngilizce kitapta:** İngilizce paragraflar yazım (Türkçe), okunabilirlik ve tutarlılığa girmez; `dil_ozeti` kayda yazılır,
  Özet sekmesi «Kitabın %X'i İngilizce, bu kısımlar Türkçe kriterlerle denetlenmedi» der.
- **İngilizce yazım** (`tur="ingilizce_yazim"`, kriter yazım, güven 0,6; pyspellchecker 0.8.3 sözlüğü, çevrimdışı): büyük harf içeren
  sözcük (özel ad/kısaltma), < 4 harf, kitapta 3+ kez geçen sözcük atlanır; Britanya yazımı (colour, centre, realise) hata değil.
  Ölçüm (gerçek İngilizce kitap yok): fen5/sosyal5/turkce5'in ilk 40 sayfasına elle yazılmış 32 İngilizce paragraf eklendi
  (16 temiz + 16 harf silme/yer değiştirme): özgün kitap bulguları aynı, İngilizce bölümde Türkçe bulgu 0, temiz paragraflarda
  yanlış alarm 0, yerleştirilen 16 hatanın 16'sı bulundu. Sınır: örnek küçük ve elle yazılmış; gerçek bir MEB İngilizce kitabıyla
  (küçük harfli özel adlar, Türkçe adlar, kısaltmalar) yeniden ölçülmeli.

## «Yeni PDF yükle» akışı (panel; 26.12.2026)

- **Taranmış PDF:** `cikarim.pdf_oku` metin katmanı olmayan ve OCR ile de okunamayan (Tesseract yok/kapalı) görüntü sayfalarını
  `okunamayan_sayfalar`a yazar (kayıtta da var). Sayfaların < %10'unda metin varsa `is_akisi.OkunamayanPdfHatasi` ("Bu PDF'te
  metin katmanı yok (taranmış görüntü); sistem okuyamıyor. N sayfanın M tanesi yalnızca görüntü…") fırlar; panel bunu kenar
  çubuğunda hata olarak gösterir, çökmez; bozuk/parolalı/PDF olmayan dosya da aynı hatayla ("PDF açılamadı"). Kısmen taranmışsa
  analiz sürer, Özet sekmesi «N sayfa okunamadı: sayfa 3, 6…» uyarısı verir. Yedi kitapta bu liste kapak/görsel sayfalardır
  (fen5 1, 7, 148-150, 152; biyoloji9 5; matematik5 5...). Komut satırı `analiz`/`on_hesapla` aynı hatayı yazar (on_hesapla atlar, çıkış kodu 1).
- **Referansta olmayan sınıf (1-2, 10-12):** okunabilirlik en yakın referans sınıfını kullanır (`Referans.en_yakin_sinif`; eşitlikte
  alt sınıf: 1-2 → 3, 10-12 → 9). Bulgu açıklaması, Özet sekmesi (sarı uyarı), kenar çubuğu notu ve komut satırı bunu açıkça söyler;
  kayıtta `referans.istenen_sinif` ve `yakin_referans`. Eskiden kitabın kendi %10 dilimi kullanılıyordu (artık yalnızca referans
  tablosu hiç yoksa).
- **İlerleme:** metin çıkarma sayfa sayfa (%2-30), yazım %35-75 (100 paragrafta bir), sonra okunabilirlik ve tutarlılık.
- **Ölçüm (306 sayfa = fen5 + sosyal5 birleşik, 194 MB):** toplam 26 sn (metin çıkarma 5 sn, yazım 19 sn, okunabilirlik 0,2 sn,
  tutarlılık 0,2 sn); tepe çalışma kümesi 351 MB. Bu bilgisayarda Tesseract kurulu değil; OCR'lı taranmış kitap süresi ölçülmedi
  (OCR sayfa başına birkaç saniye ekler).
- **Kaydet:** «Bu analizi kaydet» PDF'i `veri/<ad>.pdf`, kaydı `cikti/<ad>_bulgular.json` yazar (`panel.analizi_kaydet`); ad
  dosya adından güvenli biçimde türetilir, aynı ad varsa üzerine yazma onayı ister. Sonra «Hazır analiz» listesinde, sayfa
  görüntüleri ve Canlı Meydan Okuma ile birlikte çalışır.

## Gerçek İngilizce kitap: `veri/ingilizce5.pdf` (WORKBOOK 1, 77 sayfa, sınıf 5 varsayıldı; 26.12.2026)

- **İlk ölçüm (düzeltmeden önce):** görünen 171 bulgunun 0'ı gerçek hata (%0): 152 Türkçe «bilinmeyen kelime» (İngilizce kelime listeleri 95,
  tema kutuları 25, tanım cümleleri 31, "karışık" yanlış kararı 1: hepsi dili belirsiz kalıp Türkçeye düşmüştü) + 19 İngilizce yazım
  (kıvrık kesme işareti 5, Türkçe harfli ad 4, sözlükte olmayan geçerli sözcük 3, bilerek hatalı alıştırma 7). Dil kararı: 644 İngilizce /
  682 Türkçe / 1 karışık; gerçekte 179 paragraf (98'i bulmaca harfi) İngilizce olduğu halde Türkçe sayılmıştı.
- **Düzeltmeler:** (1) İngilizce ağırlıklı kitapta (kesin paragrafların ≥ %40'ı İngilizce) dili belirsiz birim İngilizce sayılır; yalnızca
  sayfada kesin Türkçe birim İngilizceden çoksa (harita, künye, ulusal metin) Türkçe kalır. (2) Tek harfler dil kanıtı değil; "o" ve "her"
  Türkçe işlev listesinden çıktı; "M O Ğ O L İ S T A N" gibi aralıklı harf dizisi Türkçe harf içeriyorsa Türkçe, yoksa belirsiz.
  (3) İngilizce yazım `’` kesme işaretini tanır. (4) ASCII olmayan harfli sözcük (İzmir, Yedigöller) denetlenmez. (5) Küçük izin
  listesi (hoodie, playlist, pyjamas…); bir paragrafta sözlükte karşılığı olan ≥ 3 harf karışığı sözcük varsa karışık harf alıştırması.
  (6) **Alıştırma filtresi** (`ingilizce_yazim.alistirma_paragraflari`): "Find and correct the mistakes", "What is wrong", "Unscramble",
  "letters in order" gibi yönergeden (kendisi dahil) sonra, aynı sayfada bir sonraki başlığa ya da emir kipiyle başlayan yeni yönergeye
  kadar paragraflar İngilizce yazım bulgusu üretmez (sayfa değişince kapsam biter).
- **Sonuç:** ingilizce5 görünen bulgu 171 → 0 (ham 187 → 0); dil kararı 825 İngilizce / 502 Türkçe / 0 karışık (harita sayfaları 471/471 Türkçe).
  Yedi Türkçe kitabın bulguları ve `degerlendirme.json` bayt bayt aynı (dil kapısı: İngilizce oranı < %3). Sentetik test (32 paragraf, 3 kitap):
  16/16 hata bulundu, temiz paragrafta yanlış alarm 0. ingilizce5'in bir paragrafına 5 harf hatası konunca (silme, yer değiştirme, değiştirme,
  ekleme, çiftleme) iki paragrafta da 5/5 bulundu (öneriler doğru). Sınır: kitapta gerçek yazım hatası olmadığı için kesinlik ölçülemedi.

## Doğrulama işaretlemesinden düzeltmeler (100 bulgu elle işaretlendi; 26.12.2026)

- **İşaretli küme** (`cikti\dogrulama.json`, 21 gerçek / 77 yanlış / 2 emin değilim; doğruluk 21/98 = %21,4): yanlış alarmların 43'ü
  «bilinmeyen kelime» (Latince adlar, tanımlı terimler, şekil etiketleri, listeler), 15'i «X :» etiketlerinde noktalama öncesi boşluk,
  8'i okunabilirlik (çoğu etkinlik yönergesi), 5'i diyalogda küçük harfle cümle, 3'ü noktalama sonrası boşluk.
- **Alan terimi kanıtları** (`yazim._terim_kanitlarini_isaretle`; kitapta 3 kezden az geçse de «bilinmeyen kelime» güven 0,3'e düşer):
  A tanım kalıbı ("grana diye adlandırılır", "hif adı verilen", "Buz satrancı da denilen curling", "olarak bilinen kokoşnikle"),
  B PDF'te kısa kalın/italik öbek (`yazi_bilgisi.vurgulu_kelimeler`, `CikarimSonucu.vurgulu_kelimeler`; öbek ≤ 4 kelime, uzunsa
  yalnızca parantezden önceki Latince ad), C aynı sayfadaki `etiket` paragrafında geçiyor, D virgüllü listede diğer öğelerin ≥ %50'si
  bilinmeyen/terim. Bir biçim bir yerde kanıtlanırsa kitapta her yerde terimdir. **Koruma:** tek işlemle kitapta geçen geçerli bir
  kelimeye dönüşen biçim ("anektod" → "anekdot") hiçbir kanıtla gizlenmez (gerçek yazım hatası; ilk denemede C kuralı "Anektod kaydı"
  etiketi yüzünden bunu gizliyordu). Sınır: tanım kalıbında gerçekten yanlış yazılmış ama öneri üretilemeyen kelime gizlenir
  (biyoloji9 s.57 "makromoleküller" «olarak adlandırılır» önünde; basılı sayfada da böyle yazılı, işaret gözden geçirilmeli).
- **Noktalama sonrası görsel boşluk** (`yazi_bilgisi.noktalama_bosluklari`, PyMuPDF rawdict karakter koordinatları): noktalamayla
  sonraki harf arasındaki mesafe > 0,12 punto ya da yazı biçimi kalın→normal değişiyorsa ("ultrason:Yüksek" tanım maddesi) bulgu
  yok. Yedi kitaptaki 12 bulgunun 11'inde karakterler gerçekten bitişik ("yaşar.Tohumlu", "Prof.Dr.", "Özyürek,A"; boşluk 0,0) ve
  kalır; yalnızca fen7 s.150 "ultrason:Yüksek" yazı tipi sınırından düştü. Metin çıkarma 5,0 → 6,1 sn (306 sayfa).
- **Okunabilirlik:** sayı okunuşları ("sekiz milyon beş yüz bin") hece ve kelime sayımına girmez (`sayi_okunusu_maskesi`; "bir", "yedi",
  "yüz", "bin" gibi sıradan sözcükler yalnızca yanında başka sayı sözcüğü varsa; milyon/milyar/trilyon tek başına). Ölçüm sürümü 7,
  referans yeniden üretildi. Sekiz kitapta yalnızca ≈15 birim sayı okunuşu içerir; bulgu değişmedi.
  **Yapılmayan:** «ortalama cümle uzunluğu sınıf ortancasından kısaysa işaretleme». Sekiz kitapta 66 sınıf-üstü bulgudan 5'i bu
  koşulu taşır ve işaretli kümede 1 gerçek (fen3 s.9), 2 yanlış (fen3 s.24, matematik5 s.99) içerir; fen3 s.9 ile s.24 aynı profilde
  (etkinlik yönergesi, kısa cümle, "-ımız" ekli uzun kelimeler) olduğundan kural ikisini ayıramaz ve gerçek hatayı da düşürürdü.
- **Sınır / yapılmayanlar:** fen5 "Tükiye" ve fen7 "Sindirilmeyenen" bu değişikliklerden önce de bulunmuyordu (özel isim / cümle başı büyük
  harfli çözümsüz kelime kitap analizinde denetlenmez; yalnızca canlı sayfada). «X :» etiketlerinde noktalama öncesi boşluk (15/16
  yanlış) ve diyalogda küçük harfle cümle (5/5 yanlış) henüz düzeltilmedi.

## Etiket/diyalog düzeltmesi, «bilinmeyen kelime» katmanları ve kararlı doğrulama örneklemi (27.12.2026)

- **«X :» etiketleri ve diyalog** (`yazim.py`): iki noktadan önce en çok 4 kelimelik parça ve iki noktadan sonra büyük harf ("Cümle :",
  "ham madde : Bir…", "Yönerge :") etiket sayılır; "10 ." madde numarası, "9 3=? çarpma" simge, `!`/`?` sonrası konuşma bildirimi ("dedim",
  "diye", "sordum") ve aynı sayfada ≥ 3 «küçük harfle cümle» bulgusu (oyun/diyalog/sözlükçe sayfası) bulgu değil. İşaretli 100'de
  doğruluk %21,4 → %34,4 (gerçek 21/21 korundu), 8 kitapta görünen bulgu 324 → 247, test seti oranları aynı (yanlış alarm 0).
- **Yapılmayanlar (ölçüldü, uygulanmadı):** (1) önerisi olmayan «bilinmeyen kelime»yi gizlemek: doğruluk %34 → %50 ama işaretli gerçek
  hataların 5/21'i (öğretmlerimiz, tabloyı…) gizlenirdi; yerine katmanlı gösterim yapıldı. (2) Cümle başı büyük harfli çözümsüz kelimeyi
  öneri şartıyla kitap analizine açmak: 8 kitapta 7 yeni bulgunun yalnızca 1'i gerçek (Tükiye); Vona→Ona (yer adı), Sizce→Size
  (zeyrek sınırı), Infografik (I/İ kodlaması), Dîvânu, Okur-yazarlığı yanlış alarm.
- **Katmanlar** (`panel.katman`): «bilinmeyen kelime» bulguları öneri bulunabiliyorsa «Yüksek güven – düzeltme önerisi var», değilse
  «İnceleme gerekiyor – terim veya özel ad olabilir». Öneri artık kitap analizinde de hesaplanır (`YazimAnalizoru._oneri_ekle`,
  `oneri.oneri_bul`, bulgunun `oneri` alanı); güven ve görünürlük değişmez (ikisi de 0,5, varsayılan süzgeçte görünür, bulgu sayıları aynı).
  Bulgular sekmesinde tablo katmana göre sıralanır (önerililer önce) ve «Katman» sütunu vardır; Özet'te katman sayıları; PDF raporda
  kriter içinde önce önerili katman, özet paragrafı ve bulgu satırında katman adı.
- **Doğrulama sonuçları katmana göre** (`dogrulama.sonuc_hesapla`: `katman`, `oneri_var`; Wilson aralığıyla): Doğrulama sekmesinde
  «Katman» tablosu, Genel Bakış'ta «Gerçek kitaplarda doğruluk» yanında «Öneri sunulan bulgularda doğruluk» kartı (düzeltme önerisi olan
  yazım bulguları). Ölçüm (27.12.2026, 100 işaretli bulgu, 8 kitap): genel 27G/68Y %28,4 [%20-38]; önerili katman 4G/6Y %40 [%17-69];
  inceleme katmanı 6G/43Y %12 [%6-24]; öneri sunulan yazım bulguları 7G/13Y %35 [%18-57]. Aralıklar geniş; katman ayrımı yönü
  gösteriyor ama önerili katman da düşük kesinlikte.
- **Kararlı doğrulama örneklemi** (`dogrulama.ornek_getir`, `kararli_ornek`): eskiden örneklem analiz dosyaları her değiştiğinde
  baştan çekiliyordu; işaretli bulguların bir kısmı yeni örneklemde yer almıyor, panelden yeniden işaretlenemiyordu («yaşar.To» /
  «makromoleküller» düzeltmeleri bu yüzden yazılamadı: makromoleküller kural değişikliğiyle zaten görünmez olmuştu). Şimdi örneklem
  kimlikleri `dogrulama.json`'da (`ornek`) saklanır; analiz değişince önceki örneklemin ve işaretlilerin hâlâ görünen bulguları kalır,
  eksik yer sabit tohumla tamamlanır; artık görünmeyen bulguların işaretleri dosyada durur, hesaba girmez, panel sayısını söyler.
  İşaret yazımı (`isaretle`) aynı bulgunun kararını günceller (üzerine yazar) ve `ornek` anahtarını korur. Kaydetme akışı
  `AppTest` ile uçtan uca denendi (yeniden işaretleme dosyaya yazılıyor).

## Üç kitaplı karşılaştırma verisi (27.12.2026; kimya11 = K1, edebiyat12 = K2, ingilizce9 = K3; bizim yazılım = Y4)

- **Dondurulmuş sürüm:** analiz kuralları 5ecef7f'te; bu çalışmada `dkds/analiz/`, `is_akisi.py`, `cikarim.py` değişmedi. Eklenenler: `python -m dkds
  sayfa_bulgulari <kitap> <sayfa listesi> [--json]` (belirtilen sayfalardaki TÜM bulgular, gizliler dahil, GÖRÜNÜR/gizli işaretli; "5 10-12 40,41"),
  Doğrulama sekmesinde «Kitap seç, bütün bulguları işaretle» modu (`dogrulama.kitap_bulgulari`; işaretler `cikti\dogrulama_3kitap.json`, 100'lük
  örneklemin `dogrulama.json`'undan ayrı), `rapor/karsilastirma/arac/` (süre ölçümü `olcum_sure.py`, ön değerlendirme `on_degerlendirme.py`, üretim `uret.py`).
- **Çıktılar** (`rapor/karsilastirma/`): `karsilastirma_verisi.md` (her şey), `bulgular_3kitap.xlsx` (kitap başına sayfa, tüm bulgular + ön değerlendirme),
  `ozet_3kitap.xlsx`, `on_degerlendirme.json`, `ornek_sayfalar/` (kırmızı kutulu PNG), `ekran/` (panel görüntüleri). PDF'ler git'e girmez.
- **Ölçüm (3 çalıştırma, ortalama):** K1 51,3 sn (333 s.), K2 60,9 sn (268 s.), K3 13,7 sn (162 s.; Türkçe analiz atlandığı için hızlı); tepe RAM
  270 / 271 / 334 MB; bulgu sayıları çalıştırmalar arasında aynı. K1'in ilk toplu ölçümü birim testleriyle çakıştığı için temiz yeniden ölçüldü.
- **Sayılar:** ham 979 / 561 / 29; varsayılan görünen 117 / 351 / 29; benzersiz (aynı metin+tür+sayfa) 105 / 335 / 27; (aynı sözcük kitapta bir kez) 94 / 306 / 25.
  K3'ün %96,5'i (kelime) İngilizce, yalnızca İngilizce yazım çalışır (3 bilinmeyen kelime + 26 İngilizce yazım).
- **Ön değerlendirme (geliştirici kontrolü bekliyor):** görünen 497 bulgunun hepsi okundu; 27'si basılı sayfa görüntüsüyle, kalanı bağlam cümlesi ve kuralla
  değerlendirildi. Olası gerçek / yanlış alarm / belirsiz: K1 26/78/13, K2 18/315/18, K3 1/28/0. Yanlış alarm nedenleri: K1 terim/formül/kısaltma, K2 alıntı metin
  (eski imla, Orhun yazıtı s.246-253) ve sözlükçe/boşluk doldurma biçimi, K3 geçerli İngilizce sözcük ve tireyle bölünmüş sözcüğün birleşmesi («yes-no» → yesno).
  Düzeltme yapılmadı (kural değişikliği yasak; karar kullanıcıda).
- **Gözlem:** panelde `cikti\` içindeki bu üç kitabın taze kayıtları ve kullanıcının eskiden yüklediği kayıtlar birlikte listelenir (14 kitap).
- **K2 tabakalı örneklem modu (27.12.2026):** `cikti\` içinde eski yükleme kopyaları silindi (11 kitap kaldı). Doğrulama › «Kitap seç» modunda edebiyat12 için «Tabakalı
  örneklem» (varsayılan) ve «Bütün bulgular» seçeneği var; K1 ve K3'te hep bütün bulgular. Tabaka 1 = `rapor/karsilastirma/on_degerlendirme.json`'da «olası gerçek»
  ya da «belirsiz» olanların hepsi, tabaka 2 = «olası yanlış alarm»dan sabit tohumla (2026) 40 bulgu. Kitap kesinliği = (N1·p1 + N2·p2)/(N1+N2) (N = tabakanın tüm
  bulgu sayısı; Emin değilim paydada yok), aralık p2'nin Wilson aralığından; yöntem ekranda yazar (`dogrulama.agirlikli_kesinlik`, `YONTEM_METNI`). İşaretler
  `dogrulama_3kitap.json`'da, «Bütün bulgular» modunla paylaşılır. Ön değerlendirme tahmindir: tabakalama onun isabetine bağlı.

## İsteğe bağlı yerel yapay zekâ desteği (`dkds/llm.py`, Ollama + qwen2.5:7b; 27.12.2026)

- **Kurallar:** ana kitap analizine GİRMEZ (analiz kodu, bulgu sayıları, test seti oranları, «yanlış alarm 0» değişmedi; `tests/test_llm.py`
  analiz modüllerinin `llm`/ollama içermediğini denetler). Panelde kenar çubuğu anahtarı «Yapay zekâ desteği», varsayılan KAPALI; Ollama yoksa
  «kullanılamıyor» der, panel normal çalışır. Yalnızca standart kütüphane (`urllib`), `localhost:11434/api/chat`, sıcaklık 0, tohum 2026, top_k 1,
  JSON şeması (`format`) ile yapılandırılmış çıktı; bozuk JSON sessizce yok sayılır (None). Sonuçlar `cikti\llm_onbellek.json`'da önbelleklenir
  (anahtar: model + `PROMPT_SURUMU` + istem; istem değişirse `PROMPT_SURUMU` artırılır). Testler `llm._istek` taklidiyle Ollama'sız geçer.
- **Üç iş:** (1) İnceleme katmanı bulgularına «Yapay zekâ görüşü» (`kelime_gorusu`: geçerli terim / özel ad / yabancı / eski yazım / yazım hatası),
  tabloda sütun + toplu düğme + seçili bulgu ayrıntısı; bulgu asla silinmez. (2) Canlı Meydan Okuma «🤖 Yapay zekâya sor» (`hata_ara`).
  (3) Belirsiz tutarlılık adayları için «Yapay zekâ ile değerlendir» (`celiski_gorusu`; Özet sekmesi ve Meydan Okuma).
- **`hata_ara` üç aşamalıdır** (yanlış alarmı düşürmek için): 7B model ilk denemede hatasız paragrafların %40'ında sahte hata bildirdi. Aşamalar:
  aday listesi; kural süzgeci (kelime metinde geçmeli, «doğrusu» farklı, ≤ 2 harf uzak, aynı ilk harf, yalnızca harf, ≥ 4 harf); iki cümlenin (özgün ↔
  düzeltilmiş) A/B karşılaştırması, iki sırayla da düzeltilmiş cümle seçilmeli (sıra yanlılığı). Tek cümleli «evet/hayır» doğrulaması işe yaramadı.
  Ölçümde istemdeki örnek cümle test cümlesiyle çakıştığı için örnek değiştirildi (örnek sızıntısı sonuçları şişiriyordu).
- **Ölçüm** (`rapor/llm_olcum/olcum.py`, `ozet.py`, çıktı `sonuc.md`, `sonuc_<model>.json`; `dogrulama.json` yalnızca okunur; 27.12.2026, işaretli 60 «bilinmeyen kelime»
  bulgusu o anki işaretlerle): (a) yapay zekânın «hata mı» kararı ↔ kullanıcı işareti: doğru %71 (42/59); gerçek hatanın 5/10'unu «hata» dedi, 5'ini
  terim/eski yazım saydı («öğretmlerimiz», «tabloyı»…); yanlış alarmların 37/49'unu eledi. «Hata değil» diyenleri gizleseydik kesinlik %17 → %29
  (5/17) olurdu ama gerçek hataların %50'si kaybolurdu: GİZLEME ÖNERİLMEZ, yalnızca görüş gösterilir. (b) Hatasız 30 paragrafta sahte hata: 0/30
  (%0, %95 üst sınır %11; ilk sürümde 12/30 = %40). (c) Geçerli kelimeye dönüşen 20 yapay hata: 4/20 bulundu (%20; ilk sürümde 8/20 ama 8 sahte
  hatayla). (d) Süre: model yükleme ≈ 3 sn; Ay paragrafı ≈ 3 sn; paragraf başına ortalama 4,6 sn (ortanca 3,1; en uzun 15), kelime başına 3,4 sn.
  **Ay örneği («saplanmıştır» → «saptanmıştır») bulunamadı** (örnek sızıntısı giderilince; tek cümlede de bulunamıyor): 7B model bu tür anlam
  hatalarında güvenilir değil. Yanlış alarm ↔ duyarlılık dengesinde yanlış alarm tercih edildi.
- **Model karşılaştırması (27.12.2026, aynı istem ve ölçüm; `rapor/llm_olcum/sonuc.md` sonunda, `DKDS_LLM_MODEL` ortam değişkeniyle; varsayılan
  `qwen2.5:7b` değişmedi):** uyum / gerçek hata / elenen yanlış alarm / hatasız paragrafta sahte hata / geçerli kelimeli 20 hata / Ay: qwen2.5:7b %71 · 5/10 ·
  37/49 · %0 · 4/20 · bulunamadı (3 sn); qwen2.5:14b %75 · 6/10 · 38/49 · %3 · 8/20 · bulundu (16 sn; kısmen CPU, soru başına 8-16 sn); gemma2:9b %81 ·
  8/10 · 40/49 · %20 (sınır üstü) · 7/20 · bulunamadı. Tek koşu, küçük örneklem: farklar gürültü payı taşır.
- **Göreve göre varsayılan model (27.12.2026):** `llm.GOREV_MODELLERI`: kelime görüşü → gemma2:9b, paragraf tarama (`hata_ara`) ve tutarlılık
  (`celiski_gorusu`) → qwen2.5:14b; yüklü değilse `YEDEK_MODEL` qwen2.5:7b (`model_sec`, `modeller`, `durum`; ikisi de yoksa görev None döner).
  Ortam değişkenleri: `DKDS_LLM_MODEL` (hepsi), `DKDS_LLM_MODEL_KELIME/TARAMA/CELISKI` (göreve özel, öncelikli). Panel kenar çubuğunda ve her
  görüşün altında kullanılan modeli (yedekse «yedek») yazar; Önbellek anahtarı modele özeldir. Uzun sorgularda ilerleme: `hata_ara(..., ilerleme=)`
  geri çağrısı (paragraf taranıyor → aday n/N doğrulanıyor), toplu kelime görüşünde kalan süre tahmini, tutarlılıkta açıklamalı spinner.
  Ölçüm betikleri `DKDS_LLM_MODEL` ile tek modele sabitlenir. Analiz, dogrulama dosyaları değişmedi.

## Alıntı / eski metin katmanı (v2, `dkds/alinti.py`; 27.12.2026)

- **Amaç:** edebiyat kitabındaki yanlış alarmların çoğu bilerek özgün yazımla basılmış alıntılardan (yazıt, eski imla, ağız, şiir) geliyordu. Bu paragraflardaki
  YAZIM bulguları «Alıntı metin – özgün yazım olabilir» katmanına alınır: silinmez, tabloda en sonda. Dondurulmuş analiz değişmedi: katman, kayıt okunurken
  panelde (`app.alinti_katmani`) `<kitap>_meydan.json` paragraflarından hesaplanır; kayıt dosyaları, bulgu sayıları, `varsayilan_gorunur_mu` ve test seti oranları aynı.
  Panelde «Alıntı / eski metin katmanını ayır (v2)» onay kutusu (varsayılan açık); kapatınca gösterilen bulgu sayısı aynı kalır.
- **Kurallar:** kaynak etiketi/kutu başlığıyla biten edebî blok, paragraf sonu parantezli kaynak, yazıt transkripsiyonu, -meğe/-mağa, dize akışı, yoğun bilinmeyen kelime
  (yalnızca sayfada başka kanıt varsa), «metne gönderen» soruda tırnaklı alıntı. **Kapı:** yalnızca «Yazar, Eser» biçiminde ≥ 20 kaynak etiketi olan kitapta çalışır
  (edebiyat12: 54; diğer 10 kitap ≤ 2); kapı olmadan fen/sosyal/biyoloji kitaplarının kendi metni alıntı sayılıyordu. `sik_yanlis` muaftır. Yazı tipi ipucu kullanılamadı.
- **Yapay zekâ adımı** (isteğe bağlı, `llm.paragraf_alinti_mi`, kelime görüşü modeli gemma2:9b): düğme ile; sonuç önbellekten okunur.
- **Ölçüm** (`rapor/alinti_olcum/sonuc.md`): işaretli 53 yanlış alarmın 32'si (%60) alıntı tanındı, 5 gerçek hatanın 1'i (onüç) yanlışlıkla; yapay zekâ eklenince yanlış alarm
  tanıma artmadı (32); diğer 10 kitapta kural 0, yapay zekâ 1 bulgu (fen3 s.22, yanlış tanıma). Yapay zekâ adımı ≈ 5,6 sn/paragraf.
