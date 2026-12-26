"""Noktalamadan sonra görsel boşluk (yazi_bilgisi.noktalama_bosluklari): "yaşar.Tohumlu" yalnızca gerçekten bitişikse bulgudur."""
import unittest

from dkds.analiz.yazim import YazimAnalizoru
from dkds.models import Paragraf
from dkds.yazi_bilgisi import noktalama_bosluklari


def karakterler(metin, x0, genislik=5.0, bosluk_sonra=None):
    """bosluk_sonra: {karakter sırası: ek mesafe}"""
    sonuc, x = [], x0
    for i, c in enumerate(metin):
        sonuc.append({"c": c, "bbox": (x, 0, x + genislik, 10)})
        x += genislik + (bosluk_sonra or {}).get(i, 0.0)
    return sonuc


def satir(*spanlar):
    return {"blocks": [{"lines": [{"spans": list(spanlar)}]}]}


def span(metin, font="MyriadPro-Regular", flags=4, **kw):
    return {"font": font, "flags": flags, "size": 10.0, "chars": karakterler(metin, 0, **kw)}


class NoktalamaBosluklariTest(unittest.TestCase):
    def test_bitisik_metin_ayrik_degil(self):
        self.assertEqual(noktalama_bosluklari(satir(span("yaşar.Tohumlu bitkiler"))), set())

    def test_karakterler_arasi_mesafe_bosluk_sayilir(self):
        # "." (5. karakter) ile "T" arasında 3 punto (0,3 em): sayfada boşluk var
        self.assertEqual(noktalama_bosluklari(satir(span("yaşar.Tohumlu bitkiler", bosluk_sonra={5: 3.0}))), {"yaşar.Tohumlu"})

    def test_dar_aralik_bosluk_degil(self):
        self.assertEqual(noktalama_bosluklari(satir(span("yaşar.Tohumlu", bosluk_sonra={5: 0.5}))), set())

    def test_kalin_terim_ve_tanim_siniri(self):
        ham = satir(span("ultrason:", "Arial-BoldMT", 16), span("Yüksek frekanslı"))
        self.assertEqual(noktalama_bosluklari(ham), {"ultrason:Yüksek"})

    def test_ayni_yazi_tipinde_bitisik_kalir(self):
        self.assertEqual(noktalama_bosluklari(satir(span("ultrason:Yüksek", "Arial-BoldMT", 16))), set())


class YazimAnalizoruBosluklaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yazim = YazimAnalizoru(sozluk_denetimi=False)

    def turler(self, metin, ayrik=None):
        self.yazim.noktalama_bosluklari = {10: ayrik} if ayrik else {}
        p = Paragraf(sayfa=10, paragraf=1, metin=metin, konum=(0, 0, 1, 1), tur="govde")
        return [b.tur for b in self.yazim.analiz_et([p]) if b.tur == "noktalama_sonrasi_bosluk"]

    def test_bitisikse_bulgu(self):
        self.assertEqual(self.turler("Bitki suda yaşar.Tohumlu bitkiler karada yaşar."), ["noktalama_sonrasi_bosluk"])

    def test_sayfada_ayriksa_bulgu_yok(self):
        self.assertEqual(self.turler("Bitki suda yaşar.Tohumlu bitkiler karada yaşar.", {"yaşar.Tohumlu"}), [])

    def test_baska_obek_ayriksa_bu_obek_bulgu_kalir(self):
        self.assertEqual(self.turler("Bitki suda yaşar.Tohumlu bitkiler. Ali git,gel dedi.", {"git,gel"}),
                         ["noktalama_sonrasi_bosluk"])


if __name__ == "__main__":
    unittest.main()
