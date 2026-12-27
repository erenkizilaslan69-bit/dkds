"""Yazım ve dil hatası analizörü (kriter 1).

Yalnızca gövde, soru ve liste paragraflarını inceler; başlık ve etiketler
(harita adları, tablo hücreleri) yanlış alarm üreteceği için atlanır.

Kesin kurallar (güven yüksek):
    noktalama_oncesi_bosluk   "kelime ,"        -> "kelime,"
    noktalama_sonrasi_bosluk  "ve,sonra"        -> "ve, sonra"
    tekrar                    "ve ve"           -> "ve"
    kucuk_harfle_cumle        ". bu cümle"      -> ". Bu cümle"
    sik_yanlis                "herkez"          -> "herkes"

Morfolojik denetim (güven orta):
    bilinmeyen_kelime         zeyrek'in çözümleyemediği kelime aday hatadır.
                              Özel isimler (büyük harfle başlayan), kısaltmalar,
                              TAMAMEN BÜYÜK HARFLİ kelimeler, sayılar ve birimler
                              denetlenmez.

Olası metin çıkarma sorunu (güven düşük, yazım hatası sayılmaz):
    karakter_kaybi            Kelime s->ş, g->ğ, i->ı, c->ç, o->ö, u->ü değişiklikleriyle
                              geçerli hale geliyorsa ("Günes" -> "Güneş") sorun büyük
                              olasılıkla yazımda değil PDF'in metin katmanındadır:
                              fen5.pdf s.56'da basılı sayfada "Güneş" yazar ama
                              dekoratif yazı tipi ş'yi s olarak kodlar.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from itertools import combinations

from ..models import Bulgu, Paragraf
from .ulusal_metin import ulusal_metinleri_ayikla
from .morfoloji import Morfoloji
from .oneri import oneri_bul

KRITER = "yazim"
INCELENEN_TURLER = {"govde", "soru", "liste"}

KESIN_GUVEN = 0.9
BILINMEYEN_GUVEN = 0.5
# Kitapta çok geçen bilinmeyen kelime yazım hatası değil alan terimi olasıdır ("ökaryot" 28 kez); 1-2 kez geçen
# ("öğretmlerimiz", "anektod") gerçek hata olabilir, güveni düşürülmez
ALAN_TERIMI_EN_AZ_GECIS = 3
ALAN_TERIMI_GUVEN = 0.3
KOK_ONEKI_UZUNLUGU = 6  # aynı aileden sayılmak için ortak ilk harf sayısı
# Terim kanıtları (kitapta 3 kezden az geçse de «bilinmeyen kelime» alan terimi sayılır; güven ALAN_TERIMI_GUVEN):
#   A tanım kalıbı ("grana diye adlandırılır", "hif adı verilen", "Buz satrancı da denilen curling")
#   B PDF'te kısa kalın/italik öbek (Latince tür adı "Pinus pinea"; yazi_bilgisi.py)
#   C aynı sayfadaki şekil/görsel etiketinde geçiyor ("Grana")
#   D virgülle sıralanmış listede öğelerin en az yarısı bilinmeyen/terim ("ksantofil, beta-karoten, lutein, likopen")
LISTE_EN_AZ_OGE = 3
LISTE_DIGER_OGE_ORANI = 0.5
_TANIM_SONRA = (r"(?:(?:diye |olarak |adıyla )?(?:adlandırıl(?:ır|an|maktadır|mıştır)|isimlendiril(?:ir|en)|anıl(?:ır|an)|"
                r"tanımlan(?:ır|an))|(?:olarak |diye )?bilin(?:ir|en|mektedir)|adı\s+veril(?:ir|en|mektedir|miştir|miş)|"
                r"den(?:ir|il(?:ir|en|mektedir|miştir|miş)|en|mektedir|miş))\b")
_TANIM_ONCE = (r"(?:(?:olarak |diye )?(?:bilinen|adlandırılan|isimlendirilen)|adı\s+verilen|denilen|denen)")
# Bu başlıklardan sonraki paragraflar (kaynak listesi: yabancı yazar ve başlıklar) yazım denetiminden çıkarılır
# Başlıkta yazı tipi artığı olabilir ("KAYNAKÇA�", matematik5 s.169)
_KAYNAKCA_BASLIGI = re.compile(r"^\W*kaynak(?:ça|lar)\W*$")
# Yazar-yıl biçimli kaynak künyesi: "Aktaş, M. (2013). ..."; başlığı tanınmayan sayfada da kaynakça sayılır
_KUNYE = re.compile(r"^[^()]{2,90}\(\d{4}[a-z]?\)\.")
KUNYE_EN_AZ = 3
# Kapak ve iç kapak (sayfa 1-2): süslü başlık yazı tipi harfleri ayrı kutulara böler ("Mate atematik matik")
KAPAK_SAYFASI = 2
KAPAK_EN_AZ_KITAP_SAYFASI = 10  # kısa belgelerde (örnek PDF, tek sayfalık metin) ilk sayfalar kapak sayılmaz
# Geometri gösterimi artığı: ⊥ // ∠ simgeleri, "m ( )" açı ölçüsü, yay/üst çizgi işaretinin "\\\\" artığı, art arda virgüller
_GOSTERIM_ARTIGI = re.compile(r"[⊥∥∠△⌒]|\\\\|(?:\s*,){2,}\s|\)\s*m\s*\(|\bm\s*\(\s*\)")
# Sözlük maddesi harf başlığı: "- B - birimkare: ..."
_SOZLUK_HARF_BASLIGI = re.compile(r"^\s*-\s*[A-ZÇĞİÖŞÜ]\s*$")
KISA_ETIKET_EN_FAZLA_KELIME = 4  # "5. Dağ ?" (boş tablo hücresi), "İL MERKEZİ Elâzığ !" (harita simgesi)
NOKTA_EKSIK_GUVEN = 0.7
KARAKTER_KAYBI_GUVEN = 0.3
KARAKTER_KAYBI_BAGLAM_GUVEN = 0.2

# Metin katmanında Türkçe harfin yerine geçebilen ASCII harf -> Türkçe harf
TURKCE_KARSILIK = {"s": "ş", "g": "ğ", "i": "ı", "c": "ç", "o": "ö", "u": "ü"}
EN_FAZLA_DEGISIKLIK = 3  # "Düsünsene" için 2 değişiklik yeterli; 3 hızı korur

# Sözlükte olmayan ama metinlerde geçen ölçü birimleri ve kısaltmalar
BIRIMLER = {"m", "km", "cm", "mm", "kg", "mg", "ml", "sn", "dk", "kcal", "cal", "lt", "gr", "ms", "mö"}

# Türk Dil Kurumunun "sık yapılan yanlışlar" listesinden seçilmiş örnekler.
# Anahtarlar küçük harfle yazılır; iki kelimelik yanlışlar da olabilir.
SIK_YANLISLAR = {
    "herkez": "herkes",
    "yanlız": "yalnız",
    "yalnış": "yanlış",
    "birşey": "bir şey",
    "herşey": "her şey",
    "hiçbirşey": "hiçbir şey",
    "birsürü": "bir sürü",
    "hergün": "her gün",
    "herzaman": "her zaman",
    "birgün": "bir gün",
    "pekçok": "pek çok",
    "yada": "ya da",
    "orjinal": "orijinal",
    "laboratuar": "laboratuvar",
    "eşortman": "eşofman",
    "süpriz": "sürpriz",
    "mütevazi": "mütevazı",
    "traş": "tıraş",
    "deyil": "değil",
    "egzos": "egzoz",
    "entellektüel": "entelektüel",
    "bir çok": "birçok",
    "bir kaç": "birkaç",
    "hiç bir": "hiçbir",
    "her hangi": "herhangi",
}

# Art arda yazılması hiçbir zaman doğru olmayan kelimeler. "yavaş yavaş",
# "kat kat", "tek tek" gibi ikilemeler doğru olduğu için tekrar kuralı yalnızca
# bağlaç, edat ve zamirlere uygulanır.
TEKRARLANAMAZ = {
    "ve", "ile", "veya", "ya", "ama", "fakat", "ancak", "çünkü", "ki", "de", "da",
    "için", "gibi", "kadar", "göre", "bu", "şu", "o", "bir", "her", "en", "daha",
    "ben", "sen", "biz", "siz", "onlar", "olan", "olarak",
}

# Ardından küçük harf gelebilen kısaltmalar: "vb. araçlar", "örn. hücre"
# Yüklem eki taşıyan sözcüğün art arda tekrarı yazım hatasıdır ("tutulmalıdır tutulmalıdır"); ikilemeler ("yavaş
# yavaş", "koşa koşa", "kıpır kıpır") yalın kök, zarf-fiil ya da yansıma sözcüktür ve bu ekleri taşımaz.
# Ekler: -dır/-tır (bildirme), -mış, -yor, -acak/-ecek, -dı/-tı (geçmiş), -malı/-meli; ardından kişi/çokluk eki olabilir.
_YUKLEM_EKI = re.compile(
    r"(?:[dt][ıiuü]r|m[ıiuü]ş|[ıiuü]?yor|[ae]c[ae][kğ]|[dt][ıiuü]|m[ae]l[ıi])"
    r"(?:[ıiuü]?m|s[ıiuü]n|[ıiuü]?z|s[ıiuü]n[ıiuü]z|[ıiuü]n[ıiuü]z|l[ae]r|n|k|[dt][ıiuü]r|l[ae]rd[ıi]r)?$"
)
YUKLEM_EN_AZ_HARF = 5  # "adı", "kedi" gibi kısa sözcükler yüklem eki taşıyor sanılmasın
YUKLEM_EN_AZ_KOK = 3
YUKLEM_TEKRARI_GUVEN = 0.8


def yuklem_ekli_mi(sozcuk: str) -> bool:
    """Küçük harfli sözcük bir yüklem ekiyle bitiyor mu (-dır, -mış, -yor, -acak, -dı, -malı...)?"""
    # ekten önce kök kalmalı (en az 2 harf: "olacak", "gidiyor"); -dır/-tır ekinde en az 3 harf: yansıma
    # ikilemeleri ("çıtır çıtır") bu eke benzer biter
    m = _YUKLEM_EKI.search(sozcuk)
    if len(sozcuk) < YUKLEM_EN_AZ_HARF or m is None:
        return False
    bildirme = re.match(r"[dt][ıiuü]r", sozcuk[m.start():]) is not None
    return m.start() >= (YUKLEM_EN_AZ_KOK if bildirme else 2)


KISALTMALAR = {"vb", "vs", "örn", "bkz", "yy", "vd", "s", "sf", "no", "nu", "çev", "haz", "yay", "der"}

_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w.-]+\.(?:gov|com|org|edu|net|tr)\b\S*", re.IGNORECASE)
_NOKTALAMA_ONCESI = re.compile(r"(\w+)(\s+)([,;:!?]|\.(?!\.))")
_NOKTALAMA_SONRASI = re.compile(r"([^\W\d_]+)([,;:!?])([^\W\d_]+)")
_NOKTA_SONRASI = re.compile(r"([a-zçğıöşü]{2,})\.([A-ZÇĞİÖŞÜ][a-zçğıöşü])")
_TEKRAR = re.compile(r"\b(\w+)\s+(\1)\b", re.IGNORECASE)
_KUCUK_HARFLE_CUMLE = re.compile(r"(\S*)([.!?])\s+([a-zçğıöşüâîû]\w*)")
# Nokta eksik: yüklemden hemen sonra, arada noktalama olmadan büyük harfle başlayan sıradan bir kelime
_YUKLEM_VE_BUYUK_HARF = re.compile(
    r"(?<![\w'’´-])([a-zçğıöşüâîû]{4,})[ \t\n]+(?=([A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]*)(?![\w'’´-]))")
# Yanlış yazılsa da yüklem olduğu kesin olan bileşik ekler ("yapmışdır", "bulunmaktadır")
_KESIN_YUKLEM = re.compile(r"..(?:m[ıiuü]ş[dt][ıiuü]r|m[ae]kt[ae]d[ıi]r)$")
_BILDIRME_EKI = re.compile(r"[dt][ıiuü]r$")
_ROMA_RAKAMI = re.compile(r"[IVXLC]+")
# Sözlükçe maddesi: küçük harfli madde başı (en fazla üç kelime) ve hemen ardından ":"
_SOZLUK_MADDESI = re.compile(r"(?:\s+[^\s.:;!?]+){0,2}:")
_FORM_ETIKETI = re.compile(r"[^\W\d_]+\s+:")
# "Cümle :", "ham madde : tanım", "Belirlenmesi :" - iki nokta öncesinde boşluk bırakan (Fransız usulü) etiket/tanım yazımı:
# iki noktadan önceki tümce parçası en çok bu kadar kelimeyse etikettir, bulgu değildir
ETIKET_EN_FAZLA_KELIME = 4
_TUMCE_BASI = re.compile(r"(?:^|[.!?]\s+|\n)([^.!?\n]*)$")
# Konuşma bildirimi: "Siz anlatınız! dedim.", "…dersiniz? diye sorduğum zaman" (! ve ? sonrası küçük harf doğru)
_KONUSMA_FIILI = ("ded", "diye", "diyo", "sord", "söyled", "bağırd", "haykırd", "fısıldad", "cevap", "karşılık")
# Aynı sayfada bu kadar «küçük harfle cümle» bulgusu varsa sayfa özeldir (oyun/diyalog metni, sözlükçe, tablo) ve hiçbiri bulgu değildir
KUCUK_HARF_SAYFA_ESIGI = 3
# Kelime: harflerden oluşur, kesme işareti ve kısa çizgiyle bağlanmış parçaları olabilir
# ("Dünya’nın", "e-içerik"). Rakama veya kesme işaretine bitişik başlayan parçalar
# ("10’uncu" içindeki "uncu") kelime sayılmaz.
_KELIME = re.compile(r"(?<![\w'’´-])[^\W\d_]+(?:[-'’´‘][^\W\d_]+)*(?![\w'’´‘])")
# Kesme işareti yerine kullanılan karakterler. sosyalbilgiler5.pdf: "New York´taki", "TBMM‘nin"
_KESME = re.compile(r"['’´‘]")
# Satır sonu tirelemesinde tireden önce boşluk: "hedefle - mektedir" (fen5.pdf s.31)
_BOSLUKLU_TIRE = re.compile(r"([^\W\d_]+) - ([a-zçğıöşü][^\W\d_]*)")
_TIRNAK = "\"”’'"
_ACIKLAMA_PARANTEZI = re.compile(r"\s*\([a-zçğıöşüâîû]")


def _sik_yanlis_deseni() -> re.Pattern:
    secenekler = sorted(SIK_YANLISLAR, key=len, reverse=True)  # önce uzun ifadeler
    return re.compile(r"\b(" + "|".join(re.escape(s).replace(r"\ ", r"\s+") for s in secenekler) + r")\b",
                      re.IGNORECASE)


_SIK_YANLIS = _sik_yanlis_deseni()


def _kucuk(metin: str) -> str:
    """Türkçeye uygun küçük harfe çevirme ("I" -> "ı", "İ" -> "i")."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def _denetlenecek_parcalar(kelime: str) -> list[str]:
    """Bir kelimenin morfolojik olarak denetlenecek parçaları (küçük harfle).

    Boş liste dönerse kelime denetlenmez:
      - Büyük harf içeren kelimeler: özel isim ("Hattuşa"), kısaltma ("MÖ", "pH")
        veya TAMAMEN BÜYÜK HARFLİ yazı. Büyük harfli yazıda sosyalbilgiler5.pdf'te
        İ harfi metin katmanında I olarak geliyor ("ÖĞRENELIM"); denetlemek yanlış
        alarm üretir.
      - Kesme işaretinden sonraki ek ("km’dir" -> "km") ayrıca denetlenmez.
      - İki harfli parçalar ve birimler ("km", "kcal").
    Kısa çizgiyle bağlı kelimelerin ("e-içerik") her parçası ayrı denetlenir.
    """
    if any(k.isupper() for k in kelime):
        return []
    govde = _KESME.split(kelime)[0]
    return [p for p in govde.split("-") if len(p) > 2 and p not in BIRIMLER]


def _denetim_disi_mi(metin: str, m: re.Match) -> bool:
    """Küçük harfli kelime bağlamı yüzünden morfolojik denetimden muaf mı?

      - Küçük harfle başlayan bir parantezin hemen önünde ya da içinde: yabancı kelimenin
        okunuşu veya bir terimin açıklaması verilir: "curling (körling)", "plov (pılov)",
        "karum (pazar yeri)". "(Görsel 2.38)" gibi atıflar bu kuralı tetiklemez; yoksa
        atıftan önceki sıradan kelimeler denetlenmezdi.
      - İki büyük harfli kelimenin arasında: özel ismin parçasıdır ("Antonie van
        Leeuwenhoek", "Leonardo da Vinci").
      - Kelimeye bitişik kapanış tırnağından sonra: tırnak içindeki söze gelen ek
        kesmeyle ayrılmaz ("Fethiye"nin; TDK kuralı).
    """
    once, sonra = metin[: m.start()], metin[m.end():]
    if _ACIKLAMA_PARANTEZI.match(sonra):
        return True  # kelimenin hemen ardından "(körling)"
    acik = once.rfind("(")
    if acik > once.rfind(")") and metin[acik + 1: acik + 2].islower():
        return True  # kelime "(pazar yeri)" gibi küçük harfle başlayan parantezin içinde
    onceki = once.split()[-1:] or [""]
    sonraki = sonra.split()[:1] or [""]
    if onceki[0][:1].isupper() and sonraki[0][:1].isupper():
        return True
    return len(once) >= 2 and once[-1] in _TIRNAK and once[-2].isalnum()


def turkce_karakterli_bicimler(kelime: str) -> Iterator[str]:
    """Kelimedeki s, g, i, c, o, u harflerinin Türkçe karşılıklarıyla değiştirildiği bicimler.

    Önce tek harfi değişmiş bicimler, sonra iki, en fazla EN_FAZLA_DEGISIKLIK:
        "günes" -> "güneş", ...
    """
    yerler = [i for i, k in enumerate(kelime) if k in TURKCE_KARSILIK]
    for adet in range(1, min(len(yerler), EN_FAZLA_DEGISIKLIK) + 1):
        for secilen in combinations(yerler, adet):
            harfler = list(kelime)
            for i in secilen:
                harfler[i] = TURKCE_KARSILIK[harfler[i]]
            yield "".join(harfler)


def _kelimeler(metin: str) -> list[str]:
    """Metindeki kelimeler, küçük harfle ve kesme işaretinden sonraki ek atılarak ("Güneş’in" -> "güneş")."""
    return [_kucuk(_KESME.split(m.group())[0]) for m in _KELIME.finditer(metin)]


def denetlenen_paragraflar(paragraflar: Iterable[Paragraf]) -> list[Paragraf]:
    """Yazım denetimine giren paragraflar: incelenen türler (gövde, soru, liste), ulusal metin sayfaları ve
    kaynakça dışında kalanlar.

    "KAYNAKÇA"/"KAYNAKLAR" başlığı kaynak listesini açar; sonraki başlık ya da etiket (ama "Görsel ve genel ağ
    kaynakçası" gibi kaynakçaya ait olanlar değil) kapatır."""
    sonuc = []
    kaynakcada = False
    paragraflar = list(ulusal_metinleri_ayikla(paragraflar))
    if max((p.sayfa for p in paragraflar), default=0) > KAPAK_EN_AZ_KITAP_SAYFASI:
        paragraflar = [p for p in paragraflar if p.sayfa > KAPAK_SAYFASI]
    kunyeli = _kunye_sayfalari(paragraflar)
    for p in paragraflar:
        if p.sayfa in kunyeli and _KUNYE.match(p.metin.strip()):
            continue
        if p.tur in ("baslik", "etiket"):
            kucuk = _kucuk(p.metin)
            if _KAYNAKCA_BASLIGI.match(kucuk):
                kaynakcada = True
            elif "kaynakça" not in kucuk:
                kaynakcada = False
        if not kaynakcada and p.tur in INCELENEN_TURLER:
            sonuc.append(p)
    return sonuc


def _kunye_sayfalari(paragraflar: Iterable[Paragraf]) -> set[int]:
    sayac: Counter[int] = Counter(p.sayfa for p in paragraflar if p.tur == "govde" and _KUNYE.match(p.metin.strip()))
    return {sayfa for sayfa, n in sayac.items() if n >= KUNYE_EN_AZ}


class YazimAnalizoru:
    def __init__(self, morfoloji: Morfoloji | None = None, sozluk_denetimi: bool = True) -> None:
        """sozluk_denetimi=False ise yalnızca kesin kurallar uygulanır (zeyrek yüklenmez)."""
        if sozluk_denetimi and morfoloji is None:
            morfoloji = Morfoloji()
        self.morfoloji = morfoloji if sozluk_denetimi else None
        self._turkce_bicim: dict[str, str | None] = {}  # kelime -> geçerli Türkçe karakterli biçimi
        self._kitap_kelimeleri: Counter[str] = Counter()
        # sayfa -> kalın/italik kelimeler (CikarimSonucu.vurgulu_kelimeler); boşsa B kuralı çalışmaz
        self.vurgulu_kelimeler: dict[int, set[str]] = {}
        # sayfa -> metin katmanında boşluksuz ama sayfada ayrık görünen öbekler (CikarimSonucu.noktalama_bosluklari)
        self.noktalama_bosluklari: dict[int, set[str]] = {}
        self._paragraf_metinleri: dict[tuple[int, int], str] = {}
        self._etiket_kelimeleri: dict[int, Counter[str]] = {}

    def analiz_et(self, paragraflar: Iterable[Paragraf], ilerleme=None) -> list[Bulgu]:
        """`ilerleme(oran)`: isteğe bağlı, yaklaşık her 100 paragrafta (0-1) çağrılır."""
        # İstiklal Marşı, Gençliğe Hitabe, Öğrenci Andı sayfaları denetlenmez (arkaik sözcükler: serhaddim, vecd, hürriyyet)
        paragraflar = ulusal_metinleri_ayikla(paragraflar)
        # Kitaptaki kelime sıklıkları: "yasamın" gibi geçerli görünen ama karakter
        # kaybına uğramış kelimeleri ayırt etmek için kullanılır.
        self._kitap_kelimeleri = Counter(k for p in paragraflar for k in _kelimeler(p.metin))
        self._paragraf_metinleri = {(p.sayfa, p.paragraf): p.metin for p in paragraflar}
        self._etiket_kelimeleri = {}
        for p in paragraflar:
            if p.tur == "etiket":
                self._etiket_kelimeleri.setdefault(p.sayfa, Counter()).update(_kelimeler(p.metin))
        bulgular: list[Bulgu] = []
        denetlenenler = list(denetlenen_paragraflar(paragraflar))
        for i, p in enumerate(denetlenenler):
            if ilerleme and i % 100 == 0:
                ilerleme(i / len(denetlenenler))
            bulgular.extend(self.paragraf_incele(p))
        self._alan_terimlerini_isaretle(bulgular)
        self._oneri_ekle(bulgular)
        # Aynı sayfada çok sayıda küçük harfle başlayan cümle: oyun/diyalog metni, sözlükçe ya da tablo; sayfa özeldir
        sayfa_sayisi = Counter(b.sayfa for b in bulgular if b.tur == "kucuk_harfle_cumle")
        return [b for b in bulgular if not (b.tur == "kucuk_harfle_cumle" and sayfa_sayisi[b.sayfa] >= KUCUK_HARF_SAYFA_ESIGI)]

    def _oneri_ekle(self, bulgular: list[Bulgu]) -> None:
        """«Bilinmeyen kelime» bulgularına tek işlemlik düzeltme önerisi (analiz/oneri.py) yazar. Öneri bulgunun görünürlüğünü
        ya da güvenini değiştirmez; panel ve rapor onu iki katmana ayırmakta kullanır (öneri var: yüksek güven; yok: inceleme)."""
        if self.morfoloji is None:
            return
        for b in bulgular:
            if b.tur != "bilinmeyen_kelime" or b.oneri:
                continue
            kelimeler = _kelimeler(b.sorunlu_metin)
            if len(kelimeler) != 1 or "-" in b.sorunlu_metin:
                continue
            govde = kelimeler[0]
            oneri = oneri_bul(govde, self.morfoloji.gecerli_mi, self._kitap_kelimeleri)
            if oneri is None:
                continue
            if b.sorunlu_metin[0].isupper():
                oneri = ("İ" if oneri[0] == "i" else oneri[0].upper()) + oneri[1:]
            b.oneri = oneri + b.sorunlu_metin[len(govde):]  # kesme işaretli ek korunur

    def _alan_terimlerini_isaretle(self, bulgular: list[Bulgu]) -> None:
        """Kitapta çok geçen bilinmeyen kelimeleri (alan terimi olasılığı) düşük güvenle işaretler.

        Sayım kök ailesi başınadır: yazılışı ortak ilk KOK_ONEKI_UZUNLUGU harfi paylaşan bilinmeyen bicimler aynı aile
        sayılır ("ökaryot", "ökaryotik", "ökaryotlar"). Yalnızca bilinmeyen (bulgu üretilen) bicimler sayılır; bu yüzden
        geçerli sözcüklerle ortak önek paylaşan gerçek hata ("öğretmlerimiz" ~ "öğretmen") ailesini büyütmez.
        Kısa sözcükler (önekten kısa) yalnızca kendi bicimleriyle sayılır."""
        bicimler: dict[str, str] = {}  # bulgunun kelimesi -> küçük harfli kök biçimi
        aileler: dict[str, set[str]] = {}
        for b in bulgular:
            if b.tur != "bilinmeyen_kelime":
                continue
            bicim = _KESME.split(_kucuk(b.sorunlu_metin))[0]
            anahtar = bicim[:KOK_ONEKI_UZUNLUGU] if len(bicim) >= KOK_ONEKI_UZUNLUGU else bicim
            bicimler[b.sorunlu_metin] = anahtar
            aileler.setdefault(anahtar, set()).add(bicim)
        for b in bulgular:
            if b.tur != "bilinmeyen_kelime":
                continue
            uyeler = aileler[bicimler[b.sorunlu_metin]]
            gecis = sum(self._kitap_kelimeleri[u] for u in uyeler)
            if gecis < ALAN_TERIMI_EN_AZ_GECIS:
                continue
            b.guven = ALAN_TERIMI_GUVEN
            if len(uyeler) > 1:
                ornek = ", ".join(sorted(uyeler, key=lambda u: (-self._kitap_kelimeleri[u], u))[:3])
                b.aciklama = (f"'{b.sorunlu_metin}' Türkçe kök ve eklere ayrılamadı; kitapta bu kök ailesi ({ornek}...) "
                              f"{gecis} kez geçiyor, alan terimi olabilir.")
            else:
                b.aciklama = (f"'{b.sorunlu_metin}' Türkçe kök ve eklere ayrılamadı; kitapta {gecis} kez geçiyor, "
                              "alan terimi olabilir.")
        self._terim_kanitlarini_isaretle(bulgular)

    # ------------------------------------------------------------------ terim kanıtları (A-D)

    def _kanit_tanim(self, kelime: str, metin: str) -> str | None:
        """A: "X denir / X adı verilen / X olarak bilinir" ya da "denilen X / adı verilen X" kalıbı."""
        k = re.escape(kelime)
        sonra = re.search(rf"(?<![\w]){k}[\"”’')\]]*,?\s*(?:\([^)]{{0,40}}\)\s*)?{_TANIM_SONRA}", metin, re.I)
        once = re.search(rf"{_TANIM_ONCE}\s+[\"“‘'(]?{k}(?![\w])", metin, re.I)
        m = sonra or once
        if not m:
            return None
        return f"tanım kalıbında geçiyor («{metin[max(0, m.start() - 15):m.end()].strip()}»)"

    def _kanit_vurgu(self, sayfa: int, bicim: str) -> str | None:
        """B: aynı sayfada kısa kalın/italik öbeğin içinde."""
        return "PDF'te kalın ya da italik yazılmış" if bicim in self.vurgulu_kelimeler.get(sayfa, ()) else None

    def _kanit_etiket(self, sayfa: int, paragraf: int, bicim: str) -> str | None:
        """C: aynı sayfadaki şekil/görsel etiketinde geçiyor (başka paragrafta)."""
        # bulgular yalnızca gövde/soru/liste paragraflarından gelir; etiket paragrafları hep başka paragraftır
        return "aynı sayfadaki şekil/görsel etiketinde geçiyor" if self._etiket_kelimeleri.get(sayfa, {}).get(bicim) else None

    def _kanit_liste(self, kelime: str, bicim: str, metin: str, bilinmeyenler: set[str]) -> str | None:
        """D: virgülle sıralanmış listede diğer öğelerin en az yarısı bilinmeyen/terim."""
        for m in re.finditer(rf"(?<![\w]){re.escape(kelime)}(?![\w])", metin):
            bas = max((metin.rfind(c, 0, m.start()) for c in ".;:!?()"), default=-1) + 1
            son = [i for i in (metin.find(c, m.end()) for c in ".;:!?()") if i >= 0]
            parca = metin[bas:min(son) if son else len(metin)]
            oge_metinleri = [o.strip() for o in re.split(r",|\s+(?:ve|veya|ile)\s+", parca) if o.strip()]
            if len(oge_metinleri) < LISTE_EN_AZ_OGE:
                continue
            kendi = [o for o in oge_metinleri if re.search(rf"(?<![\w]){re.escape(kelime)}(?![\w])", o)]
            if len(kendi) != 1 or len(kendi[0].split()) > 3:
                continue
            digerleri = [o for o in oge_metinleri if o is not kendi[0]]
            bilinmeyen = sum(1 for o in digerleri if any(k in bilinmeyenler for k in _kelimeler(o)))
            if len(digerleri) >= 2 and bilinmeyen / len(digerleri) >= LISTE_DIGER_OGE_ORANI:
                return f"virgülle sıralanmış listede ({bilinmeyen}/{len(digerleri)} öğe bilinmeyen terim)"
        return None

    def _terim_kanitlarini_isaretle(self, bulgular: list[Bulgu]) -> None:
        """A-D kanıtlarından birini taşıyan «bilinmeyen kelime»yi alan terimi (güven 0,3) yapar. Bir biçim bir yerde
        terim olarak kanıtlanırsa kitapta aynı biçimle geçtiği her yerde de terimdir."""
        aday = [b for b in bulgular if b.tur == "bilinmeyen_kelime" and b.guven > ALAN_TERIMI_GUVEN]
        if not aday:
            return
        bilinmeyen_paragrafta: dict[tuple[int, int], set[str]] = {}
        for b in bulgular:
            if b.tur == "bilinmeyen_kelime":
                bilinmeyen_paragrafta.setdefault((b.sayfa, b.paragraf), set()).add(_kucuk(_KESME.split(b.sorunlu_metin)[0]))
        terim_bicimleri = {_kucuk(_KESME.split(b.sorunlu_metin)[0]) for b in bulgular
                           if b.tur == "bilinmeyen_kelime" and b.guven <= ALAN_TERIMI_GUVEN}
        kanitli: dict[str, str] = {}
        for b in aday:
            bicim = _kucuk(_KESME.split(b.sorunlu_metin)[0])
            metin = self._paragraf_metinleri.get((b.sayfa, b.paragraf), "")
            if self.morfoloji is not None and oneri_bul(bicim, self.morfoloji.gecerli_mi, self._kitap_kelimeleri):
                continue  # tek işlemle kitapta geçen geçerli bir kelimeye dönüşüyor ("anektod" -> "anekdot"): yazım hatası olasılığı
            kanit = (self._kanit_tanim(b.sorunlu_metin, metin) if metin else None) \
                or self._kanit_vurgu(b.sayfa, bicim) \
                or self._kanit_etiket(b.sayfa, b.paragraf, bicim) \
                or (self._kanit_liste(b.sorunlu_metin, bicim, metin,
                                      bilinmeyen_paragrafta[(b.sayfa, b.paragraf)] | terim_bicimleri) if metin else None)
            if kanit:
                kanitli.setdefault(bicim, kanit)
                b.guven = ALAN_TERIMI_GUVEN
                b.aciklama = f"'{b.sorunlu_metin}' Türkçe kök ve eklere ayrılamadı; {kanit}, alan terimi olabilir."
        for b in aday:  # aynı biçimin kitaptaki öbür geçişleri
            bicim = _kucuk(_KESME.split(b.sorunlu_metin)[0])
            if b.guven > ALAN_TERIMI_GUVEN and bicim in kanitli:
                b.guven = ALAN_TERIMI_GUVEN
                b.aciklama = (f"'{b.sorunlu_metin}' Türkçe kök ve eklere ayrılamadı; kitabın başka yerinde terim olarak "
                              f"geçiyor ({kanitli[bicim]}), alan terimi olabilir.")

    def turkce_bicim(self, kelime: str) -> str | None:
        """Kelimenin geçerli olan ilk Türkçe karakterli biçimi (yoksa None). Önbelleğe alınır."""
        if kelime not in self._turkce_bicim:
            self._turkce_bicim[kelime] = next(
                (b for b in turkce_karakterli_bicimler(kelime) if self.morfoloji.gecerli_mi(b)), None
            )
        return self._turkce_bicim[kelime]

    def paragraf_incele(self, p: Paragraf) -> list[Bulgu]:
        metin = _URL.sub(lambda m: " " * len(m.group()), p.metin)  # adresler denetlenmez

        def bulgu(tur, sorunlu, aciklama, oneri, guven=KESIN_GUVEN):
            return Bulgu(sayfa=p.sayfa, paragraf=p.paragraf, kriter=KRITER, sorunlu_metin=sorunlu,
                         aciklama=aciklama, guven=guven, oneri=oneri, konum=p.konum, tur=tur)

        # Form/tablo: "Adı : ... Amacı : ... Süre : ..." gibi iki nokta üst üsteleri sütun
        # halinde hizalanmış satırlar. Metin katmanındaki boşluk hizalamadan gelir.
        form = len(_FORM_ETIKETI.findall(metin)) >= 2

        # Matematik gösterimi ve kısa etiketler: "AW ," (geometri simgesi artığı), "5. Dağ ?" (tablo hücresi), "Elâzığ !"
        gosterim = bool(_GOSTERIM_ARTIGI.search(metin))
        kisa_etiket = len(_KELIME.findall(metin)) <= KISA_ETIKET_EN_FAZLA_KELIME and metin.rstrip().endswith(("?", "!"))
        sonuc = []
        for m in _NOKTALAMA_ONCESI.finditer(metin):
            if form and m.group(3) == ":":
                continue
            if gosterim or (kisa_etiket and m.group(3) in "?!"):
                continue
            if m.group(3) == ":":
                parca = _TUMCE_BASI.search(metin[:m.start(2)])
                sonraki = metin[m.end():].lstrip()[:1]
                if (parca and len(_KELIME.findall(parca.group(1))) + 1 <= ETIKET_EN_FAZLA_KELIME
                        and not sonraki.islower()):
                    continue  # etiket/tanım: "Cümle :", "ham madde : Bir maddenin..." (iki noktadan sonra küçük harf: düz cümle)
            if m.group(3) == "." and m.group(1).isdigit():
                continue  # madde numarası: "10 . Destek ve hareket sistemi..."
            sonuc.append(bulgu("noktalama_oncesi_bosluk", m.group(),
                               f"'{m.group(3)}' işaretinden önce boşluk bırakılmaz.",
                               m.group(1) + m.group(3)))
        def sayfada_ayrik(m: re.Match) -> bool:
            """Eşleşmenin içinde olduğu boşluksuz öbek sayfada görsel olarak ayrık mı (yazi_bilgisi.py)?"""
            ayrik = self.noktalama_bosluklari.get(p.sayfa)
            if not ayrik:
                return False
            bas = max(metin.rfind(" ", 0, m.start()), metin.rfind("\n", 0, m.start())) + 1
            son = [i for i in (metin.find(" ", m.end()), metin.find("\n", m.end())) if i >= 0]
            return metin[bas:min(son) if son else len(metin)] in ayrik

        for m in _NOKTALAMA_SONRASI.finditer(metin):
            if sayfada_ayrik(m):
                continue
            sonuc.append(bulgu("noktalama_sonrasi_bosluk", m.group(),
                               f"'{m.group(2)}' işaretinden sonra boşluk bırakılmalı.",
                               f"{m.group(1)}{m.group(2)} {m.group(3)}"))
        for m in _NOKTA_SONRASI.finditer(metin):
            if sayfada_ayrik(m):
                continue
            sonuc.append(bulgu("noktalama_sonrasi_bosluk", m.group(),
                               "Cümle sonundaki noktadan sonra boşluk bırakılmalı.",
                               f"{m.group(1)}. {m.group(2)}"))
        for m in _TEKRAR.finditer(metin):
            sozcuk = _kucuk(m.group(1))
            if sozcuk != _kucuk(m.group(2)):
                continue
            if sozcuk in TEKRARLANAMAZ:
                sonuc.append(bulgu("tekrar", m.group(), f"'{m.group(1)}' kelimesi art arda iki kez yazılmış.",
                                   m.group(1)))
            elif yuklem_ekli_mi(sozcuk):
                sonuc.append(bulgu("tekrar", m.group(), f"'{m.group(1)}' kelimesi art arda iki kez yazılmış "
                                   "(yüklem eki taşıyan sözcük ikileme olmaz).", m.group(1), guven=YUKLEM_TEKRARI_GUVEN))
        for m in _KUCUK_HARFLE_CUMLE.finditer(metin):
            onceki, kelime = m.group(1), m.group(3)
            if onceki.endswith((".", "…")) or onceki[-1:].isdigit() or _ROMA_RAKAMI.fullmatch(onceki):
                continue  # "...", "36. sayfa", "II. mikroskop"
            if _kucuk(onceki) in KISALTMALAR | BIRIMLER:
                continue  # "vb. araçlar", "12 km. kuzeyinde"
            if len(onceki) == 1:
                continue  # ad baş harfi: "Konyar, E. ve Ergin, G. (2011)"
            if len(kelime) == 1:
                continue  # şık harfi ya da kısaltma: "? b. Ay’ın", "(2006). s. 72"
            if not any(c.isalpha() for c in onceki):
                continue  # "9 3=? çarpma": önünde yalnızca sayı/simge var
            if m.group(2) in "!?" and kelime.lower().startswith(_KONUSMA_FIILI):
                continue  # "Siz anlatınız! dedim.", "…istek göstermiyorsun? diye sorduğum"
            if _SOZLUK_MADDESI.match(metin, m.end(3)):
                continue  # sözlükçe maddesi: "... gök bilimi. ataş: Kâğıtları ..."
            sonuc.append(bulgu("kucuk_harfle_cumle", f"{m.group(2)} {kelime}",
                               "Cümle büyük harfle başlamalı.", kelime[0].upper() + kelime[1:]))
        for m in _SIK_YANLIS.finditer(metin):
            yanlis = m.group()
            dogru = SIK_YANLISLAR[" ".join(_kucuk(yanlis).split())]
            if yanlis[0].isupper():
                dogru = dogru[0].upper() + dogru[1:]
            sonuc.append(bulgu("sik_yanlis", yanlis, f"Sık yapılan bir yazım yanlışı; doğrusu '{dogru}'.",
                               dogru, guven=0.95))
        if self.morfoloji is not None:
            for m in _YUKLEM_VE_BUYUK_HARF.finditer(metin):
                yuklem, sonraki = m.group(1), m.group(2)
                if not (_KESIN_YUKLEM.search(yuklem)
                        or (_BILDIRME_EKI.search(yuklem) and self.morfoloji.bildirme_yuklemi_mi(yuklem))):
                    continue
                # özel isim olabilecek kelimeden önce nokta aranmaz: devrik cümle ("biridir Basri amca")
                if not self.morfoloji.yalniz_siradan_mi(_kucuk(sonraki)):
                    continue
                sonuc.append(bulgu("nokta_eksik", f"{yuklem} {sonraki}",
                                   f"Nokta eksik olabilir: '{yuklem}' cümleyi bitiriyor gibi görünüyor, '{sonraki}' "
                                   "büyük harfle başlıyor.", f"{yuklem}. {sonraki}", guven=NOKTA_EKSIK_GUVEN))
        # Bozuk kodlamalı metinde ("ezan�ar") kelimeler parçalanır; morfolojik denetim
        # anlamsız parçaları yazım hatası sanır. Bu sayfalar için cikarim.py zaten uyarı verir.
        if self.morfoloji is not None and "�" not in metin:
            sonuc.extend(self._morfolojik_denetim(metin, sonuc, bulgu))
        return sonuc

    def _morfolojik_denetim(self, metin: str, kesin_bulgular: list[Bulgu], bulgu) -> list[Bulgu]:
        sonuc: list[Bulgu] = []
        sik_yanlislar = {_kucuk(b.sorunlu_metin) for b in kesin_bulgular if b.tur == "sik_yanlis"}
        gecerli_kelimeler: list[str] = []  # paragrafta karakter kaybı varsa üçüncü adımda bakılır

        def karakter_kaybi(kelime, dogru, guven, neden=None):
            neden = neden or f"'{_kucuk(kelime)}' çözümlenemedi ama '{_kucuk(dogru)}' geçerli bir kelime."
            return bulgu("karakter_kaybi", kelime,
                         f"{neden} Yazım hatası değil, olası metin çıkarma sorunu: basılı sayfada doğru "
                         "yazılmış olabilir; bazı yazı tipleri ş, ğ gibi harfleri metin katmanına s, g "
                         "olarak aktarır.",
                         dogru, guven=guven)

        # Boşluklu tire: parçalar tek tek çözümlenemez ama birleşik hali geçerlidir.
        # Parçaları ayrıca raporlamamak için yerleri atlanacaklar arasına eklenir.
        atlanacak: set[int] = set()
        for m in _BOSLUKLU_TIRE.finditer(metin):
            sol, sag = _kucuk(m.group(1)), m.group(2)
            if len(m.group(1)) == 1 and _SOZLUK_HARF_BASLIGI.match(metin[: m.end(1)]):
                atlanacak.update((m.start(1), m.start(2)))  # "- B - birimkare": sözlük harf başlığı, bölünmüş kelime değil
                continue
            birlesik = m.group(1) + sag
            if self.morfoloji.gecerli_mi(sag):
                continue  # "Neden - sonuç": sağdaki bağımsız bir kelime, gerçek tire
            if self.morfoloji.gecerli_mi(sol + sag):
                sonuc.append(bulgu(
                    "bosluklu_tire", m.group(),
                    f"Satır sonunda bölünen kelimede tireden önce boşluk bırakılmış; "
                    f"kelime '{birlesik}' olarak birleşmeli.", birlesik, guven=0.8))
            else:
                # fen5.pdf s.118: "sınıflandırabil - ceksiniz" -> "sınıflandırabileceksiniz"
                sonuc.append(bulgu(
                    "bosluklu_tire", m.group(),
                    f"Satır sonunda bölünen kelimede tireden önce boşluk bırakılmış. Birleşik hali "
                    f"('{birlesik}') de çözümlenemedi; kelimede eksik harf olabilir.", None, guven=0.6))
            atlanacak.update((m.start(1), m.start(2)))

        for m in _KELIME.finditer(metin):
            kelime = m.group()
            kucuk = _kucuk(kelime)
            if kucuk in sik_yanlislar or m.start() in atlanacak:
                continue  # zaten sık yanlış ya da boşluklu tire olarak raporlandı

            # 1) Büyük harfle başlayan kelime: özel isim olabilir, bilinmeyen kelime denetlenmez.
            #    Ama sıradan kelime olarak çözümlenemiyor, Türkçe karakterli biçimi geçerli ve
            #    kitapta kendisinden daha sık geçiyorsa ("Günes" 2 kez, "güneş" 115 kez)
            #    karakter kaybıdır. Sıklık şartı özel isimleri korur: "Sivas" -> "sıvaş" de
            #    zeyrek'e göre geçerli ama kitapta hiç geçmez.
            #    Cümle başındaki büyük harf özel isim olduğunu göstermez: cümle başındaki
            #    kelime özel isim olarak da tanınmıyorsa ("Düsünsene") sıklık şartı aranmaz.
            if kelime[0].isupper() and kelime[1:].islower():
                govde = _kucuk(_KESME.split(kelime)[0])
                if len(govde) > 2 and not self.morfoloji.gecerli_mi(govde):
                    dogru = self.turkce_bicim(govde)
                    onceki = metin[: m.start()].rstrip()
                    cumle_basi = not onceki or onceki.endswith((".", "!", "?", ":"))
                    kanit = (self._kitap_kelimeleri[dogru] > self._kitap_kelimeleri[govde]
                             or (cumle_basi and not self.morfoloji.gecerli_mi(govde, ozel_isim=True)))
                    if dogru and kanit:
                        sonuc.append(karakter_kaybi(kelime, dogru[0].upper() + dogru[1:], KARAKTER_KAYBI_GUVEN))
                continue

            # 2) Küçük harfli kelime: çözümlenemeyen parça önce karakter kaybı açısından denenir.
            #    Denetlenmeyen durumlar (bkz. _denetim_disi_mi): yabancı kelimenin parantezli
            #    okunuşu, özel isim içindeki küçük harfli kelime, tırnaktan sonra gelen ek.
            if _denetim_disi_mi(metin, m):
                continue
            for parca in _denetlenecek_parcalar(kelime):
                if self.morfoloji.gecerli_mi(parca):
                    continue
                dogru = self.turkce_bicim(parca)
                if dogru:
                    sonuc.append(karakter_kaybi(kelime, dogru, KARAKTER_KAYBI_GUVEN))
                else:
                    sonuc.append(bulgu(
                        "bilinmeyen_kelime", kelime,
                        f"'{parca}' Türkçe kök ve eklere ayrılamadı; yazım hatası olabilir.",
                        None, guven=BILINMEYEN_GUVEN))
                break
            else:
                if _denetlenecek_parcalar(kelime) == [kucuk]:
                    gecerli_kelimeler.append(kelime)

        # 3) Paragrafta karakter kaybı bulunduysa aynı yazı tipiyle yazılmış başka kelimeler de
        #    etkilenmiş olabilir. "yasamın" geçerli bir kelimedir (yasa + m + ın) ama kitapta
        #    "yaşamın" daha sık geçiyorsa büyük olasılıkla o da karakter kaybına uğramıştır.
        if any(b.tur == "karakter_kaybi" for b in sonuc):
            for kelime in gecerli_kelimeler:
                kucuk = _kucuk(kelime)
                for bicim in turkce_karakterli_bicimler(kucuk):
                    if (self._kitap_kelimeleri[bicim] > self._kitap_kelimeleri[kucuk]
                            and self.morfoloji.gecerli_mi(bicim)):
                        sonuc.append(karakter_kaybi(
                            kelime, bicim, KARAKTER_KAYBI_BAGLAM_GUVEN,
                            neden=f"'{kucuk}' geçerli bir kelime ama kitapta '{bicim}' daha sık geçiyor "
                                  "ve aynı paragrafta başka karakter kaybı bulundu."))
                        break
        return sonuc
