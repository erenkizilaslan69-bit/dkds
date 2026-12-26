"""İngilizce paragraflarda yazım denetimi (çevrimdışı, pyspellchecker sözlüğü). Yalnızca güvenli olduğunda bulgu üretir.

Yanlış alarmı azaltan kurallar: büyük harf içeren sözcükler (özel ad, kısaltma), 4 harften kısa sözcükler, rakamlı sözcükler,
kitapta (İngilizce paragraflarda) 3 ya da daha fazla kez geçen sözcükler (alan terimi / kitap kahramanı adı) ve İngiliz
yazımı ("colour", "centre", "realise") denetlenmez. Bulgu türü "ingilizce_yazim", kriter "yazim".
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

from ..models import Bulgu, Paragraf

KRITER = "yazim"
TUR = "ingilizce_yazim"
GUVEN = 0.6
EN_AZ_UZUNLUK = 4
ATLAMA_GECIS = 3
_SOZCUK = re.compile(r"[^\W\d_]+(?:['\u2019][^\W\d_]+)?")  # Unicode harfler ve düz/kıvrık kesme işareti
# Sözlükte olmayan ama geçerli yaygın sözcükler (pyspellchecker sözlüğünün eksikleri)
IZIN_LISTESI = frozenset({"hoodie", "playlist", "pyjamas", "pyjama", "selfie", "emoji", "podcast", "smartphone", "wifi"})
ANAGRAM_ESIGI = 3

# --- Alıştırma filtresi: bilerek hatalı yazılmış sözcük içeren etkinlikler -------------------------------------------
# Yönerge tetikleyicisi: "Find and correct the mistakes", "What is wrong", "Unscramble the words", "Put the letters in order"
_TETIKLEYICI = re.compile(
    r"\b(?:mistakes?|errors?)\b|\bwhat(?:'s|\u2019s| is) wrong\b|\bwrong (?:word|spelling|sentence)s?\b|\bunscramble\b|"
    r"\bscrambled\b|\bjumbled\b|\bletters in (?:the )?(?:correct |right )?order\b|\b(?:re)?arrange the letters\b|"
    r"\bmisspelled\b|\bspelling mistakes?\b|\bcorrect (?:the|these) (?:sentences|words|spelling)\b", re.I)
# Yeni etkinliğin yönergesi: emir kipiyle başlayan kısa paragraf ("Complete the table...", "Read the text...")
_YONERGE_FIILI = re.compile(
    r"^\W*(?:complete|read|match|write|listen|look|find|choose|circle|fill|answer|ask|work|talk|make|use|put|underline|tick|"
    r"number|order|unscramble|correct|say|tell|draw|think|check|discuss|compare|report|role-play|rewrite|rearrange|decide|"
    r"describe|imagine|repeat|sing|play|name|identify|label|cross|rewrite|look|study|choose|select|sort|group|classify|"
    r"fill in|act|practise|practice)\b", re.I)
YONERGE_EN_FAZLA_KELIME = 30


def alistirma_paragraflari(paragraflar: list[Paragraf]) -> set[tuple[int, int]]:
    """Hata ayıklama/düzeltme ya da harf sıralama alıştırması bağlamındaki paragraflar: {(sayfa, paragraf)}.

    Tetikleyici yönergeden (kendisi dahil) sonraki paragraflar, aynı sayfada bir sonraki başlığa ya da yeni etkinliğin
    yönergesine (emir kipiyle başlayan kısa paragraf) kadar kapsanır. Sayfa değişince kapsam biter.
    """
    kapsam: set[tuple[int, int]] = set()
    acik_sayfa = None
    for p in sorted(paragraflar, key=lambda x: (x.sayfa, x.paragraf)):
        kelime = len(p.metin.split())
        yonerge = p.tur in ("govde", "baslik") and kelime <= YONERGE_EN_FAZLA_KELIME and bool(_YONERGE_FIILI.match(p.metin))
        if acik_sayfa is not None and (p.sayfa != acik_sayfa or p.tur == "baslik" or yonerge):
            acik_sayfa = None
        if yonerge and _TETIKLEYICI.search(p.metin):
            acik_sayfa = p.sayfa
        if acik_sayfa is not None:
            kapsam.add((p.sayfa, p.paragraf))
    return kapsam

_BRITANYA_RE = ("cent", "met", "lit", "theat", "fib")  # centre, metre, litre, theatre, fibre (genel "re" kuralı "brothre"yi de geçirirdi)
_BRITANYA = (("our", "or"), ("ise", "ize"), ("isa", "iza"), ("lled", "led"), ("lling", "ling"), ("ogue", "og"))


class IngilizceYazim:
    def __init__(self) -> None:
        from spellchecker import SpellChecker  # yalnızca İngilizce kitapta yüklenir

        self._s = SpellChecker()
        self._ana: dict[str, set[str]] | None = None

    def _bilinen(self, k: str) -> bool:
        if k in self._s:
            return True
        # Britanya yazımı ve basit ekler: "colour"->"color", "centres"->"center"
        adaylar = {k, k[:-1] if k.endswith("s") else k}
        for ing, ame in _BRITANYA:
            adaylar |= {x.replace(ing, ame) for x in list(adaylar) if ing in x}
        for govde in _BRITANYA_RE:
            for ek in ("re", "res"):
                if k == govde + ek:
                    adaylar.add(govde + "er" + ek[2:])
        return any(a in self._s for a in adaylar)

    def _anagram_indeksi(self) -> dict[str, set[str]]:
        if self._ana is None:
            self._ana = {}
            for w in self._s.word_frequency.dictionary:
                self._ana.setdefault("".join(sorted(w)), set()).add(w)
        return self._ana

    def analiz_et(self, paragraflar: Iterable[Paragraf]) -> list[Bulgu]:
        paragraflar = list(paragraflar)
        sayim = Counter(m.group().lower() for p in paragraflar for m in _SOZCUK.finditer(p.metin))
        alistirma = alistirma_paragraflari(paragraflar)
        bulgular: list[Bulgu] = []
        for p in paragraflar:
            if (p.sayfa, p.paragraf) in alistirma:
                continue  # "hatayı bul/düzelt", "harfleri sırala": hata bilerek konmuş
            adaylar = []
            for m in _SOZCUK.finditer(p.metin):
                k = m.group()
                if len(k) < EN_AZ_UZUNLUK or any(c.isupper() for c in k) or sayim[k.lower()] >= ATLAMA_GECIS:
                    continue
                if not k.replace("\u2019", "").replace("'", "").isascii():
                    continue  # Türkçe harfli sözcük (Yedigöller, İzmir): İngilizce denetime girmez
                tam = k.replace("\u2019", "'").lower()
                govde = tam.split("'")[0]
                if len(govde) < EN_AZ_UZUNLUK or govde in IZIN_LISTESI or self._bilinen(tam) or self._bilinen(govde):
                    continue
                adaylar.append((m, govde))
            # Bir paragrafta sözlükte karşılığı olan en az 3 harf karışığı sözcük: karışık harf alıştırması
            ana = self._anagram_indeksi()
            karisik = [a for a in adaylar if ana.get("".join(sorted(a[1])), set()) - {a[1]}]
            if len(karisik) >= ANAGRAM_ESIGI:
                adaylar = [a for a in adaylar if a not in karisik]
            for m, govde in adaylar:
                k = m.group()
                oneri = self._s.correction(govde)
                bulgular.append(Bulgu(
                    sayfa=p.sayfa, paragraf=p.paragraf, kriter=KRITER, sorunlu_metin=k, guven=GUVEN, tur=TUR,
                    aciklama=f"'{k}' İngilizce sözlükte bulunamadı (kitapta {sayim[k.lower()]} kez geçiyor).",
                    oneri=oneri if oneri and oneri != govde else None, konum=p.konum))
        return bulgular
