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


class KelimeGorusuTest(unittest.TestCase):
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
