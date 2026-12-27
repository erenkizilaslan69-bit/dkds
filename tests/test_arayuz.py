"""Streamlit demo panelinin (app.py) temel akış testi: streamlit.testing.v1.AppTest.

Gerçek kitaplara bağlı değildir: geçici bir veri/ ve cikti/ klasörü kurulur (örnek PDF + gerçek analiz kaydı),
app.py bu klasörleri DKDS_VERI / DKDS_CIKTI ortam değişkenleriyle kullanır.
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    AppTest = None

APP = str(Path(__file__).resolve().parent.parent / "app.py")

# fen5 s.31'in gerçek hatası ("hedeflenmektedi .") ve iki sayfada çelişen tarih içeren örnek kitap
S31 = ("Türkiye, uzay alanındaki yeteneklerini ve teknolojik kapasitesini artırmak amacıyla bir program başlatmıştır. "
       "Projenin hayata geçmesi ile birlikte uzay ile ilgili daha birçok alanda başarı sağlanması hedeflenmektedi .")
S31 = S31.translate(str.maketrans("ğşıĞŞİ", "gsiGSI"))  # PDF'e yazılan yerleşik yazı tipi bu harfleri taşımaz


FETIH_1 = ("Fatih Sultan Mehmet’in ordusu İstanbul’u 1453 yılında fethetti. Bu olay Orta Çağ’ın sonu sayılır ve büyük bir "
           "dönüm noktasıdır. Fetihten sonra şehir yeni bir başkent olarak hızla büyüdü.")
FETIH_2 = ("İstanbul’un fethi 1453 yılında gerçekleşti ve Osmanlı tarihinin en önemli olaylarından biri olarak kabul edilir. "
           "Öğrenciler bu olayı derslerinde ayrıntılı olarak incelerler ve sonuçlarını arkadaşlarıyla tartışırlar.")


def ornek_kitap(klasor: Path) -> None:
    """veri/fen5.pdf (31 sayfa) ve cikti/fen5_bulgular.json (gerçek analiz) oluşturur."""
    from dkds.is_akisi import kitabi_analiz_et

    (klasor / "veri").mkdir()
    (klasor / "cikti").mkdir()
    pdf = klasor / "veri" / "fen5.pdf"
    belge = fitz.open()
    for no in range(1, 32):
        sayfa = belge.new_page()
        if no == 31:
            sayfa.insert_textbox(fitz.Rect(60, 400, 540, 520), S31, fontsize=11)
        else:
            sayfa.insert_textbox(fitz.Rect(60, 100, 540, 200), "Kuvvet hareketi değiştirebilir.", fontsize=11)
    belge.save(pdf)
    belge.close()
    kayit = kitabi_analiz_et(pdf, 5)
    # canlı meydan okuma sekmesi paragrafları <kitap>_meydan.json önbelleğinden okur (Türkçe harfli, temiz metin)
    paragraflar = [
        {"sayfa": 20, "paragraf": 1, "metin": FETIH_1, "konum": [50, 100, 500, 160], "ocr": False, "tur": "govde"},
        {"sayfa": 21, "paragraf": 1, "metin": FETIH_2, "konum": [50, 100, 500, 160], "ocr": False, "tur": "govde"},
    ]
    (klasor / "cikti" / "fen5_meydan.json").write_text(json.dumps({"paragraflar": paragraflar, "kopya": []},
                                                                  ensure_ascii=False), encoding="utf-8")
    (klasor / "cikti" / "fen5_bulgular.json").write_text(json.dumps(kayit, ensure_ascii=False), encoding="utf-8")
    # ikinci kitap: farklı bulgu türleri (kitap değişince süzgeç seçimlerinin sıfırlandığını denemek için)
    ikinci = {**kayit, "kaynak": "turkce5.pdf", "sinif": 5, "bulgular": [
        {**kayit["bulgular"][0], "tur": "tekrar", "guven": 0.9, "sayfa": 2}]}
    (klasor / "cikti" / "turkce5_bulgular.json").write_text(json.dumps(ikinci, ensure_ascii=False), encoding="utf-8")
    # alfabetik olarak fen5'ten ÖNCE gelen kitap: varsayılan seçim listenin ilki değil fen5 olmalı
    onceki = {**ikinci, "kaynak": "biyoloji9.pdf", "sinif": 9}
    (klasor / "cikti" / "biyoloji9_bulgular.json").write_text(json.dumps(onceki, ensure_ascii=False), encoding="utf-8")


@unittest.skipIf(fitz is None or AppTest is None, "PyMuPDF ya da streamlit kurulu değil")
class PanelAkisiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.klasor = tempfile.TemporaryDirectory()
        cls.kok = Path(cls.klasor.name)
        ornek_kitap(cls.kok)

    @classmethod
    def tearDownClass(cls):
        cls.klasor.cleanup()

    def setUp(self):
        # tıklama/süzgeç değişince panel yeniden çalışır: ortam testin sonuna kadar geçerli kalmalı
        self.enterContext(mock.patch.dict(os.environ, {"DKDS_CIKTI": str(self.kok / "cikti"),
                                                       "DKDS_VERI": str(self.kok / "veri")}))

    def ac(self) -> "AppTest":
        at = AppTest.from_file(APP, default_timeout=60).run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        return at

    def metinler(self, at) -> str:
        return "\n".join(m.value for m in at.markdown)

    def test_dogrulama_sekmesi_isaretler_kaydeder_ve_karti_gosterir(self):
        dosya = self.kok / "cikti" / "dogrulama.json"
        dosya.unlink(missing_ok=True)
        self.addCleanup(lambda: dosya.unlink(missing_ok=True))
        at = self.ac()
        self.assertNotIn("Gerçek kitaplarda doğruluk", self.metinler(at))  # işaret yokken kart görünmez
        at.button(key="dg_gercek").click().run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertTrue(dosya.exists())
        self.assertIn("1 bulgu incelendi", self.metinler(self.ac()))  # yeniden açılışta kayıt okunur, Genel Bakış'ta kart var
        self.assertIn("Gerçek kitaplarda doğruluk", self.metinler(self.ac()))

    def test_kitap_modu_butun_bulgulari_ayri_dosyaya_isaretler(self):
        genel = self.kok / "cikti" / "dogrulama.json"
        kitap_dosyasi = self.kok / "cikti" / "dogrulama_3kitap.json"
        for d in (genel, kitap_dosyasi):
            d.unlink(missing_ok=True)
            self.addCleanup(lambda d=d: d.unlink(missing_ok=True))
        at = self.ac()
        at.radio(key="dg_mod").set_value("Kitap seç, bütün bulguları işaretle").run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        at.selectbox(key="dgk_kitap").select("fen5").run()
        self.assertIn("fen5: varsayılan süzgeçte görünen bütün bulgular", " ".join(c.value for c in at.caption))
        at.button(key="dg_yanlis").click().run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertTrue(kitap_dosyasi.exists())
        self.assertFalse(genel.exists())  # 100'lük örneklemin işaretlerine karışmaz
        veri = json.loads(kitap_dosyasi.read_text(encoding="utf-8"))
        self.assertEqual([v["karar"] for v in veri["isaretler"].values()], ["yanlis"])

    def test_edebiyat12_tabakali_ornek_modu(self):
        gercek = Path(APP).parent / "cikti" / "edebiyat12_bulgular.json"  # git'e girmeyen gerçek analiz; yoksa test atlanır
        if not gercek.exists():
            self.skipTest("edebiyat12 analizi yok")
        hedef = self.kok / "cikti" / "edebiyat12_bulgular.json"
        hedef.write_bytes(gercek.read_bytes())
        self.addCleanup(lambda: hedef.unlink(missing_ok=True))
        kitap_dosyasi = self.kok / "cikti" / "dogrulama_3kitap.json"
        self.addCleanup(lambda: kitap_dosyasi.unlink(missing_ok=True))
        kitap_dosyasi.unlink(missing_ok=True)
        at = self.ac()
        at.radio(key="dg_mod").set_value("Kitap seç, bütün bulguları işaretle").run()
        at.selectbox(key="dgk_kitap").select("edebiyat12").run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertIn("tabakalı örneklem", " ".join(c.value for c in at.caption))
        at.button(key="dg_gercek").click().run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertIn("Kitap kesinliği tahmini", self.metinler(at))
        at.radio(key="dgk_kapsam_edebiyat12").set_value("Bütün bulgular").run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertIn("varsayılan süzgeçte görünen bütün bulgular", " ".join(c.value for c in at.caption))

    def test_alinti_katmani_bulgular_sekmesinde(self):
        kok = Path(APP).parent / "cikti"
        if not (kok / "edebiyat12_bulgular.json").exists() or not (kok / "edebiyat12_meydan.json").exists():
            self.skipTest("edebiyat12 kayıtları yok")
        for ad in ("edebiyat12_bulgular.json", "edebiyat12_meydan.json"):
            hedef = self.kok / "cikti" / ad
            hedef.write_bytes((kok / ad).read_bytes())
            self.addCleanup(lambda h=hedef: h.unlink(missing_ok=True))
        at = self.ac()
        at.selectbox(key="hazir_kitap").select("edebiyat12").run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertTrue(at.checkbox(key="f_alinti_edebiyat12").value)  # varsayılan: açık
        self.assertIn("Alıntı metin – özgün yazım olabilir", " ".join(c.value for c in at.caption))
        n_acik = int(next(m for m in (x.value for x in at.markdown) if "bulgu gösteriliyor" in m).split("**")[1])
        at.checkbox(key="f_alinti_edebiyat12").set_value(False).run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertNotIn("Alıntı metin – özgün yazım olabilir", " ".join(c.value for c in at.caption))
        n_kapali = int(next(m for m in (x.value for x in at.markdown) if "bulgu gösteriliyor" in m).split("**")[1])
        self.assertEqual(n_acik, n_kapali)  # katman bulguları silmez: gösterilen sayı aynı

    def test_yapay_zeka_destegi_varsayilan_kapali_ve_ollama_yoksa_bozulmaz(self):
        import streamlit as st
        from dkds import llm

        st.cache_data.clear()
        at = self.ac()
        self.assertFalse(at.toggle(key="ai_destek").value)  # varsayılan kapalı
        self.assertTrue(at.button(key="md_yz_sor").disabled)
        self.assertNotIn("Yapay zekâ görüşü", self.metinler(at))
        with mock.patch.object(llm, "_istek", return_value=None):  # Ollama çalışmıyor
            st.cache_data.clear()
            at.toggle(key="ai_destek").set_value(True).run()
            self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
            self.assertIn("kullanılamıyor", " ".join(w.value for w in at.sidebar.warning))
            self.assertTrue(at.button(key="md_yz_sor").disabled)  # panel normal çalışır, düğme pasif
            at.button(key="md_denetle").click().run()
            self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])

    def test_yapay_zekaya_sor_ve_bozuk_cevap(self):
        import json as _json

        import streamlit as st
        from dkds import llm

        def sahte(yol, veri, zaman):
            if yol == "/api/tags":
                return {"models": [{"name": llm.MODEL}]}
            if veri["messages"][-1]["content"].startswith("Aşağıdaki iki cümle"):
                return {"message": {"content": _json.dumps({"dogru": "B" if "fethetmştir" in veri["messages"][-1]["content"].split("A: «")[1].split("»")[0] else "A"})}}
            return {"message": {"content": _json.dumps({"hatalar": [{"kelime": "fethetmştir", "dogrusu": "fethetmiştir", "neden": "harf eksik"}]})}}

        st.cache_data.clear()
        with mock.patch.object(llm, "_istek", sahte):
            at = self.ac()
            at.toggle(key="ai_destek").set_value(True).run()
            at.text_area(key="md_metin").set_value("II. Mehmet İstanbul'u 1453'te fethetmştir.").run()
            at.button(key="md_yz_sor").click().run()
            self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
            self.assertIn("«fethetmştir» → «fethetmiştir»", " ".join(w.value for w in at.warning))
            self.assertIn("Model: qwen2.5:7b (yedek)", " ".join(w.value for w in at.warning))  # panel hangi modeli kullandığını söyler
            yan = " ".join(c.value for c in at.sidebar.caption)
            self.assertIn("gemma2:9b", yan)  # istenen model yüklü değil: yedeğe düşüldüğü yazar
            self.assertIn("yedek", yan)
        with mock.patch.object(llm, "_istek", lambda y, v, z: {"models": [{"name": llm.MODEL}]} if y == "/api/tags" else {"message": {"content": "bozuk"}}):
            at.button(key="md_yz_sor").click().run()
            self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])  # bozuk JSON sessizce yok sayılır

    def test_acilista_ozet_ve_uc_sekme(self):
        at = self.ac()
        self.assertEqual([t.label for t in at.tabs],
                         ["🏠 Genel Bakış", "📊 Özet", "🔎 Bulgular", "⭐ Öne çıkan bulgular", "🎯 Canlı Meydan Okuma", "✅ Doğrulama"])
        self.assertIn("DKDS – Ders Kitabı Denetim Sistemi", self.metinler(at))  # üst bant
        genel = self.metinler(at)  # Genel Bakış: büyük sayılar, akış ve yönlendirme kutusu
        for parca in ("Analiz edilen kitap", "Toplam sayfa", "Toplam bulgu", "Test setinde yanlış alarm", "Canlı Meydan Okuma'yı deneyin"):
            self.assertIn(parca, genel)
        basliklar = [h.value for h in at.subheader]
        for baslik in ("Başarı ölçümü", "Bulguların kriterlere dağılımı", "Sistem nasıl çalışır"):
            self.assertIn(baslik, basliklar)
        etiketler = [m.label for m in at.metric]
        for beklenen in ("Yüksek güvenli bulgu", "Yazım", "Okunabilirlik", "Tutarlılık", "Aday çelişki"):
            self.assertIn(beklenen, etiketler)
        # örnek kitapta ölçülecek gövde metni yok: puan yerine açıklama gösterilir (çökmez)
        self.assertIn("okunabilirlik puanı hesaplanamadı", " ".join(i.value for i in at.info))
        self.assertEqual(at.sidebar.selectbox(key="hazir_kitap").value, "fen5")  # alfabetik ilk kitap
        self.assertIn("fen5 (5. sınıf)", at.sidebar.selectbox(key="hazir_kitap").format_func("fen5"))

    def test_varsayilan_filtre_dusuk_guvenlileri_gizler_tumunu_goster_acar(self):
        at = self.ac()
        sayi = lambda a: next(m for m in (x.value for x in a.markdown) if "bulgu gösteriliyor" in m)  # noqa: E731
        self.assertEqual(at.slider(key="f_guven_fen5").value, 0.5)
        self.assertFalse(at.checkbox(key="f_hepsi_fen5").value)
        self.assertRegex(" ".join(m.value for m in at.markdown), r"\d+ yüksek güvenli\*\*, \d+ düşük güvenli")
        varsayilan = int(sayi(at).split("**")[1])
        toplam = int(sayi(at).split("toplam ")[1].rstrip(").").strip())
        self.assertLess(varsayilan, toplam)  # örnek kitapta düşük güvenli bulgular var ve gizli
        at.checkbox(key="f_hepsi_fen5").check().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(int(sayi(at).split("**")[1]), toplam)
        self.assertTrue(at.slider(key="f_guven_fen5").disabled)

    def test_kitap_degisince_suzgec_secimleri_sifirlanir(self):
        at = self.ac()
        self.assertEqual(at.sidebar.selectbox(key="hazir_kitap").options, ["biyoloji9 (9. sınıf)", "fen5 (5. sınıf)", "turkce5 (5. sınıf)"])
        fen5_turleri = set(at.multiselect(key="f_tur_fen5").options)
        at.sidebar.selectbox(key="hazir_kitap").select("turkce5").run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        yeni = at.multiselect(key="f_tur_turkce5")
        self.assertEqual(set(yeni.options), {"Kelime tekrarı"})
        self.assertEqual(yeni.value, ["tekrar"])  # yeni kitabın türleri seçili, öncekinin seçimi kalmadı
        self.assertNotEqual(fen5_turleri, set(yeni.options))
        self.assertIn("**1** bulgu gösteriliyor", " ".join(m.value for m in at.markdown))

    def test_varsayilan_kitap_fen5(self):
        at = self.ac()
        self.assertEqual(at.sidebar.selectbox(key="hazir_kitap").value, "fen5")  # biyoloji9 alfabetik olarak önce gelir
        self.assertIn("fen5.pdf", " ".join(h.value for h in at.header))

    def test_varsayilan_kitap_yoksa_listenin_ilki(self):
        (self.kok / "cikti" / "fen5_bulgular.json").rename(self.kok / "cikti" / "fen5_gecici.json")
        try:
            at = self.ac()
            self.assertEqual(at.sidebar.selectbox(key="hazir_kitap").value, "biyoloji9")
        finally:
            (self.kok / "cikti" / "fen5_gecici.json").rename(self.kok / "cikti" / "fen5_bulgular.json")

    def test_rapor_hazirlanir_ve_indirilir(self):
        at = self.ac()
        etiketler = lambda a: [d.proto.label for d in a.get("download_button")]  # noqa: E731
        self.assertNotIn("Raporu PDF olarak indir", etiketler(at))  # hazırlanmadan indirme yok
        at.button(key="rapor_hazirla_fen5").click().run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertIn("Raporu PDF olarak indir", etiketler(at))
        self.assertTrue(at.session_state["rapor_fen5"].startswith(b"%PDF"))

    def test_canli_meydan_okuma_denetle_ve_rastgele_hata(self):
        at = self.ac()
        self.assertIn("md_metin", at.session_state)  # sekme ilk açılışta paragraf getirir
        self.assertIn(at.session_state["md_metin"], (FETIH_1, FETIH_2))
        at.button(key="md_denetle").click().run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertIn("saniyede bitti", " ".join(c.value for c in at.caption))
        # tarih değiştirilince kitabın öbür sayfası söylenir
        at.text_area(key="md_metin").set_value(FETIH_1.replace("1453", "1435")).run()
        at.session_state["md_p"] = (20, 1)
        at.button(key="md_denetle").click().run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertIn("Kitabın 21. sayfasında «1453» yazıyor", " ".join(i.value for i in at.info))
        # rastgele hata yerleştirme skor tablosu verir
        at.button(key="md_hata_yerlestir").click().run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertTrue(any(h.value.startswith("Yerleştirilen") and "hatadan" in h.value for h in at.subheader))
        # özgün metne dönünce sonuç temizlenir
        at.button(key="md_ozgun").click().run()
        self.assertNotIn("md_sonuc", at.session_state)

    def test_bulgu_tablosu_ve_suzgecler(self):
        at = self.ac()
        sayi = lambda a: next(m for m in (x.value for x in a.markdown) if "bulgu gösteriliyor" in m)  # noqa: E731
        self.assertIn("(toplam ", sayi(at))
        toplam = int(sayi(at).split("**")[1])
        # güven eşiğini 1'e çekince hiç bulgu kalmaz ve kullanıcıya söylenir
        at.slider(key="f_guven_fen5").set_value(1.0).run()
        self.assertEqual(len(at.exception), 0)
        self.assertIn("**0** bulgu gösteriliyor", sayi(at))
        self.assertIn("Bu süzgeçle bulgu yok", " ".join(i.value for i in at.info))
        # kriter süzgeci: yalnızca okunabilirlik
        at.slider(key="f_guven_fen5").set_value(0.0)
        at.multiselect(key="f_kriter_fen5").set_value(["okunabilirlik"]).run()
        okunabilirlik = int(sayi(at).split("**")[1])
        self.assertLessEqual(okunabilirlik, toplam)
        # çıkarım sorunları varsayılan olarak gizli, kutu işaretlenince tabloya girer
        self.assertFalse(at.checkbox(key="f_cikarim_fen5").value)
        self.assertNotIn("cikarim_sorunu", at.multiselect(key="f_tur_fen5").value)

    def test_indirme_dugmeleri_var(self):
        at = self.ac()
        indirmeler = at.get("download_button")
        self.assertEqual(sorted(d.proto.label for d in indirmeler), ["CSV indir", "Excel indir"])

    def test_one_cikan_bulgu_tek_tikla_sayfayi_acar(self):
        at = self.ac()
        # örnek kitapta yalnızca fen5 var: diğer kitapların düğmeleri pasif
        self.assertFalse(at.button(key="oc_fen5_s31").disabled)
        self.assertTrue(at.button(key="oc_sosyal5_catalhoyuk").disabled)
        at.button(key="oc_fen5_s31").click().run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        metin = self.metinler(at)
        self.assertIn("fen5 s.31 – yarım kalmış kelime", " ".join(h.value for h in at.subheader))
        self.assertIn("hedeflenmektedi", " ".join(i.value for i in at.info))  # sorunlu metin kutusu
        self.assertIn("sayfa 31", metin)
        self.assertEqual(len(at.get("image")), 2)  # öne çıkan bulgunun sayfası + Doğrulama sekmesindeki ilk bulgunun sayfası
        self.assertEqual(len(at.warning), 0)

    def test_pdf_yoksa_uyari_verir_ama_bozulmaz(self):
        with tempfile.TemporaryDirectory() as bos:
            os.environ["DKDS_VERI"] = bos
            at = self.ac()
            at.button(key="oc_fen5_s31").click().run()
            self.assertEqual(len(at.exception), 0)
            self.assertIn("PDF bulunamadı", " ".join(w.value for w in at.warning))

    def test_yeni_pdf_yukle_secenegi_analiz_dugmesi_pasif(self):
        at = self.ac()
        at.sidebar.radio(key="kaynak_turu").set_value("Yeni PDF yükle").run()
        self.assertEqual(len(at.exception), 0)
        self.assertTrue(at.sidebar.button(key="analiz_et").disabled)  # dosya seçilmeden
        self.assertIn("Soldan bir kitap seçin", " ".join(i.value for i in at.info))

    def test_hazir_analiz_yoksa_yonlendirir(self):
        with tempfile.TemporaryDirectory() as bos:
            os.environ.update({"DKDS_CIKTI": bos, "DKDS_VERI": bos})
            at = AppTest.from_file(APP, default_timeout=60).run()
            self.assertEqual(len(at.exception), 0)
            self.assertIn("on_hesapla", " ".join(e.value for e in at.sidebar.error))


if __name__ == "__main__":
    unittest.main()
