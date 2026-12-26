"""Paragraf ve cümle dili: Türkçe / İngilizce / karışık (çevrimdışı, ek kütüphanesiz sezgisel kural).

İngilizce ders kitabında her İngilizce kelime "bilinmeyen kelime" ve her İngilizce paragraf "sınıf düzeyinin üstünde" olurdu;
Türkçe kriterler yalnızca Türkçe kısımlara uygulanır. Karar iki işarete dayanır:
  - İngilizce işlev sözcükleri ("the", "is", "you", "my"...; Türkçede de anlamlı olanlar ("on", "at", "an", "do") listede yok),
  - Türkçe'ye özgü işaretler: ç ğ ı ö ş ü harfli küçük harfli kelimeler (özel adlar sayılmaz: büyük harfle başlayanlar) ve
    Türkçe işlev sözcükleri ("ve", "bir", "için", "bu"...).
Kısa birimlerde (4 kelimeden az: başlık, kelime listesi, madde) belirleme yapılmaz ("belirsiz"); sayfadaki diğer paragrafların
çoğunluğu, o da yoksa kitabın baskın dili kullanılır. Türkçe kitaplarda belirsiz her zaman Türkçe sayılır (eski davranış).
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

from ..models import Paragraf

TR, EN, KARISIK, BELIRSIZ = "tr", "en", "karisik", "belirsiz"

INGILIZCE_ISLEV = frozenset("""
the and is are was were be been am of to you your my his her he she it its we they them this that these those with for from
have has had do does did can could will would should what where when who whom whose why how not but or if because there here
about our their very like want need please yes no thank thanks hello hi good morning afternoon evening name old years from live
likes likes look listen read write say tell ask answer match complete choose circle fill colour color
""".split()) - {"no", "name", "old", "live", "hi", "good", "look", "like", "likes", "want", "need", "read", "write", "say",
              "say", "tell", "ask", "answer", "match", "complete", "choose", "circle", "fill", "colour", "color", "years",
              "from", "yes", "please", "thank", "thanks", "hello", "morning", "afternoon", "evening", "listen", "very"}
TURKCE_ISLEV = frozenset("""
ve bir bu şu ile için de da ki mi mı mu mü ama fakat çünkü gibi kadar daha çok en hangi nasıl neden niçin kim ne
olarak olan olur oldu olmak değil var yok ise ya veya hem ancak sonra önce göre arasında üzerinde içinde
""".split())
_KELIME = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
_CUMLE = re.compile(r"(?<=[.!?…])\s+(?=[A-ZÇĞİÖŞÜ\"“(])")
_TR_HARF = re.compile(r"[çğıöşüÇĞİÖŞÜ]")

EN_AZ_KELIME = 4
EN_AZ_ISLEV = 2
EN_ISLEV_ORANI = 0.20
SAYFA_COGUNLUGU = 0.7
KITAP_BASKIN_ORANI = 0.4


def _ozellikler(metin: str) -> tuple[int, int, int, int]:
    """(kelime sayısı, İngilizce işlev sözcüğü, Türkçe işaret, küçük harfli Türkçe harfli kelime)"""
    n = en = tr = harfli = 0
    for m in _KELIME.finditer(metin):
        k = m.group()
        if len(k) == 1:  # tek harf (bulmaca, şık işareti, "I"/"a") dil kanıtı değildir; "o" ve "her" iki dilde de var
            continue
        n += 1
        kucuk = k.split("'")[0].split("’")[0].replace("İ", "i").replace("I", "ı").lower()
        en += kucuk in INGILIZCE_ISLEV and not _TR_HARF.search(k)
        turkce_harf = bool(_TR_HARF.search(k)) and not k[0].isupper()
        harfli += turkce_harf
        tr += turkce_harf or (kucuk in TURKCE_ISLEV and "'" not in k and "’" not in k)
    return n, en, tr, harfli


def birim_dili(metin: str) -> str:
    """Tek bir metin parçasının (paragraf ya da cümle) dili; yeterli kanıt yoksa BELIRSIZ."""
    kelimeler = [m.group() for m in _KELIME.finditer(metin)]
    if len(kelimeler) >= 3 and all(len(k) == 1 for k in kelimeler):
        # aralıklı harf dizisi ("M O Ğ O L İ S T A N"): Türkçe'ye özgü harf varsa Türkçe kanıt, yoksa (bulmaca) belirsiz
        return TR if _TR_HARF.search(metin) else BELIRSIZ
    n, en, tr, harfli = _ozellikler(metin)
    if n < EN_AZ_KELIME:
        return BELIRSIZ
    if en >= EN_AZ_ISLEV and en / n >= EN_ISLEV_ORANI and harfli / n < 0.05 and en >= 3 * (tr - harfli):
        return EN
    if tr >= 1 and tr / n >= 0.1 and en <= tr:
        return TR
    if en == 0 and tr >= 1:
        return TR
    return BELIRSIZ


def paragraf_dili(metin: str) -> str:
    """Paragrafın dili: tümü Türkçe/İngilizce ya da cümleler iki dilde güvenle ayrışıyorsa KARISIK."""
    genel = birim_dili(metin)
    cumleler = [c for c in _CUMLE.split(metin) if c.strip()]
    if len(cumleler) >= 2:
        diller = {birim_dili(c) for c in cumleler} - {BELIRSIZ}
        if diller == {TR, EN}:
            return KARISIK
    return genel


def ingilizce_cumleleri_maskele(metin: str) -> str:
    """KARISIK paragrafta İngilizce cümleleri aynı uzunlukta boşlukla değiştirir (konumlar bozulmaz)."""
    sonuc, konum = [], 0
    for m in re.finditer(r"\S.*?(?:[.!?…](?=\s+[A-ZÇĞİÖŞÜ\"“(])|$)", metin, flags=re.S):
        sonuc.append(metin[konum:m.start()])
        parca = m.group()
        sonuc.append(re.sub(r"\S", " ", parca) if birim_dili(parca) == EN else parca)
        konum = m.end()
    sonuc.append(metin[konum:])
    return "".join(sonuc)


def kitap_dilleri(paragraflar: Iterable[Paragraf]) -> dict[tuple[int, int], str]:
    """{(sayfa, paragraf): TR/EN/KARISIK}; BELIRSIZ olanlar İngilizce ağırlıklı kitapta İngilizce (sayfada kesin Türkçe
    çoğunluk yoksa), diğer kitaplarda sayfanın kesin çoğunluğundan, o da yoksa Türkçe sayılır."""
    paragraflar = list(paragraflar)
    ham = {(p.sayfa, p.paragraf): paragraf_dili(p.metin) for p in paragraflar}
    sayfa_sayac: dict[int, Counter] = {}
    for p in paragraflar:
        sayfa_sayac.setdefault(p.sayfa, Counter())[ham[(p.sayfa, p.paragraf)]] += 1
    kesin = Counter()
    for sayac in sayfa_sayac.values():
        kesin.update({d: v for d, v in sayac.items() if d != BELIRSIZ})
    toplam_kesin = sum(kesin.values())
    kitap_ingilizce = toplam_kesin > 0 and kesin[EN] / toplam_kesin >= KITAP_BASKIN_ORANI
    sonuc = {}
    for p in paragraflar:
        anahtar = (p.sayfa, p.paragraf)
        dil = ham[anahtar]
        if dil == BELIRSIZ:
            sayac = sayfa_sayac[p.sayfa]
            kesin_sayfa = sum(v for d, v in sayac.items() if d != BELIRSIZ)
            if kitap_ingilizce and not (kesin_sayfa >= 2 and sayac[TR] > sayac[EN]):
                # İngilizce ağırlıklı kitapta dili belirsiz birim (kelime listesi, tema kutusu, tanım) İngilizcedir;
                # yalnızca sayfada kesin Türkçe birimler İngilizceden çoksa (harita, künye, ulusal metin) Türkçe kalır
                dil = EN
            elif kesin_sayfa >= 2 and sayac[EN] / kesin_sayfa >= SAYFA_COGUNLUGU:
                dil = EN
            else:
                dil = TR
        sonuc[anahtar] = dil
    return sonuc


# Kitabın paragraflarının bu oranı kadarı İngilizceyse kitap "dil ayrımı yapılan" kitaptır. Türkçe kitaplarda yalnızca
# kaynakçadaki İngilizce başlıklar vardır (altı kitapta %0 - %0,3); orada eski davranış aynen sürer (hepsi Türkçe sayılır).
KITAP_EN_ESIGI = 0.03


def dilleri_ayir(paragraflar: Iterable[Paragraf]) -> tuple[list[Paragraf], list[Paragraf], dict]:
    """(Türkçe kriterlere girecek paragraflar, İngilizce paragraflar, özet).

    Türkçe liste: Türkçe paragraflar olduğu gibi; karışık paragraflarda İngilizce cümleler boşlukla maskelenir (konumlar
    korunur); İngilizce paragraflar listede yoktur. Kitabın İngilizce oranı KITAP_EN_ESIGI'nin altındaysa hiçbir şey
    ayrılmaz (Türkçe kitaplarda sonuçlar dil tanımasından etkilenmez)."""
    from dataclasses import replace

    paragraflar = list(paragraflar)
    diller = kitap_dilleri(paragraflar)
    toplam = len(paragraflar) or 1
    en = [p for p in paragraflar if diller[(p.sayfa, p.paragraf)] == EN]
    karisik = [p for p in paragraflar if diller[(p.sayfa, p.paragraf)] == KARISIK]
    kelime_toplam = sum(len(_KELIME.findall(p.metin)) for p in paragraflar) or 1
    ozet = {"paragraf": len(paragraflar), "ingilizce_paragraf": 0, "karisik_paragraf": 0,
            "ingilizce_oran": 0.0, "ayrildi": False}
    if (len(en) + len(karisik)) / toplam < KITAP_EN_ESIGI:
        return paragraflar, [], ozet
    turkce = []
    for p in paragraflar:
        d = diller[(p.sayfa, p.paragraf)]
        if d == EN:
            continue
        turkce.append(replace(p, metin=ingilizce_cumleleri_maskele(p.metin)) if d == KARISIK else p)
    ingilizce_kelime = sum(len(_KELIME.findall(p.metin)) for p in en)
    ozet.update(ingilizce_paragraf=len(en), karisik_paragraf=len(karisik), ayrildi=True,
                ingilizce_oran=round(ingilizce_kelime / kelime_toplam, 4),
                ingilizce_sayfalar=sorted({p.sayfa for p in en}))
    return turkce, en, ozet
