"""Okunabilirlik analizörü (kriter 2): yaş / sınıf seviyesine uygunluk.

Bu dosyanın ilk bölümü ölçüm araçlarıdır (cümle ayırma, hece sayma, formüller);
ikinci bölümde (OkunabilirlikAnalizoru) paragraflara uygulanır.

İki formül kullanılır:

Ateşman (1997):
    puan = 198,825 − 40,175 × (hece / kelime) − 2,610 × (kelime / cümle)
    Yüksek puan kolay metindir (90–100 ≈ 4. sınıf, 40–49 ≈ lisans).

Bezirci-Yılmaz (2010), "Yeni Okunabilirlik Düzeyi" (YOD):
    YOD = √( OKS × (H3 × 0,84 + H4 × 1,5 + H5 × 3,5 + H6 × 26,25) )
    OKS: ortalama cümle uzunluğu (kelime), H3…H6: cümle başına ortalama 3, 4, 5 ve
    6+ heceli kelime sayısı. Karekök TÜM çarpımın üzerindedir; bu, makalenin Çizelge 8
    ve 9'undaki sayılarla doğrulanmıştır (ör. 3,03 × 7 = 21,21 ve √21,21 = 4,61).
    Yüksek puan zor metindir; makale puanı doğrudan sınıf düzeyi olarak yorumlar
    (7,34 → 7–8. sınıf; 1–8 ilköğretim, 9–12 lise, 12–16 lisans, 16+ akademik).

Hece sayısı = sesli harf sayısı (Türkçede her hecenin tek ünlüsü vardır).
"""
from __future__ import annotations

import math
import re
import statistics
import warnings
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

from .ulusal_metin import ulusal_metinleri_ayikla
from ..models import Bulgu, Konum, Paragraf
from .referans import Referans, SinifReferansi, referans_yukle, yuzdelik

# --------------------------------------------------------------------------- hece ve kelime

UNLULER = frozenset("aeıioöuüâîûAEIİOÖUÜÂÎÛ")

# Harflerden oluşan kelime; kesme işareti ve kısa çizgiyle bağlanan parçalar tek kelimedir
# ("Dünya’nın", "e-içerik"). Yalnızca rakamlardan oluşan parçalar ("3,5", "9.500") kelime sayılmaz.
_KELIME = re.compile(r"[^\W\d_]+(?:['’´‘-][^\W\d_]+)*")


def kelimeleri_bul(metin: str) -> list[str]:
    """Metindeki kelimeler (en az bir harf içeren parçalar)."""
    return _KELIME.findall(metin)


def hece_say(kelime: str) -> int:
    """Hece sayısı = sesli harf sayısı."""
    return sum(1 for k in kelime if k in UNLULER)


# --------------------------------------------------------------------------- cümle ayırma

# Ardından küçük harfle devam edilse de cümle bitmiş sayılmayan kısaltmalar zaten
# "sonraki küçük harf" kuralıyla ayrılır; buradaki liste ardından BÜYÜK harf gelen
# kısaltmalar içindir ("Dr. Ayşe", "Hz. İsa", "Bkz. Çizelge 2").
KISALTMALAR = frozenset({
    "dr", "prof", "doç", "yrd", "öğr", "uzm", "av", "mimar", "müh", "sn", "bn", "hz",
    "bkz", "krş", "vb", "vs", "vd", "örn", "yy", "no", "nu", "s", "sf", "çev", "haz",
    "yay", "der", "ed", "cad", "sok", "mah", "bul", "tel", "st", "mö", "ms", "tc",
})

_ROMA_RAKAMI = re.compile(r"[IVXLC]{1,4}")
# "M.Ö", "T.C", "A": tek harf ya da harf-nokta zincirleri (ad baş harfleri, kısaltmalar)
_BASHARF_ZINCIRI = re.compile(r"(?:[^\W\d_]\.)*[^\W\d_]")
# Madde işaretleri cümlenin parçası değildir: "a. Güneş…", "ç. Hem dönme…", "A) Kültür", "b) Ay".
# Çıkarılınca "cisimleridir. d. Kendi" gibi şık listeleri doğru yerden bölünür.
_MADDE_ISARETI = re.compile(r"(?:(?<=\s)|^)(?:[^\W\d_]\)|[a-zçğıöşü]\.(?=\s+[A-ZÇĞİÖŞÜ]))\s*")
_ACILIS = "\"“‘«('[ "
# Cümle sonu adayı: noktalama + kapanış tırnağı/parantezi + boşluk
_SON_ADAYI = re.compile(r"([.!?…]+)([\"”’»)\]]*)\s+")


def _kucuk_harf_mi(k: str) -> bool:
    return k.isalpha() and k.islower()


def _cumle_sonu_mu(once: str, noktalama: str, sonraki: str) -> bool:
    """Noktalamanın bir cümleyi bitirip bitirmediğine karar verir.

    once: noktalamaya kadar olan metin, sonraki: noktalama ve boşluktan sonraki metin.
    """
    sonraki = sonraki.lstrip(_ACILIS)
    if not sonraki:
        return True
    if _kucuk_harf_mi(sonraki[0]):
        return False  # "36. sayfa", "vb. araçlar", "26 km. güneybatısında", "? b. Ay’ın"
    if noktalama.endswith(".") and not noktalama.endswith(".."):
        parcalar = once.split()
        token = parcalar[-1].strip("(\"“‘«'[") if parcalar else ""
        if token.casefold() in KISALTMALAR or _BASHARF_ZINCIRI.fullmatch(token):
            return False  # "Dr. Ayşe", "Şahin, H. Konyar", "M.Ö. 7500"
        if _ROMA_RAKAMI.fullmatch(token):
            return False  # "II. Dünya Savaşı"
    return True


def cumlelere_ayir(metin: str) -> list[str]:
    """Metni cümlelere ayırır.

    Cümle sonu: ".", "!", "?" ya da "…" işaretinden sonra boşluk ve büyük harf/rakam gelmesi.
    Bölünmeyen durumlar: Türkçe kısaltmalar ("vb.", "örn.", "s.", "Dr.", "Hz."), ad baş
    harfleri ve "M.Ö." gibi zincirler, sıra sayıları ("36. sayfa"), Roma rakamları
    ("II. Dünya Savaşı"), küçük harfle devam eden metin ve ondalık/binlik sayılar ("3,5",
    "9.500": noktadan sonra boşluk yoktur). Hiç kelime içermeyen parçalar ("1.") atılır.
    """
    metin = " ".join(_MADDE_ISARETI.sub(" ", metin).split())
    cumleler: list[str] = []
    baslangic = 0
    for m in _SON_ADAYI.finditer(metin):
        if _cumle_sonu_mu(metin[baslangic: m.start()], m.group(1), metin[m.end():]):
            cumleler.append(metin[baslangic: m.end()].strip())
            baslangic = m.end()
    kalan = metin[baslangic:].strip()
    if kalan:
        cumleler.append(kalan)
    return [c for c in cumleler if kelimeleri_bul(c)]


# --------------------------------------------------------------------------- ölçümler


@dataclass
class Metrikler:
    """Bir metnin (ya da birleştirilmiş birçok metnin) sayım sonuçları."""

    kelime: int = 0
    cumle: int = 0
    hece: int = 0
    h3: int = 0  # 3 heceli kelime sayısı (toplam; cümle başına ortalaması h3 / cumle)
    h4: int = 0
    h5: int = 0
    h6: int = 0  # 6 ve daha fazla heceli

    def __add__(self, diger: Metrikler) -> Metrikler:
        return Metrikler(*(a + b for a, b in zip(self._degerler(), diger._degerler())))

    def _degerler(self) -> tuple[int, ...]:
        return self.kelime, self.cumle, self.hece, self.h3, self.h4, self.h5, self.h6

    @property
    def hazir(self) -> bool:
        return self.kelime > 0 and self.cumle > 0

    @property
    def ortalama_cumle_uzunlugu(self) -> float:
        """OKS: cümle başına ortalama kelime sayısı."""
        return self.kelime / self.cumle

    @property
    def hece_kelime(self) -> float:
        return self.hece / self.kelime

    @property
    def atesman(self) -> float:
        return atesman_puani(self.hece_kelime, self.ortalama_cumle_uzunlugu)

    @property
    def bezirci_yilmaz(self) -> float:
        c = self.cumle
        return bezirci_yilmaz_puani(self.ortalama_cumle_uzunlugu, self.h3 / c, self.h4 / c, self.h5 / c, self.h6 / c)


# Sayı okunuşları ("sekiz milyon beş yüz bin") uzun kelime değildir; hece ve kelime sayımına girmez. "bir", "yedi" (yemek),
# "yüz" (yüzmek), "bin" (binmek), "on", "altı" sıradan sözcüklerle aynı yazıldığı için bir sözcük ancak yanındaki sözcük de
# sayı okunuşuysa sayılır ("on sekiz", "yüz kırk"); "milyon", "milyar", "trilyon" tek başına da sayıdır.
_SAYI_SOZCUKLERI = frozenset({"sıfır", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz", "on", "yirmi", "otuz",
                              "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan", "yüz", "bin"})
_BUYUK_SAYILAR = frozenset({"milyon", "milyar", "trilyon"})


def sayi_okunusu_maskesi(kelimeler: list[str]) -> list[bool]:
    """Her kelime için: sayı okunuşunun parçası mı (hece/kelime sayımı dışı)?"""
    k = [w.replace("İ", "i").replace("I", "ı").lower() for w in kelimeler]
    sayi = [w in _SAYI_SOZCUKLERI or w in _BUYUK_SAYILAR for w in k]
    return [w in _BUYUK_SAYILAR or (sayi[i] and ((i > 0 and sayi[i - 1]) or (i + 1 < len(k) and sayi[i + 1])))
            for i, w in enumerate(k)]


def metrikleri_hesapla(cumleler: list[str]) -> Metrikler:
    """Cümle listesinin kelime, hece ve uzun kelime sayımlarını çıkarır (sayı okunuşları sayılmaz)."""
    m = Metrikler(cumle=len(cumleler))
    for cumle in cumleler:
        kelimeler = kelimeleri_bul(cumle)
        sayi_mi = sayi_okunusu_maskesi(kelimeler)
        for kelime, sayidir in zip(kelimeler, sayi_mi):
            if sayidir:
                continue
            h = hece_say(kelime)
            m.kelime += 1
            m.hece += h
            if h == 3:
                m.h3 += 1
            elif h == 4:
                m.h4 += 1
            elif h == 5:
                m.h5 += 1
            elif h >= 6:
                m.h6 += 1
    return m


def metin_metrikleri(metin: str) -> Metrikler:
    return metrikleri_hesapla(cumlelere_ayir(metin))


# --------------------------------------------------------------------------- formüller


def atesman_puani(hece_kelime: float, kelime_cumle: float) -> float:
    """Ateşman okunabilirlik puanı (yüksek = kolay)."""
    return 198.825 - 40.175 * hece_kelime - 2.610 * kelime_cumle


def bezirci_yilmaz_puani(oks: float, h3: float, h4: float, h5: float, h6: float) -> float:
    """Bezirci-Yılmaz Yeni Okunabilirlik Düzeyi (yüksek = zor). Karekök tüm çarpımın üzerindedir."""
    return math.sqrt(oks * (h3 * 0.84 + h4 * 1.5 + h5 * 3.5 + h6 * 26.25))


# Ateşman puanı → sınıf düzeyi. (alt sınır, ad); puan alt sınırı geçen ilk satırın düzeyindedir.
ATESMAN_DUZEYLERI = (
    (90, "4. sınıf ve altı"),
    (80, "5-6. sınıf"),
    (70, "7-8. sınıf"),
    (60, "9-10. sınıf"),
    (50, "11-12. sınıf"),
    (40, "lisans"),
    (float("-inf"), "lisans üstü"),
)


def atesman_kademesi(puan: float) -> int:
    """Ateşman puanının tablodaki kademesi: 0 = 4. sınıf ve altı … 6 = lisans üstü."""
    for kademe, (alt_sinir, _ad) in enumerate(ATESMAN_DUZEYLERI):
        if puan >= alt_sinir:
            return kademe
    raise AssertionError("ulaşılamaz")  # son satırın alt sınırı -sonsuz


def atesman_duzeyi(puan: float) -> str:
    return ATESMAN_DUZEYLERI[atesman_kademesi(puan)][1]


def bezirci_yilmaz_duzeyi(puan: float) -> str:
    """Makalenin yorumu: puan sınıf düzeyidir; 7,34 → 7-8. sınıf (1-8 ilköğretim, 9-12 lise,
    12-16 lisans, 16 ve üstü akademik)."""
    if puan >= 16:
        return "akademik"
    if puan >= 12:
        return "lisans"
    tam = max(1, int(puan))
    return f"{tam}-{tam + 1}. sınıf"


# =========================================================================== analizör

KRITER = "okunabilirlik"
INCELENEN_TURLER = {"govde"}

# Ölçümü değiştiren her düzenlemede (cümle ayırma, hece/kelime sayımı, birim oluşturma,
# atlama kuralları, formüller) artırılır. referans.json bu sürümle üretilir; sürüm
# uyuşmazsa referans yeniden üretilmelidir: python -m dkds referans (bkz. README).
OLCUM_SURUMU = 7  # 7: sayı okunuşları ("sekiz milyon beş yüz bin") hece/kelime sayımı dışı; 6: Ateşman < 0 tek başına çıkarım şüphesi değil (tekrar/kopya katman kanıtı gerekir); 5: ulusal metin sayfaları ölçüm dışı; 2: form/künye atlanıyor; 3: kopya metin katmanı temizleniyor, çıkarım şüphesi birimleri ölçüm dışı; 4: satır sonu yumuşak tire birleştiriliyor

# Bundan az kelimeli gövde paragrafları aynı sayfadaki komşu gövde paragraflarıyla
# birleştirilerek değerlendirilir; çok kısa metinde formüller güvenilir sonuç vermez.
EN_AZ_KELIME = 40
# Cümle sonu işareti olmayan paragraf cümle değildir: kelime listesi (fen5.pdf s.58
# "ANAHTAR KAVRAMLAR" altındaki liste), haber başlığı, tablo hücresi ya da ifade listesi.
# Atlanır; yoksa komşu cümlelerle birleşip tek dev "cümle" oluşturur. İlk sürümde yalnızca
# 8+ kelimelik diziler atlanıyordu; kısa parçalar (fen5 s.86, sosyal5 s.115) birleşip en zor
# paragraf listesini doldurduğu için sınır, sınıflandırıcının etiket sınırına (4 kelime) çekildi.
ISARETSIZ_EN_AZ_KELIME = 4
# Çıkarım şüphesi: Ateşman puanı 0'ın altındaysa (gerçek bir metin bu kadar uzun cümlelerle
# yazılmaz: kopya katman, okuma sırası karışması ya da noktalamasız birleşme) ya da metinde
# aynı kelime dizisi birbiriyle örtüşmeden iki kez geçiyorsa (kopya metin katmanı) birim
# okunabilirlik ölçümüne girmez; "olası metin çıkarma sorunu" olarak ayrı bulgu verilir.
# Dizi uzunluğu 10: 6 ve 8 kelimede gerçek şablon cümleler de yakalanıyordu (turkce5.pdf s.12
# "Okulunuzdaki Türkçe öğretmenleri tarafından belirlenen listeden öğretmeninizle seçeceğiniz" iki
# ödev maddesinde; fen7 "…sistemini oluşturan yapı ve organların…" soruları); kopya katmanlar ise
# satırları bütün olarak tekrarlar.
TEKRAR_EN_AZ_KELIME = 10
# Ateşman'ı 0'ın altındaki birimde tekrar kanıtı için daha uzun dizi aranır: uzun gerçek metin ifade yineleyebilir
# (sosyal5 s.125 görev metni aynı 10 kelimelik ifadeyi iki cümlede kullanır)
NEGATIF_TEKRAR_EN_AZ_KELIME = 12
EN_ZOR_PARAGRAF_SAYISI = 10
EN_UZUN_KELIME_SAYISI = 4
SORUNLU_METIN_EN_FAZLA = 240

# Gerçek cümle sonu: noktalamadan sonra boşluk ya da metin sonu gelir. Sayıların içindeki
# nokta ("4.000", "3.5") ve adreslerdeki nokta ("meb.gov.tr") cümle sonu sayılmaz.
_CUMLE_SONU_ISARETI = re.compile(r"[.!?…]+[\"”’»)\]]*(?:\s|$)")
# Uzun cümleyi bölmek için uygun yerler: virgül/noktalı virgülden sonra ya da bu sözcüklerden önce
_BOLME_SOZCUKLERI = frozenset({"ancak", "fakat", "ama", "çünkü", "oysa", "ayrıca", "böylece", "ki"})
_BOLME_EN_AZ_KELIME = 5  # bölünen her parça en az bu kadar kelime içermeli


@dataclass
class Birim:
    """Değerlendirilen metin: tek bir gövde paragrafı ya da birleştirilmiş komşu paragraflar."""

    sayfa: int
    paragraflar: list[int]
    metin: str
    konum: Konum
    cumleler: list[str]
    metrikler: Metrikler
    suphe: str | None = None  # None değilse olası metin çıkarma sorunu (bkz. cikarim_suphesi)

    @property
    def olculebilir(self) -> bool:
        """Formüllerle ölçülebilir ve çıkarım şüphesi taşımıyor mu (dağılıma ve referansa girer)."""
        return self.metrikler.hazir and self.suphe is None


@dataclass
class OkunabilirlikSonucu:
    bulgular: list[Bulgu] = field(default_factory=list)
    ozet: dict = field(default_factory=dict)


def sayi_yaz(deger: float, ondalik: int = 1) -> str:
    return f"{deger:.{ondalik}f}".replace(".", ",")


def _buyuk_harf(kelime: str) -> str:
    """Kelimenin ilk harfini Türkçeye uygun büyütür (i → İ, ı → I)."""
    ilk = {"i": "İ", "ı": "I"}.get(kelime[:1], kelime[:1].upper())
    return ilk + kelime[1:]


def bolme_noktasi(cumle: str) -> tuple[str, str] | None:
    """Uzun cümlenin bölünebileceği yeri bulur: (birinci cümle, ikinci cümle) ya da None.

    Aday yerler virgül/noktalı virgülden sonrası ve "ancak", "çünkü" gibi sözcüklerden
    öncesidir; her iki parça da en az 5 kelime içermelidir. Cümlenin ortasına en yakın
    aday seçilir.
    """
    kelimeler = cumle.split()
    n = len(kelimeler)
    adaylar = []
    for i in range(_BOLME_EN_AZ_KELIME - 1, n - _BOLME_EN_AZ_KELIME):  # i: ilk parçanın son kelimesi
        sonraki = kelimeler[i + 1].strip(",;").casefold()
        if kelimeler[i].endswith((",", ";")) or sonraki in _BOLME_SOZCUKLERI:
            adaylar.append(i)
    if not adaylar:
        return None
    i = min(adaylar, key=lambda a: abs((a + 1) - n / 2))
    ilk = " ".join(kelimeler[: i + 1]).rstrip(",;") + "."
    ikinci = _buyuk_harf(" ".join(kelimeler[i + 1:]).lstrip(",; "))
    return ilk, ikinci


def _kisalt(metin: str, kelime_sayisi: int, sondan: bool = False) -> str:
    kelimeler = metin.split()
    if len(kelimeler) <= kelime_sayisi:
        return metin
    if sondan:
        return "… " + " ".join(kelimeler[-kelime_sayisi:])
    return " ".join(kelimeler[:kelime_sayisi]) + " …"


# Sözlükçe maddesi: ". âlim: İlim sahibi kişi." Madde başı küçük harfle başlar ve iki nokta ile biter.
# Bir paragrafta en az 3 madde varsa paragraf sözlükçedir (başında "A-B-C-Ç" gibi harf başlığı olabilir).
_SOZLUK_MADDESI = re.compile(
    r"(?:^|[.;?!]\s+)(?:[A-ZÇĞİÖŞÜ](?:-[A-ZÇĞİÖŞÜ])+\s+)?"
    r"[a-zçğıöşüâîû][\w’'-]*(?:\s+[a-zçğıöşüâîû][\w’'-]*){0,2}\s?:\s"
)
SOZLUK_EN_AZ_MADDE = 3
# Tek maddelik sözlükçe paragrafı: küçük harfli madde başıyla ("arşiv : Belge…", "anaerobik: Oksijensiz…") ya da madde
# başı ayrı bloğa düşmüş tanımla (": Bilişim sistemlerinde…") başlar. Kısa paragraflar birimde birleştiği için tek tek
# yakalanmazsa sözlük sayfası bütünüyle (fen3 s.152, biyoloji9 s.159-160) ölçüme giriyordu.
_SOZLUK_PARAGRAFI = re.compile(r"^\s*(?:[a-zçğıöşüâîû][\w’'-]*(?:\s+[a-zçğıöşüâîû][\w’'-]*){0,2}\s?)?:\s")
# Ad listesi (künye, yazar kurulu): kelimelerin çoğu büyük harfle başlıyorsa düzyazı değildir (fen3 s.3).
AD_LISTESI_ORANI = 0.75  # 0,6 özel isim yoğun düzyazıyı da (fen7 s.29 biyografi, sosyal5 s.24 haber) atlıyordu
AD_LISTESI_EN_AZ_KELIME = 12  # kısa diyaloglar ("Sena: Önce … Samet: Haklısın.") cümle başı büyük harfle dolu


# Form / etkinlik künyesi: "Adı : Rol Kartları Amacı : … Beceri : … Süre : 2 ders saati". Alan adından
# sonra boşluklu ":" gelir (sütun hizası); düzyazıda boşluktan önce ":" yazılmaz. En az 3 alan varsa
# paragraf düzyazı değil formdur (sosyalbilgiler5 etkinlik künyeleri, fen3 "Süre : Konu : Görev :",
# biyoloji9 rapor başlığı).
_FORM_ALANI = re.compile(r"[^\W\d_]+ : ")
FORM_EN_AZ_ALAN = 3


def atlama_nedeni(metin: str) -> str | None:
    """Paragraf okunabilirlik ölçümüne uygun değilse nedeni, uygunsa None."""
    if not _CUMLE_SONU_ISARETI.search(metin) and len(kelimeleri_bul(metin)) >= ISARETSIZ_EN_AZ_KELIME:
        return "cumle_isaretsiz"
    if len(_SOZLUK_MADDESI.findall(metin)) >= SOZLUK_EN_AZ_MADDE or _SOZLUK_PARAGRAFI.match(metin):
        return "sozluk"
    if len(_FORM_ALANI.findall(metin)) >= FORM_EN_AZ_ALAN:
        return "form"
    kelimeler = kelimeleri_bul(metin)
    if len(kelimeler) >= AD_LISTESI_EN_AZ_KELIME and sum(k[:1].isupper() for k in kelimeler) / len(kelimeler) >= AD_LISTESI_ORANI:
        return "ad_listesi"
    return None


def tekrar_eden_dizi(metin: str, uzunluk: int = TEKRAR_EN_AZ_KELIME) -> str | None:
    """Metinde örtüşmeden iki kez geçen ilk `uzunluk` kelimelik dizi (yoksa None)."""
    # Türkçe küçük harf: casefold() "İ"yi "i̇" (i + nokta) yapar, "I"yı "i" bırakır
    kelimeler = [k.replace("İ", "i").replace("I", "ı").lower() for k in kelimeleri_bul(metin)]
    ilk_gorulen: dict[tuple[str, ...], int] = {}
    for i in range(len(kelimeler) - uzunluk + 1):
        dizi = tuple(kelimeler[i:i + uzunluk])
        onceki = ilk_gorulen.setdefault(dizi, i)
        if onceki != i and i - onceki >= uzunluk:
            return " ".join(dizi)
    return None


def cikarim_suphesi(metin: str, atesman: float, kopya_sayfasi: bool = False) -> str | None:
    """Birim olası bir metin çıkarma sorunu taşıyorsa nedeni, yoksa None.

    - Ateşman ≥ 0: aynı 10 kelimelik dizi örtüşmeden iki kez geçiyorsa "tekrar".
    - Ateşman < 0 tek başına çıkarım sorunu DEĞİLDİR (gerçek aşırı uzun cümle de negatif puan alır; sürüm 6'dan beri):
      ancak tekrarlı metin kanıtı varsa çıkarım sorunudur — sayfada kopya metin katmanı temizlendiyse "kopya_katman",
      metinde aynı 12 kelimelik dizi iki kez geçiyorsa "tekrar". Kanıt yoksa birim ölçülür ve gerekirse sınıf üstü
      okunabilirlik bulgusu olur.
    """
    if atesman < 0:
        if kopya_sayfasi:
            return "kopya_katman"
        if tekrar_eden_dizi(metin, NEGATIF_TEKRAR_EN_AZ_KELIME):
            return "tekrar"
        return None
    if tekrar_eden_dizi(metin):
        return "tekrar"
    return None


def _birlestir(konumlar: list[Konum]) -> Konum:
    return (min(k[0] for k in konumlar), min(k[1] for k in konumlar),
            max(k[2] for k in konumlar), max(k[3] for k in konumlar))


def birimleri_olustur(paragraflar: Iterable[Paragraf], kopya_sayfalari: Iterable[int] = ()) -> tuple[list[Birim], Counter]:
    """Gövde paragraflarını değerlendirme birimlerine ayırır; atlananları sayar.

    - Cümle sonu işareti olmayan paragraflar ve sözlükçe paragrafları atlanır
      (bkz. atlama_nedeni).
    - EN_AZ_KELIME'den kısa paragraflar aynı sayfadaki sonraki gövde paragraflarıyla
      birleştirilir; sayfanın sonunda kalan kısa parça bir öncekine eklenir.
    - Sayfada toplam EN_AZ_KELIME kelimelik gövde metni yoksa sayfa atlanır.
    - Ulusal metin sayfaları (İstiklal Marşı, Gençliğe Hitabe, Öğrenci Andı; bkz. ulusal_metin.py) hiç alınmaz.
    - `kopya_sayfalari`: kopya metin katmanı temizlenen sayfalar (çıkarım sorunu kanıtı; bkz. cikarim_suphesi).
    """
    kopya = set(kopya_sayfalari)
    sayfalar: dict[int, list[Paragraf]] = defaultdict(list)
    for p in ulusal_metinleri_ayikla(paragraflar):  # İstiklal Marşı, Gençliğe Hitabe, Öğrenci Andı ölçüm dışı
        if p.tur in INCELENEN_TURLER:
            sayfalar[p.sayfa].append(p)

    birimler: list[Birim] = []
    atlanan: Counter = Counter()
    for sayfa_no in sorted(sayfalar):
        gruplar: list[list[Paragraf]] = []
        mevcut: list[Paragraf] = []
        mevcut_kelime = 0
        for p in sayfalar[sayfa_no]:
            neden = atlama_nedeni(p.metin)
            if neden:
                atlanan[neden] += 1
                continue
            mevcut.append(p)
            mevcut_kelime += len(kelimeleri_bul(p.metin))
            if mevcut_kelime >= EN_AZ_KELIME:
                gruplar.append(mevcut)
                mevcut, mevcut_kelime = [], 0
        if mevcut:
            if gruplar:
                gruplar[-1].extend(mevcut)
            else:
                atlanan["kisa_sayfa"] += len(mevcut)
        birimler.extend(_birim(sayfa_no, g, sayfa_no in kopya) for g in gruplar)
    return birimler, atlanan

def _birim(sayfa_no: int, grup: list[Paragraf], kopya_sayfasi: bool = False) -> Birim:
    metin = " ".join(p.metin for p in grup)
    cumleler = cumlelere_ayir(metin)
    metrikler = metrikleri_hesapla(cumleler)
    return Birim(
        sayfa=sayfa_no,
        paragraflar=[p.paragraf for p in grup],
        metin=metin,
        konum=_birlestir([p.konum for p in grup]),
        cumleler=cumleler,
        metrikler=metrikler,
        suphe=cikarim_suphesi(metin, metrikler.atesman, kopya_sayfasi) if metrikler.hazir else None,
    )


@dataclass
class Esik:
    """Bulgu eşiği ve dayanağı: Ateşman puanı p10'un altındaki birimler bulgu alır."""

    yontem: str  # "sinif_referansi" ya da "kitap_ici"
    p10: float
    ortanca: float
    sinif_referansi: SinifReferansi | None = None


def _varsayilan_referans() -> Referans:
    try:
        referans = referans_yukle()
    except FileNotFoundError:
        return Referans()  # tablo yok: kitabın kendi dağılımı kullanılır
    if referans.olcum_surumu != OLCUM_SURUMU:
        warnings.warn(
            f"referans.json ölçüm sürümü {referans.olcum_surumu}, kod sürümü {OLCUM_SURUMU}: referans eski "
            "ölçümle üretilmiş; python -m dkds referans ile yeniden üretin.", stacklevel=3)
    return referans


class OkunabilirlikAnalizoru:
    """Gövde paragraflarının okunabilirliğini kitabın sınıfındaki referans dağılımla karşılaştırır.

    Kural: bir birimin Ateşman puanı, kitabın sınıfındaki referans dağılımın %10 diliminin altındaysa
    (yani o sınıf kitaplarındaki paragrafların %90'ından daha zorsa) bulgu üretilir. Referans
    tablosunda olmayan sınıflarda (ör. 1-2, 10-12) kitabın kendi %10 dilimi kullanılır ve açıklama
    bunu söyler. Ateşman'ın puan → sınıf tablosu yalnızca bilgi olarak gösterilir: Türkçe ders
    kitabı metnini sistematik olarak çok zor gösterdiği için karar vermekte kullanılmaz.
    """

    def __init__(self, sinif: int, referans: Referans | None = None) -> None:
        if not 1 <= sinif <= 12:
            raise ValueError("sınıf 1 ile 12 arasında olmalı")
        self.sinif = sinif
        self.referans = referans if referans is not None else _varsayilan_referans()

    # ------------------------------------------------------------------ değerlendirme birimleri

    def birimleri_olustur(self, paragraflar: Iterable[Paragraf], kopya_sayfalari: Iterable[int] = ()) -> tuple[list[Birim], Counter]:
        return birimleri_olustur(paragraflar, kopya_sayfalari)

    # ------------------------------------------------------------------ analiz

    def analiz_et(self, paragraflar: Iterable[Paragraf]) -> list[Bulgu]:
        return self.incele(paragraflar).bulgular

    def esik_belirle(self, birimler: list[Birim]) -> Esik | None:
        """Sınıfın referansı varsa onun %10 dilimi, yoksa kitabın kendi %10 dilimi."""
        yakin = self.referans.en_yakin_sinif(self.sinif)  # referansta olmayan sınıfta (1-2, 10-12) en yakın sınıf
        referans = self.referans.sinif(yakin) if yakin is not None else None
        if referans:
            return Esik("sinif_referansi", referans.atesman.p10, referans.atesman.ortanca, referans)
        if not birimler:
            return None
        puanlar = [b.metrikler.atesman for b in birimler]
        return Esik("kitap_ici", yuzdelik(puanlar, 0.1), yuzdelik(puanlar, 0.5))

    def incele(self, paragraflar: Iterable[Paragraf], kopya_sayfalari: Iterable[int] = ()) -> OkunabilirlikSonucu:
        """`kopya_sayfalari`: CikarimSonucu.kopya_katman_sayfalari (negatif puanlı birimde çıkarım sorunu kanıtı)."""
        birimler, atlanan = self.birimleri_olustur(paragraflar, kopya_sayfalari)
        suphe_birimleri = [b for b in birimler if b.metrikler.hazir and b.suphe]
        birimler = [b for b in birimler if b.olculebilir]
        toplam = Metrikler()
        for b in birimler:
            toplam = toplam + b.metrikler

        esik = self.esik_belirle(birimler)
        kitap_oks = toplam.ortalama_cumle_uzunlugu if toplam.hazir else 0.0
        bulgular = [self._bulgu(b, esik, kitap_oks) for b in birimler if esik and b.metrikler.atesman < esik.p10]
        ozet = self._ozet(birimler, toplam, atlanan, esik)
        ozet["isaretlenen_birim"] = len(bulgular)
        ozet["isaretlenen_oran"] = len(bulgular) / len(birimler) if birimler else 0.0
        ozet["cikarim_suphesi_birim"] = len(suphe_birimleri)
        cikarim_bulgulari = [self._cikarim_bulgusu(b) for b in suphe_birimleri]
        return OkunabilirlikSonucu(bulgular=bulgular + cikarim_bulgulari, ozet=ozet)

    @staticmethod
    def _cikarim_bulgusu(b: Birim) -> Bulgu:
        """Okunabilirlik sorunu değil, olası metin çıkarma sorunu (yazımdaki karakter_kaybı gibi)."""
        puan = b.metrikler.atesman
        if b.suphe == "kopya_katman":
            neden = (f"Ateşman puanı {sayi_yaz(puan)} (0'ın altında, {sayi_yaz(b.metrikler.ortalama_cumle_uzunlugu)} "
                     "kelimelik cümle) ve bu sayfada kopya metin katmanı temizlendi: satırlar iç içe geçmiş olabilir.")
        else:
            dizi = tekrar_eden_dizi(b.metin) or tekrar_eden_dizi(b.metin, NEGATIF_TEKRAR_EN_AZ_KELIME)
            neden = f"Metinde aynı kelime dizisi iki kez geçiyor («{dizi}»): kopya metin katmanı olabilir."
        return Bulgu(
            sayfa=b.sayfa, paragraf=b.paragraflar[0], kriter=KRITER,
            sorunlu_metin=_kisalt(b.metin, 40) if len(b.metin) > SORUNLU_METIN_EN_FAZLA else b.metin,
            aciklama=(f"Olası metin çıkarma sorunu, okunabilirlik bulgusu değil. {neden} Birim okunabilirlik "
                      "ölçümüne ve referansa katılmadı; basılı sayfayla karşılaştırılmalı."),
            guven=0.3, oneri="Basılı sayfadaki metinle karşılaştırın; çıkarım hatasıysa düzeltilmeli.",
            konum=b.konum, tur="cikarim_sorunu",
        )

    def _referans_ifadesi(self, puan: float, esik: Esik) -> str:
        """Bulgunun referansa dayalı ilk cümlesi."""
        ref_sinif = esik.sinif_referansi.sinif if esik.sinif_referansi else self.sinif
        if esik.yontem == "kitap_ici":
            kapsam = self.referans.kapsam
            kapsam_metni = (f"referans {kapsam[0]}-{kapsam[1]}. sınıf kitaplarını kapsıyor" if kapsam
                            else "referans tablosu bulunamadı")
            return (f"Bu paragraf, bu kitaptaki paragrafların %90'ından daha zor (Ateşman puanı {sayi_yaz(puan)}; "
                    f"kitabın %10 sınırı {sayi_yaz(esik.p10)}, ortancası {sayi_yaz(esik.ortanca)}). "
                    f"{self.sinif}. sınıf için referans tablosu yok ({kapsam_metni}); bu yüzden kitabın kendi "
                    "dağılımı kullanıldı.")
        sinif, araliga = self.referans.tipik_duzey(puan)
        if araliga:
            r = self.referans.sinif(sinif)
            tipik = (f"{sinif}. sınıf kitaplarının tipik düzeyinde (o sınıfın paragraflarının %10-%90 aralığı "
                     f"{sayi_yaz(r.atesman.p10)}-{sayi_yaz(r.atesman.p90)} içinde)")
        else:
            tipik = (f"referanstaki hiçbir sınıfın tipik aralığına girmiyor: {sinif}. sınıf kitaplarındaki "
                     "paragrafların da %90'ından daha zor")
        yakin_notu = (f" {self.sinif}. sınıf için referans yok; en yakın referans sınıfı olan {ref_sinif}. sınıf kullanıldı."
                      if ref_sinif != self.sinif else "")
        return (f"Bu paragraf, {ref_sinif}. sınıf kitaplarındaki paragrafların %90'ından daha zor "
                f"(Ateşman puanı {sayi_yaz(puan)}; {ref_sinif}. sınıf referansında %10 sınırı "
                f"{sayi_yaz(esik.p10)}, ortanca {sayi_yaz(esik.ortanca)}); {tipik}.{yakin_notu}")

    def _bulgu(self, b: Birim, esik: Esik, kitap_oks: float) -> Bulgu:
        m = b.metrikler
        puan = m.atesman
        yod = m.bezirci_yilmaz

        kelime_heceleri: dict[str, int] = {}
        for k in kelimeleri_bul(b.metin):
            kelime_heceleri.setdefault(k.casefold(), hece_say(k))
        en_uzunlar = sorted(kelime_heceleri.items(), key=lambda kv: (-kv[1], -len(kv[0]), kv[0]))
        en_uzunlar = ", ".join(f"{k} ({h} hece)" for k, h in en_uzunlar[:EN_UZUN_KELIME_SAYISI])

        yod_metni = f"Bezirci-Yılmaz puanı {sayi_yaz(yod)} ({bezirci_yilmaz_duzeyi(yod)})"
        if esik.sinif_referansi:
            by = esik.sinif_referansi.bezirci_yilmaz
            yod_metni += (f"; {esik.sinif_referansi.sinif}. sınıf referansının ortancası {sayi_yaz(by.ortanca)}, "
                          f"%90 sınırı {sayi_yaz(by.p90)}")
        aciklama = (
            f"{self._referans_ifadesi(puan, esik)} {yod_metni}. "
            f"Ortalama cümle uzunluğu {sayi_yaz(m.ortalama_cumle_uzunlugu)} kelime "
            f"(kitap ortalaması {sayi_yaz(kitap_oks)}), kelime başına {sayi_yaz(m.hece_kelime, 2)} hece. "
            f"En uzun kelimeler: {en_uzunlar}. "
            f"Ateşman tablosuna göre {atesman_duzeyi(puan)} düzeyi (yalnızca bilgi)."
        )
        if len(b.paragraflar) > 1:
            aciklama += (f" {len(b.paragraflar)} kısa gövde paragrafı birleştirilerek değerlendirildi "
                         f"(paragraf {b.paragraflar[0]}–{b.paragraflar[-1]}).")

        # Güven: puan eşiğin ne kadar altındaysa o kadar yüksek (eşik ile ortanca arasındaki
        # mesafe kadar aşağıdayken üst sınır 0,7)
        genislik = max(esik.ortanca - esik.p10, 1e-9)
        guven = 0.4 + 0.3 * min(1.0, (esik.p10 - puan) / genislik)
        return Bulgu(
            sayfa=b.sayfa, paragraf=b.paragraflar[0], kriter=KRITER,
            sorunlu_metin=_kisalt(b.metin, 40) if len(b.metin) > SORUNLU_METIN_EN_FAZLA else b.metin,
            aciklama=aciklama, guven=guven,
            oneri=self._oneri(b), konum=b.konum, tur="sinif_ustu",
        )

    @staticmethod
    def _oneri(b: Birim) -> str:
        en_uzun = max(b.cumleler, key=lambda c: len(kelimeleri_bul(c)))
        n = len(kelimeleri_bul(en_uzun))
        nokta = bolme_noktasi(en_uzun)
        if nokta:
            ilk, ikinci = nokta
            return (f"En uzun cümle {n} kelime; şu noktadan iki cümleye bölünebilir: "
                    f"«{_kisalt(ilk, 6, sondan=True)}» | «{_kisalt(ikinci, 6)}»")
        return (f"En uzun cümle {n} kelime: «{_kisalt(en_uzun, 12)}». Daha kısa cümlelere bölünmeli "
                "ve uzun kelimeler sadeleştirilmeli.")

    # ------------------------------------------------------------------ kitap özeti

    def _ozet(self, birimler: list[Birim], toplam: Metrikler, atlanan: Counter, esik: Esik | None) -> dict:
        ozet: dict = {"sinif": self.sinif, "birim_sayisi": len(birimler),
                      "atlanan": dict(atlanan), "kelime": toplam.kelime, "cumle": toplam.cumle}
        if not toplam.hazir:
            return ozet
        atesman, yod = toplam.atesman, toplam.bezirci_yilmaz
        puanlar = sorted(b.metrikler.atesman for b in birimler)
        medyan = statistics.median(puanlar)
        ozet.update(
            ortalama_cumle_uzunlugu=toplam.ortalama_cumle_uzunlugu,
            hece_kelime=toplam.hece_kelime,
            atesman={"puan": atesman, "duzey": atesman_duzeyi(atesman)},
            bezirci_yilmaz={"puan": yod, "duzey": bezirci_yilmaz_duzeyi(yod)},
            # Birim başına Ateşman dağılımı: kitabı referansla ve diğer kitaplarla karşılaştırmak için
            atesman_dagilimi={
                "ortalama": statistics.fmean(puanlar), "std": statistics.pstdev(puanlar), "medyan": medyan,
                "p10": yuzdelik(puanlar, 0.1), "p90": yuzdelik(puanlar, 0.9),
            },
        )
        if esik:
            kullanilan = esik.sinif_referansi.sinif if esik.sinif_referansi else self.sinif
            referans = {"yontem": esik.yontem, "sinif": kullanilan, "istenen_sinif": self.sinif,
                        "yakin_referans": kullanilan != self.sinif, "p10": esik.p10, "ortanca": esik.ortanca,
                        "medyan_farki": medyan - esik.ortanca}
            if esik.sinif_referansi:
                r = esik.sinif_referansi
                referans.update(ara_deger=r.ara_deger, kitaplar=r.kitaplar, birim_sayisi=r.birim_sayisi,
                                kaynak_siniflar=r.kaynak_siniflar)
            ozet["referans"] = referans
        en_zorlar = sorted(birimler, key=lambda b: b.metrikler.atesman)[:EN_ZOR_PARAGRAF_SAYISI]
        ozet["en_zor_paragraflar"] = [
            {
                "sayfa": b.sayfa, "paragraflar": b.paragraflar,
                "atesman": b.metrikler.atesman, "atesman_duzeyi": atesman_duzeyi(b.metrikler.atesman),
                "bezirci_yilmaz": b.metrikler.bezirci_yilmaz,
                "kelime": b.metrikler.kelime, "cumle": b.metrikler.cumle,
                "ortalama_cumle_uzunlugu": b.metrikler.ortalama_cumle_uzunlugu,
                "metin": _kisalt(b.metin, 30),
            }
            for b in en_zorlar
        ]
        return ozet
