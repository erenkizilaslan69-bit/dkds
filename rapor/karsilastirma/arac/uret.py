"""K1 (kimya11), K2 (edebiyat12), K3 (ingilizce9) için karşılaştırma verisini üretir:
karsilastirma_verisi.md, bulgular_3kitap.xlsx, ozet_3kitap.xlsx, on_degerlendirme.json, örnek sayfa PNG'leri.
Kullanım (proje kökünden): python rapor/karsilastirma/arac/uret.py <olcum_klasoru> <test_ciktisi.txt> [commit]"""
import collections
import json
import statistics
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(Path(__file__).parent))

import fitz  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

import on_degerlendirme as od  # noqa: E402
from dkds import dogrulama, meydan_okuma, panel  # noqa: E402
from dkds.analiz.dil import EN, KARISIK, TR, kitap_dilleri  # noqa: E402

CIKTI = KOK / "cikti"
HEDEF = KOK / "rapor" / "karsilastirma"
KITAPLAR = [("K1", "kimya11"), ("K2", "edebiyat12"), ("K3", "ingilizce9")]
YAZIM = ("bilinmeyen_kelime", "ingilizce_yazim", "tekrar", "sik_yanlis", "turkce_karakter", "karakter_kaybi")
NOKTALAMA = ("noktalama_oncesi_bosluk", "noktalama_sonrasi_bosluk", "kucuk_harfle_cumle", "bosluklu_tire", "nokta_eksik")
BILISSEL = ("sinif_ustu", "cikarim_sorunu")
DIGER = ("tarih_celiskisi", "sayisal_celiski")
KATEGORILER = ["Yazım", "Noktalama", "Bilimsel içerik", "Pedagojik uygunluk", "Bilişsel yük ve uzunluk", "Bağlantılar", "Diğer"]
TUR_ADI = {"bilinmeyen_kelime": "Bilinmeyen kelime", "ingilizce_yazim": "İngilizce yazım", "tekrar": "Kelime tekrarı",
           "sik_yanlis": "Sık yapılan yanlış", "turkce_karakter": "Türkçe karakter eksik", "karakter_kaybi": "Karakter kaybı (gizli)",
           "noktalama_oncesi_bosluk": "Noktalama öncesi boşluk", "noktalama_sonrasi_bosluk": "Noktalama sonrası boşluk",
           "kucuk_harfle_cumle": "Küçük harfle cümle", "bosluklu_tire": "Boşluklu tire", "nokta_eksik": "Nokta eksik",
           "sinif_ustu": "Sınıf düzeyinin üstünde", "cikarim_sorunu": "Olası metin çıkarma sorunu (gizli)",
           "tarih_celiskisi": "Tarih çelişkisi", "sayisal_celiski": "Sayısal çelişki"}


def kategori(tur: str) -> str:
    if tur in YAZIM:
        return "Yazım"
    if tur in NOKTALAMA:
        return "Noktalama"
    if tur in BILISSEL:
        return "Bilişsel yük ve uzunluk"
    if tur in DIGER:
        return "Diğer"
    return "Diğer"


def anahtar_a(b):  # aynı sorunlu metin + aynı tür + aynı sayfa
    return (b["sorunlu_metin"], b["tur"], b["sayfa"])


def anahtar_b(b):  # aynı kelime/ifade kitapta tekrar (sayfadan bağımsız)
    return (b["tur"], " ".join(b["sorunlu_metin"].lower().split()))


def yuzde(x, n, k=1):
    return f"%{100 * x / n:.{k}f}".replace(".", ",") if n else "-"


def sayi(x, k=1):
    return f"{x:.{k}f}".replace(".", ",")


def referans_metni(d):
    r = (d["kay"].get("okunabilirlik_ozeti") or {}).get("referans") or {}
    if not r:
        return "-"
    if r.get("yakin_referans"):
        return f"{r['sinif']}. sınıf (istenen {r['istenen_sinif']}; en yakın referans)"
    return f"{r['sinif']}. sınıf (doğrudan)"


def kitap_bilgisi():
    return {
        "kimya11": dict(ad="Kimya 11. Sınıf Ders Kitabı", yayinci="T.C. Millî Eğitim Bakanlığı (MEB Yayınları, Yayın No 10723, Ders Kitapları Dizisi 2473)",
                        yil="2026 (kapakta 2026; TTKB onayı 18.05.2026; matbaa bilgisi boş: taslak baskı)", ders="Kimya (Ortaöğretim)", sinif="11"),
        "edebiyat12": dict(ad="Türk Dili ve Edebiyatı 12. Sınıf Ders Kitabı", yayinci="T.C. Millî Eğitim Bakanlığı (MEB Yayınları, Yayın No 9500, Ders Kitapları Dizisi 1943)",
                           yil="Kapakta yıl yok; TTKB onayı 11.07.2023 (2023-2024 öğretim yılı)", ders="Türk Dili ve Edebiyatı (Ortaöğretim)", sinif="12"),
        "ingilizce9": dict(ad="Waymark 9 / B1.1 Student's Book (9. Sınıf İngilizce Ders Kitabı)", yayinci="T.C. Millî Eğitim Bakanlığı (MEB Yayınları, Yayın No 10305, Ders Kitapları Dizisi 2286)",
                           yil="2026 (kapakta 2026; TTKB onayı 14.08.2025)", ders="Yabancı dil – İngilizce (Ortaöğretim)", sinif="9"),
    }


def main(olcum_klasoru: Path, test_dosyasi: Path, commit: str):
    bilgi = kitap_bilgisi()
    tum = {}
    for kod, k in KITAPLAR:
        kay = json.loads((CIKTI / f"{k}_bulgular.json").read_text(encoding="utf-8"))
        par, kopya = meydan_okuma.paragraflari_oku(k, KOK / "veri" / f"{k}.pdf", CIKTI)
        diller = collections.Counter(kitap_dilleri(par).values())
        metinler = {(p.sayfa, p.paragraf): p.metin for p in par}
        pdf = KOK / "veri" / f"{k}.pdf"
        sure = [json.loads((olcum_klasoru / f"{k}_{i}.json").read_text(encoding="utf-8")) for i in (1, 2, 3)]
        degerler = od.hepsini_degerlendir(k, kay, metinler)
        tum[k] = dict(kod=kod, kay=kay, par=par, diller=diller, metinler=metinler, pdf=pdf, sure=sure, deg=degerler,
                      mb=pdf.stat().st_size / 2**20)

    # ---------------------------------------------------------------- kayıt düzeyi hesaplar
    for k, d in tum.items():
        kay = d["kay"]
        tum_b = kay["bulgular"]
        gor = [b for b in tum_b if panel.varsayilan_gorunur_mu(b)]
        d["ham"], d["gorunur"] = len(tum_b), len(gor)
        d["gizli_turler"] = collections.Counter(b["tur"] for b in tum_b if not panel.varsayilan_gorunur_mu(b))
        d["gorunur_turler"] = collections.Counter(b["tur"] for b in gor)
        # yinelenen işaretleme (xlsx için): tüm bulgular
        goruldu_a, goruldu_b = set(), set()
        d["yinelenen"] = {}
        for i, b in enumerate(gor):
            a, bb = anahtar_a(b), anahtar_b(b)
            if a in goruldu_a:
                d["yinelenen"][id(b)] = "Evet (aynı sayfada aynı metin)"
            elif bb in goruldu_b:
                d["yinelenen"][id(b)] = "Evet (kitapta başka sayfada aynı sözcük)"
            else:
                d["yinelenen"][id(b)] = "Hayır"
            goruldu_a.add(a)
            goruldu_b.add(bb)
        d["tek_a"] = len({anahtar_a(b) for b in gor})
        d["tek_b"] = len({anahtar_b(b) for b in gor})
        tekil = {}
        for b in gor:
            tekil.setdefault(anahtar_a(b), b)
        d["tekil"] = list(tekil.values())
        d["kat_say"] = collections.Counter(kategori(b["tur"]) for b in d["tekil"])
        d["katman"] = collections.Counter(panel.KATMAN_KISA[panel.katman(b)] for b in d["tekil"] if panel.katman(b))
        d["katman_diger"] = sum(1 for b in d["tekil"] if not panel.katman(b))
        d["okunamayan"] = kay.get("okunamayan_sayfalar", [])
        d["incelenen"] = kay["sayfa_sayisi"] - len(d["okunamayan"])
        # karar sayıları (görünen kayıtlar ve tekil bulgular)
        d["karar"] = collections.Counter(v["karar"] for _, v in d["deg"])
        gor_tekil = {}
        for b, v in d["deg"]:
            gor_tekil.setdefault(anahtar_a(b), v)
        d["karar_tekil"] = collections.Counter(v["karar"] for v in gor_tekil.values())
        d["gruplar"] = collections.Counter(v["grup"] for _, v in d["deg"] if v["karar"] == od.YANLIS)
        d["gruplar_tekil"] = collections.Counter(v["grup"] for v in gor_tekil.values() if v["karar"] == od.YANLIS)
        # zaman
        toplamlar = [s["toplam"] for s in d["sure"]]
        d["t_ort"] = statistics.mean(toplamlar)
        d["t_asama"] = {a: statistics.mean(s["asamalar"][a] for s in d["sure"]) for a in ("metin_cikarma", "yazim", "okunabilirlik", "tutarlilik")}
        d["ram"] = max(s["tepe_ram_mb"] for s in d["sure"])
        d["hata"] = [s["hata"] for s in d["sure"] if s["hata"]]

    # ---------------------------------------------------------------- ön değerlendirme kaydı (JSON)
    kayit_json = {}
    for k, d in tum.items():
        kayit_json[k] = [dict(sayfa=b["sayfa"], paragraf=b["paragraf"], tur=b["tur"], sorunlu_metin=b["sorunlu_metin"],
                              karar=v["karar"], grup=v["grup"], gerekce=v["gerekce"], durum="geliştirici kontrolü bekliyor")
                         for b, v in d["deg"]]
    (HEDEF / "on_degerlendirme.json").write_text(json.dumps(kayit_json, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------------------------------------------------------------- bulgular_3kitap.xlsx
    wb = Workbook()
    wb.remove(wb.active)
    baslik = ["Kitap kodu", "Sayfa", "Paragraf", "Ana kategori", "Bulgu türü", "Katman", "Sorunlu metin", "Bağlam", "Açıklama", "Öneri",
              "Güven", "Görünür mü", "Yinelenen mi", "Ön değerlendirme", "Gerekçe", "Yanlış alarm nedeni", "Durum"]
    boya = {od.GERCEK: "C6EFCE", od.YANLIS: "FFC7CE", od.BELIRSIZ: "FFEB9C"}
    for k, d in tum.items():
        ws = wb.create_sheet(d["kod"])
        ws.append(baslik)
        deg = {id(b): v for b, v in d["deg"]}
        for b in sorted(d["kay"]["bulgular"], key=lambda b: (not panel.varsayilan_gorunur_mu(b), b["sayfa"], b["paragraf"])):
            gorunur = panel.varsayilan_gorunur_mu(b)
            v = deg.get(id(b))
            kat = panel.katman(b)
            baglam = dogrulama.baglam_cumlesi(d["metinler"].get((b["sayfa"], b["paragraf"])), b["sorunlu_metin"], 300) or ""
            ws.append([d["kod"], b["sayfa"], b["paragraf"], kategori(b["tur"]), TUR_ADI.get(b["tur"], b["tur"]),
                       panel.KATMAN_KISA[kat] if kat else "-", b["sorunlu_metin"], baglam, b["aciklama"], b.get("oneri") or "",
                       b["guven"], "Evet" if gorunur else "Hayır (gizli)", d["yinelenen"].get(id(b), "-") if gorunur else "-",
                       v["karar"] if v else "Değerlendirilmedi (gizli bulgu)", v["gerekce"] if v else "",
                       od.GRUPLAR.get(v["grup"], "") if v and v["grup"] else "",
                       "geliştirici kontrolü bekliyor" if v else ""])
            if v:
                ws.cell(ws.max_row, 14).fill = PatternFill("solid", fgColor=boya[v["karar"]])
        for i, g in enumerate([9, 7, 9, 22, 24, 10, 28, 60, 50, 18, 7, 12, 30, 20, 50, 40, 28], 1):
            ws.column_dimensions[get_column_letter(i)].width = g
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1B365D")
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
    wb.save(HEDEF / "bulgular_3kitap.xlsx")

    # ---------------------------------------------------------------- doğrulama ve yapay hata testi
    isaretler = dogrulama.isaretleri_oku(CIKTI / "dogrulama.json")
    idler = dogrulama.ornek_kimlikleri_oku(CIKTI / "dogrulama.json")
    kitaplar8 = sorted({i.split("|")[0] for i in idler})
    kayitlar8 = {k: json.loads((CIKTI / f"{k}_bulgular.json").read_text(encoding="utf-8")) for k in kitaplar8}
    gorunen = dogrulama.gorunen_bulgular(kayitlar8)
    ornek = [gorunen[i] for i in idler if i in gorunen]
    sonuc = dogrulama.sonuc_hesapla(ornek, isaretler)
    deg = json.loads((CIKTI / "degerlendirme.json").read_text(encoding="utf-8"))
    test_metni = test_dosyasi.read_text(encoding="utf-8", errors="replace")
    import re
    m = re.search(r"Ran (\d+) tests? in ([\d.]+)s", test_metni)
    test_n, test_s = (int(m.group(1)), m.group(2)) if m else (0, "?")
    test_ok = "\nOK" in test_metni
    atlanan = re.search(r"skipped=(\d+)", test_metni)

    # ---------------------------------------------------------------- ozet_3kitap.xlsx
    satirlar = []  # (başlık, [K1, K2, K3])

    def ekle(ad, f):
        satirlar.append((ad, [f(tum[k]) for _, k in KITAPLAR]))

    ekle("Kitap", lambda d: bilgi[[k for k in tum if tum[k] is d][0]]["ad"])
    ekle("Ders ve sınıf", lambda d: f"{bilgi[[k for k in tum if tum[k] is d][0]]['ders']}, {bilgi[[k for k in tum if tum[k] is d][0]]['sinif']}. sınıf")
    ekle("Kullanılan referans sınıfı (okunabilirlik)", referans_metni)
    ekle("PDF sayfa sayısı", lambda d: d["kay"]["sayfa_sayisi"])
    ekle("Dosya boyutu (MB, 2^20 bayt)", lambda d: round(d["mb"], 1))
    ekle("İncelenen sayfa", lambda d: d["incelenen"])
    ekle("Okunamayan sayfa", lambda d: len(d["okunamayan"]))
    ekle("Paragraf (TR / EN / karışık)", lambda d: f"{d['diller'].get(TR, 0)} / {d['diller'].get(EN, 0)} / {d['diller'].get(KARISIK, 0)}")
    ekle("Ham uyarı (gizliler dahil)", lambda d: d["ham"])
    ekle("Varsayılan görünen bulgu (kayıt)", lambda d: d["gorunur"])
    ekle("Benzersiz bulgu (a: metin+tür+sayfa)", lambda d: d["tek_a"])
    ekle("Benzersiz bulgu (b: aynı sözcük kitapta bir kez)", lambda d: d["tek_b"])
    for kt in KATEGORILER:
        ekle(f"Ana kategori: {kt} (adet / %)", lambda d, kt=kt: "-" if kt in ("Bilimsel içerik", "Pedagojik uygunluk", "Bağlantılar") else f"{d['kat_say'].get(kt, 0)} / {yuzde(d['kat_say'].get(kt, 0), d['tek_a'])}")
    ekle("Katman: Önerili (adet / %)", lambda d: f"{d['katman'].get('Önerili', 0)} / {yuzde(d['katman'].get('Önerili', 0), sum(d['katman'].values()))}" if sum(d['katman'].values()) else "-")
    ekle("Katman: İnceleme (adet / %)", lambda d: f"{d['katman'].get('İnceleme', 0)} / {yuzde(d['katman'].get('İnceleme', 0), sum(d['katman'].values()))}" if sum(d['katman'].values()) else "-")
    ekle("100 sayfada benzersiz bulgu (a)", lambda d: round(100 * d["tek_a"] / d["incelenen"], 1))
    ekle("100 sayfada benzersiz bulgu (b)", lambda d: round(100 * d["tek_b"] / d["incelenen"], 1))
    ekle("Süre ortalaması (sn, 3 çalıştırma)", lambda d: round(d["t_ort"], 1))
    ekle("Sayfa başına süre (sn)", lambda d: round(d["t_ort"] / d["kay"]["sayfa_sayisi"], 3))
    ekle("Tepe RAM (MB)", lambda d: round(d["ram"]))
    ekle("Teknik hata / kesinti", lambda d: "Yok" if not d["hata"] else str(d["hata"]))
    ekle("Ön değerlendirme: olası gerçek / yanlış alarm / belirsiz (kayıt)", lambda d: f"{d['karar'][od.GERCEK]} / {d['karar'][od.YANLIS]} / {d['karar'][od.BELIRSIZ]}")
    ekle("Ön değerlendirme: aynısı benzersiz bulguda (a)", lambda d: f"{d['karar_tekil'][od.GERCEK]} / {d['karar_tekil'][od.YANLIS]} / {d['karar_tekil'][od.BELIRSIZ]}")
    wb2 = Workbook()
    ws = wb2.active
    ws.title = "Sonuç"
    ws.append(["Ölçüt", "Y4 – K1 (kimya11)", "Y4 – K2 (edebiyat12)", "Y4 – K3 (ingilizce9)"])
    for ad, v in satirlar:
        ws.append([ad] + v)
    ws2 = wb2.create_sheet("Performans")
    ws2.append(["Kitap", "Sayfa", "Çalıştırma 1 (sn)", "Çalıştırma 2 (sn)", "Çalıştırma 3 (sn)", "Ortalama (sn)", "Sayfa başına (sn)",
                "Metin çıkarma (sn)", "Yazım (sn)", "Okunabilirlik (sn)", "Tutarlılık (sn)", "Tepe RAM (MB)", "Hata"])
    for kod, k in KITAPLAR:
        d = tum[k]
        ws2.append([f"Y4 – {kod}", d["kay"]["sayfa_sayisi"], *[round(s["toplam"], 1) for s in d["sure"]], round(d["t_ort"], 1),
                    round(d["t_ort"] / d["kay"]["sayfa_sayisi"], 3), *[round(d["t_asama"][a], 1) for a in ("metin_cikarma", "yazim", "okunabilirlik", "tutarlilik")],
                    round(d["ram"]), "Yok" if not d["hata"] else str(d["hata"])])
    ws3 = wb2.create_sheet("Ana kategori")
    ws3.append(["Ana kategori"] + [f"Y4 – {kod} adet" for kod, _ in KITAPLAR] + [f"Y4 – {kod} %" for kod, _ in KITAPLAR])
    for kt in KATEGORILER:
        cizgi = kt in ("Bilimsel içerik", "Pedagojik uygunluk", "Bağlantılar")
        ws3.append([kt] + ["-" if cizgi else tum[k]["kat_say"].get(kt, 0) for _, k in KITAPLAR] +
                   ["-" if cizgi else yuzde(tum[k]["kat_say"].get(kt, 0), tum[k]["tek_a"]) for _, k in KITAPLAR])
    ws3.append(["Toplam benzersiz bulgu (a)"] + [tum[k]["tek_a"] for _, k in KITAPLAR] + ["%100"] * 3)
    ws4 = wb2.create_sheet("Bulgu türleri")
    ws4.append(["Bulgu türü", "Ana kategori"] + [f"{kod} görünen kayıt" for kod, _ in KITAPLAR] + [f"{kod} gizli kayıt" for kod, _ in KITAPLAR])
    for tur in TUR_ADI:
        ws4.append([TUR_ADI[tur], kategori(tur)] + [tum[k]["gorunur_turler"].get(tur, 0) for _, k in KITAPLAR] +
                   [tum[k]["gizli_turler"].get(tur, 0) for _, k in KITAPLAR])
    ws5 = wb2.create_sheet("Yanlış alarm nedenleri")
    ws5.append(["Neden", "Açıklama"] + [f"{kod} kayıt" for kod, _ in KITAPLAR])
    for g, ad in od.GRUPLAR.items():
        ws5.append([g, ad] + [tum[k]["gruplar"].get(g, 0) for _, k in KITAPLAR])
    ws6 = wb2.create_sheet("Doğrulama (100 bulgu)")
    ws6.append(["Küme", "Gerçek", "Yanlış", "Emin değilim", "Doğruluk", "Wilson %95 alt", "Wilson %95 üst"])

    def dsatir(ad, s):
        ws6.append([ad, s["gercek"], s["yanlis"], s["emin_degil"], round(s["oran"], 3) if s["oran"] is not None else "-", round(s["alt"], 3), round(s["ust"], 3)])

    dsatir("Genel", sonuc["genel"])
    dsatir("Önerili katman", sonuc["katman"][panel.KATMAN_ONERILI])
    dsatir("İnceleme katmanı", sonuc["katman"][panel.KATMAN_INCELEME])
    dsatir("Öneri sunulan yazım bulguları", sonuc["oneri_var"])
    for kr, s in sonuc["kriter"].items():
        dsatir(f"Kriter: {kr}", s)
    for kt, s in sonuc["kitap"].items():
        dsatir(f"Kitap: {kt}", s)
    ws7 = wb2.create_sheet("Yapay hata testi")
    ws7.append(["Kriter", "Hata türü", "Yerleştirilen", "Bulunan", "Görünür", "Duyarlılık (yapay hata)", "Görünür oran"])
    for r in deg["ozet"]:
        if r["hata_mi"]:
            ws7.append([r["kriter"], r["tur"], r["yerlestirilen"], r["bulunan"], r["gorunur"], round(r["duyarlilik"], 3), round(r["gorunur_oran"], 3)])
    for w in wb2.worksheets:
        for c in w[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1B365D")
        for i in range(1, w.max_column + 1):
            w.column_dimensions[get_column_letter(i)].width = 54 if i == 1 else 24
        for row in w.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        w.freeze_panes = "B2"
    wb2.save(HEDEF / "ozet_3kitap.xlsx")

    # ---------------------------------------------------------------- örnek PNG'ler
    png_dir = HEDEF / "ornek_sayfalar"
    png_dir.mkdir(exist_ok=True)
    SECIM = {
        "kimya11": dict(gercek=[(46, "tedari"), (113, "şartarda"), (157, "derşimin"), (204, "illişkin"), (278, "çözleltisi")],
                        yanlis=[(265, "ki :"), (201, "derişimi ."), (None, "taurin")]),
        "edebiyat12": dict(gercek=[(48, "herşey"), (95, "söyleyebillirsiniz"), (123, "çoşkul"), (164, "herşey"), (50, "Herşey")],
                           yanlis=[(68, "nedenle"), (16, "kadim"), (234, "Yazarın")]),
        "ingilizce9": dict(gercek=[(13, "owoa")], yanlis=[(46, "chool"), (102, "yesno"), (14, "filmshowing")]),
    }
    secilenler = {}
    for k, d in tum.items():
        belge = fitz.open(str(d["pdf"]))
        secilenler[k] = []
        for tur_adi, liste in SECIM[k].items():
            for n, (s, m) in enumerate(liste, 1):
                aday = [b for b, v in d["deg"] if (s is None or b["sayfa"] == s) and m.lower() in b["sorunlu_metin"].lower()]
                if not aday:
                    continue
                b = aday[0]
                resim = panel.sayfayi_isaretle(belge, panel.bulgu_isaretleri(b)[0], 1.4, False)
                ad = f"{d['kod']}_{'gercek' if tur_adi == 'gercek' else 'yanlis_alarm'}_{n}_s{b['sayfa']}.png"
                (png_dir / ad).write_bytes(resim)
                secilenler[k].append((ad, b["sayfa"], b["sorunlu_metin"], tur_adi))
        belge.close()

    # ---------------------------------------------------------------- Markdown
    L = []
    w = L.append
    w("# Ortak karşılaştırma verisi — Y4 (DKDS) için K1, K2, K3")
    w("")
    w("Kodlar: **Y4** = bizim yazılım (DKDS, Ders Kitabı Denetim Sistemi). **K1** = kimya11, **K2** = edebiyat12, **K3** = ingilizce9.")
    w("")
    w("## 1. Sürüm ve birim testleri")
    w("")
    w(f"- Analiz sürümü (dondurulmuş kurallar): commit `5ecef7f` (\"Bilinmeyen kelime katmanlari …\"). Üç kitabın tüm ölçümleri bu sürümle yapıldı.")
    w(f"- Bu verileri üreten araç commit'i: `{commit}`. `5ecef7f`'ten bu yana `dkds/analiz/`, `dkds/is_akisi.py` ve `dkds/cikarim.py` dosyalarında değişiklik YOK (analiz kuralları aynı); eklenenler yalnızca `sayfa_bulgulari` komutu, panelde «Kitap seç, bütün bulguları işaretle» modu ve rapor araçları.")
    w(f"- Birim testleri: **{test_n} test, {'hepsi geçti (OK)' if test_ok else 'BAŞARISIZ VAR – ayrıntı için test çıktısına bakın'}**, süre {sayi(float(test_s)) if test_s != '?' else test_s} sn" + (f", atlanan {atlanan.group(1)}" if atlanan else ", atlanan 0") + ". Komut: `python -m unittest`.")
    w("")
    w("## 2. Çalışma ortamı")
    w("")
    w("| Öğe | Değer |")
    w("|---|---|")
    w("| İşlemci | AMD Ryzen 7 8845HS (8 çekirdek, 16 mantıksal) |")
    w("| Bellek | 31,3 GB RAM |")
    w("| İşletim sistemi | Windows 11 Pro (10.0.26300) |")
    w("| Python | 3.14.0 (sanal ortam `.venv`) |")
    w("| Arayüz | Streamlit 1.67.0 (yerel; `streamlit run app.py`) |")
    w("| İnternet gereksinimi | Yok (analiz tamamen çevrimdışı: Zeyrek sözlüğü, pyspellchecker sözlüğü ve referans tablosu yerel) |")
    w("| API maliyeti | 0 (LLM/bulut API kullanılmıyor) |")
    w("| Yükleme sınırı | Streamlit varsayılanı 200 MB (`.streamlit/config.toml`'da `server.maxUploadSize` tanımlı değil). En büyük K3 dosyası 144,4 MB → sınır içinde |")
    w("")
    w("## 3. Kitap künyeleri")
    w("")
    w("| | K1 | K2 | K3 |")
    w("|---|---|---|---|")
    for etiket, alan in (("Ad", "ad"), ("Yayıncı", "yayinci"), ("Baskı yılı", "yil"), ("Ders", "ders"), ("Sınıf", "sinif")):
        w(f"| {etiket} | " + " | ".join(bilgi[k][alan] for _, k in KITAPLAR) + " |")
    w("| Kullanılan referans sınıfı (okunabilirlik) | " + " | ".join(referans_metni(tum[k]) for _, k in KITAPLAR) + " |")
    w("")
    w("Not: 10–12. sınıflar referans tablosunda yok; okunabilirlik en yakın referans sınıfını (9. sınıf) kullanır (`Referans.en_yakin_sinif`).")
    w("")
    w("## 4. Sonuç tablosu (Y4)")
    w("")
    w("| Ölçüt | Y4–K1 (kimya11) | Y4–K2 (edebiyat12) | Y4–K3 (ingilizce9) |")
    w("|---|---|---|---|")
    for ad, v in satirlar[3:]:
        w(f"| {ad} | " + " | ".join(sayi(x, 3 if "Sayfa başına" in ad else 1) if isinstance(x, float) else str(x) for x in v) + " |")
    w("")
    w("**Okunamayan sayfalar:** " + "; ".join(f"{tum[k]['kod']}: {', '.join(map(str, tum[k]['okunamayan'])) or '-'}" for _, k in KITAPLAR) + " (metin katmanı olmayan görsel sayfalar; OCR kurulu değil).")
    w("")
    w("**Dil dağılımı (paragraf):** " + "; ".join(
        f"{tum[k]['kod']}: TR {tum[k]['diller'].get(TR, 0)}, EN {tum[k]['diller'].get(EN, 0)}, karışık {tum[k]['diller'].get(KARISIK, 0)} (İngilizce+karışık paragraf oranı {yuzde(tum[k]['diller'].get(EN, 0) + tum[k]['diller'].get(KARISIK, 0), sum(tum[k]['diller'].values()))})" for _, k in KITAPLAR) + f". K3'te kelime bazında İngilizce oranı {yuzde(tum['ingilizce9']['kay']['dil_ozeti']['ingilizce_oran'], 1)} (kayıttaki `dil_ozeti`).")
    w("K3 İngilizce ağırlıklı kitap olduğu için (≥ %3) İngilizce paragraflar Türkçe yazım, okunabilirlik ve tutarlılık kriterlerine girmez; yalnızca İngilizce yazım çalışır. K1 ve K2'de İngilizce paragraf eşiğin altında olduğundan dil ayrımı yapılmaz (hepsi Türkçe sayılır).")
    w("")
    w("### Tanımlar (yinelenen kayıtlar)")
    w("")
    w("- **Ham uyarı:** kayıttaki tüm bulgular (gizli, düşük güvenli ve çıkarım türü dahil).")
    w("- **Görünür bulgu:** panelin varsayılan süzgecinde görünen kayıt (güven ≥ 0,5, `cikarim_sorunu`/`karakter_kaybi` türü değil; tutarlılık eşikten muaf).")
    w("- **(a) Benzersiz bulgu:** aynı *sorunlu metin* + aynı *tür* + aynı *sayfa* olan görünür kayıtlar tek sayılır (aynı paragrafta ya da aynı sayfadaki başka paragrafta tekrar eden kayıtlar). Ana kategori, katman ve 100 sayfa başına oranlar (a)'ya göre hesaplandı.")
    w("- **(b) Benzersiz bulgu:** aynı *tür* + aynı sorunlu metin (küçük harfe çevrilmiş) kitapta kaç sayfada geçerse geçsin bir kez sayılır (aynı kelimenin kitap boyunca tekrarı). (b) ≤ (a).")
    w("- **100 sayfada bulgu** = 100 × benzersiz bulgu ÷ incelenen sayfa; **incelenen sayfa** = PDF sayfa sayısı − okunamayan sayfa.")
    w("- Yinelenen kayıt sayısı = görünür kayıt − benzersiz: " + "; ".join(
        f"{tum[k]['kod']}: (a) {tum[k]['gorunur'] - tum[k]['tek_a']}, (b) {tum[k]['gorunur'] - tum[k]['tek_b']}" for _, k in KITAPLAR) + ".")
    w("")
    w("### Ana kategori eşlemesi (her bulgu tek kategoride)")
    w("")
    w("| Ana kategori | Bulgu türleri |")
    w("|---|---|")
    w("| Yazım | bilinmeyen_kelime, ingilizce_yazim, tekrar (kelime tekrarı), sik_yanlis (ör. «herşey»), turkce_karakter |")
    w("| Noktalama | noktalama_oncesi_bosluk, noktalama_sonrasi_bosluk, kucuk_harfle_cumle, bosluklu_tire, nokta_eksik |")
    w("| Bilimsel içerik | «-» (kontrol yok) |")
    w("| Pedagojik uygunluk | «-» (kontrol yok) |")
    w("| Bilişsel yük ve uzunluk | sinif_ustu (okunabilirlik: uzun cümle / sınıf düzeyi üstü) |")
    w("| Bağlantılar | «-» (kontrol yok) |")
    w("| Diğer | tarih_celiskisi, sayisal_celiski (kitap içi tutarlılık) |")
    w("")
    w("Katman yalnızca «bilinmeyen kelime» bulgularında tanımlıdır (önerili = düzeltme önerisi bulunan; inceleme = öneri yok, terim/özel ad olabilir). Diğer türlerde katman «-» olur ve katman yüzdelerinin paydasına girmez.")
    w("")
    w("### Bulgu türü dağılımı (görünür kayıt / gizli kayıt)")
    w("")
    w("| Bulgu türü | Kategori | K1 görünür | K2 görünür | K3 görünür | K1 gizli | K2 gizli | K3 gizli |")
    w("|---|---|---|---|---|---|---|---|")
    for tur in TUR_ADI:
        vals = [tum[k]["gorunur_turler"].get(tur, 0) for _, k in KITAPLAR] + [tum[k]["gizli_turler"].get(tur, 0) for _, k in KITAPLAR]
        if any(vals):
            w(f"| {TUR_ADI[tur]} | {kategori(tur)} | " + " | ".join(map(str, vals)) + " |")
    w("")
    w("## 5. Süre ve kaynak kullanımı")
    w("")
    w("Süre: analiz komutunun başlamasından (`is_akisi.kitabi_analiz_et`) sonuçların hazır olmasına kadar; dosya yükleme ve rapor indirme dahil değil. Zeyrek sözlüğünün ilk yüklenmesi (her çalıştırmada yeni süreç) süreye dahildir. Her kitap 3 kez, ayrı süreçte çalıştırıldı; bulgu sayıları 3 çalıştırmada aynı (belirlenimci).")
    w("")
    w("| Kitap | Sayfa | Çal. 1 (sn) | Çal. 2 (sn) | Çal. 3 (sn) | Ortalama (sn) | Sayfa başına (sn) | Metin çıkarma | Yazım | Okunabilirlik | Tutarlılık | Tepe RAM (MB) | Hata |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for kod, k in KITAPLAR:
        d = tum[k]
        w(f"| Y4–{kod} | {d['kay']['sayfa_sayisi']} | " + " | ".join(sayi(s["toplam"]) for s in d["sure"]) +
          f" | {sayi(d['t_ort'])} | {sayi(d['t_ort'] / d['kay']['sayfa_sayisi'], 3)} | " +
          " | ".join(sayi(d["t_asama"][a]) for a in ("metin_cikarma", "yazim", "okunabilirlik", "tutarlilik")) +
          f" | {round(d['ram'])} | {'Yok' if not d['hata'] else d['hata']} |")
    w("")
    w("Aşama süreleri ortalama saniyedir. Tepe RAM, işlemin en yüksek çalışma kümesidir (Windows `PeakWorkingSetSize`). Yazım aşaması süreyi belirler (Zeyrek morfolojik çözümleme); K3'te Türkçe analiz atlandığı için yaklaşık 4 kat hızlıdır.")
    w("")
    w("**Ölçüm notu (dürüstlük):** ilk toplu çalıştırmada K1'in 1. ve 2. koşusu, aynı anda çalışan birim testleriyle çakıştı (süre şişti); K1 üç kez temiz olarak yeniden çalıştırıldı ve tabloda yalnızca bu temiz koşular var. K2 ve K3 çakışmasız ölçüldü.")
    w("")
    w("## 6. Kullanılan eşikler ve parametreler")
    w("")
    w("Hepsi kodda sabit olarak tanımlıdır; bu sürümde hiçbiri bu karşılaştırma için değiştirilmedi. «Neden» sütunu kod yorumlarından ve `CLAUDE.md` kayıtlarından alınmıştır.")
    w("")
    w("| Parametre | Değer | Dosya | Neden |")
    w("|---|---|---|---|")
    for p in PARAMETRELER:
        w("| " + " | ".join(p) + " |")
    w("")
    w("## 7. Bulguların ön değerlendirmesi (geliştirici kontrolü bekliyor)")
    w("")
    w(f"Görünen **tüm** bulgular (K1 117, K2 351, K3 29 = 497 kayıt) tek tek okundu. Karar bulgunun bağlam cümlesi, kural bilgisi ve — {len(od.SAYFA_GORUNTUSUYLA)} bulguda — PDF'in basılı sayfa görüntüsüyle (kırmızı kutulu) verildi; kalan kararlar **yalnızca metin bağlamına ve kurala** dayanır, sayfa görüntüsüyle tek tek doğrulanmadı. Bu nedenle hepsi **ön değerlendirme**dir ve «geliştirici kontrolü bekliyor». Karar sütunları `bulgular_3kitap.xlsx`'te.")
    w("")
    w("| Kitap | Görünen kayıt | Olası gerçek hata | Olası yanlış alarm | Belirsiz | Ön doğruluk (gerçek / (gerçek+yanlış)) |")
    w("|---|---|---|---|---|---|")
    for kod, k in KITAPLAR:
        d = tum[k]
        c = d["karar"]
        w(f"| {kod} | {len(d['deg'])} | {c[od.GERCEK]} | {c[od.YANLIS]} | {c[od.BELIRSIZ]} | {yuzde(c[od.GERCEK], c[od.GERCEK] + c[od.YANLIS])} |")
    w("")
    w("(Karar sayıları kayıt düzeyindedir; aynı sözcüğün tekrarları ayrı sayılır. Benzersiz (a) düzeyinde: " + "; ".join(
        f"{tum[k]['kod']} {tum[k]['karar_tekil'][od.GERCEK]}/{tum[k]['karar_tekil'][od.YANLIS]}/{tum[k]['karar_tekil'][od.BELIRSIZ]}" for _, k in KITAPLAR) + " (gerçek/yanlış/belirsiz).)")
    w("")
    w("### Yanlış alarmların nedene göre gruplanması (kayıt sayısı)")
    w("")
    w("| Neden | K1 | K2 | K3 |")
    w("|---|---|---|---|")
    for g, ad in od.GRUPLAR.items():
        v = [tum[k]["gruplar"].get(g, 0) for _, k in KITAPLAR]
        if any(v):
            w(f"| {ad} | " + " | ".join(map(str, v)) + " |")
    w("")
    w("**Kitaplara göre başlıca bulgular:**")
    w("")
    w("- **K1 (kimya11):** gerçek hata adayları basılı metinde de yanlış yazılmış (tedariğinin, şartarda, derşiminin, illişkin, çözleltisi, nörtalleşme, açıklanalabilir, cavaplayınız…) ve noktalama (virgül öncesi boşluk). Yanlış alarmların çoğu kimya terimi/bileşik adı (apolar, spatül, kloratın, taurin, siklohekzan…), formül/indis artığı («ki :», «derişimi .») ve pH ile başlayan cümlede «küçük harfle cümle».")
    w("- **K2 (edebiyat12):** «bilinmeyen kelime»nin ezici çoğunluğu alıntı metin dili (eski imla -meğe/-mağa, Osmanlıca, halk ağzı, Orhun yazıtı transkripsiyonu s.246-253); sözlükçe maddeleri («kadim : …») yüzünden noktalama ve küçük harfle cümle; şık satırlarında «nokta eksik»; boşluk doldurma çizgisi yüzünden «noktalama öncesi boşluk». Gerçek adaylar az: «herşey» (basılı sayfada bitişik; alıntıda özgün yazım olabilir), «söyleyebillirsiniz», «çoşkulu»; «büğünkü» (yazarın özgün yazımı olabilir) belirsiz.")
    w("- **K3 (ingilizce9):** 29 bulgunun 28'i yanlış alarm: tireyle bölünmüş sözcüklerin birleşmesi («yes-no» → yesno), büyük başlangıç harfi («School» → chool, görüntüyle doğrulandı), geçerli İngilizce sözcükler sözlükte yok (vlogger, smartphones, technoparks…). Tek olası gerçek hata s.40 «owoa» (fonetik tablo).")
    w("")
    w("### Sayfa görüntüsüyle kontrol edilen bulgular")
    w("")
    w("Kontrol edilenler (kitap, sayfa, bulgu): " + "; ".join(sorted(f"{ {'kimya11': 'K1', 'edebiyat12': 'K2', 'ingilizce9': 'K3'}[a] } s.{b} «{c}»" for a, b, c in od.SAYFA_GORUNTUSUYLA)) + ".")
    w("")
    w("## 8. Örnek sayfa görüntüleri (`ornek_sayfalar/`)")
    w("")
    w("Her kitap için kırmızı kutulu sayfa görüntüleri (bulgunun paragrafı kırmızı çerçeveli, sorunlu sözcük vurgulu). K3'te yalnızca 1 olası gerçek hata bulunduğundan 5 değil 1 görüntü var.")
    w("")
    for k, liste in secilenler.items():
        for ad, s, mt, tr in liste:
            w(f"- `{ad}` — {tum[k]['kod']} s.{s} «{mt}» ({'olası gerçek hata' if tr == 'gercek' else 'olası yanlış alarm'})")
    w("")
    w("## 9. Birim testleri")
    w("")
    w(f"- Toplam **{test_n}** test; sonuç: **{'tümü geçti (başarı oranı %100)' if test_ok else 'başarısız test var'}**; süre {sayi(float(test_s)) if test_s != '?' else test_s} sn. Testler `unittest` ile yazılır; her modülün testi kendi dosyasındadır (`tests/`). Bu çalıştırmada yeni eklenenler: `sayfa_bulgulari` ve «Kitap seç» modu testleri.")
    w("")
    w("## 10. Yapay hata testi (yapay hata duyarlılığı)")
    w("")
    w(f"Yöntem: fen5, sosyalbilgiler5 ve turkce5'in çıkarılmış paragraflarının **kopyasına** sabit tohumla (2026) bilinen yerlere yapay hata yerleştirilir; sistem özgün ve değiştirilmiş metinde çalışır. Bu bir **duyarlılık (yerleştirilen hatanın bulunma oranı)** ölçümüdür; gerçek hataların recall'u değildir (gerçek hata dağılımı bilinmiyor). Ölçüm tarihi {deg.get('tarih')}, `python -m dkds degerlendir`.")
    w("")
    w("| Kriter | Hata türü | Yerleştirilen | Bulunan | Görünür | Yapay hata duyarlılığı | Görünür oran |")
    w("|---|---|---|---|---|---|---|")
    for r in deg["ozet"]:
        if r["hata_mi"]:
            w(f"| {r['kriter']} | {r['tur']} | {r['yerlestirilen']} | {r['bulunan']} | {r['gorunur']} | {yuzde(r['duyarlilik'], 1, 0)} | {yuzde(r['gorunur_oran'], 1, 0)} |")
    toplam_y = sum(r['yerlestirilen'] for r in deg['ozet'] if r['hata_mi'])
    toplam_b = sum(r['bulunan'] for r in deg['ozet'] if r['hata_mi'])
    tol = [r for r in deg["ozet"] if not r["hata_mi"]]
    w("")
    w(f"Toplam: {toplam_y} yerleştirilen hatanın {toplam_b}'i bulundu ({yuzde(toplam_b, toplam_y)}). Yanlış alarm (değiştirilmiş metinde çıkıp özgünde olmayan, hiçbir yerleştirmeye denk gelmeyen bulgu): " +
      ", ".join(f"{r['kriter']} {r['yanlis_alarm']} (özgün bulgu {r['ozgun_bulgu']})" for r in deg["yanlis_alarm"]) +
      (f". Tolerans içi değişikliklerden gelen bulgu: {sum(r['bulunan'] for r in tol)}" if tol else "") + ".")
    w("")
    w("Sınırlar: yapay hatalar gerçek hata dağılımını temsil etmez; en çok kaçan türler kelime tekrarı (ikilemelerle ayırt edilemediği için bilinçli) ve okunabilirlikte çıkarım şüphesi/komşu birleşmesi; ayrıntı `CLAUDE.md` «Değerlendirme» bölümündedir. Kitap içi tutarlılık yerleştirmesinde cümle kitaptaki bir cümlenin kopyası olduğundan gerçek çelişkilerde duyarlılık daha düşük olabilir.")
    w("")
    w("## 11. Gerçek kitaplarda doğrulama (elle işaretlenmiş 100 bulgu)")
    w("")
    g = sonuc["genel"]
    w(f"Sekiz kitaptan (fen3, fen5, fen7, biyoloji9, sosyalbilgiler5, turkce5, matematik5, ingilizce5; ingilizce5'te görünen bulgu olmadığından örnekleme {len(kitaplar8)} kitap girdi: {', '.join(kitaplar8)}) varsayılan süzgeçte görünen bulgularından tohum 2026 ile tabakalı örneklem; bulgular PDF'in basılı sayfasıyla karşılaştırılarak elle işaretlendi (`cikti/dogrulama.json`, bu dosya üretim sırasında yalnızca okundu). Örneklem {sonuc['ornek']} bulgu, işaretlenen {sonuc['incelenen']}. Doğruluk (precision) = Gerçek / (Gerçek + Yanlış); «Emin değilim» paydaya girmez; aralıklar %95 Wilson.")
    w("")
    w("| Küme | Gerçek | Yanlış | Emin değilim | Doğruluk | %95 Wilson aralığı |")
    w("|---|---|---|---|---|---|")

    def drow(ad, s):
        o = yuzde(s["oran"], 1, 1) if s["oran"] is not None else "-"
        w(f"| {ad} | {s['gercek']} | {s['yanlis']} | {s['emin_degil']} | {o} | %{100 * s['alt']:.0f} – %{100 * s['ust']:.0f} |".replace(".", ","))

    drow("Genel", sonuc["genel"])
    drow("Önerili katman («bilinmeyen kelime», öneri var)", sonuc["katman"][panel.KATMAN_ONERILI])
    drow("İnceleme katmanı («bilinmeyen kelime», öneri yok)", sonuc["katman"][panel.KATMAN_INCELEME])
    drow("Öneri sunulan yazım bulguları", sonuc["oneri_var"])
    for kr, s in sonuc["kriter"].items():
        drow(f"Kriter: {panel.KRITER_ADLARI.get(kr, kr)}", s)
    w("")
    w("Yorum: genel doğruluk düşük (çoğu yanlış alarm «bilinmeyen kelime»den: Latince/alan terimleri, özel adlar, şekil etiketleri); önerili katman inceleme katmanından belirgin daha isabetli ama aralıklar geniştir (örneklem küçük; tutarlılıkta tek bulgu). Örneklem yazım ağırlıklıdır ve K1–K3'ü içermez.")
    w("")
    w("## 12. Notlar ve sınırlar")
    w("")
    w("- K1–K3 ölçümleri `veri/kimya11.pdf`, `veri/edebiyat12.pdf`, `veri/ingilizce9.pdf` dosyalarıyla yapıldı; PDF'ler git'e eklenmez. Aynı kitapların kullanıcı tarafından panelden yüklenmiş eski kayıtları `cikti/` içinde ayrıca duruyor (silinmedi); tablolardaki sayılar yeni kayıtlardandır.")
    w(f"- Ön değerlendirme tek kişinin (geliştirici + yapay zekâ) hızlı incelemesidir; basılı sayfa karşılaştırması yalnızca işaretli {len(od.SAYFA_GORUNTUSUYLA)} bulguda yapıldı. Kalan kararlar için bağlam cümlesi okundu ama sayfa görüntüsü tek tek açılmadı; özellikle K2 «bilinmeyen kelime» (267) kararlarının çoğu alıntı/eski imla varsayımına dayanır.")
    w("- K1 ve K2'de kitap künyesindeki yayıncı/baskı bilgisi PDF'ten okunmuştur; K1 taslak baskıdır (matbaa adı boş).")
    w("- K3'te Türkçe kriterler çalışmadığı için «Bilişsel yük», «Diğer» kategorileri 0'dır; bu eksiklik değil tasarım kararıdır (İngilizce kitaba Türkçe Ateşman formülü uygulanmaz).")
    w("- Bu sürümde Bilimsel içerik, Pedagojik uygunluk ve Bağlantılar kontrolleri yoktur («-»).")
    w("")
    w("## 13. Dosyalar")
    w("")
    w("- `bulgular_3kitap.xlsx`: K1, K2, K3 sayfaları; tüm bulgular (gizliler dahil), sütunlar: Kitap kodu, Sayfa, Paragraf, Ana kategori, Bulgu türü, Katman, Sorunlu metin, Bağlam, Açıklama, Öneri, Güven, Görünür mü, Yinelenen mi, Ön değerlendirme, Gerekçe (+ Yanlış alarm nedeni, Durum).")
    w("- `ozet_3kitap.xlsx`: sonuç tablosu (Y4 sütunları), performans, ana kategori, bulgu türleri, yanlış alarm nedenleri, doğrulama, yapay hata testi.")
    w("- `on_degerlendirme.json`: görünen 497 kayıt için karar + gerekçe + durum.")
    w("- `ornek_sayfalar/`: kırmızı kutulu sayfa görüntüleri; `ekran/`: panel ekran görüntüleri.")
    w("- Komut: `python -m dkds sayfa_bulgulari <kitap> <sayfa listesi>` (ör. `python -m dkds sayfa_bulgulari kimya11 46 113 200-204`) belirtilen sayfalardaki tüm bulguları (gizliler dahil, görünür/gizli işaretli) listeler.")
    (HEDEF / "karsilastirma_verisi.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("tamam", {k: (d["gorunur"], d["tek_a"], d["tek_b"], dict(d["kat_say"])) for k, d in tum.items()})


PARAMETRELER = [
    ("BILINMEYEN_GUVEN", "0,5", "dkds/analiz/yazim.py", "Sözlükte bulunmayan kelimenin varsayılan güveni; varsayılan panel süzgeci de 0,5 olduğundan görünür"),
    ("KESIN_GUVEN", "0,9", "dkds/analiz/yazim.py", "Kural tabanlı kesin hatalar (bağlaç tekrarı, boşluk kuralları) için yüksek güven"),
    ("ALAN_TERIMI_EN_AZ_GECIS", "3", "dkds/analiz/yazim.py", "Kitapta ≥ 3 kez geçen bilinmeyen kelime alan terimi sayılır (ökaryot 28 kez); 1-2 kez geçen gerçek hata olabilir"),
    ("ALAN_TERIMI_GUVEN", "0,3", "dkds/analiz/yazim.py", "Alan terimi adayının güveni; varsayılan süzgeçte gizlenir (sabit 0,55 eşik gerçek hataları da gizlediği için bırakıldı)"),
    ("KOK_ONEKI_UZUNLUGU", "6", "dkds/analiz/yazim.py", "Terim sayımı kök ailesi başınadır: ortak ilk 6 harf (ökaryot/ökaryotik)"),
    ("LISTE_EN_AZ_OGE / LISTE_DIGER_OGE_ORANI", "3 / 0,5", "dkds/analiz/yazim.py", "Terim kanıtı D: virgüllü listede öğelerin ≥ %50'si bilinmeyense terim listesi sayılır"),
    ("KISA_ETIKET_EN_FAZLA_KELIME", "4", "dkds/analiz/yazim.py", "≤ 4 kelimelik paragrafta «?» / «!» öncesi boşluk bulgu değil (harita/tablo etiketi: «Elâzığ !»)"),
    ("ETIKET_EN_FAZLA_KELIME", "4", "dkds/analiz/yazim.py", "«Cümle :» gibi iki nokta etiketi: iki noktadan önce en çok 4 kelime"),
    ("KUCUK_HARF_SAYFA_ESIGI", "3", "dkds/analiz/yazim.py", "Aynı sayfada ≥ 3 «küçük harfle cümle» bulgusu varsa (oyun/diyalog/sözlükçe sayfası) hepsi bulgu değil"),
    ("NOKTA_EKSIK_GUVEN", "0,7", "dkds/analiz/yazim.py", "«-mıştır/-maktadır + büyük harfli kelime» kuralı kesin değil; orta-yüksek güven"),
    ("KARAKTER_KAYBI_GUVEN / BAGLAM", "0,3 / 0,2", "dkds/analiz/yazim.py", "ş/ğ → s/g kaybı yazı tipi artığıdır (çıkarım sorunu); varsayılan süzgeçte gizli"),
    ("YUKLEM_TEKRARI_GUVEN", "0,8", "dkds/analiz/yazim.py", "Yüklem ekli sözcük tekrarı (ikilemeler bu ekleri taşımaz); altı kitapta 0 yanlış alarm"),
    ("YUKLEM_EN_AZ_HARF / KOK", "5 / 3", "dkds/analiz/yazim.py", "«adı», «kedi» gibi kısa sözcükler yüklem eki taşıyor sanılmasın; «çıtır çıtır» yanlış alarmı"),
    ("KAPAK_SAYFASI / KAPAK_EN_AZ_KITAP_SAYFASI", "2 / 10", "dkds/analiz/yazim.py", "10 sayfadan uzun kitapta 1-2. sayfa (süslü başlık harfleri) yazımda denetlenmez"),
    ("KUNYE_EN_AZ", "3", "dkds/analiz/yazim.py", "≥ 3 yazar-yıl künyeli sayfa kaynakça sayılır, yazım denetimi dışı"),
    ("EN_FAZLA_DEGISIKLIK", "3", "dkds/analiz/yazim.py", "Düzeltme önerisi için en çok 3 harf işlemi aranır (hız)"),
    ("EN_KISA_KELIME / BASKIN_KAT", "4 / 3", "dkds/analiz/oneri.py", "4 harften kısa kelimeye öneri üretilmez; birden çok adayda kitapta ≥ 3 kat sık geçen seçilir"),
    ("INCELENEN_TURLER (yazım)", "govde, soru, liste", "dkds/analiz/yazim.py", "Başlık/etiket paragrafları denetlenmez (harita etiketleri, kutu başlıkları)"),
    ("VARSAYILAN_EN_DUSUK_GUVEN", "0,5", "dkds/panel.py", "Varsayılan görünürlük sınırı (≥ dahil); tutarlılık eşikten muaf (Çatalhöyük güveni 0,45)"),
    ("EN_AZ_KELIME (okunabilirlik birimi)", "40", "dkds/analiz/okunabilirlik.py", "40 kelimeden kısa paragraflar komşu gövde paragraflarıyla birleştirilir; kısa metinde formüller güvenilmez"),
    ("Referans sınırı (%10 dilimi)", "sınıfa göre (9. sınıf: Ateşman %10 = 23,4)", "dkds/analiz/referans.json", "Birimin Ateşman puanı kendi sınıfındaki referans dağılımın %10 diliminin altındaysa bulgu; sabit eşik fen5'te birimlerin %88'ini işaretliyordu"),
    ("OLCUM_SURUMU", "7", "dkds/analiz/okunabilirlik.py", "Ölçüm kuralları değişince artar ve referans yeniden üretilir (test uyuşmazlığı yakalar)"),
    ("ISARETSIZ_EN_AZ_KELIME", "4", "dkds/analiz/okunabilirlik.py", "Cümle sonu işareti olmayan ≥ 4 kelimelik paragraf ölçüme girmez (kavram listesi, tablo hücresi)"),
    ("TEKRAR_EN_AZ_KELIME / NEGATİF", "10 / 12", "dkds/analiz/okunabilirlik.py", "Aynı kelime dizisi iki kez geçerse çıkarım şüphesi (kopya metin katmanı); 6-8 kelimede gerçek şablon cümleler yakalanıyordu; negatif Ateşman'da 12"),
    ("SOZLUK_EN_AZ_MADDE / FORM_EN_AZ_ALAN", "3 / 3", "dkds/analiz/okunabilirlik.py", "Sözlükçe ve künye paragrafları ölçüm dışı"),
    ("AD_LISTESI_ORANI / EN_AZ_KELIME", "0,75 / 12", "dkds/analiz/okunabilirlik.py", "≥ 12 kelime ve %75'i büyük harfli ise ad listesi (0,6 özel isim yoğun düzyazıyı da atlıyordu)"),
    ("SORUNLU_METIN_EN_FAZLA", "240", "dkds/analiz/okunabilirlik.py", "Bulguda gösterilen en çok karakter"),
    ("GORELI_TOLERANS", "0,01 (%1)", "dkds/analiz/sayilar.py", "Sayısal olgularda 384.000 ~ 384.400 yuvarlama farkı çelişki değil"),
    ("REFERANS_YILI", "2000", "dkds/analiz/tutarlilik.py", "Kitabın kendi sayma kuralı («2000'li yıllarda olduğumuz düşünüldüğünde»)"),
    ("VARLIK_EN_FAZLA_UZAKLIK", "80 karakter", "dkds/analiz/tutarlilik.py", "Olgunun varlığı aynı cümledeki en yakın özel isim"),
    ("EN_AZ_BAGLAM_BENZERLIGI", "0,1 (Jaccard)", "dkds/analiz/tutarlilik.py", "Aynı nicelik sayılmak için bağlam sözcükleri benzerliği; varlıksızda 0,25 ve ≥ 2 ortak kök"),
    ("YONERGE_EN_COK_KELIME / BLOK_BITIREN_KELIME", "40 / 30", "dkds/analiz/tutarlilik.py", "Alıştırma yönergesi ≤ 40 kelime; > 30 kelimelik gövde paragrafı anlatımdır, alıştırma bloğu biter"),
    ("ANAFORA_GERI_CUMLE", "2", "dkds/analiz/tutarlilik.py", "Zamirle başlayan cümlede varlık en çok 2 önceki cümleden alınır"),
    ("VARLIK_KAYNAGI_CARPANI", "cümle 1,0 / çoğul 0,9 / önceki 0,8", "dkds/analiz/tutarlilik.py", "Varlığın nereden geldiğine göre bulgu güveni çarpılır"),
    ("KITAP_EN_ESIGI", "0,03 (%3)", "dkds/analiz/dil.py", "Paragrafların < %3'ü İngilizceyse dil ayrımı yapılmaz (Türkçe kitaplar etkilenmez)"),
    ("EN_AZ_KELIME / EN_AZ_ISLEV / EN_ISLEV_ORANI (dil)", "4 / 2 / 0,20", "dkds/analiz/dil.py", "< 4 kelimelik birim dili belirsiz; İngilizce için ≥ 2 işlev sözcüğü ve ≥ %20 oranı"),
    ("SAYFA_COGUNLUGU / KITAP_BASKIN_ORANI", "0,7 / 0,4", "dkds/analiz/dil.py", "Sayfanın kesin paragraflarının ≥ %70'i İngilizceyse sayfa İngilizce; kitapta ≥ %40 ise dili belirsiz birim İngilizce"),
    ("GUVEN (İngilizce yazım)", "0,6", "dkds/analiz/ingilizce_yazim.py", "pyspellchecker sözlüğü sınırlı: Türkçe «bilinmeyen kelime»den biraz yüksek güven"),
    ("EN_AZ_UZUNLUK / ATLAMA_GECIS (İngilizce)", "4 / 3", "dkds/analiz/ingilizce_yazim.py", "< 4 harfli ve kitapta ≥ 3 kez geçen sözcük atlanır; büyük harfli sözcük özel ad/kısaltma"),
    ("ANAGRAM_ESIGI / YONERGE_EN_FAZLA_KELIME", "3 / 30", "dkds/analiz/ingilizce_yazim.py", "Alıştırma filtresi: karışık harf ve «correct the mistakes» yönergesi altındaki paragraflar denetlenmez"),
    ("SATIR_BENZERLIGI / BLOK_BENZERLIGI / KUTU_ORTUSMESI", "0,85 / 0,8 / 0,7", "dkds/duzen.py", "Kopya metin katmanı temizliği: art arda benzer satırlar ve aynı yerdeki benzer bloklar tek sayılır"),
    ("TARANMIS_ESIK", "30 karakter", "dkds/cikarim.py", "Sayfada < 30 karakter ve görsel varsa taranmış sayfa (okunamayan)"),
]

if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "(commit)")
