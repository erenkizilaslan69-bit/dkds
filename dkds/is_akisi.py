"""Tam analiz iş akışı: PDF -> çıkarım -> yazım + okunabilirlik + tutarlılık -> kayıt (JSON'a yazılabilir sözlük).

Komut satırı (`python -m dkds analiz`, `python -m dkds on_hesapla`) ve Streamlit paneli (app.py) aynı
işlevleri kullanır; böylece panel ile komut satırı aynı sonucu üretir.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from .cikarim import pdf_oku
from .models import Bulgu, CikarimSonucu

Ilerleme = Callable[[float, str], None]  # (0-1 arası oran, aşama adı)


class OkunamayanPdfHatasi(Exception):
    """PDF açılamadı ya da hiç okunabilir metin içermiyor (ör. taranmış görüntü); mesaj kullanıcıya gösterilir."""


def okunabilirligi_denetle(sonuc: CikarimSonucu) -> None:
    """Metin çıkarma sonucunda (neredeyse) hiç metin yoksa anlaşılır bir hata verir."""
    metinli = {p.sayfa for p in sonuc.paragraflar}
    # Üst/alt bilgi temizliği az metinli sayfaları da boşaltabilir; bu yüzden yalnızca sayfaların çoğu görüntü
    # olup metinli sayfa azsa (ya da hiç metin kalmadıysa ve görüntü sayfa varsa) hata verilir.
    if not sonuc.okunamayan_sayfalar:
        return
    if metinli and not (len(sonuc.okunamayan_sayfalar) >= 0.9 * sonuc.sayfa_sayisi
                        and len(metinli) < max(1, sonuc.sayfa_sayisi // 10)):
        return
    raise OkunamayanPdfHatasi(
        f"Bu PDF'te metin katmanı yok (taranmış görüntü); sistem okuyamıyor. {sonuc.sayfa_sayisi} sayfanın "
        f"{len(sonuc.okunamayan_sayfalar)} tanesi yalnızca görüntü. Metni seçilebilir (OCR yapılmış) bir PDF yükleyin "
        "ya da Tesseract OCR'ı Türkçe dil paketiyle kurun.")


def sinifi_dosya_adindan_bul(yol: Path) -> int | None:
    """"fen5.pdf" -> 5, "biyoloji9.pdf" -> 9; sondaki sayı 1-12 değilse ya da yoksa None."""
    eslesme = re.search(r"(\d{1,2})$", Path(yol).stem)
    if eslesme and 1 <= int(eslesme.group(1)) <= 12:
        return int(eslesme.group(1))
    return None


def analiz_calistir(sonuc: CikarimSonucu, sinif: int | None, ilerleme: Ilerleme | None = None):
    """Üç analizörü çalıştırır; (bulgular, okunabilirlik sonucu ya da None, tutarlılık sonucu) döndürür."""
    from .analiz.okunabilirlik import OkunabilirlikAnalizoru
    from .analiz.tutarlilik import TutarlilikAnalizoru
    from .analiz.yazim import YazimAnalizoru  # zeyrek yüklemesi yalnızca analizde

    def bildir(oran: float, ad: str) -> None:
        if ilerleme:
            ilerleme(oran, ad)

    from .analiz.dil import dilleri_ayir

    # İngilizce ders kitabı: İngilizce paragraflar Türkçe kriterlere girmez (yalnızca İngilizce yazım denetimi alır)
    paragraflar, ingilizce, sonuc.dil_ozeti = dilleri_ayir(sonuc.paragraflar)
    bildir(0.35, "Yazım analizi (morfolojik kelime denetimi)")
    yazim = YazimAnalizoru()
    yazim.vurgulu_kelimeler = {s: set(k) for s, k in sonuc.vurgulu_kelimeler.items()}
    yazim.noktalama_bosluklari = {s: set(k) for s, k in sonuc.noktalama_bosluklari.items()}
    bulgular: list[Bulgu] = yazim.analiz_et(
        paragraflar, ilerleme=lambda o: bildir(0.35 + 0.4 * o, f"Yazım analizi (%{o * 100:.0f})"))
    if ingilizce:
        from .analiz.ingilizce_yazim import IngilizceYazim

        bulgular += IngilizceYazim().analiz_et(ingilizce)
    okunabilirlik = None
    if sinif:
        bildir(0.75, "Okunabilirlik analizi")
        okunabilirlik = OkunabilirlikAnalizoru(sinif).incele(paragraflar, sonuc.kopya_katman_sayfalari)
        bulgular += okunabilirlik.bulgular
    bildir(0.9, "Tutarlılık analizi")
    tutarlilik = TutarlilikAnalizoru().incele(paragraflar)
    bulgular += tutarlilik.bulgular
    return bulgular, okunabilirlik, tutarlilik


def analiz_kaydi(sonuc: CikarimSonucu, bulgular: list[Bulgu], okunabilirlik, tutarlilik, sinif: int | None) -> dict:
    """Analiz sonucunun JSON'a yazılan biçimi (her bulguya paragrafın türü de eklenir)."""
    tur = {(p.sayfa, p.paragraf): p.tur for p in sonuc.paragraflar}
    kayit = {
        "kaynak": sonuc.kaynak, "sinif": sinif, "sayfa_sayisi": sonuc.sayfa_sayisi, "uyarilar": sonuc.uyarilar,
        "okunamayan_sayfalar": sonuc.okunamayan_sayfalar,
        "bulgular": [{**asdict(b), "paragraf_turu": tur.get((b.sayfa, b.paragraf), "")} for b in bulgular],
    }
    if okunabilirlik:
        kayit["okunabilirlik_ozeti"] = okunabilirlik.ozet
    kayit["tutarlilik_ozeti"] = tutarlilik.ozet
    if sonuc.dil_ozeti and sonuc.dil_ozeti.get("ayrildi"):
        kayit["dil_ozeti"] = sonuc.dil_ozeti
    kayit["tutarlilik_belirsiz"] = [x.sozluk() for x in tutarlilik.belirsizler]
    return kayit


def kitabi_analiz_et(pdf: Path, sinif: int | None, ocr: bool = True, ilerleme: Ilerleme | None = None) -> dict:
    """PDF'i baştan sona analiz eder ve kaydı (sözlük) döndürür."""
    if ilerleme:
        ilerleme(0.02, "PDF açılıyor")
    try:
        sonuc = pdf_oku(Path(pdf), ocr=ocr, ilerleme=(lambda o, a: ilerleme(0.02 + 0.28 * o, a)) if ilerleme else None)
    except OkunamayanPdfHatasi:
        raise
    except Exception as hata:  # bozuk, parolalı ya da PDF olmayan dosya
        raise OkunamayanPdfHatasi(f"PDF açılamadı: {hata}") from hata
    okunabilirligi_denetle(sonuc)
    bulgular, okunabilirlik, tutarlilik = analiz_calistir(sonuc, sinif, ilerleme)
    if ilerleme:
        ilerleme(1.0, "Tamamlandı")
    return analiz_kaydi(sonuc, bulgular, okunabilirlik, tutarlilik, sinif)
