"""Hata yerleştirilmiş test seti (degerlendirme.py): yerleştirme işlevleri, eşleştirme ve küçük uçtan uca senaryolar."""
import random
import unittest

from dkds import degerlendirme as d
from dkds.analiz.tutarlilik import TutarlilikAnalizoru
from dkds.models import Bulgu, Paragraf

GOVDE = ("Fotosentez bitkilerin besin üretmesidir. Bitkiler güneş ışığını kullanarak besin üretir, yaprak bu işin "
         "yapıldığı yerdir. Öğrenciler deney yaparak bunu gözlemler. Sonuçları defterlerine yazarlar ve birlikte "
         "tartışırlar. Öğretmen her grubun bulgularını dinler.")


def p(sayfa, no, metin, tur="govde"):
    return Paragraf(sayfa=sayfa, paragraf=no, metin=metin, konum=(0, 0, 100, 20), tur=tur)


def bulgu(sayfa, paragraf, tur="bilinmeyen_kelime", metin="x", kriter="yazim", guven=0.5, **ek):
    return Bulgu(sayfa=sayfa, paragraf=paragraf, kriter=kriter, sorunlu_metin=metin, aciklama="", guven=guven,
                 tur=tur, **ek)


class HarfIslemiTest(unittest.TestCase):
    def test_tohumla_tekrarlanabilir(self):
        for tur in ("harf_silme", "harf_degistirme", "harf_yer_degistirme"):
            a = d.harf_islemi("gözlemler", tur, random.Random(7))
            b = d.harf_islemi("gözlemler", tur, random.Random(7))
            self.assertEqual(a, b)
            self.assertNotEqual(a, "gözlemler")
            self.assertEqual(a[0], "g")  # ilk harfe dokunulmaz

    def test_islem_turleri(self):
        rng = random.Random(1)
        self.assertEqual(len(d.harf_islemi("defterlerine", "harf_silme", rng)), len("defterlerine") - 1)
        degisik = d.harf_islemi("defterlerine", "harf_degistirme", rng)
        self.assertEqual(sum(x != y for x, y in zip(degisik, "defterlerine")), 1)
        yer = d.harf_islemi("defterlerine", "harf_yer_degistirme", rng)
        self.assertEqual(sorted(yer), sorted("defterlerine"))


class YazimYerlestirmeTest(unittest.TestCase):
    def test_her_tur_metni_beklenen_bicimde_degistirir(self):
        rng = random.Random(3)
        yeni, once, sonra, _ = d.yazim_hatasi_yerlestir(GOVDE, "kelime_tekrari", rng)
        self.assertIn(f"{once} {once}", yeni)
        yeni, once, sonra, _ = d.yazim_hatasi_yerlestir(GOVDE, "noktalama_oncesi_bosluk", rng)
        self.assertRegex(sonra, r"\w [,.;]$")
        self.assertIn(sonra, yeni)
        yeni, once, sonra, _ = d.yazim_hatasi_yerlestir(GOVDE, "kucuk_harfle_cumle", rng)
        self.assertTrue(once[0].isupper() and sonra[0].islower())
        self.assertIn(". " + sonra, yeni)

    def test_gecerli_kelime_olursa_not_dusulur(self):
        # sahte geçerlilik: her şey geçerli -> hatalı biçim de geçerli sayılır
        _, _, _, notlar = d.yazim_hatasi_yerlestir(GOVDE, "harf_silme", random.Random(2), gecerli_mi=lambda k: True)
        self.assertIn("geçerli kelime oldu", notlar)

    def test_uygun_yer_yoksa_none(self):
        self.assertIsNone(d.yazim_hatasi_yerlestir("Kısa.", "noktalama_oncesi_bosluk", random.Random(1)))
        self.assertIsNone(d.yazim_hatasi_yerlestir("Tek cümle burada", "kucuk_harfle_cumle", random.Random(1)))


class SayiBicimiTest(unittest.TestCase):
    def test_binlik_ayirici_korunur(self):
        self.assertEqual(d._sayi_bicimle(11400, "9 500"), "11 400")
        self.assertEqual(d._sayi_bicimle(460800, "384.000"), "460.800")
        self.assertEqual(d._sayi_bicimle(9000, "7500"), "9000")

    def olgu(self, cumle):
        return TutarlilikAnalizoru().olgulari_cikar([p(5, 1, cumle)])[0]

    def test_celiski_ve_yeniden_yazim(self):
        o = self.olgu("Ay’ın Dünya’ya uzaklığı 384.000 km’dir.")
        self.assertEqual(d.olgu_cumlesini_degistir(o, 0.2), "Ay’ın Dünya’ya uzaklığı 460.800 km’dir.")
        self.assertEqual(d.olgu_cumlesini_yeniden_yaz(o), "Ay’ın Dünya’ya uzaklığı 384000 km’dir.")  # aynı değer
        kucuk = self.olgu("Ay’ın çapı 3474 km’dir.")
        self.assertEqual(d.olgu_cumlesini_yeniden_yaz(kucuk), "Ay’ın çapı 3.474 km’dir.")
        on = self.olgu("Ay’ın yüzeyinde sıcaklık 25 °C olur.")  # küçük sayı: önüne "yaklaşık" eklenir
        self.assertEqual(d.olgu_cumlesini_yeniden_yaz(on), "Ay’ın yüzeyinde sıcaklık yaklaşık 25 °C olur.")
        self.assertIsNone(d.olgu_cumlesini_degistir(self.olgu("Ay’ın çapı 1 km’dir."), 0.2))  # yuvarlama: değişmez


class BirlestirmeTest(unittest.TestCase):
    METIN = "Ali geldi. Ayşe gitti. Ankara büyük. Ay’ın yüzeyi soğuk. Hava güzel."

    def test_hepsi_tek_cumle(self):
        self.assertEqual(d.cumleleri_birlestir(self.METIN),
                         "Ali geldi, ayşe gitti, ankara büyük, Ay’ın yüzeyi soğuk, hava güzel.")

    def test_ucerli_gruplar(self):
        self.assertEqual(d.cumleleri_birlestir(self.METIN, 3),
                         "Ali geldi, ayşe gitti, ankara büyük. Ay’ın yüzeyi soğuk, hava güzel.")

    def test_az_cumlede_none(self):
        self.assertIsNone(d.cumleleri_birlestir("Ali geldi. Ayşe gitti."))


class EslestirmeTest(unittest.TestCase):
    def test_yeni_bulgular_coklu_sayar(self):
        ozgun = [bulgu(1, 1, metin="a"), bulgu(1, 1, metin="a")]
        degisik = [bulgu(1, 1, metin="a"), bulgu(1, 1, metin="a"), bulgu(1, 1, metin="a"), bulgu(2, 1, metin="b")]
        self.assertEqual([(b.sayfa, b.sorunlu_metin) for b in d.yeni_bulgular(ozgun, degisik)], [(1, "a"), (2, "b")])

    def test_tolerans_ici_eslesmesi_yanlis_alarmdir(self):
        hata = d.Yerlestirme("k", "tutarlilik", "celiski", 3, 900, "a", "b")
        tolerans = d.Yerlestirme("k", "tutarlilik", "tolerans_ici", 4, 901, "a", "b", hata_mi=False)
        yeni = [bulgu(3, 900, kriter="tutarlilik", tur="sayisal_celiski", guven=0.7),
                bulgu(4, 901, kriter="tutarlilik", tur="sayisal_celiski", guven=0.7),
                bulgu(8, 1, kriter="tutarlilik", tur="sayisal_celiski")]
        alarm = d._esle([hata, tolerans], yeni, lambda y, b: (y.sayfa, y.paragraf) == (b.sayfa, b.paragraf))
        self.assertTrue(hata.bulundu and hata.gorunur)
        self.assertEqual(sorted(b.sayfa for b in alarm), [4, 8])

    def test_gorunurluk_cikarim_turunde_yok(self):
        y = d.Yerlestirme("k", "yazim", "harf_degistirme", 1, 1, "a", "b")
        d._esle([y], [bulgu(1, 1, tur="karakter_kaybi", guven=0.3)], lambda y, b: True)
        self.assertTrue(y.bulundu)
        self.assertFalse(y.gorunur)


class UctanUcaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dkds.analiz.yazim import YazimAnalizoru

        cls.yazim = YazimAnalizoru()

    def test_yazim_senaryosu_tohumla_ayni_sonuc(self):
        kitap = [p(s, 1, GOVDE) for s in range(10, 40)]
        a, _, _ = d.yazim_senaryosu("x", kitap, random.Random(5), self.yazim, kitap_basina=2)
        b, _, _ = d.yazim_senaryosu("x", kitap, random.Random(5), self.yazim, kitap_basina=2)
        self.assertEqual([(y.tur, y.sayfa, y.sonra) for y in a], [(y.tur, y.sayfa, y.sonra) for y in b])
        self.assertEqual(len(a), 12)  # 6 tür x 2
        sonuc = {y.tur: y for y in a if y.tur in ("noktalama_oncesi_bosluk", "kucuk_harfle_cumle")}
        self.assertTrue(all(y.bulundu for y in sonuc.values()))
        self.assertEqual(kitap[0].metin, GOVDE)  # özgün paragraflar değişmez

    def test_tutarlilik_senaryosu_celiskiyi_bulur(self):
        kitap = [p(5, 1, "Ay’ın Dünya’ya uzaklığı yaklaşık 384.000 km’dir.")] + [p(s, 1, GOVDE) for s in range(6, 12)]
        yerlestirmeler, ozgun, alarm = d.tutarlilik_senaryosu("x", kitap, random.Random(1), celiski_sayisi=1,
                                                              tolerans_sayisi=0)
        self.assertEqual(ozgun, [])
        self.assertEqual(len(yerlestirmeler), 1)
        y = yerlestirmeler[0]
        self.assertNotEqual(y.sayfa, 5)  # başka sayfaya eklendi
        self.assertIn("460.800", y.sonra)
        self.assertTrue(y.bulundu, y.sonuc)
        self.assertEqual(alarm, [])

    def test_tolerans_ici_degisiklik_bulgu_uretmez(self):
        kitap = [p(5, 1, "Ay’ın Dünya’ya uzaklığı yaklaşık 384.000 km’dir.")] + [p(s, 1, GOVDE) for s in range(6, 12)]
        yerlestirmeler, _, alarm = d.tutarlilik_senaryosu("x", kitap, random.Random(1), celiski_sayisi=0,
                                                          tolerans_sayisi=1)
        self.assertEqual([y.tur for y in yerlestirmeler], ["tolerans_ici"])
        self.assertFalse(yerlestirmeler[0].bulundu)
        self.assertEqual(alarm, [])


if __name__ == "__main__":
    unittest.main()
