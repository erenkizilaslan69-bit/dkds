"""Alıntı / eski metin katmanı (dkds/alinti.py, v2): sentetik paragraflarla kurallar, gerçek kayıtlarla kapı ve örnekler."""
import json
import unittest
from pathlib import Path
from unittest import mock

from dkds import alinti, llm, panel

KOK = Path(__file__).resolve().parent.parent
CIKTI = KOK / "cikti"


def p(sayfa, paragraf, tur, metin):
    return {"sayfa": sayfa, "paragraf": paragraf, "tur": tur, "metin": metin}


def b(sayfa, paragraf, tur="bilinmeyen_kelime", metin="x", kriter="yazim", oneri=None):
    return {"sayfa": sayfa, "paragraf": paragraf, "kriter": kriter, "tur": tur, "sorunlu_metin": metin, "oneri": oneri, "guven": 0.5,
            "aciklama": "", "konum": [0, 0, 1, 1]}


def edebi_kitap(*paragraflar):
    """Kapıyı açar: 20 «Yazar, Eser» kaynak etiketi (başka sayfalarda) + verilen paragraflar."""
    adlar = "Alfa Beta Gama Delta Epsilon Zeta Eta Teta Iota Kapa Lamda Mü Nü Ksi Omikron Pi Ro Sigma Tau Ipsilon Fi Ki".split()
    etiketler = [p(200 + i, 1, "etiket", f"Ahmet Yazar, Eser {adlar[i]}") for i in range(alinti.EDEBI_KITAP_EN_AZ_KAYNAK)]
    return list(paragraflar) + etiketler


class KaynakEtiketiTest(unittest.TestCase):
    def test_kaynak_etiketleri(self):
        for m in ("Bilge Karasu, Kılavuz", "Peyami Safa, Dokuzuncu Hariciye Koğuşu", "Kök Türk Yazıtları’ndan", "Mehmet Âkif Ersoy"):
            self.assertTrue(alinti.kaynak_etiketi_mi(p(1, 1, "etiket", m)), m)

    def test_kaynak_etiketi_olmayanlar(self):
        for m in ("Dr. Döndü KARACA", "Dil Uzmanı", "A B C", "Bilgi Kutusu", "Hazırlık", "Yağda Çözünen Vitaminler",
                  "Kıymetli Anacığım,", "Üniteyi Tamamlıyoruz", "Yazarın Biyografisi"):
            self.assertFalse(alinti.kaynak_etiketi_mi(p(1, 1, "etiket", m)) and alinti._virgullu_kaynak_mi(p(1, 1, "etiket", m)), m)
        self.assertFalse(alinti.kaynak_etiketi_mi(p(1, 1, "govde", "Bilge Karasu, Kılavuz")))  # yalnızca etiket türü

    def test_edebi_kitap_kapisi(self):
        self.assertFalse(alinti.edebi_kitap_mi([p(1, i, "etiket", "Ay Işığı, Türk Bölgeleri") for i in range(5)]))
        self.assertTrue(alinti.edebi_kitap_mi(edebi_kitap()))


class BlokTest(unittest.TestCase):
    def test_kaynak_etiketine_kadar_gövde_alıntıdır_baslik_ve_soru_degil(self):
        par = edebi_kitap(
            p(10, 1, "baslik", "PAŞA"),
            p(10, 2, "govde", "Arkamda hafif bir ayak sesi ve sıçrayış."),
            p(10, 3, "govde", "Salonda akşam karanlığı arttığı için yüzünü göremez olmuştum."),
            p(10, 4, "etiket", "Peyami Safa, Dokuzuncu Hariciye Koğuşu"),
            p(10, 5, "govde", "Kitabın kendi anlatımı olan sonraki paragraf."),
        )
        blok = alinti.blok_paragraflari(par)
        self.assertEqual({k for k in blok if k[0] == 10}, {(10, 2), (10, 3)})

    def test_soru_ve_yonerge_blogu_keser(self):
        par = edebi_kitap(
            p(10, 1, "liste", "9. Okuduğunuz metinde “Nerde benim sokaklarım?” cümlesi yazarın üslubuna örnektir."),
            p(10, 2, "govde", "Çatal Gölgelerin iğri kaldırımlara düştüğü saatti."),
            p(10, 3, "etiket", "Bahaeddin Özkişi, Göç Zamanı"),
        )
        self.assertEqual({k for k in alinti.blok_paragraflari(par) if k[0] == 10}, {(10, 2)})

    def test_bilgi_kutusu_altindaki_kutu_metni_alinti_degil(self):
        par = edebi_kitap(
            p(20, 10, "govde", "Arkamda hafif bir ayak sesi duydum."),
            p(20, 13, "etiket", "Bilgi Kutusu"),
            p(20, 14, "govde", "Kutunun kendi açıklama metni."),
            p(20, 15, "govde", "Salonda akşam karanlığı arttığı için yüzünü göremedim."),
            p(21, 1, "etiket", "Peyami Safa, Dokuzuncu Hariciye Koğuşu"),
        )
        blok = {k for k in alinti.blok_paragraflari(par) if k[0] in (20, 21)}
        self.assertIn((20, 15), blok)
        self.assertIn((20, 10), blok)  # «Bilgi Kutusu» da bitirici: kutudan önceki metin
        self.assertNotIn((20, 14), blok)

    def test_edebi_olmayan_kitapta_blok_kapali(self):
        par = [p(10, 1, "govde", "Böcek yiyen güneşgülü bitkisi böcekleri yakalar."), p(10, 2, "etiket", "Bilgi Kutusu")]
        self.assertEqual(alinti.blok_paragraflari(par), set())


class MetinKurallariTest(unittest.TestCase):
    def test_eski_imla(self):
        self.assertIn("eski_imla", alinti.metin_nedenleri("Yemeğini, südünü vermeğe davrandığımda yanımda bitiverir."))
        self.assertIn("eski_imla", alinti.metin_nedenleri("Onun gereklerine uymağa çalıştığımın bilinmesini isterim."))
        self.assertEqual(alinti.metin_nedenleri("Yemeğini vermeye davrandığımda yanımda bitiverir."), [])

    def test_transkripsiyon(self):
        self.assertIn("transkripsiyon", alinti.metin_nedenleri("(G 1) Tengri͡ teğ Tengride͡ bolmış Türük Bilge Kağan, bu ödke olurtum."))
        self.assertEqual(alinti.metin_nedenleri("Ö̈ğrenciler ö̈dev yaptı."), [])  # çıkarım artığı (U+0308) yazıt işareti değil

    def test_kaynak_parantezi_latince_tur_adi_degil(self):
        self.assertIn("kaynak_parantezi", alinti.metin_nedenleri("Hikâyenin sonunda deniz sustu. (Sait Faik, Alemdağ’da Var Bir Yılan)"))
        self.assertEqual(alinti.metin_nedenleri("b) Pinus brutia (Pinus burutiya, Kızılçam)"), [])

    def test_siir_akisi(self):
        siir = ("cazgır vur ha vur vur davul baş pehlivan havası çıksın bekir osman mestanoğlu dülger ahmed vur ha vur vur davul "
                "gürlemenin sırası davran bre pehlivan ha ömrüne bereket")
        self.assertIn("siir", alinti.metin_nedenleri(siir))
        self.assertEqual(alinti.metin_nedenleri("martial arts film (n) a film where characters fight using skills like karate or kung fu now"), [])

    def test_ders_kitabi_anlatimi_alinti_degil(self):
        self.assertEqual(alinti.metin_nedenleri("Ünitede incelenen romanlardan biri üzerine tanıtma-değerlendirme yazısı yazmayı öğreneceksiniz."), [])


class KatmanTest(unittest.TestCase):
    def test_yogun_bilinmeyen_tek_basina_yetmez_ama_sayfa_destegiyle_tutulur(self):
        metin = "alfa beta gama delta epsilon zeta eta teta iota kapa"  # 10 kelime, 3 bilinmeyen = %30
        bul = [b(5, 1, metin="alfa"), b(5, 1, metin="beta"), b(5, 1, metin="gama")]
        yalniz = alinti.alinti_paragraflari(edebi_kitap(p(5, 1, "govde", metin)), bul)
        self.assertEqual(yalniz, {})  # terim yoğun paragraf tek başına alıntı sayılmaz
        destekli = alinti.alinti_paragraflari(edebi_kitap(p(5, 1, "govde", metin), p(5, 2, "govde", "(G 1) Tengri͡ bolmış (G 2) bunta urtum.")), bul)
        self.assertIn((5, 1), destekli)
        self.assertEqual(alinti.alinti_paragraflari([p(5, 1, "govde", metin), p(5, 2, "govde", "(G 1) Tengri͡ bolmış (G 2) bunta urtum.")], bul), {})  # edebî kitap değil

    def test_kayda_uygula_yalnizca_yazim_ve_sik_yanlis_muaf(self):
        bulgular = [b(1, 1, metin="vermeğe"), b(1, 1, "sik_yanlis", "herşey"), b(1, 1, "sinif_ustu", "uzun", kriter="okunabilirlik"), b(2, 1)]
        sonuc = alinti.kayda_uygula(bulgular, {(1, 1): ["eski_imla"]})
        self.assertEqual([bool(x.get("alinti")) for x in sonuc], [True, False, False, False])
        self.assertNotIn("alinti", bulgular[0])  # kayıt değişmez, kopya döner
        self.assertEqual(len(sonuc), len(bulgular))  # hiçbir bulgu silinmez
        hepsi = alinti.kayda_uygula(bulgular, {(1, 1): ["eski_imla"]}, muaf_turler=())
        self.assertTrue(hepsi[1].get("alinti"))

    def test_tirnak_alintisi_yalniz_metne_gonderen_soruda(self):
        soru = p(3, 1, "soru", "7. Metinde “Gök, hava, toprak, herşey beyaz bir dokunulmazlık içindeydi.” cümlesinde hangi ögeler var?")
        sonuc = alinti.kayda_uygula([b(3, 1, metin="dokunulmazlık")], {}, [soru])
        self.assertEqual(sonuc[0]["alinti"], ["tirnak_alintisi"])
        sosyal = p(3, 1, "liste", "1. Merhaba arkadaşlar, ben Eren. “Bugün tarifi imkânsız tecrübeler yaşadım olmalısın.” dedi.")  # «metin» geçmiyor
        self.assertNotIn("alinti", alinti.kayda_uygula([b(3, 1, metin="olmalısın")], {}, [sosyal])[0])

    def test_panel_katmani_en_sonda_ve_sayim(self):
        a = {**b(1, 1, metin="vermeğe"), "alinti": ["eski_imla"]}
        inceleme = b(2, 1, metin="kovalent")
        onerili = b(3, 1, metin="nesile", oneri="nesle")
        diger = b(4, 1, "tekrar", "bir bir")
        sirali = panel.katmana_gore_sirala([a, inceleme, onerili, diger])
        self.assertIs(sirali[-1], a)
        self.assertEqual(panel.katman(a), panel.KATMAN_ALINTI)
        self.assertEqual(panel.KATMAN_KISA[panel.KATMAN_ALINTI], "Alıntı")
        self.assertEqual(panel.alinti_sayisi(sirali), 1)
        self.assertEqual(panel.katman_sayilari(sirali), {panel.KATMAN_ONERILI: 1, panel.KATMAN_INCELEME: 1})  # eski sayımlar değişmez
        self.assertTrue(panel.varsayilan_gorunur_mu(a))  # görünürlük kuralı değişmedi: alıntı bulgusu gizlenmez


class YapayZekaAdimiTest(unittest.TestCase):
    @staticmethod
    def yanit(icerik):
        return {"message": {"content": icerik if isinstance(icerik, str) else json.dumps(icerik)}}

    def test_alinti_cevabi_ve_bozuk_cevap(self):
        with mock.patch.object(llm, "_istek", return_value=self.yanit({"tur": "alinti", "aciklama": "eski imla"})):
            g = llm.paragraf_alinti_mi("Vermeğe davrandım.", ["vermeğe"], None, "gemma2:9b")
        self.assertEqual(g, {"alinti": True, "aciklama": "eski imla"})
        with mock.patch.object(llm, "_istek", return_value=self.yanit({"tur": "anlatim", "aciklama": ""})):
            self.assertFalse(llm.paragraf_alinti_mi("Ders metni.", [], None, "gemma2:9b")["alinti"])
        for kotu in ("json degil", {"tur": "belki"}, {"yok": 1}):
            with mock.patch.object(llm, "_istek", return_value=self.yanit(kotu)):
                self.assertIsNone(llm.paragraf_alinti_mi("Metin.", [], None, "gemma2:9b"))
        with mock.patch.object(llm, "_istek", return_value=None):
            self.assertIsNone(llm.paragraf_alinti_mi("Metin.", [], None, "gemma2:9b"))

    def test_kelime_gorusu_modeliyle_sorulur(self):
        gidenler = []

        def sahte(yol, veri, zaman):
            gidenler.append(veri["model"])
            return self.yanit({"tur": "anlatim", "aciklama": ""})

        with mock.patch.object(llm, "_istek", sahte), mock.patch.object(llm, "_yuklu_adlar", return_value=["gemma2:9b", "qwen2.5:7b"]):
            llm.paragraf_alinti_mi("Metin burada.", [])
        self.assertEqual(gidenler, ["gemma2:9b"])


@unittest.skipUnless((CIKTI / "edebiyat12_bulgular.json").exists() and (CIKTI / "edebiyat12_meydan.json").exists(), "gerçek kayıtlar yok")
class GercekKitapTest(unittest.TestCase):
    @staticmethod
    def yukle(kitap):
        kay = json.loads((CIKTI / f"{kitap}_bulgular.json").read_text(encoding="utf-8"))
        par = json.loads((CIKTI / f"{kitap}_meydan.json").read_text(encoding="utf-8"))["paragraflar"]
        return kay, par

    def test_edebiyat12_alintilar_taninir_kitabin_anlatimi_taninmaz(self):
        kay, par = self.yukle("edebiyat12")
        sonuc = alinti.kayda_uygula(kay["bulgular"], alinti.alinti_paragraflari(par, kay["bulgular"]), par)
        dizin = {(x["sayfa"], x["paragraf"], x["sorunlu_metin"]): x for x in sonuc}
        self.assertEqual(len(sonuc), len(kay["bulgular"]))  # hiçbir bulgu silinmedi
        for anahtar in ((20, 15, "yaştanberi"), (160, 1, "vermeğe"), (246, 12, "kağanıng"), (124, 2, "ırgada")):  # edebî metin, eski imla, yazıt, şiir
            self.assertTrue(dizin[anahtar].get("alinti"), anahtar)
        for anahtar in ((109, 12, "poetikasını"), (123, 4, "çoşkulu"), (95, 4, "söyleyebillirsiniz"), (163, 13, "içeliği")):  # biyografi, soru
            self.assertFalse(dizin[anahtar].get("alinti"), anahtar)
        self.assertFalse(any(x.get("alinti") for x in sonuc if x["tur"] == "sik_yanlis"))

    def test_edebi_olmayan_kitaplarda_hicbir_bulgu_alintiya_gecmez(self):
        for kitap in ("fen3", "fen5", "fen7", "biyoloji9", "kimya11", "matematik5", "sosyalbilgiler5", "turkce5", "ingilizce9"):
            if not (CIKTI / f"{kitap}_meydan.json").exists():
                continue
            kay, par = self.yukle(kitap)
            sonuc = alinti.kayda_uygula(kay["bulgular"], alinti.alinti_paragraflari(par, kay["bulgular"]), par)
            self.assertEqual([x for x in sonuc if x.get("alinti")], [], kitap)


if __name__ == "__main__":
    unittest.main()
