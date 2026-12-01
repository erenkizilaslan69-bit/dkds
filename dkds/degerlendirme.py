"""Hata yerleştirilmiş test seti ile ölçüm (kesinlik / duyarlılık).

Kitabın çıkarılmış paragraflarının KOPYASINA (PDF değişmez) sabit tohumlu rastgele üreteçle bilinen yerlere hata
yerleştirilir, analizörler hem özgün hem değiştirilmiş metinde çalıştırılır:

- **Duyarlılık (recall)** = bulunan / yerleştirilen, hata türü başına. "Görünür" sütunu, bulgunun panelin varsayılan
  süzgecinde de görünüp görünmediğidir (güven ≥ 0,5 ve çıkarım türü değil).
- **Yanlış alarm**: değiştirilmiş metinde çıkan ama özgün metinde olmayan ve hiçbir yerleştirilmiş hataya denk gelmeyen
  bulgular. Toleransın İÇİNDE kalan tutarlılık değişiklikleri bulgu üretirse o da yanlış alarmdır.

Üç senaryo ayrı ayrı çalışır (yazım, tutarlılık, okunabilirlik); böylece bir türün yerleştirmesi öbür analizörün
sonucunu karıştırmaz. Paragraf başına en çok bir yerleştirme yapılır.
"""
from __future__ import annotations

import random
import re
from collections import Counter
from dataclasses import asdict, dataclass, field, replace

from .models import Bulgu, Paragraf

TOHUM = 2026
KITAPLAR = (("fen5", 5), ("sosyalbilgiler5", 5), ("turkce5", 5))
YAZIM_TURLERI = ("harf_silme", "harf_degistirme", "harf_yer_degistirme", "kelime_tekrari",
                 "noktalama_oncesi_bosluk", "kucuk_harfle_cumle")
YAZIM_KITAP_BASINA = 12  # her yazım türünden kitap başına (3 kitap x 12 = 36 >= 30)
TUTARLILIK_KITAP_BASINA = 12  # çelişki yerleştirmesi (varlıklı olgusu yeterli olan kitaplarda)
TOLERANS_ICI_KITAP_BASINA = 10
OKUNABILIRLIK_KITAP_BASINA = 8  # her okunabilirlik türünden
CELISKI_ORANI = 0.2  # tutarlılık: değer %20 değiştirilir
EN_AZ_KELIME = 15  # yazım yerleştirmesi için paragrafın en az kelimesi
CIKARIM_TURLERI = ("cikarim_sorunu", "karakter_kaybi")
GORUNUR_GUVEN = 0.5

KUCUK_HARFLER = "abcçdefgğhıijklmnoöprsştuüvyz"
_KELIME = re.compile(r"(?<![\w'’-])[a-zçğıöşü]{5,}(?![\w'’-])")
_HERHANGI_KELIME = re.compile(r"(?<![\w'’-])[^\W\d_]{2,}(?![\w'’-])")
_NOKTALAMA = re.compile(r"([^\W\d_]{2,})([,.;])(\s+)(?=[^\W\d_])")
_CUMLE_BASI = re.compile(r"([a-zçğıöşü]{2,}[.!?])(\s+)([A-ZÇĞİÖŞÜ])([a-zçğıöşü]{2,})")
_SAYI = re.compile(r"\d{1,3}(?:[. ]\d{3})+|\d+")


@dataclass
class Yerlestirme:
    """Yerleştirilmiş tek hata ve ölçüm sonucu."""

    kitap: str
    kriter: str  # yazim, tutarlilik, okunabilirlik
    tur: str  # harf_silme, ..., celiski, tolerans_ici, uzun_cumle
    sayfa: int
    paragraf: int
    once: str  # değiştirilen parça (ya da kaynak olgu cümlesi)
    sonra: str  # yerleştirilen parça
    hata_mi: bool = True  # False: toleransın içinde kalan değişiklik (bulgu ÇIKMAMALI)
    notlar: list[str] = field(default_factory=list)  # ör. "geçerli kelime oldu", "bağlaç/zamir tekrarı"
    bulundu: bool = False
    gorunur: bool = False
    sonuc: str = ""  # bulunan bulgunun türü ya da kaçırma nedeni


@dataclass
class KitapSonucu:
    kitap: str
    yerlestirmeler: list[Yerlestirme]
    ozgun_bulgu: Counter  # kriter -> özgün metindeki bulgu sayısı
    yanlis_alarm: dict  # kriter -> [eşleşmeyen yeni bulgu (sözlük)]


# ------------------------------------------------------------------ yardımcılar


def _kucuk_harf(sozcuk: str) -> str:
    return sozcuk.replace("I", "ı").replace("İ", "i").lower()


def _degistir(paragraflar: list[Paragraf], hedef: Paragraf, yeni_metin: str) -> None:
    i = next(i for i, p in enumerate(paragraflar) if p.sayfa == hedef.sayfa and p.paragraf == hedef.paragraf)
    paragraflar[i] = replace(paragraflar[i], metin=yeni_metin)


def _anahtar(b: Bulgu) -> tuple:
    return (b.sayfa, b.paragraf, b.kriter, b.tur, b.sorunlu_metin)


def yeni_bulgular(ozgun: list[Bulgu], degisik: list[Bulgu]) -> list[Bulgu]:
    """Değiştirilmiş metinde çıkıp özgünde çıkmayan bulgular (konum + tür + metin; aynı anahtar çoklu sayılır)."""
    kalan = Counter(_anahtar(b) for b in ozgun)
    sonuc = []
    for b in degisik:
        k = _anahtar(b)
        if kalan[k]:
            kalan[k] -= 1
        else:
            sonuc.append(b)
    return sonuc


def _gorunur(b: Bulgu) -> bool:
    return b.guven >= GORUNUR_GUVEN and b.tur not in CIKARIM_TURLERI


# ------------------------------------------------------------------ yazım hataları


def harf_islemi(sozcuk: str, tur: str, rng: random.Random) -> str:
    """Sözcüğe harf silme / değiştirme / yer değiştirme uygular (ilk harfe dokunmaz)."""
    i = rng.randrange(1, len(sozcuk) - 1)
    if tur == "harf_silme":
        return sozcuk[:i] + sozcuk[i + 1:]
    if tur == "harf_degistirme":
        yeni = rng.choice([h for h in KUCUK_HARFLER if h != sozcuk[i]])
        return sozcuk[:i] + yeni + sozcuk[i + 1:]
    # yer değiştirme: farklı iki komşu harf
    adaylar = [j for j in range(1, len(sozcuk) - 1) if sozcuk[j] != sozcuk[j + 1]]
    j = rng.choice(adaylar) if adaylar else i
    return sozcuk[:j] + sozcuk[j + 1] + sozcuk[j] + sozcuk[j + 2:]


def yazim_hatasi_yerlestir(metin: str, tur: str, rng: random.Random, gecerli_mi=None) -> tuple[str, str, str, list[str]] | None:
    """Metne tek bir yazım hatası yerleştirir: (yeni metin, önce, sonra, notlar) ya da uygun yer yoksa None.

    `gecerli_mi(sozcuk)`: morfolojik geçerlilik (verilirse harf işlemlerinde özgün sözcüğün geçerli olması aranır ve
    hatalı biçim de geçerliyse "geçerli kelime oldu" notu düşülür)."""
    notlar: list[str] = []
    if tur in ("harf_silme", "harf_degistirme", "harf_yer_degistirme"):
        adaylar = [m for m in _KELIME.finditer(metin) if m.start() > 0
                   and len(re.findall(rf"(?<!\w){re.escape(m.group())}(?!\w)", metin)) == 1
                   and (gecerli_mi is None or gecerli_mi(m.group()))]
        if not adaylar:
            return None
        m = rng.choice(adaylar)
        hatali = harf_islemi(m.group(), tur, rng)
        if hatali == m.group():
            return None
        if gecerli_mi is not None and gecerli_mi(hatali):
            notlar.append("geçerli kelime oldu")
        return metin[:m.start()] + hatali + metin[m.end():], m.group(), hatali, notlar
    if tur == "kelime_tekrari":
        adaylar = list(_HERHANGI_KELIME.finditer(metin))
        if not adaylar:
            return None
        m = rng.choice(adaylar)
        from .analiz.yazim import TEKRARLANAMAZ

        notlar.append("bağlaç/zamir tekrarı" if _kucuk_harf(m.group()) in TEKRARLANAMAZ else "içerik sözcüğü tekrarı")
        return metin[:m.end()] + " " + m.group() + metin[m.end():], m.group(), f"{m.group()} {m.group()}", notlar
    if tur == "noktalama_oncesi_bosluk":
        adaylar = [m for m in _NOKTALAMA.finditer(metin) if m.end() < len(metin)]
        if not adaylar:
            return None
        m = rng.choice(adaylar)
        sonra = f"{m.group(1)} {m.group(2)}"
        return metin[:m.start()] + sonra + metin[m.start(2) + 1:], m.group(1) + m.group(2), sonra, notlar
    if tur == "kucuk_harfle_cumle":
        adaylar = [m for m in _CUMLE_BASI.finditer(metin)
                   if gecerli_mi is None or gecerli_mi(_kucuk_harf(m.group(3) + m.group(4)))]
        if not adaylar:
            return None
        m = rng.choice(adaylar)
        sozcuk = m.group(3) + m.group(4)
        kucuk = _kucuk_harf(m.group(3)) + m.group(4)
        return metin[:m.start(3)] + kucuk + metin[m.end(4):], sozcuk, kucuk, notlar
    raise ValueError(tur)


def _yazim_eslesir(y: Yerlestirme, b: Bulgu) -> bool:
    if (b.sayfa, b.paragraf) != (y.sayfa, y.paragraf) or b.kriter != "yazim":
        return False
    metin = _kucuk_harf(b.sorunlu_metin)
    if y.tur in ("harf_silme", "harf_degistirme", "harf_yer_degistirme"):
        return _kucuk_harf(y.sonra) in metin
    if y.tur == "kelime_tekrari":
        return b.tur == "tekrar"
    if y.tur == "noktalama_oncesi_bosluk":
        return b.tur == "noktalama_oncesi_bosluk"
    if y.tur == "kucuk_harfle_cumle":
        return b.tur == "kucuk_harfle_cumle" and _kucuk_harf(y.sonra) in metin
    return False


def yazim_senaryosu(kitap: str, paragraflar: list[Paragraf], rng: random.Random, analizor=None,
                    kitap_basina: int = YAZIM_KITAP_BASINA):
    from .analiz.yazim import YazimAnalizoru, denetlenen_paragraflar

    analizor = analizor or YazimAnalizoru()
    ozgun = analizor.analiz_et(paragraflar)
    bulgulu = {(b.sayfa, b.paragraf) for b in ozgun}
    adaylar = [p for p in denetlenen_paragraflar(paragraflar)
               if p.tur == "govde" and len(p.metin.split()) >= EN_AZ_KELIME and (p.sayfa, p.paragraf) not in bulgulu]
    rng.shuffle(adaylar)
    gecerli_mi = analizor.morfoloji.gecerli_mi if analizor.morfoloji else None
    degisik = list(paragraflar)
    yerlestirmeler: list[Yerlestirme] = []
    for tur in YAZIM_TURLERI:
        sayac = 0
        while sayac < kitap_basina and adaylar:
            p = adaylar.pop()
            sonuc = yazim_hatasi_yerlestir(p.metin, tur, rng, gecerli_mi)
            if sonuc is None:
                continue
            yeni_metin, once, sonra, notlar = sonuc
            _degistir(degisik, p, yeni_metin)
            yerlestirmeler.append(Yerlestirme(kitap, "yazim", tur, p.sayfa, p.paragraf, once, sonra, notlar=notlar))
            sayac += 1
    yeni = yeni_bulgular(ozgun, analizor.analiz_et(degisik))
    return yerlestirmeler, ozgun, _esle(yerlestirmeler, yeni, _yazim_eslesir)


# ------------------------------------------------------------------ tutarlılık

def _sayi_bicimle(sayi: int, ornek: str) -> str:
    """Sayıyı özgün yazımdaki binlik ayırıcıyla yazar ("9 500" -> boşluk, "384.000" -> nokta)."""
    duz = str(sayi)
    ayirici = " " if " " in ornek else "." if "." in ornek else ""
    if not ayirici or len(duz) <= 3:
        return duz
    parcalar = []
    while duz:
        parcalar.insert(0, duz[-3:])
        duz = duz[:-3]
    return ayirici.join(parcalar)


def _ifadeyi_degistir(olgu, yeni_ifade: str) -> str | None:
    bas = olgu.cumle.find(olgu.ifade)
    if bas < 0 or yeni_ifade == olgu.ifade:
        return None
    return olgu.cumle[:bas] + yeni_ifade + olgu.cumle[bas + len(olgu.ifade):]


def olgu_cumlesini_degistir(olgu, oran: float) -> str | None:
    """Olgunun cümlesindeki ilk sayıyı `oran` kadar değiştirir; değişmiyorsa (yuvarlama) None."""
    m = _SAYI.search(olgu.ifade)
    if not m:
        return None
    eski = int(re.sub(r"\D", "", m.group()))
    yeni = round(eski * (1 + oran))
    if yeni == eski:
        return None
    return _ifadeyi_degistir(olgu, olgu.ifade[:m.start()] + _sayi_bicimle(yeni, m.group()) + olgu.ifade[m.end():])


def olgu_cumlesini_yeniden_yaz(olgu) -> str | None:
    """Değeri DEĞİŞTİRMEDEN yazımı değiştirir (toleransın içinde kalan değişiklik): binlik ayırıcıyı kaldırır/ekler
    ("4.000" -> "4000", "9500" -> "9.500"), olmazsa sayının önüne "yaklaşık" ekler."""
    m = _SAYI.search(olgu.ifade)
    if not m:
        return None
    sayi = int(re.sub(r"\D", "", m.group()))
    if sayi >= 1000:
        yeni = str(sayi) if not m.group().isdigit() else _sayi_bicimle(sayi, "1.000")
        return _ifadeyi_degistir(olgu, olgu.ifade[:m.start()] + yeni + olgu.ifade[m.end():])
    if "yaklaşık" in olgu.ifade.lower() or "yaklaşık" in olgu.cumle.lower():
        return None
    return _ifadeyi_degistir(olgu, olgu.ifade[:m.start()] + "yaklaşık " + olgu.ifade[m.start():])


def tutarlilik_senaryosu(kitap: str, paragraflar: list[Paragraf], rng: random.Random,
                         celiski_sayisi: int = TUTARLILIK_KITAP_BASINA, tolerans_sayisi: int = TOLERANS_ICI_KITAP_BASINA):
    """Kitaptaki gerçek olgulardan (cümlesinde özel isim geçen, tek değerli) birinin değerini değiştirip cümleyi başka bir
    sayfanın başına yeni paragraf olarak ekler. Çelişki: %20 fark. Tolerans içi: farkın yarısı toleransın yarısı kadar."""
    from .analiz.tutarlilik import TutarlilikAnalizoru, celisiyor_mu
    from .analiz.ulusal_metin import ulusal_metin_sayfalari

    analizor = TutarlilikAnalizoru()
    ozgun = analizor.incele(paragraflar)
    olgular = [o for o in ozgun.olgular if o.varlik and o.varlik_kaynagi == "cumle" and o.alt == o.ust
               and _SAYI.search(o.ifade) and o.deger]
    rng.shuffle(olgular)
    ulusal = ulusal_metin_sayfalari(paragraflar)
    sayfalar = sorted({p.sayfa for p in paragraflar if p.tur == "govde" and p.sayfa not in ulusal})
    degisik = list(paragraflar)
    yerlestirmeler: list[Yerlestirme] = []
    kullanilan: set = set()
    istek = [("celiski", celiski_sayisi), ("tolerans_ici", tolerans_sayisi)]
    for tur, adet in istek:
        sayac = 0
        for o in olgular:
            if sayac >= adet:
                break
            anahtar = (o.anahtar, o.boyut)
            if anahtar in kullanilan:
                continue
            if tur == "celiski":
                # %20 fark, yuvarlama toleransının (iki olgu için toplam) açıkça dışında kalmalı: "yaklaşık 4 cm" ile
                # "yaklaşık 5 cm" çelişki sayılmaz, böyle olgular atlanır
                if CELISKI_ORANI * abs(o.deger) <= 2 * o.tolerans * (1 + CELISKI_ORANI):
                    continue
                cumle = olgu_cumlesini_degistir(o, CELISKI_ORANI)
            else:
                cumle = None
                if o.tolerans > 0:  # önce toleransın yarısı kadar sayısal değişiklik
                    oran = 0.5 * o.tolerans / abs(o.deger)
                    # yeni değer kitaptaki aynı varlık/boyuttaki BÜTÜN olgularla tolerans içinde kalmalı (yalnızca kaynakla
                    # değil): "yaklaşık 600 N" -> 628 N, başka sayfadaki kesin "600 N" ile çelişir
                    sahte = replace(o, alt=o.alt * (1 + oran), ust=o.ust * (1 + oran))
                    if not any(celisiyor_mu(sahte, k) for k in ozgun.olgular if k.anahtar == o.anahtar and k.boyut == o.boyut):
                        cumle = olgu_cumlesini_degistir(o, oran)
                cumle = cumle or olgu_cumlesini_yeniden_yaz(o)
            if cumle is None:
                continue
            hedefler = [s for s in sayfalar if s != o.sayfa]
            if not hedefler:
                continue
            sayfa = rng.choice(hedefler)
            ilk = next(i for i, p in enumerate(degisik) if p.sayfa == sayfa)
            yeni = Paragraf(sayfa=sayfa, paragraf=900 + len(yerlestirmeler), metin=cumle, konum=degisik[ilk].konum)
            degisik.insert(ilk, yeni)
            kullanilan.add(anahtar)
            yerlestirmeler.append(Yerlestirme(kitap, "tutarlilik", tur, sayfa, yeni.paragraf, o.cumle, cumle,
                                              hata_mi=tur == "celiski",
                                              notlar=[f"kaynak s.{o.sayfa}", f"{o.varlik} / {o.boyut}", o.ifade]))
            sayac += 1
    sonuc = analizor.incele(degisik)
    yeni = yeni_bulgular(ozgun.bulgular, sonuc.bulgular)
    belirsiz = {}
    for b in sonuc.belirsizler:
        for o in (b.a, b.b):
            belirsiz.setdefault((o.sayfa, o.paragraf), b.neden)
    olgusu_olan = {(o.sayfa, o.paragraf) for o in sonuc.olgular}

    def eslesir(y, b):
        return (y.sayfa, y.paragraf) in ((b.sayfa, b.paragraf), (b.ilgili_sayfa, b.ilgili_paragraf))

    eslesmeyen = _esle(yerlestirmeler, yeni, eslesir)
    for y in yerlestirmeler:
        if not y.bulundu:
            konum = (y.sayfa, y.paragraf)
            y.sonuc = (f"belirsiz (LLM'e gider): {belirsiz[konum]}" if konum in belirsiz else
                       "olgu çıkarılamadı" if konum not in olgusu_olan else "eşleşmedi / çelişki sayılmadı")
    return yerlestirmeler, ozgun.bulgular, eslesmeyen


# ------------------------------------------------------------------ okunabilirlik


def cumleleri_birlestir(metin: str, grup: int | None = None) -> str | None:
    """Paragrafın cümlelerini virgülle birleştirir: `grup` None ise hepsi tek cümle olur, sayıysa ardışık `grup`
    cümle bir cümle olur (gerçekçi uzun cümleler). En az 3 cümle gerekir."""
    from .analiz.okunabilirlik import cumlelere_ayir

    cumleler = [c.strip() for c in cumlelere_ayir(metin) if c.strip()]
    if len(cumleler) < 3:
        return None
    grup = grup or len(cumleler)
    sonuc = []
    for bas in range(0, len(cumleler), grup):
        parca = cumleler[bas:bas + grup]
        parcalar = []
        for i, c in enumerate(parca):
            govde = c.rstrip(".!?…").rstrip() if i < len(parca) - 1 else c
            ilk = govde.split()[0] if govde.split() else ""
            # sonraki cümlelerin ilk harfi küçültülür; kesmeli ya da tamamen büyük harfli ilk sözcük (özel isim) kalır
            if i > 0 and ilk[:1].isupper() and not re.search(r"['’]", ilk) and not ilk.isupper():
                govde = _kucuk_harf(govde[0]) + govde[1:]
            parcalar.append(govde)
        birlesik = ", ".join(parcalar)
        sonuc.append(birlesik if birlesik[-1:] in ".!?…" else birlesik + ".")
    return " ".join(sonuc)


OKUNABILIRLIK_TURLERI = {"uzun_cumle_tek": None, "uzun_cumle_uclu": 3}  # tür -> birleştirilen cümle sayısı


def okunabilirlik_senaryosu(kitap: str, paragraflar: list[Paragraf], rng: random.Random, sinif: int = 5,
                            adet: int = OKUNABILIRLIK_KITAP_BASINA, kopya_sayfalari=()):
    from .analiz.okunabilirlik import OkunabilirlikAnalizoru, cumlelere_ayir, kelimeleri_bul
    from .analiz.ulusal_metin import ulusal_metin_sayfalari

    analizor = OkunabilirlikAnalizoru(sinif)
    ozgun = analizor.incele(paragraflar, kopya_sayfalari)
    isaretli = {b.sayfa for b in ozgun.bulgular}
    ulusal = ulusal_metin_sayfalari(paragraflar)
    adaylar = [p for p in paragraflar if p.tur == "govde" and p.sayfa not in isaretli and p.sayfa not in ulusal
               and len(kelimeleri_bul(p.metin)) >= 40 and len(cumlelere_ayir(p.metin)) >= 4]
    rng.shuffle(adaylar)
    degisik = list(paragraflar)
    yerlestirmeler: list[Yerlestirme] = []
    sayfalar: set[int] = set()
    for tur, grup in OKUNABILIRLIK_TURLERI.items():
        sayac = 0
        for p in adaylar:
            if sayac >= adet:
                break
            if p.sayfa in sayfalar:
                continue
            yeni = cumleleri_birlestir(p.metin, grup)
            if not yeni:
                continue
            _degistir(degisik, p, yeni)
            sayfalar.add(p.sayfa)
            sayac += 1
            yerlestirmeler.append(Yerlestirme(kitap, "okunabilirlik", tur, p.sayfa, p.paragraf,
                                              f"{len(cumlelere_ayir(p.metin))} cümle", f"{len(cumlelere_ayir(yeni))} cümle"))
    sonuc = analizor.incele(degisik, kopya_sayfalari)
    yeni = yeni_bulgular(ozgun.bulgular, sonuc.bulgular)

    def eslesir(y, b):
        return b.sayfa == y.sayfa and b.tur == "sinif_ustu"

    eslesmeyen = _esle(yerlestirmeler, yeni, eslesir)
    for y in yerlestirmeler:
        if not y.bulundu:
            cikarim = any(b.sayfa == y.sayfa and b.tur == "cikarim_sorunu" for b in yeni)
            y.sonuc = "çıkarım şüphesi sanıldı" if cikarim else "eşik altına düşmedi"
    eslesmeyen = [b for b in eslesmeyen if not any(b.sayfa == y.sayfa for y in yerlestirmeler)]
    return yerlestirmeler, ozgun.bulgular, eslesmeyen


# ------------------------------------------------------------------ eşleştirme ve rapor


def _esle(yerlestirmeler: list[Yerlestirme], yeni: list[Bulgu], eslesir) -> list[Bulgu]:
    """Yeni bulguları yerleştirmelerle eşleştirir; eşleşmeyen yeni bulguları (yanlış alarm adayı) döndürür.
    Toleransın içindeki (hata olmayan) yerleştirmeye denk gelen bulgu da yanlış alarmdır."""
    eslesmeyen = []
    for b in yeni:
        uyan = [y for y in yerlestirmeler if eslesir(y, b)]
        if not uyan:
            eslesmeyen.append(b)
            continue
        for y in uyan:
            if not y.hata_mi:
                eslesmeyen.append(b)
            if not y.bulundu or (_gorunur(b) and not y.gorunur):
                y.bulundu = True
                y.gorunur = y.gorunur or _gorunur(b)
                y.sonuc = f"{b.tur} (güven {b.guven:.2f})"
    for y in yerlestirmeler:
        if not y.bulundu and not y.sonuc:
            y.sonuc = "bulgu yok"
    return eslesmeyen


def kitabi_degerlendir(kitap: str, paragraflar: list[Paragraf], sinif: int = 5, tohum: int = TOHUM,
                       yazim_analizoru=None, kopya_sayfalari=()) -> KitapSonucu:
    # her senaryonun kendi üreteci: bir senaryodaki değişiklik öbürünün yerleştirdiği hataları değiştirmez
    y1, o1, a1 = yazim_senaryosu(kitap, paragraflar, random.Random(f"{tohum}-{kitap}-yazim"), yazim_analizoru)
    y2, o2, a2 = tutarlilik_senaryosu(kitap, paragraflar, random.Random(f"{tohum}-{kitap}-tutarlilik"))
    y3, o3, a3 = okunabilirlik_senaryosu(kitap, paragraflar, random.Random(f"{tohum}-{kitap}-okunabilirlik"),
                                         sinif, kopya_sayfalari=kopya_sayfalari)
    return KitapSonucu(
        kitap, y1 + y2 + y3, Counter({"yazim": len(o1), "tutarlilik": len(o2), "okunabilirlik": len(o3)}),
        {"yazim": [asdict(b) for b in a1], "tutarlilik": [asdict(b) for b in a2],
         "okunabilirlik": [asdict(b) for b in a3]},
    )


def ozet_tablosu(sonuclar: list[KitapSonucu]) -> list[dict]:
    """Kriter + tür başına: yerleştirilen, bulunan, duyarlılık, varsayılan süzgeçte görünen."""
    satirlar = {}
    for s in sonuclar:
        for y in s.yerlestirmeler:
            k = satirlar.setdefault((y.kriter, y.tur), {"kriter": y.kriter, "tur": y.tur, "yerlestirilen": 0,
                                                       "bulunan": 0, "gorunur": 0, "hata_mi": y.hata_mi})
            k["yerlestirilen"] += 1
            k["bulunan"] += y.bulundu
            k["gorunur"] += y.gorunur
    for k in satirlar.values():
        n = k["yerlestirilen"] or 1
        k["duyarlilik"] = k["bulunan"] / n
        k["gorunur_oran"] = k["gorunur"] / n
    return list(satirlar.values())


def yanlis_alarm_tablosu(sonuclar: list[KitapSonucu]) -> list[dict]:
    satirlar = []
    for kriter in ("yazim", "tutarlilik", "okunabilirlik"):
        ozgun = sum(s.ozgun_bulgu[kriter] for s in sonuclar)
        alarm = [b for s in sonuclar for b in s.yanlis_alarm[kriter]]
        satirlar.append({"kriter": kriter, "ozgun_bulgu": ozgun, "yanlis_alarm": len(alarm),
                         "ornekler": [(b["sayfa"], b["tur"], b["sorunlu_metin"][:40]) for b in alarm[:5]]})
    return satirlar
