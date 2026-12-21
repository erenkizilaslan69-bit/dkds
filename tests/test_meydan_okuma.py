"""Canlı meydan okuma (dkds/meydan_okuma.py): tek paragrafı mevcut modüllerle denetleme, rastgele hata yerleştirme, skor."""
import random
import tempfile
import time
import unittest
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

from dkds.analiz.oneri import oneri_bul
from dkds import meydan_okuma as md
from dkds.analiz.tutarlilik import TutarlilikAnalizoru
from dkds.analiz.yazim import YazimAnalizoru
from dkds.models import Paragraf

FETIH_1 = ("Fatih Sultan Mehmet’in ordusu İstanbul’u 1453 yılında fethetti. Bu olay Orta Çağ’ın sonu sayılır ve büyük bir "
           "dönüm noktasıdır. Fetihten sonra şehir yeni bir başkent olarak hızla büyüdü.")
FETIH_2 = ("İstanbul’un fethi 1453 yılında gerçekleşti ve Osmanlı tarihinin en önemli olaylarından biri olarak kabul edilir. "
           "Öğrenciler bu olayı derslerinde ayrıntılı olarak incelerler ve sonuçlarını arkadaşlarıyla tartışırlar.")
DOLGU = ("Bitkiler güneş ışığını kullanarak besin üretir. Bu olaya fotosentez denir ve yaprakların yeşil olması buna bağlıdır. "
         "Öğrenciler deney yaparak bunu gözlemler ve sonuçları defterlerine yazarlar.")


def p(sayfa, no, metin, tur="govde"):
    return Paragraf(sayfa=sayfa, paragraf=no, metin=metin, konum=(50.0, 100.0, 500.0, 160.0), tur=tur)


def ornek_paragraflar():
    return [p(10, 1, FETIH_1), p(20, 1, FETIH_2)] + [p(30 + i, 1, DOLGU) for i in range(6)]


@unittest.skipIf(fitz is None, "PyMuPDF kurulu değil")
class MeydanOkumaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yazim = YazimAnalizoru()
        cls.baglam = md.baglam_olustur("ornek", ornek_paragraflar(), 5, cls.yazim)
        cls.fetih = cls.baglam.paragraflar[0]

    def denetle(self, metin, paragraf=None):
        return md.denetle(self.baglam, paragraf or self.fetih, metin)

    def test_baglam_uygun_paragraflar(self):
        self.assertEqual(len(self.baglam.uygun), 8)
        kimlikler = {(q.sayfa, q.paragraf) for q in self.baglam.olgulu}
        self.assertEqual(kimlikler, {(10, 1), (20, 1)})  # 1453 iki sayfada: tutarlılık denenebilir

    def test_ozgun_metin_temiz(self):
        sonuc = self.denetle(FETIH_1)
        self.assertEqual([k.kriter for k in sonuc.kartlar if k.kriter != "okunabilirlik"], [])
        self.assertIsNotNone(sonuc.atesman)

    def test_harf_silme_bulunur_ve_vurgulanir(self):
        metin = FETIH_1.replace("başkent", "başknt")
        sonuc = self.denetle(metin)
        kart, = [k for k in sonuc.kartlar if k.kriter == "yazim"]
        self.assertEqual((kart.tur, kart.sorunlu), ("bilinmeyen_kelime", "başknt"))
        v, = [v for v in sonuc.vurgular if v.tur == "yazim"]
        self.assertEqual(metin[v.bas:v.son], "başknt")

    def test_kelime_tekrari(self):
        sonuc = self.denetle(FETIH_1.replace("büyük bir", "büyük ve ve bir"))
        self.assertEqual([k.tur for k in sonuc.kartlar if k.kriter == "yazim"], ["tekrar"])
        # içerik sözcüğü tekrarı bilerek bulgu değil (ikileme ayırt edilemez)
        self.assertEqual([k for k in self.denetle(FETIH_1.replace("başkent", "başkent başkent")).kartlar
                          if k.kriter == "yazim"], [])

    def test_tarih_degistirme_kitaptaki_diger_sayfayi_soyler(self):
        metin = FETIH_1.replace("1453", "1435")
        sonuc = self.denetle(metin)
        kart, = [k for k in sonuc.kartlar if k.kriter == "tutarlilik" and k.tur != "belirsiz"]
        self.assertEqual(kart.tur, "tarih_celiskisi")
        self.assertIn("Kitabın 20. sayfasında «1453» yazıyor; burada «1435».", kart.ek)
        v, = [v for v in sonuc.vurgular if v.tur == "tutarlilik"]
        self.assertEqual(metin[v.bas:v.son], "1435")

    def test_diger_sayfadaki_paragraf_da_ayni_sekilde_denetlenir(self):
        sonuc = md.denetle(self.baglam, self.baglam.paragraflar[1], FETIH_2.replace("1453", "1435"))
        kart, = [k for k in sonuc.kartlar if k.tur == "tarih_celiskisi"]
        self.assertIn("Kitabın 10. sayfasında «1453» yazıyor", kart.ek)

    def test_ayni_tarih_degismeden_bulgu_yok(self):
        self.assertEqual([k for k in self.denetle(FETIH_1).kartlar if k.kriter == "tutarlilik"], [])

    def test_cok_uzun_cumle_okunabilirlik_bulgusu(self):
        uzun = ("Fatih Sultan Mehmet’in komutasındaki ordunun İstanbul surlarını uzun süren kuşatmanın ardından, toplarla "
                "duvarları yıkarak, gemileri karadan Haliç’e indirerek, donanmanın büyük bölümünü de şaşırtıcı bir "
                "biçimde yeniden yönlendirerek, şehrin savunmasını kırarak sonunda ele geçirmesi ve böylece Orta Çağ’ı "
                "kapatıp Yeni Çağ’ı açması Osmanlı tarihçilerinin ve değerlendirmecilerinin üzerinde uzun uzun "
                "durduğu, ayrıntılı biçimde incelenmesi gereken önemli bir olaydır.")
        sonuc = self.denetle(uzun)
        self.assertIn("okunabilirlik", [k.kriter for k in sonuc.kartlar])
        self.assertLess(sonuc.atesman["puan"], sonuc.atesman["p10"])
        self.assertIn("5. sınıf kitaplarındaki paragrafların %90'ından daha zor", sonuc.atesman["yorum"])
        self.assertNotIn("okunabilirlik", [k.kriter for k in self.denetle(DOLGU).kartlar])

    def test_denetim_saniyeler_icinde_biter(self):
        baslangic = time.time()
        self.denetle(FETIH_1.replace("1453", "1435").replace("başkent", "başknt"))
        self.assertLess(time.time() - baslangic, 5.0)

    def test_siniflandirmasiz_kitapta_okunabilirlik_yok(self):
        baglam = md.baglam_olustur("x", ornek_paragraflar(), None, self.yazim)
        sonuc = md.denetle(baglam, baglam.paragraflar[0], FETIH_1)
        self.assertIsNone(sonuc.atesman)

    def test_vurgulu_html_kacirir_ve_isaretler(self):
        cikti = md.vurgulu_html("a <b> ve ve", [md.Vurgu(6, 11, "yazim", "açıklama \"x\"")])
        self.assertIn("a &lt;b&gt; ", cikti)
        self.assertIn(">ve ve</mark>", cikti)
        self.assertIn(md.RENKLER["yazim"], cikti)


@unittest.skipIf(fitz is None, "PyMuPDF kurulu değil")
class RastgeleHataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baglam = md.baglam_olustur("ornek", ornek_paragraflar(), 5, YazimAnalizoru())

    def yerlestir(self, tohum, paragraf=None, adet=None):
        rng = random.Random(tohum)
        paragraf = paragraf or self.baglam.paragraflar[0]
        hata = md.rastgele_hata_yerlestir(self.baglam, paragraf, rng, adet)
        denetim = md.denetle(self.baglam, paragraf, hata.metin)
        md.hata_skoru(self.baglam, paragraf, hata, denetim)
        return paragraf, hata, denetim

    def test_uc_bes_hata_tekrarlanabilir(self):
        for tohum in range(8):
            _, hata, _ = self.yerlestir(tohum)
            self.assertTrue(3 <= len(hata.yerlestirmeler) <= 5, (tohum, len(hata.yerlestirmeler)))
        a = self.yerlestir(3)[1]
        b = self.yerlestir(3)[1]
        self.assertEqual(a.metin, b.metin)
        self.assertNotEqual(a.metin, self.baglam.paragraflar[0].metin)

    def test_skor_ve_vurgular_tutarli(self):
        _, hata, denetim = self.yerlestir(2)
        bulunan = sum(1 for y in hata.yerlestirmeler if y.bulundu)
        self.assertEqual(md.skor_metni(hata.yerlestirmeler),
                         f"Yerleştirilen {len(hata.yerlestirmeler)} hatadan {bulunan} tanesi bulundu.")
        yesil = sum(1 for v in hata.vurgular if v.tur == "bulundu")
        kirmizi = sum(1 for v in hata.vurgular if v.tur == "kacti")
        self.assertEqual(yesil, sum(1 for y in hata.yerlestirmeler if y.bulundu and y.kriter != "okunabilirlik"))
        self.assertEqual(kirmizi, sum(1 for y in hata.yerlestirmeler if not y.bulundu and y.kriter != "okunabilirlik"))

    def test_yazim_hatalari_bulunur(self):
        # basit harf/noktalama/tekrar hataları kaçmamalı (geçerli kelimeye dönüşenler hariç)
        toplam = bulunan = 0
        for tohum in range(12):
            _, hata, _ = self.yerlestir(tohum, self.baglam.paragraflar[2])
            for y in hata.yerlestirmeler:
                if y.kriter == "yazim" and y.tur != "kelime_tekrari" and "geçerli kelime oldu" not in y.notlar:
                    toplam += 1
                    bulunan += y.bulundu
        self.assertGreaterEqual(toplam, 10)
        self.assertEqual(bulunan, toplam)

    def test_tarih_sayi_hatasi_yerlestirilebilir_ve_bulunur(self):
        gorulen = 0
        for tohum in range(6):
            _, hata, _ = self.yerlestir(tohum, adet=1)  # tek hata: tarih/sayı önce gelir; başka hata varlığı bozmasın
            for y in hata.yerlestirmeler:
                if y.tur == "tarih_sayi":
                    gorulen += 1
                    self.assertTrue(y.bulundu, (tohum, y.once, y.sonra))
                    self.assertNotEqual(y.once, y.sonra)
        self.assertGreater(gorulen, 0)


@unittest.skipIf(fitz is None, "PyMuPDF kurulu değil")
class DisaAcikTest(unittest.TestCase):
    def test_rastgele_paragraf_olgulu_secenegi(self):
        baglam = md.baglam_olustur("ornek", ornek_paragraflar(), 5, YazimAnalizoru())
        rng = random.Random(1)
        for _ in range(10):
            self.assertIn((md.rastgele_paragraf(baglam, rng, olgulu=True).sayfa), (10, 20))
        ilk = md.rastgele_paragraf(baglam, rng)
        digeri = md.rastgele_paragraf(baglam, rng, haric=(ilk.sayfa, ilk.paragraf))
        self.assertNotEqual((ilk.sayfa, ilk.paragraf), (digeri.sayfa, digeri.paragraf))

    def test_paragraflari_oku_onbellege_yazar(self):
        with tempfile.TemporaryDirectory() as klasor:
            pdf = Path(klasor) / "kitap.pdf"
            belge = fitz.open()
            belge.new_page().insert_textbox(fitz.Rect(50, 100, 540, 300), "Kitapları dikkatle okudum. " * 3, fontsize=11)
            belge.save(pdf)
            ilk, kopya = md.paragraflari_oku("kitap", pdf, Path(klasor))
            self.assertTrue((Path(klasor) / "kitap_meydan.json").exists())
            ikinci, _ = md.paragraflari_oku("kitap", pdf, Path(klasor))
            self.assertEqual([(q.sayfa, q.paragraf, q.metin) for q in ilk], [(q.sayfa, q.paragraf, q.metin) for q in ikinci])

    def test_yalin_yil_ana_analizde_kapali(self):
        paragraflar = ornek_paragraflar()
        self.assertEqual([o for o in TutarlilikAnalizoru().incele(paragraflar).olgular if o.ifade == "1453"], [])
        acik = TutarlilikAnalizoru(yalin_yillar=True).incele(paragraflar)
        self.assertEqual(sorted(o.sayfa for o in acik.olgular if o.ifade == "1453"), [10, 20])


@unittest.skipIf(fitz is None, "PyMuPDF kurulu değil")
class DegisenOlguNotuTest(unittest.TestCase):
    """Tarih/sayı değişti ama tutarlılık bulgusu çıkmadıysa sessiz kalınmaz: neden bilgi notu olarak söylenir."""

    VENUS = ("Venüs’ün yüzey sıcaklığı yaklaşık 460 °C’dir ve bu yüzden gezegen çok sıcak bir yer olarak bilinir. "
             "Bilim insanları bu gezegeni uzay araçlarıyla yıllardır incelemektedir.")
    AY_1 = "Sınıfta herkes bu etkinlikte Ay’ı 30 gün boyunca gözlemleyip kayıt tutar ve sonuçları arkadaşlarıyla paylaşır."
    AY_2 = "Ay’ın dönme hareketi yaklaşık 27 gün sürer ve bu süre boyunca Ay hep aynı yüzünü gösterir."
    UZAK_1 = "Ay’ın Dünya’ya uzaklığı yaklaşık 384.400 km’dir ve bu uzaklık yıl boyunca çok az değişir."
    UZAK_2 = "Astronotlar Ay’ın Dünya’ya uzaklığı olan 384.400 km’yi yolculuk planlarında dikkate alırlar."

    @classmethod
    def setUpClass(cls):
        cls.paragraflar = ornek_paragraflar() + [p(40, 1, cls.VENUS), p(50, 1, cls.AY_1), p(51, 1, cls.AY_2),
                                                 p(60, 1, cls.UZAK_1), p(61, 1, cls.UZAK_2)]
        cls.baglam = md.baglam_olustur("ornek", cls.paragraflar, 5, YazimAnalizoru())

    def notlar(self, sayfa, eski, yeni):
        par = next(q for q in self.baglam.paragraflar if q.sayfa == sayfa)
        return md.denetle(self.baglam, par, par.metin.replace(eski, yeni)).notlar

    def test_kaynak_yok(self):
        notlar = self.notlar(40, "460", "480")
        self.assertEqual(len(notlar), 1)
        self.assertIn("480", notlar[0].split(":")[0])  # not, değiştirilen ifadeyi anar
        self.assertIn("Bu bilgi kitabın başka bir yerinde geçmiyor; karşılaştırılacak kaynak yok. "
                      "Tutarlılık denetimi yalnızca kitap içi çelişkileri bulur.", notlar[0])

    def test_belirsiz(self):
        notlar = self.notlar(50, "30 gün", "36 gün")
        self.assertEqual(len(notlar), 1)
        self.assertIn("Bu değişiklik belirsiz bulundu; ileride yapay zekâ (LLM) desteğiyle değerlendirilecek.", notlar[0])

    def test_toleransi_icinde_tutarli(self):
        notlar = self.notlar(60, "384.400", "384.600")
        self.assertEqual(len(notlar), 1)
        self.assertIn("ile tutarlı", notlar[0])

    def test_tanınmayan_tarih(self):
        notlar = self.notlar(10, "1453", "2203")
        self.assertEqual(len(notlar), 1)
        self.assertIn("artık tarih ya da ölçü olarak tanınmıyor", notlar[0])

    def test_bulgu_cikinca_not_yok_ve_degismeyen_metinde_not_yok(self):
        self.assertEqual(self.notlar(10, "1453", "1435"), [])  # bulgu çıktı: ayrıca açıklama gerekmez
        self.assertEqual(self.notlar(10, "fethetti", "fethetti"), [])
        self.assertEqual(self.notlar(10, "ordusu", "ordsu"), [])  # yazım değişikliği tutarlılık notu üretmez

    def test_gecerli_kelime_olusan_harf_silme_skorda_aciklanir(self):
        metin = "Bu iki kasaba birbirine yolla bağlı olduğu için insanlar her gün birbirini ziyaret edebilirler ve alışveriş yaparlar."
        par = p(70, 1, metin)
        baglam = md.baglam_olustur("ornek", ornek_paragraflar() + [par], 5, YazimAnalizoru())
        yerlestirme = md.d.Yerlestirme("ornek", "yazim", "harf_silme", 70, 1, "bağlı", "bağı", notlar=["geçerli kelime oldu"])
        hata = md.HataSonucu(metin.replace("bağlı", "bağı"), [yerlestirme])
        denetim = md.denetle(baglam, par, hata.metin)
        md.hata_skoru(baglam, par, hata, denetim)
        self.assertFalse(yerlestirme.bulundu)
        self.assertEqual(yerlestirme.sonuc, "Kaçtı – geçerli bir kelime oluştu")
        self.assertEqual(md.skor_metni(hata.yerlestirmeler), "Yerleştirilen 1 hatadan 0 tanesi bulundu.")


class CanliDenemeDuzeltmeleriTest(unittest.TestCase):
    """Elle denemede görülenler: Türkçe karakteri eksik kelime, eksik nokta, belirsiz adaylar, "son N yıl"."""

    OZGUN = ("Ay yüzeyinde kraterler oldukça fazladır. Bilim insanları bu konuda bir çalışma yapmıştır. "
             "Bu çalışmada binlerce görüntü incelenerek kraterler sayılmıştır.")

    @classmethod
    def setUpClass(cls):
        cls.yazim = YazimAnalizoru()
        cls.paragraf = p(80, 1, cls.OZGUN)
        cls.baglam = md.baglam_olustur("ornek", ornek_paragraflar() + [cls.paragraf], 5, cls.yazim)

    def turler(self, metin):
        return [(k.tur, k.sorunlu) for k in md.denetle(self.baglam, self.paragraf, metin).kartlar if k.kriter == "yazim"]

    def test_yazilan_turkce_karakter_eksigi(self):
        d = md.denetle(self.baglam, self.paragraf, self.OZGUN.replace("oldukça", "oldukca"))
        kart, = [k for k in d.kartlar if k.tur == "turkce_karakter"]
        self.assertEqual((kart.sorunlu, kart.aciklama), ("oldukca", "Türkçe karakter eksik olabilir: oldukça"))

    def test_ozgun_metindeki_karakter_kaybi_gizli_kalir(self):
        # PDF yazı tipinden gelen "oldukca" özgün paragrafta varsa canlı sayfada da hata sayılmaz
        paragraf = p(81, 1, self.OZGUN.replace("oldukça", "oldukca"))
        self.assertNotIn("turkce_karakter", [k.tur for k in md.denetle(self.baglam, paragraf, paragraf.metin).kartlar])

    def test_eksik_nokta(self):
        for eski, yeni, beklenen in (("fazladır. Bilim", "fazladır Bilim", "fazladır Bilim"),
                                     ("yapmıştır. Bu", "yapmışdır Bu", "yapmışdır Bu")):
            self.assertIn(("nokta_eksik", beklenen), self.turler(self.OZGUN.replace(eski, yeni)))
        self.assertEqual(self.turler(self.OZGUN), [])

    def test_eksik_nokta_yanlis_alarm_vermez(self):
        # kitaplardaki yanlış alarmlar: yalın isim, devrik cümle + özel isim, küçük harfle devam
        for metin in ("Dereceli silindir Deney tüpü ve ampul gerekir.",
                      "Filmin önemli karakterlerinden biridir Basri amca.",
                      "Fırat Nehri’nin en önemli koludur Murat Nehri.",
                      "Burası çok güzeldir bu yüzden herkes gelir."):
            with self.subTest(metin=metin):
                self.assertNotIn("nokta_eksik", [b.tur for b in self.yazim.paragraf_incele(p(1, 1, metin))])

    def test_belirsiz_adaylar_bulgu_sayilmaz(self):
        paragraflar = [p(50, 1, DegisenOlguNotuTest.AY_1), p(51, 1, DegisenOlguNotuTest.AY_2)]
        baglam = md.baglam_olustur("ornek", paragraflar, 5, self.yazim)
        d = md.denetle(baglam, paragraflar[0], paragraflar[0].metin.replace("30 gün", "36 gün"))
        self.assertNotIn("belirsiz", [k.tur for k in d.kartlar])
        self.assertTrue(all(k.tur == "belirsiz" for k in d.belirsizler))

    def test_son_n_yil_olgu_sayilmaz(self):
        sonuc = TutarlilikAnalizoru().incele([
            p(1, 1, "Ay’ın yüzeyinde son yedi yılda çok sayıda krater oluştu."),
            p(2, 1, "Ay’ın dönme hareketi yaklaşık 27 gün sürer.")])
        self.assertEqual([o.ifade for o in sonuc.olgular], ["yaklaşık 27 gün"])
        self.assertEqual(sonuc.belirsizler, [])


class CumleBasiVeOneriTest(unittest.TestCase):
    OZGUN = ("Ardından halk kütüphanesinden ulaştığınız metinlerden birini seçiniz. Elde ettiğiniz bilgileri sınıfta "
             "paylaşınız. Süreci amaca uygunluk açısından Ankara ile birlikte değerlendiriniz.")

    @classmethod
    def setUpClass(cls):
        cls.yazim = YazimAnalizoru()
        cls.paragraf = p(90, 1, cls.OZGUN)
        cls.baglam = md.baglam_olustur("ornek", ornek_paragraflar() + [cls.paragraf], 5, cls.yazim)

    def yazim_kartlari(self, metin):
        return {k.sorunlu: k.oneri for k in md.denetle(self.baglam, self.paragraf, metin).kartlar if k.kriter == "yazim"}

    def test_cumle_basi_ve_oneriler(self):
        metin = (self.OZGUN.replace("Ardından", "Arıdndan").replace("ettiğiniz", "ettikiniz")
                 .replace("sınıfta", "sınıfda").replace("amaca", "amaça"))
        self.assertEqual(self.yazim_kartlari(metin),
                         {"Arıdndan": "Ardından", "ettikiniz": "ettiğiniz", "sınıfda": "sınıfta", "amaça": "amaca"})

    def test_cumle_ortasindaki_ozel_isme_ve_ozgun_metne_dokunulmaz(self):
        self.assertEqual(self.yazim_kartlari(self.OZGUN.replace("Ankara", "Zxqvara")), {})
        paragraf = p(91, 1, "Qwrtzu bu konuyu anlattı ve öğrenciler dinledi.")  # özgün metinde cümle başı yabancı ad
        self.assertEqual([k.tur for k in md.denetle(self.baglam, paragraf, paragraf.metin).kartlar if k.kriter == "yazim"], [])

    def test_oneri_secimi(self):
        self.assertEqual(oneri_bul("kitab", {"kitap", "kitaba"}.__contains__), "kitap")  # karışan harf önce gelir
        self.assertIsNone(oneri_bul("kala", {"kale", "hala"}.__contains__))  # harf değişimi listede yok
        iki = {"masa", "kasa"}.__contains__
        self.assertIsNone(oneri_bul("asa" + "x", iki))
        self.assertIsNone(oneri_bul("xasa", iki))  # aynı kademede iki aday: kitapta yoksa öneri yok
        self.assertIsNone(oneri_bul("asal", {"masal", "kasal"}.__contains__))
        self.assertEqual(oneri_bul("asal", {"masal", "kasal"}.__contains__, {"masal": 9}), "masal")


if __name__ == "__main__":
    unittest.main()
