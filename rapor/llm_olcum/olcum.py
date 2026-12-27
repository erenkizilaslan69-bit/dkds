"""Yerel LLM (Ollama) ölçümü. `cikti/dogrulama.json` YALNIZCA OKUNUR. Kullanım (proje kökünden):
python rapor/llm_olcum/olcum.py <sonuc.json> [onbellek.json]"""
import json
import random
import re
import statistics
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from dkds import degerlendirme as d, dogrulama, llm, meydan_okuma, panel  # noqa: E402
from dkds.analiz.morfoloji import Morfoloji  # noqa: E402

CIKTI = KOK / "cikti"
KITAPLAR = ("fen5", "sosyalbilgiler5", "turkce5")
TOHUM = 2026


def yukle(kitap):
    kay = json.loads((CIKTI / f"{kitap}_bulgular.json").read_text(encoding="utf-8"))
    par, _ = meydan_okuma.paragraflari_oku(kitap, KOK / "veri" / f"{kitap}.pdf", CIKTI)
    return kay, par


def dogrulama_karsilastirma(onbellek):
    isaretler = dogrulama.isaretleri_oku(CIKTI / "dogrulama.json")  # yalnızca okuma
    idler = dogrulama.ornek_kimlikleri_oku(CIKTI / "dogrulama.json")
    kitaplar = sorted({i.split("|")[0] for i in list(isaretler) + idler})
    kayitlar = {k: json.loads((CIKTI / f"{k}_bulgular.json").read_text(encoding="utf-8")) for k in kitaplar
                if (CIKTI / f"{k}_bulgular.json").exists()}
    gorunen = dogrulama.gorunen_bulgular(kayitlar)
    metinler = {k: dogrulama.paragraf_metinleri(CIKTI, k) for k in kayitlar}
    satirlar = []
    for kimlik, i in isaretler.items():
        oge = gorunen.get(kimlik)
        if not oge or oge["bulgu"]["tur"] != "bilinmeyen_kelime":
            continue
        b = oge["bulgu"]
        baglam = dogrulama.baglam_cumlesi(metinler[oge["kitap"]].get((b["sayfa"], b["paragraf"])), b["sorunlu_metin"], 400) or b["sorunlu_metin"]
        g, sure = llm.sure_olc(llm.kelime_gorusu, b["sorunlu_metin"], baglam, onbellek)
        satirlar.append({"kitap": oge["kitap"], "sayfa": b["sayfa"], "kelime": b["sorunlu_metin"], "oneri": b.get("oneri"),
                         "katman": panel.KATMAN_KISA[panel.katman(b)], "kullanici": i["karar"], "llm": g, "sure": sure,
                         "baglam": baglam})
    return satirlar


def hatasiz_paragraflar(adet=30):
    havuz = []
    for k in KITAPLAR:
        kay, par = yukle(k)
        bulgulu = {(b["sayfa"], b["paragraf"]) for b in kay["bulgular"]}
        for p in par:
            n = len(p.metin.split())
            if p.tur == "govde" and 25 <= n <= 110 and (p.sayfa, p.paragraf) not in bulgulu and p.sayfa > 8:
                havuz.append((k, p))
    rng = random.Random(TOHUM)
    secilen = []
    for k in KITAPLAR:
        sec = [x for x in havuz if x[0] == k]
        secilen += rng.sample(sec, adet // len(KITAPLAR))
    return secilen


def hatasiz_olc(onbellek):
    sonuc = []
    for k, p in hatasiz_paragraflar():
        h, sure = llm.sure_olc(llm.hata_ara, p.metin, onbellek)
        sonuc.append({"kitap": k, "sayfa": p.sayfa, "paragraf": p.paragraf, "metin": p.metin, "hatalar": h, "sure": sure})
    return sonuc


def gecerli_kelime_hatalari(onbellek, adet=20):
    morf = Morfoloji()
    rng = random.Random(TOHUM)
    havuz = []
    for k in KITAPLAR:
        kay, par = yukle(k)
        bulgulu = {(b["sayfa"], b["paragraf"]) for b in kay["bulgular"]}
        havuz += [(k, p) for p in par if p.tur == "govde" and 25 <= len(p.metin.split()) <= 110 and (p.sayfa, p.paragraf) not in bulgulu and p.sayfa > 8]
    rng.shuffle(havuz)
    sonuc, turler = [], ["harf_silme", "harf_degistirme", "harf_yer_degistirme"]
    for k, p in havuz:
        if len(sonuc) >= adet:
            break
        tur = turler[len(sonuc) % 3]
        for _ in range(30):  # geçerli kelimeye dönüşen bir yerleştirme bulana kadar dene
            y = d.yazim_hatasi_yerlestir(p.metin, tur, rng, morf.gecerli_mi)
            if y and "geçerli kelime oldu" in y[3]:
                break
        else:
            continue
        yeni, once, sonra, _n = y
        h, sure = llm.sure_olc(llm.hata_ara, yeni, onbellek)
        bulundu = bool(h) and any(x["kelime"].lower() == sonra.lower() for x in h)
        dogru_oneri = bulundu and any(x["kelime"].lower() == sonra.lower() and x["dogrusu"].lower() == once.lower() for x in h)
        sonuc.append({"kitap": k, "sayfa": p.sayfa, "tur": tur, "once": once, "sonra": sonra, "bulundu": bulundu,
                      "dogru_oneri": dogru_oneri, "hatalar": h, "sure": sure})
    return sonuc


def ay_paragrafi(onbellek):
    kay, par = yukle("fen5")
    p = next(p for p in par if "saptanmıştır" in p.metin)
    metin = p.metin.replace("saptanmıştır", "saplanmıştır", 1)
    ilk, s1 = llm.sure_olc(llm.hata_ara, metin, onbellek)
    return {"sayfa": p.sayfa, "metin": metin, "hatalar": ilk, "sure_ilk": s1}


if __name__ == "__main__":
    cikis = Path(sys.argv[1])
    onbellek = llm.Onbellek(Path(sys.argv[2]) if len(sys.argv) > 2 else None)
    ok, mesaj = llm.durum()
    print(ok, mesaj)
    if not ok:
        sys.exit(1)
    sonuc = {}
    t = time.perf_counter()
    llm.kelime_gorusu("deneme", "Bu bir deneme cümlesidir.", None)  # model yükleme (süre ölçümüne girmez)
    sonuc["isinma_sn"] = time.perf_counter() - t
    for ad, f in (("ay", ay_paragrafi), ("dogrulama", dogrulama_karsilastirma), ("hatasiz", hatasiz_olc), ("gecerli", gecerli_kelime_hatalari)):
        t = time.perf_counter()
        sonuc[ad] = f(onbellek)
        print(ad, "bitti", round(time.perf_counter() - t, 1), "sn", flush=True)
        cikis.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
