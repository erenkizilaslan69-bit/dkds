## Doğrulama işaretleriyle karşılaştırma

İşaretli «bilinmeyen kelime» bulguları: 60 (kesin karar 59, «emin değilim» 1, LLM yanıtı alınamayan 0).

**Hepsi (iki katman)** (işaretli kesin karar: 59; gerçek 10, yanlış 49)

| | LLM: yazım hatası | LLM: hata değil (terim/özel ad/yabancı/eski) |
|---|---|---|
| Sen: gerçek hata | 5 (doğru yakalama) | 5 (**kaçırılan gerçek hata**) |
| Sen: yanlış alarm | 12 (LLM de hata dedi) | 37 (doğru: yanlış alarm elendi) |

Doğru sınıflandırma: 42/59 = %71 (%59–%81). 
Kesinlik şimdi: 10/59 = %17 (%9–%28). 
LLM «terim/hata değil» diyenleri gizleseydik: kesinlik 5/17 = %29 (%13–%53); gösterilen bulgu 59 → 17; kaybolan gerçek hata 5/10 (%50).

**İnceleme katmanı (önerisiz)** (işaretli kesin karar: 49; gerçek 6, yanlış 43)

| | LLM: yazım hatası | LLM: hata değil (terim/özel ad/yabancı/eski) |
|---|---|---|
| Sen: gerçek hata | 2 (doğru yakalama) | 4 (**kaçırılan gerçek hata**) |
| Sen: yanlış alarm | 10 (LLM de hata dedi) | 33 (doğru: yanlış alarm elendi) |

Doğru sınıflandırma: 35/49 = %71 (%58–%82). 
Kesinlik şimdi: 6/49 = %12 (%6–%24). 
LLM «terim/hata değil» diyenleri gizleseydik: kesinlik 2/12 = %17 (%5–%45); gösterilen bulgu 49 → 12; kaybolan gerçek hata 4/6 (%67).

**Önerili katman** (işaretli kesin karar: 10; gerçek 4, yanlış 6)

| | LLM: yazım hatası | LLM: hata değil (terim/özel ad/yabancı/eski) |
|---|---|---|
| Sen: gerçek hata | 3 (doğru yakalama) | 1 (**kaçırılan gerçek hata**) |
| Sen: yanlış alarm | 2 (LLM de hata dedi) | 4 (doğru: yanlış alarm elendi) |

Doğru sınıflandırma: 7/10 = %70 (%40–%89). 
Kesinlik şimdi: 4/10 = %40 (%17–%69). 
LLM «terim/hata değil» diyenleri gizleseydik: kesinlik 3/5 = %60 (%23–%88); gösterilen bulgu 10 → 5; kaybolan gerçek hata 1/4 (%25).

LLM sınıfı × senin işaretin (kesin kararlar):

| LLM sınıfı | gerçek | yanlış |
|---|---|---|
| eski yazım | 2 | 7 |
| geçerli terim | 3 | 16 |
| yabancı kelime | 0 | 14 |
| yazım hatası | 5 | 12 |

Kaçırılan gerçek hatalar (LLM «hata değil» dedi):

- sosyalbilgiler5 s.101 «tabloyı» → LLM: geçerli terim
- sosyalbilgiler5 s.79 «öğretmlerimiz» → LLM: geçerli terim
- biyoloji9 s.79 «kaburmasını» → LLM: eski yazım
- matematik5 s.113 «uygularak» → LLM: geçerli terim
- turkce5 s.131 «otlakmaktı» → LLM: eski yazım

LLM'in hata dediği ama senin yanlış alarm işaretlediklerin:

- sosyalbilgiler5 s.64 «inerisi» → LLM: «inyerisi»
- turkce5 s.27 «mle» → LLM: «anlamadığınız»
- turkce5 s.127 «görmeliyiz» → LLM: «»
- fen7 s.63 «nivtın» → LLM: «nivdının»
- fen7 s.71 «pılmıştır» → LLM: «yapılmıştır»
- biyoloji9 s.110 «dengesibaşka» → LLM: «dengesine_başka»
- turkce5 s.80 «bebekti» → LLM: «beykten»
- fen7 s.120 «tutmalısınız» → LLM: «tutmamalısınız»
- turkce5 s.104 «bağlılıktı» → LLM: «bağlılık»
- biyoloji9 s.104 «porlar» → LLM: «porlarda»
- sosyalbilgiler5 s.102 «ltu» → LLM: «kültürel»
- fen7 s.139 «durmalısınız» → LLM: «»

## Hatasız 30 paragraf

Paragraf: 30; en az bir «hata» bildirilen: **0** (%0, %0–%11); toplam bildirilen 0; yanıt alınamayan 0.


## Geçerli kelimeye dönüşen 20 yapay hata

Bulunan: **4/20** (%20, %8–%42); doğru düzeltmeyle: 3. Aynı paragraflarda ayrıca bildirilen başka (sahte) hata: 0.

| tür | önce → sonra | bulundu | LLM'in dediği |
|---|---|---|---|
| harf_silme | yerden → yeden | ❌ | — |
| harf_degistirme | sormuş → sopmuş | ❌ | — |
| harf_yer_degistirme | olduğunu → odluğunu | ❌ | — |
| harf_silme | karşı → kaşı | ❌ | — |
| harf_degistirme | yüzeyde → yüzerde | ❌ | — |
| harf_yer_degistirme | başka → başak | ❌ | — |
| harf_silme | destek → desek | ❌ | — |
| harf_degistirme | yapınız → yatınız | ✅ | yatınız→yatırınız |
| harf_yer_degistirme | açıklanır → açkılanır | ✅ | açkılanır→açıklanır |
| harf_silme | görevleri → grevleri | ❌ | — |
| harf_degistirme | hasırdan → hasırlan | ❌ | — |
| harf_yer_degistirme | sesli → selsi | ❌ | — |
| harf_silme | olduğu → oluğu | ❌ | — |
| harf_degistirme | panoda → pagoda | ❌ | — |
| harf_yer_degistirme | herkesin → hereksin | ✅ | hereksin→herkesin |
| harf_silme | önemli → öneli | ❌ | — |
| harf_degistirme | alırsanız → ahırsanız | ❌ | — |
| harf_yer_degistirme | metin → metni | ❌ | — |
| harf_silme | sarılması → sarılası | ✅ | sarılası→sarılması |
| harf_degistirme | konulur → konuşur | ❌ | — |

## Süre

- Model ilk yükleme (ısınma): 3.0 sn
- Ay paragrafı («saplanmıştır», fen5 s.35): 3.0 sn; bulunan: hiçbir şey
- Paragraf başına «Yapay zekâya sor» (50 istek): ortalama 4.6 sn, ortanca 3.1, en uzun 15.3
- Kelime başına görüş (60 istek): ortalama 3.4 sn, ortanca 3.3, en uzun 4.5

---

## Üç model karşılaştırması (27.12.2026)

Aynı istemler (`PROMPT_SURUMU` 5), aynı üç aşamalı `hata_ara`, aynı ölçüm betiği (`olcum.py`), aynı 60 işaretli bulgu, aynı 30 hatasız paragraf ve
aynı 20 yapay hata (tohum 2026); istemlerde test cümlesi/örnek sızıntısı yok. Yalnızca model değişti (`DKDS_LLM_MODEL` ortam değişkeni; varsayılan
model `qwen2.5:7b` olarak kaldı). Ham sonuçlar: `sonuc_qwen7b.json`, `sonuc_qwen14b.json`, `sonuc_gemma9b.json`; tablo `karsilastir.py` ile üretildi.
Donanım: RTX 4060 Laptop 8 GB; 7B ve 9B tamamen GPU'da, 14B (≈ 9 GB) kısmen CPU'ya taşıyor (en uzun yanıt bu yüzden 94 sn).

| Ölçüt | qwen2.5:7b | qwen2.5:14b | gemma2:9b |
|---|---|---|---|
| İşaretinle uyum (kesin karar) | 42/59 (%71) | 44/59 (%75) | 48/59 (%81) |
| Gerçek hatayı «hata» sayan | 5/10 | 6/10 | 8/10 |
| Elenen yanlış alarm | 37/49 | 38/49 | 40/49 |
| Hatasız 30 paragrafta sahte hata | 0/30 (%0) | 1/30 (%3) | 6/30 (%20) |
| Geçerli kelimeye dönüşen 20 hata | 4/20 (doğru düzeltme 3) | 8/20 (doğru düzeltme 8) | 7/20 (doğru düzeltme 5) |
| Ay paragrafı | bulunamadı (3.0 sn) | bulundu (16.3 sn) | bulunamadı (2.7 sn) |
| Soru başına ortalama süre (kelime / paragraf) | 3.4 / 4.6 sn | 7.9 / 15.9 sn | 4.0 / 6.7 sn |
| Soru başına ortanca / en uzun | 3.2 / 15 sn | 8.0 / 94 sn | 4.0 / 22 sn |
| Yanıtsız soru | 0 | 0 | 0 |

**Okuma:**
- **İşaretinle uyum / gerçek hatayı tanıma:** gemma2:9b en iyi (%81; 8/10 gerçek hatayı «hata» dedi, 49 yanlış alarmın 40'ını eledi). Ama bu 59 kesin
  kararlık küçük bir örneklem: %71 ile %81 arasındaki fark istatistiksel olarak ayırt edilemez (Wilson aralıkları ≈ ±%11 ve çakışıyor).
- **Hatasız paragrafta sahte hata:** gemma2:9b %20 (6/30; çoğu «tartışınız → tartışın» gibi emir kipi eki ve «kâğıt» yazımı); belirlenen %10 sınırının
  üstünde, yani **bu haliyle «Yapay zekâya sor» için uygun değil**. qwen2.5:14b 1/30 (%3, «duygunu → duygusu»), qwen2.5:7b 0/30 (%0).
- **Geçerli kelimeye dönüşen 20 hata:** 14B 8/20 (hepsi doğru düzeltmeyle), gemma 7/20 (5 doğru düzeltme), 7B 4/20 (3 doğru). Her model hâlâ yarıdan
  fazlasını kaçırıyor.
- **Ay paragrafı («saplanmıştır» → «saptanmıştır»):** yalnızca qwen2.5:14b buldu (16,3 sn).
- **Süre:** 7B ≈ 3-5 sn, gemma ≈ 4-7 sn, 14B ≈ 8-16 sn (GPU'ya sığmadığı için); 14B ile 60 bulguluk toplu görüş ≈ 8 dk sürer.
- **Karar için özet (karar sende, varsayılan değiştirilmedi):** sahte hata sınırını ve duyarlılığı birlikte düşününce qwen2.5:14b en dengeli
  (sahte hata %3, 8/20, Ay bulundu) ama 2-3 kat yavaş; qwen2.5:7b en hızlı ve en az sahte hata verir ama duyarlılığı düşük; gemma2:9b kelime
  görüşünde iyi ama hata aramada sahte hata sınırını aşıyor. Kelime görüşü (İnceleme katmanı) için gemma, hata arama için 14B/7B ayrı ayrı
  seçilebilir; bu ölçümde model başına tek koşu yapıldı, farklar küçük örneklemlerde gürültü payı taşır (hatasız 30, yapay hata 20).
