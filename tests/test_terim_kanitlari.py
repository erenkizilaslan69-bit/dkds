"""Alan terimi kanıtları (A tanım kalıbı, B kalın/italik, C şekil etiketi, D liste): dogrulama.json incelemesinden (26.12.2026)."""
import unittest

from dkds.analiz.yazim import YazimAnalizoru
from dkds.models import Paragraf
from dkds.yazi_bilgisi import vurgulu_kelimeler


def par(metin, no=1, tur="govde", sayfa=10):
    return Paragraf(sayfa=sayfa, paragraf=no, metin=metin, konum=(0, 0, 100, 20), tur=tur)


def span(metin, font="MyriadPro-Regular", flags=4):
    return {"font": font, "flags": flags, "chars": [{"c": c} for c in metin]}


def sayfa(*satirlar):
    return {"blocks": [{"lines": [{"spans": list(s)} for s in satirlar]}]}


class TerimKanitlariTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yazim = YazimAnalizoru()

    def guvenler(self, *paragraflar, vurgulu=None):
        self.yazim.vurgulu_kelimeler = vurgulu or {}
        return {b.sorunlu_metin.lower(): b for b in self.yazim.analiz_et(list(paragraflar)) if b.tur == "bilinmeyen_kelime"}

    def test_a_tanim_kalibi(self):
        for metin, kelime in (
            ("Granumlardan oluşan bütün yapı grana diye adlandırılır.", "grana"),
            ("Çok hücreli mantarlar hif adı verilen ince ipliklerden oluşur.", "hif"),
            ("Bu durum laktoz intoleransı olarak bilinir.", "intoleransı"),
            ("Buz satrancı da denilen curling bir spordur.", "curling"),
            ("Rus başlığı olarak bilinen kokoşnikle birlikte giyilir.", "kokoşnikle"),
        ):
            b = self.guvenler(par(metin))[kelime]
            self.assertEqual(b.guven, 0.3, metin)
            self.assertIn("alan terimi olabilir", b.aciklama)

    def test_a_kalip_yoksa_guven_dusmez(self):
        self.assertEqual(self.guvenler(par("Bu yapıda grana vardır."))["grana"].guven, 0.5)

    def test_a_gercek_yazim_hatasi_terim_sayilmaz(self):
        # "anektod" tek işlemle kitapta geçen "anekdot"a dönüşür; tanım kalıbında olsa da gizlenmez
        b = self.guvenler(par("Bu yönteme anektod denir."), par("Bir anekdot anlattı.", no=2))["anektod"]
        self.assertEqual(b.guven, 0.5)

    def test_a_kitabin_baska_yerinde_de_terim(self):
        b = self.guvenler(par("Bu yapıya grana denir."), par("Şimdi grana incelensin.", no=2, sayfa=40))
        self.assertEqual([x.guven for x in b.values()], [0.3])

    def test_b_kalin_italik_terim(self):
        metin = "Pinus nigra ve Pinus pinea aynı cinstedir."
        self.assertEqual(self.guvenler(par(metin))["pinea"].guven, 0.5)
        self.assertEqual(self.guvenler(par(metin), vurgulu={10: {"pinea"}})["pinea"].guven, 0.3)
        self.assertEqual(self.guvenler(par(metin), vurgulu={11: {"pinea"}})["pinea"].guven, 0.5)  # başka sayfa

    def test_c_sekil_etiketi(self):
        p = par("Tilakoid zarında grana bulunur.")
        self.assertEqual(self.guvenler(p)["grana"].guven, 0.5)
        b = self.guvenler(p, par("Grana", no=2, tur="etiket"))["grana"]
        self.assertEqual(b.guven, 0.3)
        self.assertIn("etiketinde", b.aciklama)

    def test_d_virgullu_liste(self):
        b = self.guvenler(par("Kloroplastlarda ksantofil, beta-karoten, lutein, likopen gibi pigmentler bulunur."))
        self.assertEqual(b["lutein"].guven, 0.3)
        self.assertIn("listede", b["lutein"].aciklama)

    def test_d_gecerli_ogeli_listede_hata_gizlenmez(self):
        b = self.guvenler(par("Sınıfta kalem, silgi, defter, kitabım ve çantalarım vardı. Masada kıtap duruyordu."))
        self.assertTrue(all(x.guven == 0.5 for x in b.values()))


class YaziBilgisiTest(unittest.TestCase):
    def test_kisa_italik_obek_terim(self):
        ham = sayfa([span("b) "), span("Pinus nigra", "Charter-Italic", 6), span(" ve "), span("Pinus pinea", "Charter-Italic", 6)])
        self.assertEqual(vurgulu_kelimeler(ham), {"pinus", "nigra", "pinea"})

    def test_kalin_terim_ve_ardindaki_italik_ad(self):
        ham = sayfa([span("Bilimsel adı:", "MyriadPro-BoldCond", 20), span(" "), span("Euglena gracilis", "MyriadPro-CondIt", 6)])
        self.assertEqual(vurgulu_kelimeler(ham), {"bilimsel", "adı", "euglena", "gracilis"})

    def test_uzun_baslik_terim_degil(self):
        ham = sayfa([span("Hücrenin yapısı ve görevleri hakkında temel bilgiler", "Arial-BoldMT", 20)])
        self.assertEqual(vurgulu_kelimeler(ham), set())

    def test_parantez_oncesi_latince_ad(self):
        ham = sayfa([span("Thermopsis turcica (Termopsis turkika, Eber sarısı)", "Charter-Italic", 6)])
        self.assertEqual(vurgulu_kelimeler(ham), {"thermopsis", "turcica"})

    def test_duz_metin(self):
        self.assertEqual(vurgulu_kelimeler(sayfa([span("Sıradan bir cümle.")])), set())


if __name__ == "__main__":
    unittest.main()
