"""PDF'in yazı tipi bilgisinden (kalın/italik) kitap terimi ipuçları.

PyMuPDF'e bağlı değildir: `rawdict` biçimindeki sözlüğü (sayfa -> blok -> satır -> span -> karakter) alır, düz veri
döndürür. PyMuPDF'i çağıran tek modül `cikarim.py` kalır; bu modül yalnızca onun verdiği sözlüğü yorumlar.

Kalın ya da italik kısa bir öbek (Latince tür adı "Pinus pinea", tanımlanan terim "hif") kitabın bilerek vurguladığı bir
terimdir; yazım analizörü bu sayfada bu kelimeyi «bilinmeyen kelime» saymaz (alan terimi olarak düşük güven).
"""
from __future__ import annotations

import re

_HARFLER = re.compile(r"[^\W\d_]+")
BAYRAK_ITALIK = 2
BAYRAK_KALIN = 16
_YAZI_TIPI_ADLARI = ("bold", "italic", "oblique", "black", "heavy", "semibold", "demi")
# Satırın tamamı kalın/italik değilse ve vurgulu öbek en çok bu kadar kelimeyse terim sayılır
# (başlık ve tümüyle italik alıntı/altyazı satırları terim değildir)
EN_FAZLA_VURGULU_KELIME = 4
EN_AZ_HARF = 3


def vurgu_turu(span: dict) -> tuple[bool, bool]:
    """(kalın, italik); ikisi de False ise vurgulu değil. Bayrak ya da yazı tipi adından."""
    ad = str(span.get("font", "")).lower()
    bayrak = span.get("flags", 0)
    kalin = bool(bayrak & BAYRAK_KALIN) or any(a in ad for a in ("bold", "black", "heavy", "semibold", "demi"))
    italik = bool(bayrak & BAYRAK_ITALIK) or any(a in ad for a in ("italic", "oblique")) or ad.endswith(("-it", "cndit", "condit"))
    return kalin, italik


def vurgulu_mu(span: dict) -> bool:
    return any(vurgu_turu(span))


def _span_metni(span: dict) -> str:
    return "".join(c.get("c", "") for c in span.get("chars", []))


def _obek_kelimeleri(parcalar: list[str]) -> list[str]:
    """Bir vurgulu öbeğin kelimeleri; öbek uzunsa ("Thermopsis turcica (Termopsis turkika, Eber sarısı)") yalnızca
    parantezden önceki kısım (Latince ad), o da uzunsa hiçbiri."""
    metin = " ".join(parcalar)
    kelimeler = _HARFLER.findall(metin)
    if len(kelimeler) > EN_FAZLA_VURGULU_KELIME:
        kelimeler = _HARFLER.findall(metin.split("(")[0])
    return kelimeler if len(kelimeler) <= EN_FAZLA_VURGULU_KELIME else []


def vurgulu_kelimeler(ham: dict) -> set[str]:
    """Sayfadaki kısa kalın/italik öbeklerin kelimeleri (küçük harfle, ≥ 3 harf). Öbek, aynı satırda art arda gelen
    aynı biçimdeki (kalın ya da italik) spanlardır; başlık gibi uzun öbekler terim sayılmaz."""
    sonuc: set[str] = set()
    for blok in ham.get("blocks", []):
        for satir in blok.get("lines", []):
            spanlar = [s for s in satir.get("spans", []) if _span_metni(s).strip()]
            obek: list[str] = []
            tur = (False, False)
            for s in spanlar + [None]:
                yeni = vurgu_turu(s) if s is not None else (False, False)
                if obek and yeni != tur:
                    sonuc.update(k.replace("İ", "i").replace("I", "ı").lower()
                                 for k in _obek_kelimeleri(obek) if len(k) >= EN_AZ_HARF)
                    obek = []
                if s is not None and any(yeni):
                    obek.append(_span_metni(s))
                    tur = yeni
    return sonuc


# --- noktalama sonrası görsel boşluk --------------------------------------------------------------------------------
# Noktalamadan sonra boşluk karakteri yoksa yazım analizörü "yaşar.Tohumlu" diye bulgu üretir. Ama sayfada iki durumda
# bu bir hata değildir:
#   1. Mesafe: iki yana yaslı düzende bazı PDF'lerde kelime arası boşluk karakter olarak değil karakterler arasındaki
#      mesafe olarak durur; noktalamayı izleyen harfle arasındaki mesafe punto büyüklüğünün GORSEL_BOSLUK_EM katından
#      büyükse sayfada boşluk vardır.
#   2. Yazı tipi sınırı: "ultrason:Yüksek frekanslı..." gibi kalın (ya da italik) terim + normal yazı tanımı; noktalamadan
#      sonra yazı biçimi değişir, görsel olarak ayrıktır (sözlük/tanım maddesi biçimi).
_NOKTALAMA = ".,;:!?"
GORSEL_BOSLUK_EM = 0.12


def noktalama_bosluklari(ham: dict) -> set[str]:
    """Metin katmanında boşluksuz ama sayfada ayrık görünen öbekler ("yaşar.Tohumlu"): yukarıdaki iki durumdan biri."""
    sonuc: set[str] = set()
    for blok in ham.get("blocks", []):
        for satir in blok.get("lines", []):
            karakterler = [(c, s.get("size") or 0, vurgulu_mu(s), i) for i, s in enumerate(satir.get("spans", []))
                           for c in s.get("chars", [])]
            belirtec: list[str] = []
            ayrik = False
            for i, (c, boyut, vurgulu, span_no) in enumerate(karakterler + [({"c": " "}, 0, False, -1)]):
                if c.get("c", " ").isspace():
                    if belirtec and ayrik:
                        sonuc.add("".join(belirtec))
                    belirtec, ayrik = [], False
                    continue
                belirtec.append(c["c"])
                if i + 1 < len(karakterler) and c["c"] in _NOKTALAMA:
                    sonraki, _, sonraki_vurgulu, sonraki_span = karakterler[i + 1]
                    if not sonraki.get("c", " ").isalpha():
                        continue
                    mesafe = (sonraki["bbox"][0] - c["bbox"][2]) / boyut if boyut else 0.0
                    if mesafe > GORSEL_BOSLUK_EM or (sonraki_span != span_no and sonraki_vurgulu != vurgulu):
                        ayrik = True
    return sonuc
