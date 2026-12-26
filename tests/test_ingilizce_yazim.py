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


class GercekKitapDuzeltmeleriTest(unittest.TestCase):
    """ingilizce5.pdf incelemesinden (26.12.2026): kıvrık kesme, Türkçe harfli adlar, sözlük eksikleri, alıştırmalar."""

    @classmethod
    def setUpClass(cls):
        cls.denetci = IngilizceYazim()

    def incele(self, *metinler, tur="govde"):
        ps = [Paragraf(sayfa=1, paragraf=i + 1, metin=m, konum=(0, 0, 1, 1), tur=tur) for i, m in enumerate(metinler)]
        return self.denetci.analiz_et(ps)

    def test_kivrik_kesme_isareti_kelimeyi_bolmez(self):
        self.assertEqual(self.incele("You mustn’t run. They aren’t here. He hasn’t gone. We needn’t wait. I couldn’t see."), [])
        self.assertEqual([b.sorunlu_metin for b in self.incele("Every stduent’s book is on the desk here.")], ["stduent’s"])

    def test_turkce_harfli_sozcukler_denetlenmez(self):
        self.assertEqual(self.incele("We visited İzmir and Yedigöller National Park with Şevika last summer."), [])

    def test_sozluk_eksikleri_izin_listesinde(self):
        self.assertEqual(self.incele("I wear a hoodie and my pyjamas while I listen to a playlist."), [])

    def test_karisik_harf_aliştirmasi(self):
        # tek bir harf yer değiştirmesi gerçek hatadır; aynı paragrafta ≥ 3 anagram alıştırmadır
        self.assertEqual([b.sorunlu_metin for b in self.incele("My brothre lives in a small village near the sea.")], ["brothre"])
        self.assertEqual(self.incele("meusum lesact ribged hosppnig alml iyarrbl"), [])

    def test_alistirma_yonergesi_kapsami(self):
        ps = [
            ("govde", "Look at the descriptions and fill in the table."),
            ("govde", "Simge has got brwon eyes."),                        # yönerge dışı: gerçek hata
            ("govde", "Find and correct the mistakes. Put a tick if there is no mistake."),
            ("liste", "1. He have got a long nose and he is more beautifuler than me."),
            ("govde", "Read the text again and unscramble the words in brackets."),
            ("govde", "Dear guests, welcome to our city! I am happy to see you here and I like to wlak."),
            ("govde", "Complete the table according to the text."),         # yeni yönerge: kapsam biter
            ("govde", "The childern play in the garden."),
        ]
        paragraflar = [Paragraf(sayfa=3, paragraf=i + 1, metin=m, konum=(0, 0, 1, 1), tur=t) for i, (t, m) in enumerate(ps)]
        from dkds.analiz.ingilizce_yazim import alistirma_paragraflari

        self.assertEqual(sorted(n for _, n in alistirma_paragraflari(paragraflar)), [3, 4, 5, 6])
        bulunan = {b.sorunlu_metin for b in self.denetci.analiz_et(paragraflar)}
        self.assertEqual(bulunan, {"brwon", "childern"})  # beautifuler ve wlak alıştırma içinde: bulgu yok

    def test_alistirma_kapsami_sayfa_ve_baslikta_biter(self):
        from dkds.analiz.ingilizce_yazim import alistirma_paragraflari

        ps = [Paragraf(1, 1, "Find the mistakes in the sentences.", (0, 0, 1, 1), tur="govde"),
              Paragraf(1, 2, "She go to scool.", (0, 0, 1, 1), tur="liste"),
              Paragraf(1, 3, "THEME 2", (0, 0, 1, 1), tur="baslik"),
              Paragraf(1, 4, "The cheese is on the tabel.", (0, 0, 1, 1), tur="govde"),
              Paragraf(2, 1, "He sleeps in the bedrom.", (0, 0, 1, 1), tur="govde")]
        self.assertEqual(alistirma_paragraflari(ps), {(1, 1), (1, 2)})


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
