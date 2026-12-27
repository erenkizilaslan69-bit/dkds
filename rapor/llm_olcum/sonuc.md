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
