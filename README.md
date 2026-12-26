# DKDS – Ders Kitabı Denetim Sistemi

Ders kitaplarında içerik ve tutarlılık hatalarını PDF üzerinden otomatik olarak tespit eden sistem.
Tespit edilen her sorun, açıklamasıyla birlikte kitabın ilgili **sayfa ve paragrafında** gösterilir.

**Kurulum:** `DKDS_Kur.bat`, sonra `DKDS_Baslat.bat`. Teknik olmayan kullanıcılar için: [docs/Kullanim_Kilavuzu.md](docs/Kullanim_Kilavuzu.md).

## Değerlendirme kriterleri

| Kriter | Yöntem | Durum |
|---|---|---|
| Yazım ve dil hataları | Kural tabanlı + morfolojik analiz (zeyrek) | İlk sürüm |
| Yaş / sınıf seviyesine uygunluk | İstatistiksel (Ateşman, Bezirci-Yılmaz) | İlk sürüm (sınıf referansı) |
| Kitap içi bilgi tutarsızlığı | Kural tabanlı tarih ve birimli sayısal olgular (LLM sonra) | İlk sürüm (tarih + sayısal) |

## Mimari

```
PDF ─► Metin çıkarma ─► Temizleme ─► Analizörler ─► Bulgular ─► Arayüz / Rapor
       (sayfa, paragraf,             ├─ Yazım
        koordinat)                   ├─ Okunabilirlik
                                     └─ Tutarsızlık (LLM)
```

| Modül | Görevi |
|---|---|
| `dkds/models.py` | Ortak veri yapıları: `Blok`, `Paragraf`, `Bulgu`, `CikarimSonucu` |
| `dkds/cikarim.py` | PyMuPDF ile PDF okuma, taranmış sayfalarda OCR |
| `dkds/duzen.py` | Üst/alt bilgi temizliği, kopya (tekrarlı) metin katmanının temizlenmesi, bölünmüş paragrafların birleştirilmesi |
| `dkds/temizleme.py` | Satır sonu tirelemesi, ligatürler, bozuk kodlama tespiti |
| `dkds/siniflandirma.py` | Paragraf türü: `baslik`, `govde`, `soru`, `liste`, `etiket` (kural tabanlı) |
| `dkds/analiz/yazim.py` | Yazım analizörü: kesin kurallar, bilinmeyen kelime, Türkçe karakter kaybı ayrımı |
| `dkds/analiz/morfoloji.py` | zeyrek sarmalayıcısı: kelime geçerliliği, önbellek, zeyrek hata yaması |
| `dkds/analiz/okunabilirlik.py` | Okunabilirlik analizörü: cümle ayırma, Ateşman ve Bezirci-Yılmaz formülleri, sınıf referansıyla karşılaştırma |
| `dkds/analiz/tutarlilik.py` | Tutarlılık analizörü: tarih ve birimli sayısal olguları varlık + nicelik türü + bağlamla eşleştirip farklı sayfalardaki çelişkileri aday çelişki, emin olunamayanları belirsiz olarak raporlar |
| `dkds/analiz/sayilar.py` | Yazıyla sayılar ("yirmi dört"), sayı + birim ifadeleri (saat, km, °C, kg, N, %), ortak tabana çevirme |
| `dkds/meydan_okuma.py` | Canlı meydan okuma: tek paragrafı mevcut analizörlerle denetleme, rastgele hata yerleştirme ve skor |
| `dkds/rapor.py` | Kitap denetim raporu (PDF): kapak, özet, sayfa kırpıntılı bulgular, yöntem ve sınırlamalar; gömülü TTF yazı tipi |
| `dkds/degerlendirme.py` | Hata yerleştirilmiş test seti: tohumlu hata yerleştirme, duyarlılık ve yanlış alarm ölçümü |
| `dkds/is_akisi.py`, `dkds/panel.py`, `dkds/one_cikan.py`, `app.py` | Tam analiz iş akışı (CLI ve panel ortak), panelin Streamlit'ten bağımsız işlevleri (süzme, sayfa işaretleme, CSV/Excel), sunum için öne çıkan bulgular, Streamlit demo paneli |
| `dkds/analiz/referans.py`, `referans.json` | Sınıf başına okunabilirlik referansı: ortanca, %10 ve %90 dilimleri (3-9. sınıf kitaplarından) |

`duzen.py`, `temizleme.py` ve `siniflandirma.py` hiçbir PDF kütüphanesine bağlı değildir; böylece bağımsız olarak test edilebilirler.

## Kurulum (Windows)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Taranmış (görsel) PDF'ler için ayrıca [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) kurulmalı
ve kurulum sırasında **Turkish** dil paketi seçilmelidir. Tesseract yoksa sistem yine çalışır,
yalnızca taranmış sayfalar için uyarı verir.

## Kullanım

```powershell
python -m dkds veri\kitap.pdf
```

Çıktı `cikti\kitap.json` dosyasına yazılır:

```json
{
  "kaynak": "kitap.pdf",
  "sayfa_sayisi": 212,
  "paragraflar": [
    {"sayfa": 14, "paragraf": 2, "metin": "Fotosentez, bitkilerin ...", "konum": [56.7, 120.3, 538.6, 188.1], "ocr": false, "tur": "govde"}
  ],
  "uyarilar": ["Sayfa 3: taranmış görünüyor ancak OCR yapılamadı (...)"]
}
```

Yazım ve okunabilirlik analizi:

```powershell
python -m dkds analiz veri\kitap.pdf --sinif 5
```

`--sinif` (1-12) kitabın sınıf düzeyidir; verilirse okunabilirlik analizi de yapılır, verilmezse
yalnızca yazım analizi çalışır. Okunabilirlik analizi yalnızca gövde paragraflarını değerlendirir:
paragrafın Ateşman puanı, kitabın sınıfındaki referans dağılımın %10 diliminin altındaysa (yani o
sınıf kitaplarındaki paragrafların %90'ından daha zorsa) bulgu üretilir. Referans 3-9. sınıf
kitaplarından çıkarılmıştır (`dkds\analiz\referans.json`); bu aralığın dışındaki sınıflarda kitabın
kendi %10 dilimi kullanılır. Ateşman puanı 0'ın altındaki ya da aynı 10 kelimelik diziyi iki kez içeren
birimler okunabilirlik bulgusu sayılmaz; ölçüme katılmadan `cikarim_sorunu` türünde "olası metin çıkarma
sorunu" olarak ayrıca raporlanır. Ekranda ve JSON'daki `okunabilirlik_ozeti` bölümünde kitabın genel
Ateşman / Bezirci-Yılmaz puanı, kullanılan referans, puan dağılımı, işaretlenen oran ve en zor 10
paragraf yer alır.

Referansı yeniden üretmek (ölçüm kodu değiştiğinde ya da yeni kitap eklendiğinde):

```powershell
python -m dkds referans -k 3 veri\fen3.pdf -k 5 veri\fen5.pdf -k 5 veri\sosyalbilgiler5.pdf `
    -k 7 veri\fen7.pdf -k 9 veri\biyoloji9.pdf
```

Tutarlılık analizi (`--sinif` gerekmez) kitaptaki tarih ifadelerini ("MÖ 7500", "9 500 yıl önce") ve birimli
sayıları ("24 saatte", "-174 ⁰C", "384.000 km", "%71"; yazıyla sayılar dahil) bulur, ortak tabana çevirir
(tarihler "günümüzden kaç yıl önce", MÖ yıl + 2000) ve aynı varlık için farklı sayfalarda birbirini tutmayan
değerleri aday çelişki olarak bildirir; bulgu iki sayfayı birlikte gösterir (`ilgili_sayfa`). Gece/gündüz
sıcaklığı gibi farklı nicelikler karıştırılmaz; aynı nicelik olup olmadığından emin olunamayan çiftler aday
yapılmaz, JSON'daki `tutarlilik_belirsiz` listesine yazılır. Yaklaşık değerlerde yuvarlama toleransı tanınır.

Bulgular `cikti\kitap_bulgular.json` dosyasına yazılır; ekranda kriter, bulgu türü ve paragraf
türüne göre özet gösterilir. Her bulgu `Bulgu` formatındadır (sayfa, paragraf, kriter,
sorunlu_metin, aciklama, guven, oneri, konum, tur). `karakter_kaybi` türündeki bulgular yazım
hatası değil, olası metin çıkarma sorunudur (ör. dekoratif yazı tipi ş'yi s olarak kodlar).

## Demo nasıl başlatılır

Demo paneli Streamlit ile yazıldı (`app.py`, arayüz Türkçe). Kurulum bir kez yapılır (yukarıdaki "Kurulum"):

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
```

1. **Önceden hesaplanmış sonuçları üret** (altı kitap için yaklaşık 2-3 dakika; panel bu dosyaları anında açar).
   PDF'ler `veri\` klasöründe olmalı; sınıf dosya adından alınır (`fen5.pdf` → 5):

   ```powershell
   python -m dkds on_hesapla
   ```

   Sonuçlar `cikti\<kitap>_bulgular.json` dosyalarına yazılır (`cikti\` git'e eklenmez, her makinede bir kez üretilir).
2. **Paneli aç:** masaüstünden `DKDS_Baslat.bat` dosyasına çift tıkla (sanal ortamı etkinleştirir, `streamlit run app.py`
   çalıştırır, tarayıcı `http://localhost:8501` adresinde açılır) ya da:

   ```powershell
   streamlit run app.py
   ```

Panelde: soldan **hazır analiz** seçilir (anında açılır) ya da **yeni PDF yüklenip** sınıf seçilerek «Analiz et»e basılır
(ilerleme çubuğu gösterilir; büyük kitapta 20-60 saniye). **Özet** sekmesi kriter başına bulgu sayısını, Ateşman ve
Bezirci-Yılmaz puanını ve sınıf referansıyla karşılaştırmayı; **Bulgular** sekmesi süzülebilir bulgu tablosunu (kriter,
tür, en düşük güven; «olası metin çıkarma sorunu» türleri varsayılan olarak gizli) gösterir. Tablodan satır seçilince
sayfa görüntüsünde bulgu kırmızı kutuyla işaretlenir; tutarlılık bulgularında çelişen diğer sayfa yan yana açılır.
**Öne çıkan bulgular** sekmesi sunum için doğrulanmış örnekleri tek tıkla açar. Tablo CSV ya da Excel olarak indirilir.
Panel testleri: `python -m unittest tests.test_arayuz tests.test_panel` (Streamlit `AppTest`).

## Canlı meydan okuma (panel)

Panelde **🎯 Canlı Meydan Okuma** sekmesi: bir kitaptan rastgele uygun paragraf gelir («Başka paragraf getir», «Tarih/sayı
içeren paragraf» seçeneği), metin düzenlenir ve **Denetle** ile yalnızca bu metin saniyenin altında denetlenir (kitap yeniden
analiz edilmez). Yazım (kurallar + Zeyrek), okunabilirlik (Ateşman ve sınıf referansı) ve tutarlılık (metindeki tarih/sayı
kitabın geri kalanıyla karşılaştırılır: «Kitabın 21. sayfasında «1453» yazıyor; burada «1435».») sonuçları metin içinde renkli
vurgu ve bulgu kartları olarak gösterilir. **🎲 Rastgele hata yerleştir** paragrafa değerlendirme setindeki yerleştiricilerle 3-5
hata koyar ve «Yerleştirilen 5 hatadan 4 tanesi bulundu» tablosunu (bulunan yeşil, kaçan kırmızı) verir. Kitabın paragrafları ilk
seçimde PDF'ten okunup `cikti\<kitap>_meydan.json` önbelleğine yazılır. Mantık `dkds/meydan_okuma.py`.

## Denetim raporu (PDF)

```powershell
python -m dkds rapor veri\fen5.pdf --sinif 5
```

Kitabı analiz edip `cikti\fen5_rapor.pdf` dosyasını üretir (`--hazir`: `on_hesapla` ile hazırlanmış sonucu kullanır, analizi
yinelemez; `-o`: çıktı yolu). Rapor: kapak (kitap, sınıf, sayfa sayısı, tarih; «bulgular insan denetimi için öneridir» notu),
özet (kriter başına yüksek güvenli bulgu, Ateşman / Bezirci-Yılmaz puanı ve sınıf referansıyla karşılaştırma, tutarlılık
özeti), kriter başına bulgular (panelin varsayılan süzgeci: güven ≥ 0,5, tutarlılık aday çelişkileri güvenden bağımsız;
kriter başına en çok 50) ve her bulgu için kitap sayfasının kırmızı kutulu kırpıntısı (tutarlılıkta iki sayfa yan yana),
yöntem ve bilinen sınırlamalar. Türkçe harfler için sistemdeki bir TTF yazı tipi gömülür (Windows'ta Segoe UI / Arial,
Linux'ta DejaVu Sans; `DKDS_YAZI_TIPI` ortam değişkeniyle başka bir `.ttf` verilebilir). Panelde Özet sekmesinde
«PDF raporu hazırla» → «Raporu PDF olarak indir».

## Başarı ölçümü (hata yerleştirilmiş test seti)

```powershell
python -m dkds degerlendir
```

fen5, sosyalbilgiler5 ve turkce5'in çıkarılmış metninin kopyasına sabit tohumla bilinen hatalar yerleştirilir (harf silme /
değiştirme / yer değiştirme, kelime tekrarı, noktalamadan önce boşluk, küçük harfle cümle; kitaptaki bir olgunun %20 değiştirilmiş
kopyası; birleştirilmiş uzun cümleler) ve her hata türü için duyarlılık ile yeni yanlış alarm sayısı yazılır
(`cikti\degerlendirme.json`).

## Testler

```powershell
python -m unittest -v
```

## Yol haritası

- [x] **Hafta 2–3:** PDF'ten sayfa/paragraf bilgisiyle metin çıkarma ve temizleme
- [x] **Hafta 4–5:** Yazım ve dil hataları analizörü — ilk uçtan uca demo (ilk sürüm)
- [x] **Hafta 6–7:** Okunabilirlik / sınıf seviyesi analizörü (ilk sürüm; sınıf referansı 3-9. sınıfta sınıf başına 1-2 kitaptan)
- [ ] **Hafta 8–9:** Kitap içi bilgi tutarsızlığı analizörü (LLM)
- [ ] **Hafta 10–11:** Arayüz ve raporlama
- [x] **Hafta 12:** Değerlendirme (hata yerleştirilmiş test seti, `python -m dkds degerlendir`)
- [ ] **Hafta 13–14:** Sunum ve dokümantasyon
