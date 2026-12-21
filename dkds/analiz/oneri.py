"""Bilinmeyen kelime için düzeltme önerisi: kelimeye tek bir işlem uygulanır, zeyrek'in geçerli saydığı aday aranır.

İşlemler güçlüden zayıfa üç kademedir; ilk boş olmayan kademede karar verilir:
    1. sık karıştırılan harf değişimi   "sınıfda" -> "sınıfta", "amaça" -> "amaca", "ettikiniz" -> "ettiğiniz"
    2. yan yana iki harfin yer değişimi "arıdndan" -> "ardından"
    3. bir harf silme ya da ekleme
Aday kitapta geçiyor olmalıdır (zeyrek "diaya", "işret" gibi kimsenin yazmayacağı biçimleri de geçerli sayar); yalnızca
1. kademede tek aday kitapta geçmese de önerilir. Birden çok aday varsa biri kitapta belirgin biçimde daha sık geçmelidir.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping

HARFLER = "abcçdefgğhıijklmnoöprsştuüvyz"
KARISAN_HARFLER = ("dt", "cç", "kğ", "gğ", "sş", "bp", "iı", "oö", "uü")
EN_KISA_KELIME = 4
BASKIN_KAT = 3  # birden çok adayda: kitapta ikinciden en az bu kat sık geçen seçilir


def _degisimler(kelime: str) -> set[str]:
    karisan: dict[str, str] = {}
    for a, b in KARISAN_HARFLER:
        karisan[a] = karisan.get(a, "") + b
        karisan[b] = karisan.get(b, "") + a
    return {kelime[:i] + h + kelime[i + 1:] for i, k in enumerate(kelime) for h in karisan.get(k, "")}


def _yer_degisimleri(kelime: str) -> set[str]:
    return {kelime[:i] + kelime[i + 1] + kelime[i] + kelime[i + 2:]
            for i in range(len(kelime) - 1) if kelime[i] != kelime[i + 1]}


def _silme_ekleme(kelime: str) -> set[str]:
    return ({kelime[:i] + kelime[i + 1:] for i in range(len(kelime))}
            | {kelime[:i] + h + kelime[i:] for i in range(len(kelime) + 1) for h in HARFLER})


def oneri_bul(kelime: str, gecerli: Callable[[str], bool], sikliklar: Mapping[str, int] | None = None) -> str | None:
    """`kelime` küçük harfli olmalı; öneri de küçük harflidir."""
    if len(kelime) < EN_KISA_KELIME:
        return None
    sikliklar = sikliklar or {}
    for uret in (_degisimler, _yer_degisimleri, _silme_ekleme):
        adaylar = sorted(a for a in uret(kelime) - {kelime} if gecerli(a))
        if uret is _degisimler and len(adaylar) == 1:
            return adaylar[0]
        adaylar = sorted((a for a in adaylar if sikliklar.get(a, 0)), key=lambda a: -sikliklar[a])
        if not adaylar:
            continue
        if len(adaylar) == 1 or sikliklar[adaylar[0]] >= BASKIN_KAT * sikliklar[adaylar[1]]:
            return adaylar[0]
        return None
    return None
