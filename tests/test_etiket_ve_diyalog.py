"""«Cümle :» etiketleri ve diyalog/sözlükçe metinlerinde küçük harfle cümle (dogrulama.json incelemesi, 27.12.2026)."""
import unittest

from dkds.analiz.yazim import YazimAnalizoru
from dkds.models import Paragraf


def par(metin, no=1, sayfa=10, tur="govde"):
    return Paragraf(sayfa=sayfa, paragraf=no, metin=metin, konum=(0, 0, 1, 1), tur=tur)


class EtiketVeDiyalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yazim = YazimAnalizoru(sozluk_denetimi=False)

    def turler(self, *paragraflar):
        return [b.tur for b in self.yazim.analiz_et(list(paragraflar))]

    def test_iki_nokta_etiketi_bulgu_degil(self):
        for metin in ("1. Cümle : Bitkiler su alır.", "Organik Bileşikler : Karbon içerir.", "ham madde : Bir maddenin işlenmemiş hâli.",
                      "Soruyu okuyunuz. A noktasında : Hız artar."):
            self.assertNotIn("noktalama_oncesi_bosluk", self.turler(par(metin)), metin)

    def test_uzun_tumcede_iki_nokta_oncesi_bosluk_bulgu(self):
        self.assertIn("noktalama_oncesi_bosluk", self.turler(par("Öğrenciler sınıfa girip hemen yerlerine oturdular : sessizlik oldu.")))

    def test_virgul_ve_nokta_oncesi_bosluk_hala_bulgu(self):
        self.assertIn("noktalama_oncesi_bosluk", self.turler(par("Kuvvet , cisimlerin şeklini değiştirir.")))
        self.assertIn("noktalama_oncesi_bosluk", self.turler(par("Bu hedef gerçekleştirilmesi hedeflenmektedi .")))

    def test_madde_numarasi(self):
        self.assertNotIn("noktalama_oncesi_bosluk", self.turler(par("10 . Destek ve hareket sistemi ile ilgili soru")))

    def test_konusma_bildirimi_ve_simge(self):
        for metin in ("— Siz anlatınız! dedim.", "Neden hiç istek göstermiyorsun? diye sorduğum zaman cevap vermedi.",
                      "Ali, derste 9 3=? çarpma işleminin sonucunu sordu."):
            self.assertNotIn("kucuk_harfle_cumle", self.turler(par(metin)), metin)

    def test_gercek_kucuk_harfle_cumle_bulgu(self):
        self.assertEqual(self.turler(par("Bitki su alır. kök topraktadır."))[:1], ["kucuk_harfle_cumle"])
        self.assertEqual(self.turler(par("Bitki su alır! kök topraktadır."))[:1], ["kucuk_harfle_cumle"])

    def test_ayni_sayfada_cok_sayida_ise_sayfa_ozel(self):
        metin = "Oyun bitti. kurallar yazılı. Ali geldi! oyunun ustası. Neden? biraz bekle."
        self.assertNotIn("kucuk_harfle_cumle", self.turler(par(metin)))
        tek_sayfa = [par("Bitki su alır. kök topraktadır.", sayfa=1), par("Hava ısındı. yaz geldi.", no=1, sayfa=2)]
        self.assertEqual(self.turler(*tek_sayfa).count("kucuk_harfle_cumle"), 2)


if __name__ == "__main__":
    unittest.main()
