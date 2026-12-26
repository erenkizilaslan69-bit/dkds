import unittest

from dkds.analiz.ingilizce_yazim import IngilizceYazim
from dkds.is_akisi import analiz_calistir
from dkds.models import CikarimSonucu, Paragraf
from tests.ingilizce_ornek import PARAGRAFLAR as INGILIZCE


def paragraf(sayfa, no, metin):
    return Paragraf(sayfa=sayfa, paragraf=no, metin=metin, konum=(0, 0, 1, 1), tur="govde")


class IngilizceYazimTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.denetci = IngilizceYazim()

    def incele(self, *metinler):
        return self.denetci.analiz_et([paragraf(1, i + 1, m) for i, m in enumerate(metinler)])

    def test_temiz_ornekte_bulgu_yok(self):
        self.assertEqual(self.incele(*INGILIZCE), [])

    def test_hatali_sozcuk_bulunur(self):
        b = self.incele("My brothre lives in a small village near the sea.")
        self.assertEqual([x.sorunlu_metin for x in b], ["brothre"])
        self.assertEqual(b[0].tur, "ingilizce_yazim")
        self.assertEqual(b[0].oneri, "brother")

    def test_ozel_ad_kisaltma_ve_sik_gecenler_atlanir(self):
        self.assertEqual(self.incele("Mrs Yilmaz and the NASA team visited Samsun with Ayse."), [])
        metin = "The zorbix is a toy. We like the zorbix. Everybody plays with the zorbix."
        self.assertEqual(self.incele(metin), [])  # 3 kez geçen sözcük: alan terimi / ad sayılır

    def test_britanya_yazimi_hata_degil(self):
        self.assertEqual(self.incele("My favourite colour is blue and I visit the theatre in the city centre."), [])


class IsAkisiDilTest(unittest.TestCase):
    def test_ingilizce_paragraflar_turkce_kriterlere_girmez(self):
        ps = [paragraf(1 + i // 4, 1 + i % 4, m) for i, m in enumerate(INGILIZCE)]
        ps.append(paragraf(9, 1, "Dünya, Güneş'in etrafında dolanırken kendi ekseni etrafında da döner. "
                                 "Bu hareketler gece ve gündüzü oluşturur."))
        sonuc = CikarimSonucu(kaynak="x.pdf", sayfa_sayisi=9, paragraflar=ps)
        bulgular, _, _ = analiz_calistir(sonuc, 5)
        self.assertTrue(sonuc.dil_ozeti["ayrildi"])
        self.assertEqual({b.tur for b in bulgular if b.sayfa < 9}, set())  # temiz İngilizce: hiçbir bulgu yok
        self.assertNotIn("bilinmeyen_kelime", {b.tur for b in bulgular})


if __name__ == "__main__":
    unittest.main()
