"""Kitap denetim raporu (PDF): içerik, Türkçe karakterlerin gömülü yazı tipiyle geri okunması, kırpıntılar, sınırlar."""
import contextlib
import io
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

from dkds import rapor


def _yazi_tipi_var() -> bool:
    try:
        rapor.yazi_tipi_bul()
        return True
    except FileNotFoundError:
        return False


def bulgu(sayfa, kriter="yazim", tur="bilinmeyen_kelime", guven=0.5, metin="okdum", **ek):
    return {"sayfa": sayfa, "paragraf": 1, "kriter": kriter, "tur": tur, "sorunlu_metin": metin,
            "aciklama": "Açıklama: ışık, şeker, ağaç, İzmir.", "guven": guven, "oneri": "Öneri ğüşıöç",
            "konum": [60, 90, 540, 130], "ilgili_sayfa": None, "ilgili_paragraf": None, "ilgili_konum": None, **ek}


def ornek_pdf(sayfa_sayisi=4) -> bytes:
    belge = fitz.open()
    for no in range(1, sayfa_sayisi + 1):
        belge.new_page().insert_textbox(fitz.Rect(60, 90, 540, 130), f"Sayfa {no}: Kitapları dikkatle okdum.", fontsize=11)
    veri = belge.tobytes()
    belge.close()
    return veri


def ornek_kayit(**ek):
    kayit = {
        "kaynak": "ışık_ve_şekil.pdf", "sinif": 5, "sayfa_sayisi": 4, "uyarilar": [],
        "bulgular": [bulgu(1), bulgu(2, guven=0.3, metin="ökaryot"), bulgu(3, tur="karakter_kaybi", guven=0.8),
                     bulgu(2, "tutarlilik", "tarih_celiskisi", 0.45, metin="Çatalhöyük yaklaşık 9000 yıl önce",
                           ilgili_sayfa=4, ilgili_paragraf=1, ilgili_konum=[60, 90, 540, 130]),
                     bulgu(3, "okunabilirlik", "sinif_ustu", 0.6, metin="Uzun cümle")],
        "okunabilirlik_ozeti": {"atesman": {"puan": 55.4, "duzey": "11-12. sınıf"},
                                "bezirci_yilmaz": {"puan": 13.2, "duzey": "lisans"},
                                "referans": {"yontem": "sinif_referansi", "sinif": 5, "ortanca": 49.2, "p10": 31.6,
                                             "medyan_farki": 5.6},
                                "isaretlenen_birim": 7, "birim_sayisi": 140, "isaretlenen_oran": 0.05},
        "tutarlilik_ozeti": {"olgu_sayisi": 43, "varlikli_olgu": 29, "aday_celiski": 1, "belirsiz": 0},
    }
    kayit.update(ek)
    return kayit


def metin(belge) -> str:
    # Story metni boşlukları bölünmez boşluk olarak verebilir
    return " ".join(" ".join(s.get_text().replace(" ", " ").replace("‐", "-").split()) for s in belge)


@unittest.skipIf(fitz is None or not _yazi_tipi_var(), "PyMuPDF ya da Türkçe TTF yazı tipi yok")
class RaporTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdf = ornek_pdf()
        cls.veri = rapor.rapor_olustur(ornek_kayit(), cls.pdf, "Işık ve Şekil – Ğ İ", tarih=date(2026, 12, 1))
        cls.belge = fitz.open(stream=cls.veri, filetype="pdf")
        cls.yazi = metin(cls.belge)

    def test_kapak(self):
        kapak = metin([self.belge[0]])
        for parca in ("DKDS – Ders Kitabı Denetim Raporu", "Işık ve Şekil – Ğ İ", "Sınıf düzeyi: 5. sınıf",
                      "Sayfa sayısı: 4", "Rapor tarihi: 01.12.2026",
                      "Bu rapor otomatik olarak üretilmiştir; bulgular insan denetimi için öneridir"):
            self.assertIn(parca, kapak)
        self.assertNotIn("Millî Eğitim Bakanlığı", kapak)  # resmî kurum görünümü yok

    def test_turkce_karakterler_geri_okunur_ve_yazi_tipi_gomulu(self):
        for sozcuk in ("ışık", "şeker", "ağaç", "İzmir", "ğüşıöç", "Tutarlılık", "Okunabilirlik"):
            self.assertIn(sozcuk, self.yazi)
        yazi_tipleri = {f[1] for s in range(self.belge.page_count) for f in self.belge.get_page_fonts(s)}
        self.assertIn("ttf", yazi_tipleri)  # gömülü TrueType

    def test_ozet(self):
        for parca in ("Özet", "Ateşman puanı: 55,4", "Bezirci-Yılmaz puanı: 13,2", "ortanca Ateşman 49,2",
                      "İşaretlenen birim: 7 / 140", "aday çelişki: 1"):
            self.assertIn(parca, self.yazi)

    def test_yalniz_gorunen_bulgular_ve_kirpintilar(self):
        self.assertIn("Bulgular – Yazım: 1 bulgu", self.yazi)  # 0,3 güvenli ve karakter kaybı rapora girmez
        self.assertNotIn("Sorunlu metin: ökaryot", self.yazi)
        self.assertIn("Bulgular – Tutarlılık: 1 bulgu", self.yazi)  # 0,45 güvenli çelişki eşikten muaf
        self.assertIn("Çatalhöyük yaklaşık 9000 yıl önce", self.yazi)
        sayfalar = {s.number: s for s in self.belge}
        tutarlilik = next(s for s in sayfalar.values() if "Bulgular – Tutarlılık" in metin([s]))
        self.assertEqual(len(tutarlilik.get_images()), 2)  # iki sayfanın kırpıntısı yan yana
        yazim = next(s for s in sayfalar.values() if "Bulgular – Yazım" in metin([s]))
        self.assertEqual(len(yazim.get_images()), 1)

    def test_yontem_ve_sinirlamalar(self):
        for parca in ("Yöntem", "Bilinen sınırlamalar", "alan terimi", "Morfolojik denetim bağlam bilmez"):
            self.assertIn(parca, self.yazi)

    def test_sayfa_alt_bilgisi(self):
        self.assertIn(f"sayfa 2 / {self.belge.page_count}", metin([self.belge[1]]))

    def test_kriter_basina_en_cok_50_ve_not(self):
        kayit = ornek_kayit(bulgular=[bulgu(1 + i % 4, metin=f"okdum{i}") for i in range(55)])
        belge = fitz.open(stream=rapor.rapor_olustur(kayit, None), filetype="pdf")
        yazi = metin(belge)
        self.assertIn("55 yüksek güvenli bulgu var; raporda sayfa sırasıyla ilk 50", yazi)
        self.assertEqual(yazi.count("Sorunlu metin: okdum"), 50)
        self.assertIn("Kitap PDF'i bulunamadığı için sayfa görüntüleri eklenmedi", yazi)

    def test_komut_satiri(self):
        from dkds.__main__ import rapor as rapor_komutu

        with tempfile.TemporaryDirectory() as klasor:
            pdf = Path(klasor) / "ornek5.pdf"
            pdf.write_bytes(self.pdf)
            cikti = Path(klasor) / "rapor.pdf"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rapor_komutu([str(pdf), "--sinif", "5", "-o", str(cikti)]), 0)
            belge = fitz.open(cikti)
            self.assertIn("DKDS – Ders Kitabı Denetim Raporu", metin([belge[0]]))
            belge.close()


class YaziTipiTest(unittest.TestCase):
    def test_ortam_degiskeni_yanlis_yolsa_siradakine_gecer(self):
        eski = os.environ.pop("DKDS_YAZI_TIPI", None)
        os.environ["DKDS_YAZI_TIPI"] = "yok/olmayan.ttf"
        try:
            if _yazi_tipi_var():
                normal, kalin = rapor.yazi_tipi_bul()
                self.assertTrue(normal.exists() and kalin.exists())
        finally:
            os.environ.pop("DKDS_YAZI_TIPI")
            if eski:
                os.environ["DKDS_YAZI_TIPI"] = eski


@unittest.skipUnless(fitz is not None and _yazi_tipi_var() and Path("cikti/sosyalbilgiler5_bulgular.json").exists()
                     and Path("veri/sosyalbilgiler5.pdf").exists() and Path("cikti/fen5_bulgular.json").exists(),
                     "gerçek kitaplar ve hazır analizler yok")
class GercekKitapRaporuTest(unittest.TestCase):
    def rapor(self, kitap):
        from dkds import panel

        kayit = panel.kayit_yukle(panel.hazir_kayitlar(Path("cikti"))[kitap])
        return fitz.open(stream=rapor.rapor_olustur(kayit, f"veri/{kitap}.pdf"), filetype="pdf")

    def test_catalhoyuk_iki_sayfa_yan_yana(self):
        belge = self.rapor("sosyalbilgiler5")
        sayfa = next(s for s in belge if "Çatalhöyük" in metin([s]) and "Bulgular – Tutarlılık" in metin([s]))
        self.assertEqual(len(sayfa.get_images()), 2)
        self.assertIn("ilgili sayfa 112", metin([sayfa]))

    def test_hedeflenmektedi(self):
        belge = self.rapor("fen5")
        self.assertIn("hedeflenmektedi .", metin(belge))


if __name__ == "__main__":
    unittest.main()
