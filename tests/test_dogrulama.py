"""Doğrulama (gerçek kitaplarda doğruluk) modülü testleri: örneklem, kayıt, Wilson aralığı, sonuç tabloları."""
import tempfile
import unittest
from pathlib import Path

from dkds import dogrulama as dg


def bulgu(sayfa, kriter="yazim", tur="bilinmeyen_kelime", guven=0.9, metin=None):
    return {"sayfa": sayfa, "paragraf": 1, "kriter": kriter, "tur": tur, "sorunlu_metin": metin or f"kelime{sayfa}",
            "aciklama": "a", "guven": guven, "oneri": None, "konum": None}


def sahte_kayitlar():
    kayitlar = {}
    for kitap, yazim, okun in (("fen5", 120, 20), ("sosyal5", 60, 10), ("biyo9", 200, 30)):
        liste = [bulgu(i) for i in range(yazim)] + [bulgu(1000 + i, "okunabilirlik", "sinif_ustu") for i in range(okun)]
        liste += [bulgu(5000 + i, guven=0.3) for i in range(50)]  # varsayılan süzgeçte gizli
        liste += [bulgu(6000 + i, tur="cikarim_sorunu") for i in range(5)]  # çıkarım şüphesi: gizli
        kayitlar[kitap] = {"bulgular": liste}
    kayitlar["sosyal5"]["bulgular"].append(bulgu(7, "tutarlilik", "tarih_celiskisi", guven=0.45))
    return kayitlar


class OrneklemTest(unittest.TestCase):
    def test_toplam_ve_gorunur_bulgular(self):
        ornek = dg.ornekle(sahte_kayitlar())
        self.assertTrue(95 <= len(ornek) <= 105, len(ornek))
        for o in ornek:
            self.assertTrue(o["bulgu"]["guven"] >= 0.5 or o["bulgu"]["kriter"] == "tutarlilik")
            self.assertNotEqual(o["bulgu"]["tur"], "cikarim_sorunu")
        self.assertEqual(len({o["id"] for o in ornek}), len(ornek))

    def test_her_tabakadan_ve_orantili(self):
        ornek = dg.ornekle(sahte_kayitlar())
        sayac = {}
        for o in ornek:
            sayac[(o["kitap"], o["bulgu"]["kriter"])] = sayac.get((o["kitap"], o["bulgu"]["kriter"]), 0) + 1
        self.assertEqual(len(sayac), 7)  # tutarlılık gibi küçük tabaka da en az bir bulgu verir
        self.assertGreater(sayac[("biyo9", "yazim")], sayac[("fen5", "yazim")])
        self.assertGreater(sayac[("fen5", "yazim")], sayac[("sosyal5", "yazim")])

    def test_sabit_tohum_ayni_orneklemi_verir(self):
        a, b = dg.ornekle(sahte_kayitlar()), dg.ornekle(sahte_kayitlar())
        self.assertEqual([o["id"] for o in a], [o["id"] for o in b])
        self.assertNotEqual([o["id"] for o in a], [o["id"] for o in dg.ornekle(sahte_kayitlar(), tohum=1)])

    def test_kucuk_havuz_tamami_alinir(self):
        ornek = dg.ornekle({"k": {"bulgular": [bulgu(1), bulgu(2)]}})
        self.assertEqual(len(ornek), 2)


class KayitTest(unittest.TestCase):
    def test_isaretle_oku_ve_kaldigi_yer(self):
        ornek = dg.ornekle(sahte_kayitlar())
        with tempfile.TemporaryDirectory() as k:
            yol = dg.dosya_yolu(Path(k))
            self.assertEqual(dg.isaretleri_oku(yol), {})
            self.assertEqual(dg.ilk_isaretsiz(ornek, {}), 0)
            dg.isaretle(yol, ornek[0], dg.GERCEK)
            dg.isaretle(yol, ornek[1], dg.YANLIS)
            dg.isaretle(yol, ornek[0], dg.EMIN_DEGIL)  # değiştirilebilir
            isaretler = dg.isaretleri_oku(yol)  # yeniden açılış
            self.assertEqual(isaretler[ornek[0]["id"]]["karar"], dg.EMIN_DEGIL)
            self.assertEqual(isaretler[ornek[1]["id"]]["kriter"], ornek[1]["bulgu"]["kriter"])
            self.assertEqual(dg.ilk_isaretsiz(ornek, isaretler), 2)
            with self.assertRaises(ValueError):
                dg.isaretle(yol, ornek[2], "belki")
            dg.isareti_sil(yol, ornek[1]["id"])
            self.assertEqual(len(dg.isaretleri_oku(yol)), 1)

    def test_bozuk_dosya_bos_sayilir(self):
        with tempfile.TemporaryDirectory() as k:
            yol = dg.dosya_yolu(Path(k))
            yol.write_text("{bozuk", encoding="utf-8")
            self.assertEqual(dg.isaretleri_oku(yol), {})


class SonucTest(unittest.TestCase):
    def test_wilson_bilinen_degerler(self):
        alt, ust = dg.wilson_araligi(8, 10)
        self.assertAlmostEqual(alt, 0.490, places=3)
        self.assertAlmostEqual(ust, 0.943, places=3)
        self.assertEqual(dg.wilson_araligi(0, 0), (0.0, 1.0))
        alt, ust = dg.wilson_araligi(10, 10)
        self.assertAlmostEqual(ust, 1.0, places=6)
        self.assertAlmostEqual(alt, 0.722, places=3)

    def test_oran_gruplar_ve_yanlis_turler(self):
        ornek = dg.ornekle(sahte_kayitlar())
        isaretler = {}
        kararlar = [dg.GERCEK, dg.GERCEK, dg.GERCEK, dg.YANLIS, dg.EMIN_DEGIL, dg.YANLIS]
        for o, karar in zip(ornek, kararlar):
            isaretler[o["id"]] = {"karar": karar, "kitap": o["kitap"], "kriter": o["bulgu"]["kriter"], "tur": o["bulgu"]["tur"]}
        s = dg.sonuc_hesapla(ornek, isaretler)
        self.assertEqual((s["genel"]["gercek"], s["genel"]["yanlis"], s["genel"]["emin_degil"]), (3, 2, 1))
        self.assertAlmostEqual(s["genel"]["oran"], 0.6)  # emin değilim paydaya girmez
        self.assertEqual(s["incelenen"], 6)
        self.assertEqual(sum(x["kesin"] for x in s["kriter"].values()), 5)
        self.assertEqual(sum(x["kesin"] for x in s["kitap"].values()), 5)
        self.assertEqual(sum(x["yanlis"] for x in s["yanlis_turler"]), 2)
        self.assertEqual(s["yanlis_turler"], sorted(s["yanlis_turler"], key=lambda x: -x["yanlis"]))

    def test_yanlis_turler_gruplanir(self):
        ornek = [{"id": str(i), "kitap": "k", "bulgu": bulgu(i, tur="bilinmeyen_kelime" if i < 7 else "tekrar")} for i in range(9)]
        isaretler = {o["id"]: {"karar": dg.YANLIS} for o in ornek}
        s = dg.sonuc_hesapla(ornek, isaretler)
        self.assertEqual([(x["tur"], x["yanlis"]) for x in s["yanlis_turler"]], [("bilinmeyen_kelime", 7), ("tekrar", 2)])

    def test_kart_yalnizca_kesin_karar_varsa(self):
        ornek = [{"id": "a", "kitap": "k", "bulgu": bulgu(1)}, {"id": "b", "kitap": "k", "bulgu": bulgu(2)}]
        self.assertIsNone(dg.genel_bakis_karti(ornek, {}))
        self.assertIsNone(dg.genel_bakis_karti(ornek, {"a": {"karar": dg.EMIN_DEGIL}}))
        deger, alt = dg.genel_bakis_karti(ornek, {"a": {"karar": dg.GERCEK}, "b": {"karar": dg.YANLIS}})
        self.assertEqual(deger, "%50")
        self.assertIn("2 bulgu incelendi", alt)

    def test_eski_ornekleme_ait_isaretler_sayilmaz(self):
        ornek = [{"id": "a", "kitap": "k", "bulgu": bulgu(1)}]
        s = dg.sonuc_hesapla(ornek, {"a": {"karar": dg.GERCEK}, "eski": {"karar": dg.YANLIS}})
        self.assertEqual(s["incelenen"], 1)


class BaglamTest(unittest.TestCase):
    def test_cumle_secimi(self):
        p = "Birinci cümle burada. Hedeflenmektedi . bu ikinci cümledir. Üçüncü cümle."
        self.assertEqual(dg.baglam_cumlesi(p, "Hedeflenmektedi ."), "Hedeflenmektedi . bu ikinci cümledir.")
        self.assertTrue(dg.baglam_cumlesi(p, "yok").startswith("Birinci"))
        self.assertIsNone(dg.baglam_cumlesi(None, "x"))
        self.assertLessEqual(len(dg.baglam_cumlesi("a" * 1000, "a")), 401)


class KitapSayisiYazisiTest(unittest.TestCase):
    def test_sayiya_gore_yazilir(self):
        self.assertEqual(dg.kitap_sayisi_yazisi(6), "Altı kitabın")
        self.assertEqual(dg.kitap_sayisi_yazisi(8), "Sekiz kitabın")
        self.assertEqual(dg.kitap_sayisi_yazisi(12), "12 kitabın")


if __name__ == "__main__":
    unittest.main()
