"""Bulgu sayfası görüntüleri: kırmızı kutulu kırpıntı (PNG) ve birkaç kırpıntıyı alt alta birleştiren montaj.
Kullanım (kitaplık): bulgu_png(pdf, bulgu), montaj(pdf, bulgular, yol)."""
import io
import sys
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from dkds import panel  # noqa: E402


def bulgu_png(belge, bulgu: dict, yakin: bool = True, olcek: float = 1.6) -> bytes:
    isaret = panel.bulgu_isaretleri(bulgu)[0]
    return panel.sayfayi_isaretle(belge, isaret, olcek, yakin, en_cok_yukseklik=420)


def montaj(pdf: Path, bulgular: list[dict], yol: Path, genislik: int = 900) -> None:
    """Her bulgu için başlıklı kırpıntıyı alt alta birleştirir."""
    belge = fitz.open(str(pdf))
    parcalar = []
    for b in bulgular:
        pix = fitz.Pixmap(bulgu_png(belge, b))
        olcek = genislik / pix.width
        pix = fitz.Pixmap(pix, 0) if pix.alpha else pix
        png = pix.tobytes("png")
        parcalar.append((b, png, olcek))
    from PIL import Image, ImageDraw

    resimler = []
    for b, png, _ in parcalar:
        im = Image.open(io.BytesIO(png)).convert("RGB")
        im = im.resize((genislik, int(im.height * genislik / im.width)))
        bant = Image.new("RGB", (genislik, 22), (30, 30, 30))
        ImageDraw.Draw(bant).text((6, 5), f"s.{b['sayfa']} p{b['paragraf']} {b['tur']} «{b['sorunlu_metin'][:50]}»", fill=(255, 255, 255))
        k = Image.new("RGB", (genislik, im.height + 22))
        k.paste(bant, (0, 0))
        k.paste(im, (0, 22))
        resimler.append(k)
    toplam = Image.new("RGB", (genislik, sum(r.height for r in resimler)), (255, 255, 255))
    y = 0
    for r in resimler:
        toplam.paste(r, (0, y))
        y += r.height
    toplam.save(yol)
    belge.close()
