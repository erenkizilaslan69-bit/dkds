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
_SOZCUK = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_BRITANYA_RE = ("cent", "met", "lit", "theat", "fib")  # centre, metre, litre, theatre, fibre (genel "re" kuralı "brothre"yi de geçirirdi)
_BRITANYA = (("our", "or"), ("ise", "ize"), ("isa", "iza"), ("lled", "led"), ("lling", "ling"), ("ogue", "og"))


class IngilizceYazim:
    def __init__(self) -> None:
        from spellchecker import SpellChecker  # yalnızca İngilizce kitapta yüklenir

        self._s = SpellChecker()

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

    def analiz_et(self, paragraflar: Iterable[Paragraf]) -> list[Bulgu]:
        paragraflar = list(paragraflar)
        sayim = Counter(m.group().lower() for p in paragraflar for m in _SOZCUK.finditer(p.metin))
        bulgular: list[Bulgu] = []
        for p in paragraflar:
            for m in _SOZCUK.finditer(p.metin):
                k = m.group()
                if len(k) < EN_AZ_UZUNLUK or any(c.isupper() for c in k) or sayim[k.lower()] >= ATLAMA_GECIS:
                    continue
                govde = k.split("'")[0].lower()
                if len(govde) < EN_AZ_UZUNLUK or self._bilinen(k.lower()) or self._bilinen(govde):
                    continue
                oneri = self._s.correction(govde)
                bulgular.append(Bulgu(
                    sayfa=p.sayfa, paragraf=p.paragraf, kriter=KRITER, sorunlu_metin=k, guven=GUVEN, tur=TUR,
                    aciklama=f"'{k}' İngilizce sözlükte bulunamadı (kitapta {sayim[k.lower()]} kez geçiyor).",
                    oneri=oneri if oneri and oneri != govde else None, konum=p.konum))
        return bulgular
