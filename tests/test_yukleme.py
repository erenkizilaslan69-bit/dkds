"""«Yeni PDF yükle» akışı: taranmış/bozuk PDF, kısmen taranmış PDF, ilerleme bildirimi."""
import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz

from dkds.is_akisi import OkunamayanPdfHatasi, kitabi_analiz_et

METIN = ("Dünya, Güneş'in etrafında dolanırken kendi ekseni etrafında da döner. Bu hareketler gece ve gündüzü "
         "oluşturur. Öğrenciler bu konuyu deney yaparak öğrenir ve sonuçları defterlerine yazar.")


def goruntu_sayfasi(doc):
    sayfa = doc.new_page()
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 200, 200), False)
    pix.clear_with(200)
    sayfa.insert_image(fitz.Rect(50, 50, 400, 400), pixmap=pix)


def metin_sayfasi(doc):
    sayfa = doc.new_page()
    sayfa.insert_textbox(fitz.Rect(50, 50, 500, 400), METIN, fontname="helv", fontsize=11)


class YuklemeTest(unittest.TestCase):
    def pdf(self, sayfalar):
        klasor = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(klasor.cleanup)
        yol = Path(klasor.name) / "kitap5.pdf"
        doc = fitz.open()
        for s in sayfalar:
            s(doc)
        doc.save(yol)
        doc.close()
        return yol

    def test_tamamen_taranmis_pdf_anlasilir_hata_verir(self):
        yol = self.pdf([goruntu_sayfasi] * 4)
        with self.assertRaises(OkunamayanPdfHatasi) as h:
            kitabi_analiz_et(yol, 5, ocr=False)
        self.assertIn("metin katmanı yok (taranmış görüntü); sistem okuyamıyor", str(h.exception))
        self.assertIn("4 sayfanın 4", str(h.exception))

    def test_pdf_olmayan_dosya_cokmez(self):
        klasor = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(klasor.cleanup)
        yol = Path(klasor.name) / "bozuk.pdf"
        yol.write_bytes(b"bu bir pdf degil")
        with self.assertRaises(OkunamayanPdfHatasi) as h:
            kitabi_analiz_et(yol, 5)
        self.assertIn("PDF açılamadı", str(h.exception))

    def test_kismen_taranmis_pdf_okunamayan_sayfalari_bildirir(self):
        yol = self.pdf([metin_sayfasi, goruntu_sayfasi, metin_sayfasi, goruntu_sayfasi, metin_sayfasi])
        kayit = kitabi_analiz_et(yol, 5, ocr=False)
        self.assertEqual(kayit["okunamayan_sayfalar"], [2, 4])
        self.assertEqual(kayit["sayfa_sayisi"], 5)

    def test_ilerleme_bildirilir(self):
        yol = self.pdf([metin_sayfasi] * 12)
        olaylar = []
        kitabi_analiz_et(yol, 5, ilerleme=lambda o, a: olaylar.append((o, a)))
        oranlar = [o for o, _ in olaylar]
        self.assertEqual(oranlar, sorted(oranlar))
        self.assertTrue(any("Metin çıkarılıyor (sayfa 10 / 12)" in a for _, a in olaylar))
        self.assertEqual(olaylar[-1][0], 1.0)

    def test_baska_sinif_en_yakin_referansla_calisir(self):
        yol = self.pdf([metin_sayfasi] * 3)
        for sinif, beklenen in ((10, 9), (2, 3)):
            kayit = kitabi_analiz_et(yol, sinif)
            ref = kayit["okunabilirlik_ozeti"].get("referans")
            if ref:  # birim oluşmadıysa referans özeti de yoktur
                self.assertEqual((ref["istenen_sinif"], ref["sinif"]), (sinif, beklenen))


if __name__ == "__main__":
    unittest.main()


class KaydetTest(unittest.TestCase):
    def test_guvenli_kitap_adi(self):
        from dkds import panel

        self.assertEqual(panel.guvenli_kitap_adi("Fen Bilimleri 5.pdf"), "Fen_Bilimleri_5")
        self.assertEqual(panel.guvenli_kitap_adi("..\\..\\x\\Türkçe 5.pdf"), "Türkçe_5")
        self.assertEqual(panel.guvenli_kitap_adi("???.pdf"), "kitap")

    def test_analizi_kaydet_hazir_analizlere_ekler(self):
        from dkds import panel

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as k:
            cikti, veri = Path(k) / "cikti", Path(k) / "veri"
            kayit = {"kaynak": "x.pdf", "sinif": 5, "bulgular": [], "sayfa_sayisi": 1}
            yol = panel.analizi_kaydet(kayit, b"%PDF-1.4 sahte", "Yeni Kitap 5.pdf", cikti, veri)
            self.assertEqual(yol.name, "Yeni_Kitap_5_bulgular.json")
            self.assertIn("Yeni_Kitap_5", panel.hazir_kayitlar(cikti))
            self.assertEqual(panel.kayit_yukle(yol)["kaynak"], "Yeni_Kitap_5.pdf")
            self.assertEqual((veri / "Yeni_Kitap_5.pdf").read_bytes(), b"%PDF-1.4 sahte")
            self.assertEqual(panel.pdf_yolu(panel.kayit_yukle(yol), veri), veri / "Yeni_Kitap_5.pdf")
            with self.assertRaises(FileExistsError):  # üzerine yazma onayı olmadan eskisi korunur
                panel.analizi_kaydet(kayit, b"baska", "Yeni Kitap 5.pdf", cikti, veri)
            panel.analizi_kaydet(kayit, b"baska", "Yeni Kitap 5.pdf", cikti, veri, uzerine_yaz=True)
            self.assertEqual((veri / "Yeni_Kitap_5.pdf").read_bytes(), b"baska")

    def test_referans_sinifi(self):
        from dkds import panel

        self.assertEqual(panel.referans_sinifi(5), (5, False))
        self.assertEqual(panel.referans_sinifi(10), (9, True))
        self.assertEqual(panel.referans_sinifi(2), (3, True))
