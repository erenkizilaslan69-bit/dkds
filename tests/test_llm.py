"""Yerel LLM desteği (Ollama): hepsi taklitle çalışır, Ollama gerekmez."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dkds import llm

KOK = Path(__file__).resolve().parent.parent


def yanit(icerik) -> dict:
    return {"message": {"content": icerik if isinstance(icerik, str) else json.dumps(icerik)}}


class DurumTest(unittest.TestCase):
    def test_ollama_kapaliysa_hata_vermez(self):
        with mock.patch.object(llm, "_istek", return_value=None):
            ok, mesaj = llm.durum()
        self.assertFalse(ok)
        self.assertIn("kullanılamıyor", mesaj)

    def test_model_yoksa_kullanilamiyor(self):
        with mock.patch.object(llm, "_istek", return_value={"models": [{"name": "baska:3b"}]}):
            ok, mesaj = llm.durum()
        self.assertFalse(ok)
        self.assertIn("yüklü değil", mesaj)

    def test_model_varsa_hazir(self):
        with mock.patch.object(llm, "_istek", return_value={"models": [{"name": llm.MODEL}]}):
            self.assertTrue(llm.durum()[0])

    def test_gercek_baglanti_hatasi_sessiz(self):
        with mock.patch.object(llm, "ADRES", "http://127.0.0.1:9"):  # kapalı port
            self.assertEqual(llm.durum()[0], False)
            self.assertIsNone(llm.kelime_gorusu("x", "y"))


def etiketler(*adlar):
    return {"models": [{"name": a} for a in adlar]}


class ModelSecimiTest(unittest.TestCase):
    def setUp(self):
        for k in ("DKDS_LLM_MODEL", "DKDS_LLM_MODEL_KELIME", "DKDS_LLM_MODEL_TARAMA", "DKDS_LLM_MODEL_CELISKI"):
            patcher = mock.patch.dict("os.environ", clear=False)
            patcher.start()
            self.addCleanup(patcher.stop)
            __import__("os").environ.pop(k, None)

    def test_varsayilanlar_goreve_gore(self):
        with mock.patch.object(llm, "_istek", return_value=etiketler("gemma2:9b", "qwen2.5:14b", "qwen2.5:7b")):
            s = llm.modeller()
        self.assertEqual(s["kelime"], ("gemma2:9b", False))
        self.assertEqual(s["tarama"], ("qwen2.5:14b", False))
        self.assertEqual(s["celiski"], ("qwen2.5:14b", False))

    def test_yuklu_degilse_yedege_duser_ve_mesaj_soyler(self):
        with mock.patch.object(llm, "_istek", return_value=etiketler("qwen2.5:7b", "qwen2.5:14b:latest")):
            s = llm.modeller()
            ok, mesaj = llm.durum()
        self.assertEqual(s["kelime"], ("qwen2.5:7b", True))
        self.assertEqual(s["tarama"], ("qwen2.5:14b", False))  # :latest etiketi de yüklü sayılır
        self.assertTrue(ok)
        self.assertIn("gemma2:9b", mesaj)
        self.assertIn("yedek", mesaj)
        self.assertIn("qwen2.5:14b", mesaj)

    def test_hicbiri_yoksa_none_ve_kullanilamiyor(self):
        with mock.patch.object(llm, "_istek", return_value=etiketler("baska:3b")):
            self.assertEqual(llm.modeller()["tarama"], (None, False))
            self.assertFalse(llm.durum()[0])
            self.assertIsNone(llm.hata_ara("Bir metin burada."))
            self.assertIsNone(llm.kelime_gorusu("a", "b"))
            self.assertIsNone(llm.celiski_gorusu("c"))

    def test_ortam_degiskeni_degistirir(self):
        import os

        os.environ["DKDS_LLM_MODEL"] = "qwen2.5:7b"
        self.assertEqual(llm.istenen_model("kelime"), "qwen2.5:7b")
        os.environ["DKDS_LLM_MODEL_TARAMA"] = "gemma2:9b"
        self.assertEqual(llm.istenen_model("tarama"), "gemma2:9b")  # göreve özel olan, genel olandan önce gelir
        self.assertEqual(llm.istenen_model("celiski"), "qwen2.5:7b")

    def test_gorev_istegi_dogru_modele_gider(self):
        gidenler = []

        def sahte(yol, veri, zaman):
            if yol == "/api/tags":
                return etiketler("gemma2:9b", "qwen2.5:14b", "qwen2.5:7b")
            gidenler.append(veri["model"])
            if "celiski" in veri["format"]["properties"]:
                return yanit({"celiski": "evet", "aciklama": ""})
            if "sinif" in veri["format"]["properties"]:
                return yanit({"sinif": "ozel_ad", "dogrusu": "", "aciklama": ""})
            return yanit({"hatalar": []})

        with mock.patch.object(llm, "_istek", sahte):
            llm.kelime_gorusu("Van", "Van Gölü büyüktür.")
            llm.hata_ara("Temiz bir metin.")
            llm.celiski_gorusu("bilgi")
        self.assertEqual(gidenler, ["gemma2:9b", "qwen2.5:14b", "qwen2.5:14b"])

    def test_onbellek_anahtari_modele_ozel(self):
        o = llm.Onbellek()
        cagri = mock.Mock(return_value=yanit({"sinif": "ozel_ad", "dogrusu": "", "aciklama": ""}))
        with mock.patch.object(llm, "_istek", cagri):
            llm.kelime_gorusu("Van", "Van Gölü", o, model="gemma2:9b")
            llm.kelime_gorusu("Van", "Van Gölü", o, model="qwen2.5:7b")
            llm.kelime_gorusu("Van", "Van Gölü", o, model="gemma2:9b")
        self.assertEqual(cagri.call_count, 2)

    def test_ilerleme_geri_cagrisi(self):
        olaylar = []

        def sahte(yol, veri, zaman):
            ozellikler = veri["format"]["properties"]
            if "dogru" in ozellikler:
                return yanit({"dogru": "B" if "saptanmıştır" in veri["messages"][-1]["content"].split("B: «")[1] else "A"})
            return yanit({"hatalar": [{"kelime": "saplanmıştır", "dogrusu": "saptanmıştır", "neden": "x"}]})

        with mock.patch.object(llm, "_istek", sahte):
            llm.hata_ara("Krater sayısı saplanmıştır.", None, "qwen2.5:14b", lambda m, o: olaylar.append((m, o)))
        oranlar = [o for _, o in olaylar]
        self.assertEqual(oranlar[0], 0.05)
        self.assertEqual(oranlar[-1], 1.0)
        self.assertEqual(oranlar, sorted(oranlar))
        self.assertTrue(any("Aday doğrulanıyor (1/1)" in m for m, _ in olaylar))


class KelimeGorusuTest(unittest.TestCase):
    def setUp(self):  # model seçimi ayrı sınıfta sınanır; burada /api/tags sorgusu atlanır (istenen model kullanılır)
        p = mock.patch.object(llm, "_yuklu_adlar", return_value=None)
        p.start()
        self.addCleanup(p.stop)

    def test_istek_deterministik_ve_json(self):
        gonderilen = []

        def sahte(yol, veri, zaman):
            gonderilen.append(veri)
            return yanit({"sinif": "gecerli_terim", "dogrusu": "", "aciklama": "kimya terimi"})

        with mock.patch.object(llm, "_istek", sahte):
            g = llm.kelime_gorusu("apolar", "Apolar moleküller suda çözünmez.")
        v = gonderilen[0]
        self.assertEqual(v["options"]["temperature"], 0)
        self.assertEqual(v["options"]["seed"], 2026)
        self.assertEqual(v["format"]["type"], "object")  # JSON şeması: cevap yalnızca beklenen alanlarla gelir
        self.assertFalse(v["stream"])
        self.assertEqual(g["sinif"], "gecerli_terim")
        self.assertFalse(g["hata_mi"])
        self.assertEqual(llm.gorus_metni(g), "Geçerli terim")

    def test_yazim_hatasi_dogrusuyla(self):
        with mock.patch.object(llm, "_istek", return_value=yanit({"sinif": "yazim_hatasi", "dogrusu": "tedariğinin", "aciklama": "x"})):
            g = llm.kelime_gorusu("tedarığinin", "Su tedarığinin zor olduğu bölgeler")
        self.assertTrue(g["hata_mi"])
        self.assertEqual(llm.gorus_metni(g), "Yazım hatası → «tedariğinin»")

    def test_bozuk_cevap_sessizce_yok_sayilir(self):
        for kotu in ("json degil", "[1, 2]", {"sinif": "bilinmiyor"}, {"yok": 1}, ""):
            with mock.patch.object(llm, "_istek", return_value=yanit(kotu)):
                self.assertIsNone(llm.kelime_gorusu("a", "b"), kotu)
        with mock.patch.object(llm, "_istek", return_value={"beklenmeyen": 1}):
            self.assertIsNone(llm.kelime_gorusu("a", "b"))

    def test_onbellek_ikinci_cagriyi_onler_ve_diske_yazilir(self):
        with tempfile.TemporaryDirectory() as k:
            yol = Path(k) / "o.json"
            cagri = mock.Mock(return_value=yanit({"sinif": "ozel_ad", "dogrusu": "", "aciklama": ""}))
            with mock.patch.object(llm, "_istek", cagri):
                o = llm.Onbellek(yol)
                self.assertIsNone(llm.kelime_gorusu("Van", "Van Gölü", o, sadece_onbellek=True))
                a = llm.kelime_gorusu("Van", "Van Gölü", o)
                b = llm.kelime_gorusu("Van", "Van Gölü", llm.Onbellek(yol))  # yeni nesne diskten okur
            self.assertEqual(cagri.call_count, 1)
            self.assertEqual(a, b)

    def test_bozuk_cevap_onbellege_yazilmaz(self):
        o = llm.Onbellek()
        with mock.patch.object(llm, "_istek", return_value=yanit("bozuk")):
            llm.kelime_gorusu("a", "b", o)
        self.assertEqual(o.veri, {})


class HataAramaTest(unittest.TestCase):
    def setUp(self):  # model seçimi ayrı sınıfta sınanır; burada /api/tags sorgusu atlanır (istenen model kullanılır)
        p = mock.patch.object(llm, "_yuklu_adlar", return_value=None)
        p.start()
        self.addCleanup(p.stop)

    @staticmethod
    def sahte(aday_cevabi, cevap):
        """1. aşama (hata listesi) ve 2. aşama (A/B karşılaştırması) için ayrı cevap veren taklit."""
        def f(yol, veri, zaman):
            istem = veri["messages"][-1]["content"]
            if istem.startswith("Aşağıdaki iki cümle"):
                return yanit({"dogru": aday_cevabi(istem)})
            return yanit(cevap)
        return f

    def test_suzgec_ve_ikinci_asama(self):
        metin = "Ay'ın yüzeyinde çukurlar saplanmıştır ve toprak vardır."
        cevap = {"hatalar": [{"kelime": "saplanmıştır", "dogrusu": "saptanmıştır", "neden": "anlam"},
                             {"kelime": "uydurma", "dogrusu": "uydurmak", "neden": ""},   # metinde yok
                             {"kelime": "toprak", "dogrusu": "toprak", "neden": ""},      # aynı
                             {"kelime": "vardır", "dogrusu": "", "neden": ""},            # doğrusu yok
                             {"kelime": "çukurlar", "dogrusu": "çukur'lar", "neden": ""},  # kesme işareti: süzgeç atar
                             "bozuk"]}

        def dogru_olan(istem):  # düzeltilmiş cümleyi (saptanmıştır) doğru seç
            a = istem.split("A: «")[1].split("»")[0]
            return "A" if "saptanmıştır" in a else "B"

        with mock.patch.object(llm, "_istek", self.sahte(dogru_olan, cevap)):
            h = llm.hata_ara(metin)
        self.assertEqual(h, [{"kelime": "saplanmıştır", "dogrusu": "saptanmıştır", "neden": "anlam"}])

    def test_ikinci_asama_ikisi_derse_ya_da_tutarsizsa_bildirilmez(self):
        metin = "Ay'ın yüzeyinde çukurlar saplanmıştır."
        cevap = {"hatalar": [{"kelime": "saplanmıştır", "dogrusu": "saptanmıştır", "neden": "x"}]}
        for secim in (lambda i: "ikisi", lambda i: "A"):  # «A» her iki sırada seçilirse tutarsız (sıra yanlılığı)
            with mock.patch.object(llm, "_istek", self.sahte(secim, cevap)):
                self.assertEqual(llm.hata_ara(metin), [])

    def test_ikinci_asama_bozuksa_hicbir_sey_bildirilmez(self):
        metin = "Ay'ın yüzeyinde çukurlar saplanmıştır."
        cevap = {"hatalar": [{"kelime": "saplanmıştır", "dogrusu": "saptanmıştır", "neden": "x"}]}
        with mock.patch.object(llm, "_istek", self.sahte(lambda i: "belki", cevap)):
            self.assertIsNone(llm.hata_ara(metin))

    def test_bos_liste_ve_kullanilamayan(self):
        with mock.patch.object(llm, "_istek", return_value=yanit({"hatalar": []})):
            self.assertEqual(llm.hata_ara("Temiz metin."), [])
        with mock.patch.object(llm, "_istek", return_value=None):
            self.assertIsNone(llm.hata_ara("Temiz metin."))
        with mock.patch.object(llm, "_istek", return_value=yanit({"hatalar": "liste degil"})):
            self.assertIsNone(llm.hata_ara("Temiz metin."))

    def test_mesafe(self):
        self.assertEqual(llm._mesafe("saplanmıştır", "saptanmıştır"), 1)
        self.assertEqual(llm._mesafe("açkılanır", "açıklanır"), 1)  # komşu harf yer değişimi
        self.assertGreater(llm._mesafe("organ", "ödül"), 2)


class CeliskiTest(unittest.TestCase):
    def setUp(self):  # model seçimi ayrı sınıfta sınanır; burada /api/tags sorgusu atlanır (istenen model kullanılır)
        p = mock.patch.object(llm, "_yuklu_adlar", return_value=None)
        p.start()
        self.addCleanup(p.stop)

    def test_siniflar(self):
        for ham, beklenen in (("evet", "evet"), ("hayır", "hayir"), ("hayir", "hayir"), ("belirsiz", "belirsiz")):
            with mock.patch.object(llm, "_istek", return_value=yanit({"celiski": ham, "aciklama": "a"})):
                self.assertEqual(llm.celiski_gorusu("b" + ham)["celiski"], beklenen)
        with mock.patch.object(llm, "_istek", return_value=yanit({"celiski": "belki"})):
            self.assertIsNone(llm.celiski_gorusu("c"))


class AnalizDondurulduTest(unittest.TestCase):
    def test_analiz_kodu_llm_modulunu_kullanmaz(self):
        """LLM ana kitap analizine girmez: analizörler, çıkarım ve iş akışı `llm` modülünü içe aktarmaz."""
        dosyalar = list((KOK / "dkds" / "analiz").glob("*.py")) + [KOK / "dkds" / n for n in (
            "is_akisi.py", "cikarim.py", "degerlendirme.py", "duzen.py", "temizleme.py", "siniflandirma.py")]
        for d in dosyalar:
            kod = d.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"(^|\n)\s*(from\s+(\.|dkds\.?)+\s*import\s+[^\n]*\bllm\b|import\s+dkds\.llm|from\s+\.?llm\s+import)", kod), d.name)
            self.assertNotIn("ollama", kod.lower(), d.name)


if __name__ == "__main__":
    unittest.main()
