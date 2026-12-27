# Ortak karşılaştırma verisi — Y4 (DKDS) için K1, K2, K3

Kodlar: **Y4** = bizim yazılım (DKDS, Ders Kitabı Denetim Sistemi). **K1** = kimya11, **K2** = edebiyat12, **K3** = ingilizce9.

## 1. Sürüm ve birim testleri

- Analiz sürümü (dondurulmuş kurallar): commit `5ecef7f` ("Bilinmeyen kelime katmanlari …"). Üç kitabın tüm ölçümleri bu sürümle yapıldı.
- Bu verileri üreten araç commit'i: `bu dosyayı içeren commit (git log -1 -- rapor/karsilastirma)`. `5ecef7f`'ten bu yana `dkds/analiz/`, `dkds/is_akisi.py` ve `dkds/cikarim.py` dosyalarında değişiklik YOK (analiz kuralları aynı); eklenenler yalnızca `sayfa_bulgulari` komutu, panelde «Kitap seç, bütün bulguları işaretle» modu ve rapor araçları.
- Birim testleri: **592 test, hepsi geçti (OK)**, süre 95,8 sn, atlanan 0. Komut: `python -m unittest`.

## 2. Çalışma ortamı

| Öğe | Değer |
|---|---|
| İşlemci | AMD Ryzen 7 8845HS (8 çekirdek, 16 mantıksal) |
| Bellek | 31,3 GB RAM |
| İşletim sistemi | Windows 11 Pro (10.0.26300) |
| Python | 3.14.0 (sanal ortam `.venv`) |
| Arayüz | Streamlit 1.67.0 (yerel; `streamlit run app.py`) |
| İnternet gereksinimi | Yok (analiz tamamen çevrimdışı: Zeyrek sözlüğü, pyspellchecker sözlüğü ve referans tablosu yerel) |
| API maliyeti | 0 (LLM/bulut API kullanılmıyor) |
| Yükleme sınırı | Streamlit varsayılanı 200 MB (`.streamlit/config.toml`'da `server.maxUploadSize` tanımlı değil). En büyük K3 dosyası 144,4 MB → sınır içinde |

## 3. Kitap künyeleri

| | K1 | K2 | K3 |
|---|---|---|---|
| Ad | Kimya 11. Sınıf Ders Kitabı | Türk Dili ve Edebiyatı 12. Sınıf Ders Kitabı | Waymark 9 / B1.1 Student's Book (9. Sınıf İngilizce Ders Kitabı) |
| Yayıncı | T.C. Millî Eğitim Bakanlığı (MEB Yayınları, Yayın No 10723, Ders Kitapları Dizisi 2473) | T.C. Millî Eğitim Bakanlığı (MEB Yayınları, Yayın No 9500, Ders Kitapları Dizisi 1943) | T.C. Millî Eğitim Bakanlığı (MEB Yayınları, Yayın No 10305, Ders Kitapları Dizisi 2286) |
| Baskı yılı | 2026 (kapakta 2026; TTKB onayı 18.05.2026; matbaa bilgisi boş: taslak baskı) | Kapakta yıl yok; TTKB onayı 11.07.2023 (2023-2024 öğretim yılı) | 2026 (kapakta 2026; TTKB onayı 14.08.2025) |
| Ders | Kimya (Ortaöğretim) | Türk Dili ve Edebiyatı (Ortaöğretim) | Yabancı dil – İngilizce (Ortaöğretim) |
| Sınıf | 11 | 12 | 9 |
| Kullanılan referans sınıfı (okunabilirlik) | 9. sınıf (istenen 11; en yakın referans) | 9. sınıf (istenen 12; en yakın referans) | 9. sınıf (doğrudan) |

Not: 10–12. sınıflar referans tablosunda yok; okunabilirlik en yakın referans sınıfını (9. sınıf) kullanır (`Referans.en_yakin_sinif`).

## 4. Sonuç tablosu (Y4)

| Ölçüt | Y4–K1 (kimya11) | Y4–K2 (edebiyat12) | Y4–K3 (ingilizce9) |
|---|---|---|---|
| PDF sayfa sayısı | 333 | 268 | 162 |
| Dosya boyutu (MB, 2^20 bayt) | 47,3 | 20,9 | 144,4 |
| İncelenen sayfa | 332 | 267 | 152 |
| Okunamayan sayfa | 1 | 1 | 10 |
| Paragraf (TR / EN / karışık) | 7316 / 0 / 0 | 5213 / 4 / 0 | 506 / 3991 / 1 |
| Ham uyarı (gizliler dahil) | 979 | 561 | 29 |
| Varsayılan görünen bulgu (kayıt) | 117 | 351 | 29 |
| Benzersiz bulgu (a: metin+tür+sayfa) | 105 | 335 | 27 |
| Benzersiz bulgu (b: aynı sözcük kitapta bir kez) | 94 | 306 | 25 |
| Ana kategori: Yazım (adet / %) | 69 / %65,7 | 268 / %80,0 | 27 / %100,0 |
| Ana kategori: Noktalama (adet / %) | 18 / %17,1 | 49 / %14,6 | 0 / %0,0 |
| Ana kategori: Bilimsel içerik (adet / %) | - | - | - |
| Ana kategori: Pedagojik uygunluk (adet / %) | - | - | - |
| Ana kategori: Bilişsel yük ve uzunluk (adet / %) | 15 / %14,3 | 18 / %5,4 | 0 / %0,0 |
| Ana kategori: Bağlantılar (adet / %) | - | - | - |
| Ana kategori: Diğer (adet / %) | 3 / %2,9 | 0 / %0,0 | 0 / %0,0 |
| Katman: Önerili (adet / %) | 17 / %25,0 | 67 / %26,5 | 0 / %0,0 |
| Katman: İnceleme (adet / %) | 51 / %75,0 | 186 / %73,5 | 3 / %100,0 |
| 100 sayfada benzersiz bulgu (a) | 31,6 | 125,5 | 17,8 |
| 100 sayfada benzersiz bulgu (b) | 28,3 | 114,6 | 16,4 |
| Süre ortalaması (sn, 3 çalıştırma) | 51,3 | 60,9 | 13,7 |
| Sayfa başına süre (sn) | 0,154 | 0,227 | 0,084 |
| Tepe RAM (MB) | 270 | 271 | 334 |
| Teknik hata / kesinti | Yok | Yok | Yok |
| Ön değerlendirme: olası gerçek / yanlış alarm / belirsiz (kayıt) | 26 / 78 / 13 | 18 / 315 / 18 | 1 / 28 / 0 |
| Ön değerlendirme: aynısı benzersiz bulguda (a) | 25 / 67 / 13 | 16 / 301 / 18 | 1 / 26 / 0 |

**Okunamayan sayfalar:** K1: 5; K2: 5; K3: 6, 7, 26, 40, 54, 68, 82, 96, 110, 124 (metin katmanı olmayan görsel sayfalar; OCR kurulu değil).

**Dil dağılımı (paragraf):** K1: TR 7316, EN 0, karışık 0 (İngilizce+karışık paragraf oranı %0,0); K2: TR 5213, EN 4, karışık 0 (İngilizce+karışık paragraf oranı %0,1); K3: TR 506, EN 3991, karışık 1 (İngilizce+karışık paragraf oranı %88,8). K3'te kelime bazında İngilizce oranı %96,5 (kayıttaki `dil_ozeti`).
K3 İngilizce ağırlıklı kitap olduğu için (≥ %3) İngilizce paragraflar Türkçe yazım, okunabilirlik ve tutarlılık kriterlerine girmez; yalnızca İngilizce yazım çalışır. K1 ve K2'de İngilizce paragraf eşiğin altında olduğundan dil ayrımı yapılmaz (hepsi Türkçe sayılır).

### Tanımlar (yinelenen kayıtlar)

- **Ham uyarı:** kayıttaki tüm bulgular (gizli, düşük güvenli ve çıkarım türü dahil).
- **Görünür bulgu:** panelin varsayılan süzgecinde görünen kayıt (güven ≥ 0,5, `cikarim_sorunu`/`karakter_kaybi` türü değil; tutarlılık eşikten muaf).
- **(a) Benzersiz bulgu:** aynı *sorunlu metin* + aynı *tür* + aynı *sayfa* olan görünür kayıtlar tek sayılır (aynı paragrafta ya da aynı sayfadaki başka paragrafta tekrar eden kayıtlar). Ana kategori, katman ve 100 sayfa başına oranlar (a)'ya göre hesaplandı.
- **(b) Benzersiz bulgu:** aynı *tür* + aynı sorunlu metin (küçük harfe çevrilmiş) kitapta kaç sayfada geçerse geçsin bir kez sayılır (aynı kelimenin kitap boyunca tekrarı). (b) ≤ (a).
- **100 sayfada bulgu** = 100 × benzersiz bulgu ÷ incelenen sayfa; **incelenen sayfa** = PDF sayfa sayısı − okunamayan sayfa.
- Yinelenen kayıt sayısı = görünür kayıt − benzersiz: K1: (a) 12, (b) 23; K2: (a) 16, (b) 45; K3: (a) 2, (b) 4.

### Ana kategori eşlemesi (her bulgu tek kategoride)

| Ana kategori | Bulgu türleri |
|---|---|
| Yazım | bilinmeyen_kelime, ingilizce_yazim, tekrar (kelime tekrarı), sik_yanlis (ör. «herşey»), turkce_karakter |
| Noktalama | noktalama_oncesi_bosluk, noktalama_sonrasi_bosluk, kucuk_harfle_cumle, bosluklu_tire, nokta_eksik |
| Bilimsel içerik | «-» (kontrol yok) |
| Pedagojik uygunluk | «-» (kontrol yok) |
| Bilişsel yük ve uzunluk | sinif_ustu (okunabilirlik: uzun cümle / sınıf düzeyi üstü) |
| Bağlantılar | «-» (kontrol yok) |
| Diğer | tarih_celiskisi, sayisal_celiski (kitap içi tutarlılık) |

Katman yalnızca «bilinmeyen kelime» bulgularında tanımlıdır (önerili = düzeltme önerisi bulunan; inceleme = öneri yok, terim/özel ad olabilir). Diğer türlerde katman «-» olur ve katman yüzdelerinin paydasına girmez.

### Bulgu türü dağılımı (görünür kayıt / gizli kayıt)

| Bulgu türü | Kategori | K1 görünür | K2 görünür | K3 görünür | K1 gizli | K2 gizli | K3 gizli |
|---|---|---|---|---|---|---|---|
| Bilinmeyen kelime | Yazım | 73 | 267 | 3 | 731 | 180 | 0 |
| İngilizce yazım | Yazım | 0 | 0 | 26 | 0 | 0 | 0 |
| Kelime tekrarı | Yazım | 1 | 11 | 0 | 0 | 0 | 0 |
| Sık yapılan yanlış | Yazım | 0 | 6 | 0 | 0 | 0 | 0 |
| Karakter kaybı (gizli) | Yazım | 0 | 0 | 0 | 95 | 11 | 0 |
| Noktalama öncesi boşluk | Noktalama | 13 | 12 | 0 | 0 | 0 | 0 |
| Noktalama sonrası boşluk | Noktalama | 0 | 1 | 0 | 0 | 0 | 0 |
| Küçük harfle cümle | Noktalama | 10 | 22 | 0 | 0 | 0 | 0 |
| Nokta eksik | Noktalama | 0 | 14 | 0 | 0 | 0 | 0 |
| Sınıf düzeyinin üstünde | Bilişsel yük ve uzunluk | 15 | 18 | 0 | 23 | 18 | 0 |
| Olası metin çıkarma sorunu (gizli) | Bilişsel yük ve uzunluk | 0 | 0 | 0 | 13 | 1 | 0 |
| Sayısal çelişki | Diğer | 5 | 0 | 0 | 0 | 0 | 0 |

## 5. Süre ve kaynak kullanımı

Süre: analiz komutunun başlamasından (`is_akisi.kitabi_analiz_et`) sonuçların hazır olmasına kadar; dosya yükleme ve rapor indirme dahil değil. Zeyrek sözlüğünün ilk yüklenmesi (her çalıştırmada yeni süreç) süreye dahildir. Her kitap 3 kez, ayrı süreçte çalıştırıldı; bulgu sayıları 3 çalıştırmada aynı (belirlenimci).

| Kitap | Sayfa | Çal. 1 (sn) | Çal. 2 (sn) | Çal. 3 (sn) | Ortalama (sn) | Sayfa başına (sn) | Metin çıkarma | Yazım | Okunabilirlik | Tutarlılık | Tepe RAM (MB) | Hata |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Y4–K1 | 333 | 50,1 | 50,7 | 53,1 | 51,3 | 0,154 | 5,6 | 45,2 | 0,2 | 0,3 | 270 | Yok |
| Y4–K2 | 268 | 60,2 | 61,4 | 61,1 | 60,9 | 0,227 | 4,0 | 56,4 | 0,2 | 0,3 | 271 | Yok |
| Y4–K3 | 162 | 13,8 | 13,6 | 13,5 | 13,7 | 0,084 | 4,1 | 9,6 | 0,0 | 0,0 | 334 | Yok |

Aşama süreleri ortalama saniyedir. Tepe RAM, işlemin en yüksek çalışma kümesidir (Windows `PeakWorkingSetSize`). Yazım aşaması süreyi belirler (Zeyrek morfolojik çözümleme); K3'te Türkçe analiz atlandığı için yaklaşık 4 kat hızlıdır.

**Ölçüm notu (dürüstlük):** ilk toplu çalıştırmada K1'in 1. ve 2. koşusu, aynı anda çalışan birim testleriyle çakıştı (süre şişti); K1 üç kez temiz olarak yeniden çalıştırıldı ve tabloda yalnızca bu temiz koşular var. K2 ve K3 çakışmasız ölçüldü.

## 6. Kullanılan eşikler ve parametreler

Hepsi kodda sabit olarak tanımlıdır; bu sürümde hiçbiri bu karşılaştırma için değiştirilmedi. «Neden» sütunu kod yorumlarından ve `CLAUDE.md` kayıtlarından alınmıştır.

| Parametre | Değer | Dosya | Neden |
|---|---|---|---|
| BILINMEYEN_GUVEN | 0,5 | dkds/analiz/yazim.py | Sözlükte bulunmayan kelimenin varsayılan güveni; varsayılan panel süzgeci de 0,5 olduğundan görünür |
| KESIN_GUVEN | 0,9 | dkds/analiz/yazim.py | Kural tabanlı kesin hatalar (bağlaç tekrarı, boşluk kuralları) için yüksek güven |
| ALAN_TERIMI_EN_AZ_GECIS | 3 | dkds/analiz/yazim.py | Kitapta ≥ 3 kez geçen bilinmeyen kelime alan terimi sayılır (ökaryot 28 kez); 1-2 kez geçen gerçek hata olabilir |
| ALAN_TERIMI_GUVEN | 0,3 | dkds/analiz/yazim.py | Alan terimi adayının güveni; varsayılan süzgeçte gizlenir (sabit 0,55 eşik gerçek hataları da gizlediği için bırakıldı) |
| KOK_ONEKI_UZUNLUGU | 6 | dkds/analiz/yazim.py | Terim sayımı kök ailesi başınadır: ortak ilk 6 harf (ökaryot/ökaryotik) |
| LISTE_EN_AZ_OGE / LISTE_DIGER_OGE_ORANI | 3 / 0,5 | dkds/analiz/yazim.py | Terim kanıtı D: virgüllü listede öğelerin ≥ %50'si bilinmeyense terim listesi sayılır |
| KISA_ETIKET_EN_FAZLA_KELIME | 4 | dkds/analiz/yazim.py | ≤ 4 kelimelik paragrafta «?» / «!» öncesi boşluk bulgu değil (harita/tablo etiketi: «Elâzığ !») |
| ETIKET_EN_FAZLA_KELIME | 4 | dkds/analiz/yazim.py | «Cümle :» gibi iki nokta etiketi: iki noktadan önce en çok 4 kelime |
| KUCUK_HARF_SAYFA_ESIGI | 3 | dkds/analiz/yazim.py | Aynı sayfada ≥ 3 «küçük harfle cümle» bulgusu varsa (oyun/diyalog/sözlükçe sayfası) hepsi bulgu değil |
| NOKTA_EKSIK_GUVEN | 0,7 | dkds/analiz/yazim.py | «-mıştır/-maktadır + büyük harfli kelime» kuralı kesin değil; orta-yüksek güven |
| KARAKTER_KAYBI_GUVEN / BAGLAM | 0,3 / 0,2 | dkds/analiz/yazim.py | ş/ğ → s/g kaybı yazı tipi artığıdır (çıkarım sorunu); varsayılan süzgeçte gizli |
| YUKLEM_TEKRARI_GUVEN | 0,8 | dkds/analiz/yazim.py | Yüklem ekli sözcük tekrarı (ikilemeler bu ekleri taşımaz); altı kitapta 0 yanlış alarm |
| YUKLEM_EN_AZ_HARF / KOK | 5 / 3 | dkds/analiz/yazim.py | «adı», «kedi» gibi kısa sözcükler yüklem eki taşıyor sanılmasın; «çıtır çıtır» yanlış alarmı |
| KAPAK_SAYFASI / KAPAK_EN_AZ_KITAP_SAYFASI | 2 / 10 | dkds/analiz/yazim.py | 10 sayfadan uzun kitapta 1-2. sayfa (süslü başlık harfleri) yazımda denetlenmez |
| KUNYE_EN_AZ | 3 | dkds/analiz/yazim.py | ≥ 3 yazar-yıl künyeli sayfa kaynakça sayılır, yazım denetimi dışı |
| EN_FAZLA_DEGISIKLIK | 3 | dkds/analiz/yazim.py | Düzeltme önerisi için en çok 3 harf işlemi aranır (hız) |
| EN_KISA_KELIME / BASKIN_KAT | 4 / 3 | dkds/analiz/oneri.py | 4 harften kısa kelimeye öneri üretilmez; birden çok adayda kitapta ≥ 3 kat sık geçen seçilir |
| INCELENEN_TURLER (yazım) | govde, soru, liste | dkds/analiz/yazim.py | Başlık/etiket paragrafları denetlenmez (harita etiketleri, kutu başlıkları) |
| VARSAYILAN_EN_DUSUK_GUVEN | 0,5 | dkds/panel.py | Varsayılan görünürlük sınırı (≥ dahil); tutarlılık eşikten muaf (Çatalhöyük güveni 0,45) |
| EN_AZ_KELIME (okunabilirlik birimi) | 40 | dkds/analiz/okunabilirlik.py | 40 kelimeden kısa paragraflar komşu gövde paragraflarıyla birleştirilir; kısa metinde formüller güvenilmez |
| Referans sınırı (%10 dilimi) | sınıfa göre (9. sınıf: Ateşman %10 = 23,4) | dkds/analiz/referans.json | Birimin Ateşman puanı kendi sınıfındaki referans dağılımın %10 diliminin altındaysa bulgu; sabit eşik fen5'te birimlerin %88'ini işaretliyordu |
| OLCUM_SURUMU | 7 | dkds/analiz/okunabilirlik.py | Ölçüm kuralları değişince artar ve referans yeniden üretilir (test uyuşmazlığı yakalar) |
| ISARETSIZ_EN_AZ_KELIME | 4 | dkds/analiz/okunabilirlik.py | Cümle sonu işareti olmayan ≥ 4 kelimelik paragraf ölçüme girmez (kavram listesi, tablo hücresi) |
| TEKRAR_EN_AZ_KELIME / NEGATİF | 10 / 12 | dkds/analiz/okunabilirlik.py | Aynı kelime dizisi iki kez geçerse çıkarım şüphesi (kopya metin katmanı); 6-8 kelimede gerçek şablon cümleler yakalanıyordu; negatif Ateşman'da 12 |
| SOZLUK_EN_AZ_MADDE / FORM_EN_AZ_ALAN | 3 / 3 | dkds/analiz/okunabilirlik.py | Sözlükçe ve künye paragrafları ölçüm dışı |
| AD_LISTESI_ORANI / EN_AZ_KELIME | 0,75 / 12 | dkds/analiz/okunabilirlik.py | ≥ 12 kelime ve %75'i büyük harfli ise ad listesi (0,6 özel isim yoğun düzyazıyı da atlıyordu) |
| SORUNLU_METIN_EN_FAZLA | 240 | dkds/analiz/okunabilirlik.py | Bulguda gösterilen en çok karakter |
| GORELI_TOLERANS | 0,01 (%1) | dkds/analiz/sayilar.py | Sayısal olgularda 384.000 ~ 384.400 yuvarlama farkı çelişki değil |
| REFERANS_YILI | 2000 | dkds/analiz/tutarlilik.py | Kitabın kendi sayma kuralı («2000'li yıllarda olduğumuz düşünüldüğünde») |
| VARLIK_EN_FAZLA_UZAKLIK | 80 karakter | dkds/analiz/tutarlilik.py | Olgunun varlığı aynı cümledeki en yakın özel isim |
| EN_AZ_BAGLAM_BENZERLIGI | 0,1 (Jaccard) | dkds/analiz/tutarlilik.py | Aynı nicelik sayılmak için bağlam sözcükleri benzerliği; varlıksızda 0,25 ve ≥ 2 ortak kök |
| YONERGE_EN_COK_KELIME / BLOK_BITIREN_KELIME | 40 / 30 | dkds/analiz/tutarlilik.py | Alıştırma yönergesi ≤ 40 kelime; > 30 kelimelik gövde paragrafı anlatımdır, alıştırma bloğu biter |
| ANAFORA_GERI_CUMLE | 2 | dkds/analiz/tutarlilik.py | Zamirle başlayan cümlede varlık en çok 2 önceki cümleden alınır |
| VARLIK_KAYNAGI_CARPANI | cümle 1,0 / çoğul 0,9 / önceki 0,8 | dkds/analiz/tutarlilik.py | Varlığın nereden geldiğine göre bulgu güveni çarpılır |
| KITAP_EN_ESIGI | 0,03 (%3) | dkds/analiz/dil.py | Paragrafların < %3'ü İngilizceyse dil ayrımı yapılmaz (Türkçe kitaplar etkilenmez) |
| EN_AZ_KELIME / EN_AZ_ISLEV / EN_ISLEV_ORANI (dil) | 4 / 2 / 0,20 | dkds/analiz/dil.py | < 4 kelimelik birim dili belirsiz; İngilizce için ≥ 2 işlev sözcüğü ve ≥ %20 oranı |
| SAYFA_COGUNLUGU / KITAP_BASKIN_ORANI | 0,7 / 0,4 | dkds/analiz/dil.py | Sayfanın kesin paragraflarının ≥ %70'i İngilizceyse sayfa İngilizce; kitapta ≥ %40 ise dili belirsiz birim İngilizce |
| GUVEN (İngilizce yazım) | 0,6 | dkds/analiz/ingilizce_yazim.py | pyspellchecker sözlüğü sınırlı: Türkçe «bilinmeyen kelime»den biraz yüksek güven |
| EN_AZ_UZUNLUK / ATLAMA_GECIS (İngilizce) | 4 / 3 | dkds/analiz/ingilizce_yazim.py | < 4 harfli ve kitapta ≥ 3 kez geçen sözcük atlanır; büyük harfli sözcük özel ad/kısaltma |
| ANAGRAM_ESIGI / YONERGE_EN_FAZLA_KELIME | 3 / 30 | dkds/analiz/ingilizce_yazim.py | Alıştırma filtresi: karışık harf ve «correct the mistakes» yönergesi altındaki paragraflar denetlenmez |
| SATIR_BENZERLIGI / BLOK_BENZERLIGI / KUTU_ORTUSMESI | 0,85 / 0,8 / 0,7 | dkds/duzen.py | Kopya metin katmanı temizliği: art arda benzer satırlar ve aynı yerdeki benzer bloklar tek sayılır |
| TARANMIS_ESIK | 30 karakter | dkds/cikarim.py | Sayfada < 30 karakter ve görsel varsa taranmış sayfa (okunamayan) |

## 7. Bulguların ön değerlendirmesi (geliştirici kontrolü bekliyor)

Görünen **tüm** bulgular (K1 117, K2 351, K3 29 = 497 kayıt) tek tek okundu. Karar bulgunun bağlam cümlesi, kural bilgisi ve — 27 bulguda — PDF'in basılı sayfa görüntüsüyle (kırmızı kutulu) verildi; kalan kararlar **yalnızca metin bağlamına ve kurala** dayanır, sayfa görüntüsüyle tek tek doğrulanmadı. Bu nedenle hepsi **ön değerlendirme**dir ve «geliştirici kontrolü bekliyor». Karar sütunları `bulgular_3kitap.xlsx`'te.

| Kitap | Görünen kayıt | Olası gerçek hata | Olası yanlış alarm | Belirsiz | Ön doğruluk (gerçek / (gerçek+yanlış)) |
|---|---|---|---|---|---|
| K1 | 117 | 26 | 78 | 13 | %25,0 |
| K2 | 351 | 18 | 315 | 18 | %5,4 |
| K3 | 29 | 1 | 28 | 0 | %3,4 |

(Karar sayıları kayıt düzeyindedir; aynı sözcüğün tekrarları ayrı sayılır. Benzersiz (a) düzeyinde: K1 25/67/13; K2 16/301/18; K3 1/26/0 (gerçek/yanlış/belirsiz).)

### Yanlış alarmların nedene göre gruplanması (kayıt sayısı)

| Neden | K1 | K2 | K3 |
|---|---|---|---|
| Alan terimi / kimyasal ad / özel ad (sözlükte yok ama doğru) | 32 | 0 | 0 |
| Geçerli Türkçe sözcük, morfolojik çözümleyici tanımıyor | 11 | 0 | 0 |
| Yabancı (İngilizce/Latince) sözcük ya da dil tanıma sınırı | 1 | 15 | 3 |
| PDF metin çıkarma artığı (satır sonu parçası, ek ayrık, çizgi, indis, büyük baş harf) | 5 | 2 | 4 |
| Biçim: formül, tablo, şık, sözlükçe maddesi, boşluk doldurma çizgisi | 15 | 25 | 0 |
| Alıntı metin: eski imla, halk ağzı, şiir dili, Eski Türkçe yazıt | 0 | 242 | 0 |
| Kasıtlı/edebî tekrar ya da ikileme | 0 | 11 | 0 |
| Kısaltma / birim | 10 | 0 | 0 |
| Farklı madde/koşul için farklı değer | 4 | 0 | 0 |
| Konuşma/diyalog ya da eser adı sonrası küçük harf | 0 | 20 | 0 |
| Geçerli İngilizce sözcük / Britanya yazımı | 0 | 0 | 21 |

**Kitaplara göre başlıca bulgular:**

- **K1 (kimya11):** gerçek hata adayları basılı metinde de yanlış yazılmış (tedariğinin, şartarda, derşiminin, illişkin, çözleltisi, nörtalleşme, açıklanalabilir, cavaplayınız…) ve noktalama (virgül öncesi boşluk). Yanlış alarmların çoğu kimya terimi/bileşik adı (apolar, spatül, kloratın, taurin, siklohekzan…), formül/indis artığı («ki :», «derişimi .») ve pH ile başlayan cümlede «küçük harfle cümle».
- **K2 (edebiyat12):** «bilinmeyen kelime»nin ezici çoğunluğu alıntı metin dili (eski imla -meğe/-mağa, Osmanlıca, halk ağzı, Orhun yazıtı transkripsiyonu s.246-253); sözlükçe maddeleri («kadim : …») yüzünden noktalama ve küçük harfle cümle; şık satırlarında «nokta eksik»; boşluk doldurma çizgisi yüzünden «noktalama öncesi boşluk». Gerçek adaylar az: «herşey» (basılı sayfada bitişik; alıntıda özgün yazım olabilir), «söyleyebillirsiniz», «çoşkulu»; «büğünkü» (yazarın özgün yazımı olabilir) belirsiz.
- **K3 (ingilizce9):** 29 bulgunun 28'i yanlış alarm: tireyle bölünmüş sözcüklerin birleşmesi («yes-no» → yesno), büyük başlangıç harfi («School» → chool, görüntüyle doğrulandı), geçerli İngilizce sözcükler sözlükte yok (vlogger, smartphones, technoparks…). Tek olası gerçek hata s.40 «owoa» (fonetik tablo).

### Sayfa görüntüsüyle kontrol edilen bulgular

Kontrol edilenler (kitap, sayfa, bulgu): K1 s.103 «bağları»; K1 s.113 «nın»; K1 s.113 «şartarda»; K1 s.157 «derşimin»; K1 s.201 «derişimi»; K1 s.204 «illişkin»; K1 s.261 «nörtalleşme»; K1 s.265 «ki :»; K1 s.278 «çözleltisi»; K1 s.325 «iner»; K1 s.46 «tedari»; K2 s.123 «çoşkul»; K2 s.125 «Taşlıova»; K2 s.129 «sanatçılarla»; K2 s.161 «çalışır.Uz»; K2 s.204 «başı»; K2 s.221 «büğünkü»; K2 s.234 «Yazarın»; K2 s.256 «konuşmalara»; K2 s.48 «herşey»; K2 s.68 «nedenle»; K2 s.95 «söyleyebillirsiniz»; K3 s.102 «yesno»; K3 s.13 «owoa»; K3 s.14 «filmshowing»; K3 s.148 «wellpresentation»; K3 s.46 «chool».

## 8. Örnek sayfa görüntüleri (`ornek_sayfalar/`)

Her kitap için kırmızı kutulu sayfa görüntüleri (bulgunun paragrafı kırmızı çerçeveli, sorunlu sözcük vurgulu). K3'te yalnızca 1 olası gerçek hata bulunduğundan 5 değil 1 görüntü var.

- `K1_gercek_1_s46.png` — K1 s.46 «tedariğinin» (olası gerçek hata)
- `K1_gercek_2_s113.png` — K1 s.113 «şartarda» (olası gerçek hata)
- `K1_gercek_3_s157.png` — K1 s.157 «derşiminin» (olası gerçek hata)
- `K1_gercek_4_s204.png` — K1 s.204 «illişkin» (olası gerçek hata)
- `K1_gercek_5_s278.png` — K1 s.278 «çözleltisi» (olası gerçek hata)
- `K1_yanlis_alarm_1_s265.png` — K1 s.265 «ki :» (olası yanlış alarm)
- `K1_yanlis_alarm_2_s201.png` — K1 s.201 «derişimi .» (olası yanlış alarm)
- `K1_yanlis_alarm_3_s26.png` — K1 s.26 «taurin» (olası yanlış alarm)
- `K2_gercek_1_s48.png` — K2 s.48 «herşey» (olası gerçek hata)
- `K2_gercek_2_s95.png` — K2 s.95 «söyleyebillirsiniz» (olası gerçek hata)
- `K2_gercek_3_s123.png` — K2 s.123 «çoşkulu» (olası gerçek hata)
- `K2_gercek_4_s164.png` — K2 s.164 «herşey» (olası gerçek hata)
- `K2_gercek_5_s50.png` — K2 s.50 «Herşey» (olası gerçek hata)
- `K2_yanlis_alarm_1_s68.png` — K2 s.68 «nedenle ,» (olası yanlış alarm)
- `K2_yanlis_alarm_2_s16.png` — K2 s.16 «kadim :» (olası yanlış alarm)
- `K2_yanlis_alarm_3_s234.png` — K2 s.234 «Yazarın ,» (olası yanlış alarm)
- `K3_gercek_1_s13.png` — K3 s.13 «owoa» (olası gerçek hata)
- `K3_yanlis_alarm_1_s46.png` — K3 s.46 «chool» (olası yanlış alarm)
- `K3_yanlis_alarm_2_s102.png` — K3 s.102 «yesno» (olası yanlış alarm)
- `K3_yanlis_alarm_3_s14.png` — K3 s.14 «filmshowing» (olası yanlış alarm)

## 9. Birim testleri

- Toplam **592** test; sonuç: **tümü geçti (başarı oranı %100)**; süre 95,8 sn. Testler `unittest` ile yazılır; her modülün testi kendi dosyasındadır (`tests/`). Bu çalıştırmada yeni eklenenler: `sayfa_bulgulari` ve «Kitap seç» modu testleri.

## 10. Yapay hata testi (yapay hata duyarlılığı)

Yöntem: fen5, sosyalbilgiler5 ve turkce5'in çıkarılmış paragraflarının **kopyasına** sabit tohumla (2026) bilinen yerlere yapay hata yerleştirilir; sistem özgün ve değiştirilmiş metinde çalışır. Bu bir **duyarlılık (yerleştirilen hatanın bulunma oranı)** ölçümüdür; gerçek hataların recall'u değildir (gerçek hata dağılımı bilinmiyor). Ölçüm tarihi 2026-12-27, `python -m dkds degerlendir`.

| Kriter | Hata türü | Yerleştirilen | Bulunan | Görünür | Yapay hata duyarlılığı | Görünür oran |
|---|---|---|---|---|---|---|
| yazim | harf_silme | 36 | 35 | 33 | %97 | %92 |
| yazim | harf_degistirme | 36 | 34 | 33 | %94 | %92 |
| yazim | harf_yer_degistirme | 36 | 35 | 34 | %97 | %94 |
| yazim | kelime_tekrari | 36 | 7 | 7 | %19 | %19 |
| yazim | noktalama_oncesi_bosluk | 36 | 36 | 36 | %100 | %100 |
| yazim | kucuk_harfle_cumle | 36 | 36 | 36 | %100 | %100 |
| tutarlilik | celiski | 22 | 17 | 17 | %77 | %77 |
| okunabilirlik | uzun_cumle_tek | 24 | 16 | 14 | %67 | %58 |
| okunabilirlik | uzun_cumle_uclu | 24 | 14 | 11 | %58 | %46 |

Toplam: 286 yerleştirilen hatanın 230'i bulundu (%80,4). Yanlış alarm (değiştirilmiş metinde çıkıp özgünde olmayan, hiçbir yerleştirmeye denk gelmeyen bulgu): yazim 0 (özgün bulgu 112), tutarlilik 0 (özgün bulgu 1), okunabilirlik 0 (özgün bulgu 72). Tolerans içi değişikliklerden gelen bulgu: 0.

Sınırlar: yapay hatalar gerçek hata dağılımını temsil etmez; en çok kaçan türler kelime tekrarı (ikilemelerle ayırt edilemediği için bilinçli) ve okunabilirlikte çıkarım şüphesi/komşu birleşmesi; ayrıntı `CLAUDE.md` «Değerlendirme» bölümündedir. Kitap içi tutarlılık yerleştirmesinde cümle kitaptaki bir cümlenin kopyası olduğundan gerçek çelişkilerde duyarlılık daha düşük olabilir.

## 11. Gerçek kitaplarda doğrulama (elle işaretlenmiş 100 bulgu)

Sekiz kitaptan (fen3, fen5, fen7, biyoloji9, sosyalbilgiler5, turkce5, matematik5, ingilizce5; ingilizce5'te görünen bulgu olmadığından örnekleme 7 kitap girdi: biyoloji9, fen3, fen5, fen7, matematik5, sosyalbilgiler5, turkce5) varsayılan süzgeçte görünen bulgularından tohum 2026 ile tabakalı örneklem; bulgular PDF'in basılı sayfasıyla karşılaştırılarak elle işaretlendi (`cikti/dogrulama.json`, bu dosya üretim sırasında yalnızca okundu). Örneklem 100 bulgu, işaretlenen 100. Doğruluk (precision) = Gerçek / (Gerçek + Yanlış); «Emin değilim» paydaya girmez; aralıklar %95 Wilson.

| Küme | Gerçek | Yanlış | Emin değilim | Doğruluk | %95 Wilson aralığı |
|---|---|---|---|---|---|
| Genel | 27 | 68 | 5 | %28,4 | %20 – %38 |
| Önerili katman («bilinmeyen kelime», öneri var) | 4 | 6 | 0 | %40,0 | %17 – %69 |
| İnceleme katmanı («bilinmeyen kelime», öneri yok) | 6 | 43 | 1 | %12,2 | %6 – %24 |
| Öneri sunulan yazım bulguları | 7 | 13 | 0 | %35,0 | %18 – %57 |
| Kriter: Okunabilirlik | 13 | 11 | 4 | %54,2 | %35 – %72 |
| Kriter: Tutarlılık | 1 | 0 | 0 | %100,0 | %21 – %100 |
| Kriter: Yazım | 13 | 57 | 1 | %18,6 | %11 – %29 |

Yorum: genel doğruluk düşük (çoğu yanlış alarm «bilinmeyen kelime»den: Latince/alan terimleri, özel adlar, şekil etiketleri); önerili katman inceleme katmanından belirgin daha isabetli ama aralıklar geniştir (örneklem küçük; tutarlılıkta tek bulgu). Örneklem yazım ağırlıklıdır ve K1–K3'ü içermez.

## 12. Notlar ve sınırlar

- K1–K3 ölçümleri `veri/kimya11.pdf`, `veri/edebiyat12.pdf`, `veri/ingilizce9.pdf` dosyalarıyla yapıldı; PDF'ler git'e eklenmez. Aynı kitapların kullanıcı tarafından panelden yüklenmiş eski kayıtları `cikti/` içinde ayrıca duruyor (silinmedi); tablolardaki sayılar yeni kayıtlardandır.
- Ön değerlendirme tek kişinin (geliştirici + yapay zekâ) hızlı incelemesidir; basılı sayfa karşılaştırması yalnızca işaretli 27 bulguda yapıldı. Kalan kararlar için bağlam cümlesi okundu ama sayfa görüntüsü tek tek açılmadı; özellikle K2 «bilinmeyen kelime» (267) kararlarının çoğu alıntı/eski imla varsayımına dayanır.
- K1 ve K2'de kitap künyesindeki yayıncı/baskı bilgisi PDF'ten okunmuştur; K1 taslak baskıdır (matbaa adı boş).
- K3'te Türkçe kriterler çalışmadığı için «Bilişsel yük», «Diğer» kategorileri 0'dır; bu eksiklik değil tasarım kararıdır (İngilizce kitaba Türkçe Ateşman formülü uygulanmaz).
- Bu sürümde Bilimsel içerik, Pedagojik uygunluk ve Bağlantılar kontrolleri yoktur («-»).

## 13. Dosyalar

- `bulgular_3kitap.xlsx`: K1, K2, K3 sayfaları; tüm bulgular (gizliler dahil), sütunlar: Kitap kodu, Sayfa, Paragraf, Ana kategori, Bulgu türü, Katman, Sorunlu metin, Bağlam, Açıklama, Öneri, Güven, Görünür mü, Yinelenen mi, Ön değerlendirme, Gerekçe (+ Yanlış alarm nedeni, Durum).
- `ozet_3kitap.xlsx`: sonuç tablosu (Y4 sütunları), performans, ana kategori, bulgu türleri, yanlış alarm nedenleri, doğrulama, yapay hata testi.
- `on_degerlendirme.json`: görünen 497 kayıt için karar + gerekçe + durum.
- `ornek_sayfalar/`: kırmızı kutulu sayfa görüntüleri; `ekran/`: panel ekran görüntüleri.
- Komut: `python -m dkds sayfa_bulgulari <kitap> <sayfa listesi>` (ör. `python -m dkds sayfa_bulgulari kimya11 46 113 200-204`) belirtilen sayfalardaki tüm bulguları (gizliler dahil, görünür/gizli işaretli) listeler.
