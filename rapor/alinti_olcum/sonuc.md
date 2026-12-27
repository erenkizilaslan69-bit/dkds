# Alıntı / eski metin katmanı (v2) – ölçüm sonuçları (27.12.2026)

**Ne yapıldı:** edebiyat kitabındaki yanlış alarmların çoğu bilerek özgün yazımla basılmış alıntılardan (Kül Tigin yazıtı, eski imla, ağız, şiir)
geldiği için, bu paragraflardaki YAZIM bulguları «Alıntı metin – özgün yazım olabilir» katmanına alınıyor: **silinmiyor, varsayılan görünümde en sonda**.
Dondurulmuş analiz DEĞİŞMEDİ (kayıt dosyaları, bulgu sayıları, test seti oranları aynı; katman panelde kayıt okunurken uygulanır;
`panel.varsayilan_gorunur_mu` değişmedi). Kural katmanı: `dkds/alinti.py` (0,08 sn / 5217 paragraf). Yapay zekâ adımı: kelime görüşü modeliyle
(gemma2:9b) «kitabın kendi anlatımı mı, eski metin/ağız/edebî alıntı mı?» (paragraf başına ≈ 5,6 sn).

**Kurallar:** (1) kaynak etiketi («Bilge Karasu, Kılavuz», «Kök Türk Yazıtları’ndan») ya da kutu başlığıyla («Yazarın/Şairin Biyografisi», «Bilgi Kutusu»,
«METİN BİTERKEN...») biten edebî metin bloğu; (2) paragraf sonunda parantezli kaynak; (3) yazıt transkripsiyonu (tengri͡, «(G 12)»); (4) -meğe/-mağa eki;
(5) büyük harfsiz noktalamasız dize akışı; (6) çok yüksek bilinmeyen kelime oranı (yalnızca aynı sayfada başka kanıt varsa); (7) «Metinde “…” cümlesinde» gibi
yönergede tırnaklı alıntı (bulgu düzeyinde). **Kapı:** katman yalnızca «Yazar, Eser» biçiminde ≥ 20 kaynak etiketi olan (edebî) kitaplarda çalışır;
edebiyat12'de 54, öbür on kitapta ≤ 2. `sik_yanlis` (herşey, birşey) bulguları muaftır.
**Yazı tipi kullanılmadı:** edebiyat12'de alıntılar da kitabın kendi metniyle aynı yazı tipinde (Montserrat Regular) basılmış; yalnızca bazı şiirler italik.
Girinti ve satır düzeni de çıkarılmış paragrafta yok (tek kutu); bu ipuçları kural olarak eklenemedi.

## Kurallar nasıl daraltıldı (yanlış tanıma denemeleri)

Geliştirme sırasında kurallar ilk önce kitap kapısı olmadan tüm kitaplarda denendi; diğer on kitapta ders kitabının KENDİ metni (ve gerçek yazım hataları) alıntı sayıldı. Her yanlış tanıma için kural daraltıldı:

| yanlış tanıma | örnek | çare |
|---|---|---|
| bölüm başlığı «kaynak etiketi» sanıldı | «Yağda Çözünen Vitaminler», «Afet Öncesinde», «Bilgi Kutusu» (sosyal5 s.102) | blok kuralı yalnızca edebî kitapta (≥ 20 «Yazar, Eser» etiketi) |
| terim yoğun paragraf «bilinmeyen oranı yüksek» | biyoloji9 enzim/vitamin, kimya11 formül paragrafları | tek başına kanıt değil; yalnızca aynı sayfada başka kural varsa |
| Latince tür adı parantezi kaynak sanıldı | «(Pinus burutiya, Kızılçam)» | yazar adının her sözcüğü büyük harfli olmalı |
| küçük harfli İngilizce sözlük girdisi «şiir» sanıldı | ingilizce9 «kung fu» | Türkçe harf (çğıöşü) şartı |
| çıkarım artığı «transkripsiyon» sanıldı | U+0308 («ö̈»: turkce5 s.27, sosyal5 s.102) | yalnızca tengri͡ yayı ve «(G n)» numaraları |
| soru içindeki öğrenci örnek metni alıntı sanıldı | sosyal5 s.46 «olmalısın» | tırnak kuralı yalnızca «metin»e gönderen soru/yönergede |
| bilinen sık yanlış (herşey) alıntıda | 5 gerçek işaretin 4'ü «herşey», alıntı bloklarında ya da alıntıya gönderen sorularda | `sik_yanlis` muaf (muafiyetsiz: gerçek hatadan 5/5'i alıntı sayılırdı) |

Daraltılmış hâlin sonucu aşağıda; öbür on kitapta kural katmanı **0** bulgu taşıdı.

## Ölçüm tabloları

edebiyat12 (K2): `dogrulama_3kitap.json` yalnızca okundu. 75 işaret: {'yanlis': 70, 'gercek': 5}; bunların 58'i YAZIM bulgusu (katman yalnızca yazım bulgularına uygulanır; 17 okunabilirlik «sınıf üstü» işareti kapsam dışı).

### 1. İşaretlerinle karşılaştırma (yazım bulguları)

| Yöntem | Yanlış alarmdan alıntı olarak tanınan | Gerçek hatadan yanlışlıkla alıntı sayılan |
|---|---|---|
| Yalnızca kural katmanı | 32/53 (%60) | 1/5 (%20) |
| Yalnızca yapay zekâ (gemma2:9b) | 16/53 (%30) | 0/5 (%0) |
| Kural + yapay zekâ | 32/53 (%60) | 1/5 (%20) |
| (Karşılaştırma) kural, `sik_yanlis` muafiyeti olmadan | 33/53 (%62) | 5/5 (%100) |

Tanınmayan yanlış alarmlar (kural + yapay zekâ), ve gerçek hata işaretlerinin durumu:

- yanlis · alıntı değil · s.25 p4 noktalama_oncesi_bosluk «işlek :» 
- yanlis · alıntı değil · s.28 p6 bilinmeyen_kelime «sözdağarımız» 
- yanlis · alıntı değil · s.45 p4 bilinmeyen_kelime «yorulunmuştur» 
- gercek · alıntı değil · s.48 p5 sik_yanlis «herşey» 
- gercek · alıntı değil · s.50 p16 sik_yanlis «Herşey» 
- gercek · alıntı değil · s.52 p7 sik_yanlis «herşey» 
- gercek · alıntı değil · s.52 p11 sik_yanlis «herşey» 
- yanlis · alıntı değil · s.72 p20 bilinmeyen_kelime «nızdan» 
- yanlis · alıntı değil · s.73 p9 bilinmeyen_kelime «never» 
- yanlis · alıntı değil · s.73 p9 bilinmeyen_kelime «shoes» 
- yanlis · alıntı değil · s.87 p1 noktalama_oncesi_bosluk «basmak :» 
- yanlis · alıntı değil · s.95 p4 bilinmeyen_kelime «söyleyebillirsiniz» 
- yanlis · alıntı değil · s.109 p12 bilinmeyen_kelime «poetikasını» 
- yanlis · alıntı değil · s.123 p4 bilinmeyen_kelime «çoşkulu» 
- yanlis · alıntı değil · s.137 p20 bilinmeyen_kelime «onyedi» 
- yanlis · alıntı değil · s.155 p3 bilinmeyen_kelime «bağırışıyorlar» 
- yanlis · alıntı değil · s.161 p10 noktalama_sonrasi_bosluk «çalışır.Uz» 
- yanlis · alıntı değil · s.163 p13 bilinmeyen_kelime «içeliği» 
- yanlis · alıntı değil · s.164 p18 sik_yanlis «herşey» 
- gercek · ALINTI · s.165 p2 bilinmeyen_kelime «onüç» ['blok']
- yanlis · alıntı değil · s.168 p11 tekrar «bir bir» 
- yanlis · alıntı değil · s.178 p9 noktalama_oncesi_bosluk «durumundaki ,» 
- yanlis · alıntı değil · s.196 p9 bilinmeyen_kelime «example» 
- yanlis · alıntı değil · s.229 p9 bilinmeyen_kelime «nesile» 
- yanlis · alıntı değil · s.237 p19 nokta_eksik «araçtır D» 
- yanlis · alıntı değil · s.256 p5 noktalama_oncesi_bosluk «konuşmalara ,» 

### 2. Geliştirici ön değerlendirmesiyle karşılaştırma (351 görünür bulgu; elle verilmiş tahmin, işaret değil)

| Ön değerlendirme | bulgu | kural alıntı dedi | kural + yapay zekâ alıntı dedi |
|---|---|---|---|
| belirsiz | 18 | 8 | 8 |
| olası gerçek hata | 17 | 0 | 0 |
| olası yanlış alarm / alinti | 233 | 167 | 180 |
| olası yanlış alarm / bicim | 25 | 2 | 2 |
| olası yanlış alarm / cikarim | 2 | 0 | 0 |
| olası yanlış alarm / diyalog | 20 | 8 | 8 |
| olası yanlış alarm / ikileme | 11 | 5 | 5 |
| olası yanlış alarm / yabanci | 15 | 3 | 3 |

### 3. Diğer 10 kitapta alıntı katmanına geçen yazım bulguları (varsayılan süzgeçte görünen)

| kitap | görünen yazım bulgusu | kural | kural + yapay zekâ | yapay zekânın işaretlediği paragraf / sorulan |
|---|---|---|---|---|
| biyoloji9 | 64 | 0 | 0 | 0 / 53 |
| fen3 | 11 | 0 | 1 | 1 / 6 |
| fen5 | 18 | 0 | 0 | 0 / 10 |
| fen7 | 22 | 0 | 0 | 0 / 15 |
| ingilizce5 | 0 | 0 | 0 | 0 / 0 |
| ingilizce9 | 29 | 0 | 0 | 0 / 1 |
| kimya11 | 97 | 0 | 0 | 0 / 63 |
| matematik5 | 7 | 0 | 0 | 0 / 6 |
| sosyalbilgiler5 | 27 | 0 | 0 | 0 / 18 |
| turkce5 | 36 | 0 | 0 | 0 / 28 |

Yapay zekânın «alıntı» dediği paragraflardaki bulgular (hepsi; ders kitabının kendi metni mi diye elle bakılacak):

- fen3 s.22 p5 [govde] «langıç» — 'n çevrem langıç gö' — YZ: eski imlal

### 4. Yapay zekâ adımı

355 paragraf soruldu; ortalama 5.6 sn, ortanca 5.3 sn, en uzun 12 sn.

edebiyat12'de sorulan 155 paragraf: kural alıntı & YZ alıntı 23, kural alıntı & YZ anlatım 53, kural alıntı değil & YZ alıntı 8, ikisi de değil 71.

## Yorum

- **Yanlış alarmın kaçı alıntı sayıldı:** 53 yazım yanlış alarmının **32'si (%60)** kuralla tanındı; yapay zekâ eklenince de 32 (yapay zekâ yalnız başına 16). Kalanların çoğu
  kitabın kendi metni ya da biçim bulgusu (sözlükçe «işlek :», kendi biyografi cümleleri, gerçek yazım hatası «söyleyebillirsiniz») ve doğru olarak alıntı sayılmadı;
  gerçekten alıntı olup kaçanlar: soruda tırnaklı ama «metin» sözcüksüz alıntılar (s.28, 45), tek paragraflık roman parçaları (s.137, 155) ve tırnaklı alıntı soruları (s.28, 45), İngilizce alıntı (s.73, 196), çıkarım artığı (s.72).
- **Gerçek hatalardan alıntı sayılan:** 5 işaretli gerçek yazım hatasının **1'i** («onüç», s.165: roman parçasının içinde; yazarın özgün yazımı olabilir). Kitabın kendi
  anlatımındaki hiçbir işaretli gerçek hata (ya da «olası gerçek hata» ön değerlendirmesi: 0/17) alıntı sayılmadı. Kitabın kendi sorusunda geçen «herşey» (s.52) ve
  özgün metinde geçen «herşey» muaf tutuldu; muafiyet olmasa 5/5 gerçek hata alıntı sayılırdı.
- **Yapay zekâ adımı değer katmadı:** işaretli bulgularda kural katmanından fazla yanlış alarm tanımadı (32 → 32). Kural alıntı sayıp yapay zekânın «anlatım» dediği 53 paragraf
  var (yapay zekâ blok biçimli düzyazı alıntılarda zayıf); kural kaçırıp yapay zekâ yakaladığı 8 paragraf gerçekten alıntı (şiirler, Orhun metni, «Bilir misiniz?» kutusu). Diğer 10
  kitapta sorulan 200 paragraftan yalnızca biri alıntı sayıldı: fen3 s.22 «langıç» (çıkarım artığı metin; yapay zekânın yanlış tanıması, 1 bulgu).
  Maliyet: edebiyat12'nin 155 paragrafı ≈ 15 dk. Yapay zekâ adımı isteğe bağlı kaldı (anahtar açıkken ayrı düğme).
- **Kısıtlar:** işaretler küçük (58 yazım işareti, 5 gerçek) ve tabakalı örneklemden geliyor: gerçek hata sayısı çok az olduğu için «gerçek hatadan alıntı sayılan» oranı %0-%60 arasında oynar.
  Kapı yüzünden Türkçe 5 gibi okuma metni içeren fen/sosyal/Türkçe kitaplarında katman çalışmaz; edebiyat dışı kitaplardaki alıntıları ayırmak için ayrı bir kapı ya da yapay zekâ gerekir.
