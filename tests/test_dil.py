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


class GercekKitapDilKararlariTest(unittest.TestCase):
    """ingilizce5.pdf incelemesinden: kelime listeleri, tema kutuları, tanımlar, bulmaca harfleri, harita sayfaları."""

    def kitap(self):
        ps = [paragraf(1 + i // 4, 1 + i % 4, m) for i, m in enumerate(INGILIZCE)]  # sayfa 1-4: İngilizce metin
        ps += [paragraf(5, 1, "Find the verbs in the puzzle."), paragraf(5, 2, "borrow"), paragraf(5, 3, "clean"),
               paragraf(5, 4, "F E H E V A E L A N J O"), paragraf(5, 5, "O Q N P V I A J Y D A S C Y R"),
               paragraf(6, 1, "1. head foot leg pretty 8. tall old short hand", "liste"),
               paragraf(6, 2, "Sub-themes", "etiket"),
               paragraf(6, 3, "School rules People, roles, and responsibilities at school School routines"),
               paragraf(6, 4, "1. A combination of two slices of cooked bread and cheese. 2. A person who cooks in a restaurant.", "liste")]
        # harita sayfası: Türkçe etiketler baskın
        ps += [paragraf(7, 1 + i, m, "etiket") for i, m in enumerate(
            ["KARA VE DENİZ KOMŞULARI HARİTASI", "M O Ğ O L İ S T A N", "Sarıkamış G.", "Lefkoşa", "Kura N.", "D e n i z i"])]
        ps += [paragraf(8, 1, "Her hakkı saklıdır ve Millî Eğitim Bakanlığına aittir.")]
        return ps

    def test_belirsiz_birimler_ingilizce_kitapta_ingilizce(self):
        d = dil.kitap_dilleri(self.kitap())
        for sayfa, no in ((5, 2), (5, 3), (5, 4), (5, 5), (6, 1), (6, 2), (6, 3), (6, 4)):
            self.assertEqual(d[(sayfa, no)], dil.EN, (sayfa, no))

    def test_harita_ve_kunye_sayfalari_turkce_kalir(self):
        d = dil.kitap_dilleri(self.kitap())
        for no in range(1, 7):
            self.assertEqual(d[(7, no)], dil.TR, no)
        self.assertEqual(d[(8, 1)], dil.TR)

    def test_tek_harfler_dil_kaniti_degil(self):
        self.assertEqual(dil.birim_dili("O Q N P V I A J Y D A S C Y R"), dil.BELIRSIZ)
        self.assertEqual(dil.birim_dili("M O Ğ O L İ S T A N"), dil.TR)
        self.assertEqual(dil.paragraf_dili("My mum’s birthday is next Saturday. I her a gift."), dil.EN)  # "her" Türkçe sayılmaz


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
