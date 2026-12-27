"""«Bilinmeyen kelime» katmanları (öneri var / inceleme gerekiyor), kararlı doğrulama örneklemi ve işaret kaydı."""
import tempfile
import unittest
from pathlib import Path

from dkds import dogrulama as dg
from dkds import panel
from dkds.analiz.yazim import YazimAnalizoru
from dkds.models import Paragraf


def bulgu(sayfa, tur="bilinmeyen_kelime", oneri=None, guven=0.5, kriter="yazim", metin=None):
    return {"sayfa": sayfa, "paragraf": 1, "kriter": kriter, "tur": tur, "sorunlu_metin": metin or f"kelime{sayfa}",
            "aciklama": "a", "guven": guven, "oneri": oneri, "konum": None}


class KatmanTest(unittest.TestCase):
    def test_katman_oneriye_gore(self):
        self.assertEqual(panel.katman(bulgu(1, oneri="öçüsü")), panel.KATMAN_ONERILI)
        self.assertEqual(panel.katman(bulgu(1)), panel.KATMAN_INCELEME)
        self.assertIsNone(panel.katman(bulgu(1, tur="tekrar")))

    def test_iki_katman_da_varsayilan_suzgecte_gorunur(self):
        liste = [bulgu(1, oneri="x"), bulgu(2)]
        self.assertTrue(all(panel.varsayilan_gorunur_mu(b) for b in liste))
        self.assertEqual(panel.katman_sayilari(liste), {panel.KATMAN_ONERILI: 1, panel.KATMAN_INCELEME: 1})
        self.assertEqual(panel.guven_sayilari(liste), (2, 0))  # sayılar değişmez

    def test_siralama_onerili_once_hicbiri_atilmaz(self):
        liste = [bulgu(1), bulgu(2, oneri="a"), bulgu(3, tur="tekrar"), bulgu(4), bulgu(5, oneri="b")]
        sira = panel.katmana_gore_sirala(liste)
        self.assertEqual([b["sayfa"] for b in sira], [2, 3, 5, 1, 4])  # kararlı: katman içinde özgün sıra
        self.assertEqual(len(sira), len(liste))

    def test_tablo_sutunu(self):
        satir = panel.tablo_satirlari([bulgu(1, oneri="a"), bulgu(2)])
        self.assertEqual([s["Katman"] for s in satir], ["Önerili", "İnceleme"])

    def test_rapor_onerili_katman_once(self):
        from dkds import rapor

        kayit = {"bulgular": [bulgu(1), bulgu(9, oneri="a"), bulgu(5, oneri="b")]}
        sayfalar = [b["sayfa"] for b in rapor.rapor_bulgulari(kayit)["yazim"]]
        self.assertEqual(sayfalar, [5, 9, 1])


class AnalizorOneriTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yazim = YazimAnalizoru()

    def bilinmeyenler(self, metin):
        p = [Paragraf(sayfa=10, paragraf=1, metin=metin + " " + metin.replace("karşılatırarak", "karşılaştırarak"),
                      konum=(0, 0, 1, 1), tur="govde")]
        return [b for b in self.yazim.analiz_et(p) if b.tur == "bilinmeyen_kelime"]

    def test_oneri_varsa_bulguya_yazilir_gorunurluk_ayni(self):
        b = self.bilinmeyenler("Öğrenciler iki ürünü karşılatırarak sonuca ulaştı.")
        self.assertEqual([x.sorunlu_metin for x in b], ["karşılatırarak"])
        self.assertEqual(b[0].oneri, "karşılaştırarak")
        self.assertEqual(b[0].guven, 0.5)

    def test_oneri_yoksa_bulgu_yine_var(self):
        b = self.bilinmeyenler("Hücrede xyzqrst bulunur ve karşılatırarak anlatılır.")
        kelimeler = {x.sorunlu_metin: x.oneri for x in b}
        self.assertIn("xyzqrst", kelimeler)
        self.assertIsNone(kelimeler["xyzqrst"])


def kayitlar(n=60):
    return {"k1": {"bulgular": [bulgu(i, oneri="o" if i % 3 == 0 else None) for i in range(n)]},
            "k2": {"bulgular": [bulgu(1000 + i) for i in range(n)]}}


class KararliOrneklemTest(unittest.TestCase):
    def test_isaret_yaz_oku_ustune_yaz(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "dogrulama.json"
            ornek = dg.ornek_getir(yol, kayitlar(), toplam=20)
            oge = ornek[0]
            dg.isaretle(yol, oge, dg.YANLIS)
            self.assertEqual(dg.isaretleri_oku(yol)[oge["id"]]["karar"], dg.YANLIS)
            dg.isaretle(yol, oge, dg.GERCEK)  # yeniden işaretleme kararı günceller
            self.assertEqual(dg.isaretleri_oku(yol)[oge["id"]]["karar"], dg.GERCEK)
            self.assertEqual(len(dg.isaretleri_oku(yol)), 1)
            self.assertEqual([o["id"] for o in ornek], dg.ornek_kimlikleri_oku(yol))  # örneklem kimlikleri korunur
            dg.isareti_sil(yol, oge["id"])
            self.assertEqual(dg.isaretleri_oku(yol), {})
            self.assertEqual(len(dg.ornek_kimlikleri_oku(yol)), 20)

    def test_ornek_tekrar_acilinca_ayni(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "dogrulama.json"
            a = [o["id"] for o in dg.ornek_getir(yol, kayitlar(), toplam=20)]
            b = [o["id"] for o in dg.ornek_getir(yol, kayitlar(), toplam=20)]
            self.assertEqual(a, b)

    def test_analiz_degisince_gorunen_isaretliler_ve_ornek_kalir(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "dogrulama.json"
            ilk = dg.ornek_getir(yol, kayitlar(), toplam=20)
            for oge in ilk[:5]:
                dg.isaretle(yol, oge, dg.GERCEK)
            # kural değişti: örneklemin 3 bulgusu artık görünmüyor
            yeni = kayitlar()
            gizlenen = {o["bulgu"]["sayfa"] for o in ilk[5:8]}
            for kayit in yeni.values():
                for b in kayit["bulgular"]:
                    if b["sayfa"] in gizlenen:
                        b["guven"] = 0.3
            ikinci = dg.ornek_getir(yol, yeni, toplam=20)
            ids = [o["id"] for o in ikinci]
            self.assertEqual(len(ids), 20)
            self.assertEqual(ids[:5], [o["id"] for o in ilk[:5]])  # işaretliler yerinde
            kalan = [o["id"] for o in ilk if o["bulgu"]["sayfa"] not in gizlenen]
            self.assertTrue(set(kalan) <= set(ids))  # önceki örneklemin görünenleri yer değiştirmez
            self.assertEqual(dg.gorunmeyen_isaret_sayisi(ikinci, dg.isaretleri_oku(yol)), 0)

    def test_gorunmeyen_isaret_silinmez_ama_sayilmaz(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "dogrulama.json"
            ilk = dg.ornek_getir(yol, kayitlar(), toplam=20)
            dg.isaretle(yol, ilk[0], dg.YANLIS)
            yeni = kayitlar()
            for kayit in yeni.values():
                for b in kayit["bulgular"]:
                    if b["sayfa"] == ilk[0]["bulgu"]["sayfa"]:
                        b["guven"] = 0.1
            ornek = dg.ornek_getir(yol, yeni, toplam=20)
            isaretler = dg.isaretleri_oku(yol)
            self.assertIn(ilk[0]["id"], isaretler)  # dosyada kalır
            self.assertEqual(dg.gorunmeyen_isaret_sayisi(ornek, isaretler), 1)
            self.assertEqual(dg.sonuc_hesapla(ornek, isaretler)["incelenen"], 0)

    def test_eski_biçimli_dosya_ornek_anahtari_olmadan(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "dogrulama.json"
            ornek = dg.ornekle(kayitlar(), toplam=20)
            yol.write_text('{"tohum": 2026, "isaretler": {"%s": {"karar": "gercek", "kitap": "k1", "kriter": "yazim", "tur": "x"}}}'
                           % ornek[3]["id"], encoding="utf-8")
            yeni = dg.ornek_getir(yol, kayitlar(), toplam=20)
            self.assertIn(ornek[3]["id"], [o["id"] for o in yeni])
            self.assertEqual(dg.isaretleri_oku(yol)[ornek[3]["id"]]["karar"], "gercek")


class KitapBulgulariTest(unittest.TestCase):
    def test_gorunen_butun_bulgular_sayfa_sirasiyla(self):
        kayit = {"bulgular": [bulgu(9), bulgu(2), bulgu(5, guven=0.3), bulgu(1, tur="cikarim_sorunu"), bulgu(4)]}
        ogeler = dg.kitap_bulgulari("k", kayit)
        self.assertEqual([o["bulgu"]["sayfa"] for o in ogeler], [2, 4, 9])  # gizliler (düşük güven, çıkarım) yok, örnekleme yok
        self.assertEqual({o["kitap"] for o in ogeler}, {"k"})

    def test_ayri_dosya_adi(self):
        self.assertEqual(dg.dosya_yolu(Path("c"), dg.KITAP_DOSYASI).name, "dogrulama_3kitap.json")
        self.assertEqual(dg.dosya_yolu(Path("c")).name, "dogrulama.json")


class KatmanKesinligiTest(unittest.TestCase):
    def test_katman_ve_oneri_kesinligi(self):
        ornek = [{"id": str(i), "kitap": "k", "bulgu": bulgu(i, oneri="o" if i < 6 else None)} for i in range(14)]
        kararlar = {}
        for i, o in enumerate(ornek):
            # öneri var: 5 gerçek 1 yanlış; öneri yok: 2 gerçek 6 yanlış
            kararlar[o["id"]] = {"karar": (dg.GERCEK if i < 5 or i in (6, 7) else dg.YANLIS)}
        s = dg.sonuc_hesapla(ornek, kararlar)
        yuksek, inceleme = s["katman"][panel.KATMAN_ONERILI], s["katman"][panel.KATMAN_INCELEME]
        self.assertEqual((yuksek["gercek"], yuksek["yanlis"]), (5, 1))
        self.assertEqual((inceleme["gercek"], inceleme["yanlis"]), (2, 6))
        self.assertAlmostEqual(yuksek["oran"], 5 / 6)
        self.assertLessEqual(yuksek["alt"], yuksek["oran"])
        self.assertGreaterEqual(yuksek["ust"], yuksek["oran"])
        self.assertEqual(s["oneri_var"]["kesin"], 6)
        deger, alt = dg.oneri_karti(ornek, kararlar)
        self.assertEqual(deger, "%83")
        self.assertIn("6 bulgudan 5 gerçek", alt)
        self.assertIsNone(dg.oneri_karti(ornek, {}))

    def test_genel_kart_ayni(self):
        ornek = [{"id": "a", "kitap": "k", "bulgu": bulgu(1)}, {"id": "b", "kitap": "k", "bulgu": bulgu(2)}]
        deger, _ = dg.genel_bakis_karti(ornek, {"a": {"karar": dg.GERCEK}, "b": {"karar": dg.YANLIS}})
        self.assertEqual(deger, "%50")


if __name__ == "__main__":
    unittest.main()


class TabakaliOrnekTest(unittest.TestCase):
    def kur(self):
        bulgular = [bulgu(i, metin=f"k{i}") for i in range(1, 101)]
        on = {(i, 1, "bilinmeyen_kelime", f"k{i}"): ("olası gerçek hata" if i <= 5 else "belirsiz" if i <= 8 else "olası yanlış alarm")
              for i in range(1, 101)}
        return {"bulgular": bulgular}, on

    def test_tabaka_kesin_hepsi_yanlis_40_sabit_tohum(self):
        kayit, on = self.kur()
        ornek, evren = dg.tabakali_kitap_ornegi("k", kayit, on)
        self.assertEqual(evren, {dg.TABAKA_KESIN: 8, dg.TABAKA_YANLIS: 92})
        self.assertEqual(sum(o["tabaka"] == dg.TABAKA_KESIN for o in ornek), 8)
        self.assertEqual(sum(o["tabaka"] == dg.TABAKA_YANLIS for o in ornek), 40)
        again, _ = dg.tabakali_kitap_ornegi("k", kayit, on)
        self.assertEqual([o["id"] for o in ornek], [o["id"] for o in again])  # sabit tohum: aynı örneklem
        self.assertEqual([o["bulgu"]["sayfa"] for o in ornek], sorted(o["bulgu"]["sayfa"] for o in ornek))

    def test_on_degerlendirmesiz_bulgu_yanlis_havuzuna_girer(self):
        kayit, _ = self.kur()
        _, evren = dg.tabakali_kitap_ornegi("k", kayit, {})
        self.assertEqual(evren, {dg.TABAKA_KESIN: 0, dg.TABAKA_YANLIS: 100})

    def test_agirlikli_kesinlik(self):
        kayit, on = self.kur()
        ornek, evren = dg.tabakali_kitap_ornegi("k", kayit, on)
        kararlar = {}
        for o in ornek:
            if o["tabaka"] == dg.TABAKA_KESIN:
                kararlar[o["id"]] = {"karar": dg.GERCEK if o["bulgu"]["sayfa"] <= 4 else dg.YANLIS}  # 4 gerçek, 4 yanlış
            else:
                kararlar[o["id"]] = {"karar": dg.GERCEK if len(kararlar) % 10 == 0 else dg.YANLIS}
        s = dg.agirlikli_kesinlik(ornek, kararlar, evren)
        g2 = s["sayac"][dg.TABAKA_YANLIS][dg.GERCEK]
        p2 = g2 / 40
        self.assertAlmostEqual(s["tabaka_orani"][dg.TABAKA_KESIN], 0.5)
        self.assertAlmostEqual(s["oran"], (8 * 0.5 + 92 * p2) / 100)  # evren büyüklüğüyle ağırlıklı
        self.assertLessEqual(s["alt"], s["oran"])
        self.assertGreaterEqual(s["ust"], s["oran"])
        self.assertFalse(s["eksik"])
        self.assertIsNone(dg.agirlikli_kesinlik(ornek, {}, evren)["oran"])

    def test_gercek_on_degerlendirme_dosyasi_okunur(self):
        on = dg.on_degerlendirme_oku("edebiyat12")
        self.assertGreater(len(on), 300)
        self.assertIn("olası gerçek hata", set(on.values()))
