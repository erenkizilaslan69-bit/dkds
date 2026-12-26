import unittest
from collections import Counter

from dkds.analiz import dil
from dkds.models import Paragraf
from tests.ingilizce_ornek import PARAGRAFLAR as INGILIZCE

TURKCE = [
    "Dünya, Güneş'in etrafında dolanırken kendi ekseni etrafında da döner. Bu hareketler gece ve gündüzü oluşturur.",
    "Hücre, canlıların yapı ve görev bakımından en küçük birimidir. Bitki ve hayvan hücreleri birbirinden farklıdır.",
    "Çatalhöyük, yaklaşık 9000 yıl önce kurulmuş bir yerleşim yeridir ve Konya'nın yakınında bulunur.",
    "Aşağıdaki cümlelerde yazım yanlışı olanları bulunuz ve doğru biçimlerini defterinize yazınız.",
    "Ali okula bir saatte gitti. Annesi ona çok güzel bir çanta aldı.",
    "Verilen kelimeleri uygun yerlere yazınız: kitap, defter, kalem, silgi, çanta, masa.",
    "Hello kelimesi İngilizcede merhaba anlamına gelir; öğrenciler bu sözcüğü sıkça kullanır.",
]


def paragraf(sayfa, no, metin, tur="govde"):
    return Paragraf(sayfa=sayfa, paragraf=no, metin=metin, konum=(0, 0, 1, 1), tur=tur)


class DilTanimaTest(unittest.TestCase):
    def test_ingilizce_paragraflar(self):
        for m in INGILIZCE:
            self.assertEqual(dil.paragraf_dili(m), dil.EN, m)

    def test_turkce_paragraflar_ingilizce_sayilmaz(self):
        for m in TURKCE:
            self.assertNotEqual(dil.paragraf_dili(m), dil.EN, m)

    def test_kisa_birimler_belirsiz(self):
        for m in ("UNIT 3", "Hello!", "My family", "Sayfa 12", "Vocabulary"):
            self.assertEqual(dil.paragraf_dili(m), dil.BELIRSIZ, m)

    def test_karisik_paragraf(self):
        m = "My name is Ali and I live in Samsun with my family. Ben Samsun'da yaşıyorum ve bu şehri çok seviyorum."
        self.assertEqual(dil.paragraf_dili(m), dil.KARISIK)
        maske = dil.ingilizce_cumleleri_maskele(m)
        self.assertEqual(len(maske), len(m))
        self.assertNotIn("family", maske)
        self.assertIn("Samsun'da yaşıyorum", maske)

    def test_kisa_birim_sayfa_cogunlugundan_dil_alir(self):
        ps = [paragraf(5, i + 1, m) for i, m in enumerate(INGILIZCE[:4])] + [paragraf(5, 9, "Vocabulary list")]
        self.assertEqual(dil.kitap_dilleri(ps)[(5, 9)], dil.EN)
        ps = [paragraf(6, i + 1, m) for i, m in enumerate(TURKCE[:4])] + [paragraf(6, 9, "Vocabulary list")]
        self.assertEqual(dil.kitap_dilleri(ps)[(6, 9)], dil.TR)


class DilleriAyirTest(unittest.TestCase):
    def test_turkce_kitapta_hicbir_sey_degismez(self):
        ps = [paragraf(1 + i // 5, i, m) for i, m in enumerate(TURKCE * 10)]
        ps.append(paragraf(99, 1, INGILIZCE[0]))  # kaynakçadaki tek İngilizce paragraf
        turkce, ingilizce, ozet = dil.dilleri_ayir(ps)
        self.assertEqual(turkce, ps)
        self.assertEqual(ingilizce, [])
        self.assertFalse(ozet["ayrildi"])

    def test_ingilizce_kitap_ayrilir(self):
        ps = [paragraf(1 + i // 4, i, m) for i, m in enumerate(INGILIZCE)]
        ps += [paragraf(20, 1 + i, m) for i, m in enumerate(TURKCE[:3])]
        turkce, ingilizce, ozet = dil.dilleri_ayir(ps)
        self.assertTrue(ozet["ayrildi"])
        self.assertEqual(len(ingilizce), len(INGILIZCE))
        self.assertEqual([p.metin for p in turkce], TURKCE[:3])
        self.assertGreater(ozet["ingilizce_oran"], 0.5)


if __name__ == "__main__":
    unittest.main()
