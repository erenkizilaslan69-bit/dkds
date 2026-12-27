"""Alıntı katmanı: yapay zekâ adımı ölçümü. Kelime görüşü modeliyle (varsayılan gemma2:9b) bilinmeyen kelime içeren paragraflara sorar.
Kullanım: python rapor/alinti_olcum/yz_olcum.py <sonuc.json> <onbellek.json>   (cikti/dogrulama*.json yalnızca okunur)"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import olcum  # noqa: E402
from dkds import llm  # noqa: E402


def sorulacaklar():
    """{(kitap, sayfa, paragraf): (metin, [kelimeler], kural_alinti_mi)}: görünür bilinmeyen kelime içeren paragraflar + edebiyat12 işaretli paragraflar."""
    sonuc = {}
    for k in olcum.kitaplar():
        kay, par = olcum.yukle(k)
        idx = {(p["sayfa"], p["paragraf"]): p for p in par}
        kural = olcum.alinti.alinti_paragraflari(par, kay["bulgular"])
        kel = {}
        for b in kay["bulgular"]:
            if b["kriter"] == "yazim" and olcum.panel.varsayilan_gorunur_mu(b) and b["tur"] == "bilinmeyen_kelime":
                kel.setdefault((b["sayfa"], b["paragraf"]), []).append(b["sorunlu_metin"])
        if k == "edebiyat12":
            for i in olcum.edebiyat_isaretleri():
                if i["kriter"] == "yazim":
                    kel.setdefault((i["sayfa"], i["paragraf"]), [])
                    if i["tur"] == "bilinmeyen_kelime":
                        kel[(i["sayfa"], i["paragraf"])].append(i["metin"])
        for (s, pa), w in kel.items():
            p = idx.get((s, pa))
            if p:
                sonuc[(k, s, pa)] = (p["metin"], sorted(set(w)), (s, pa) in kural)
    return sonuc


if __name__ == "__main__":
    cikis = Path(sys.argv[1])
    onb = llm.Onbellek(Path(sys.argv[2]))
    ok, mesaj = llm.durum()
    print(ok, mesaj, flush=True)
    soru = sorulacaklar()
    print(len(soru), "paragraf", flush=True)
    sonuc = {}
    t0 = time.perf_counter()
    for n, ((k, s, pa), (metin, kel, kural)) in enumerate(sorted(soru.items()), 1):
        g, sure = llm.sure_olc(llm.paragraf_alinti_mi, metin, kel, onb)
        sonuc[f"{k}|{s}|{pa}"] = {"yz": None if g is None else g["alinti"], "aciklama": None if g is None else g["aciklama"],
                                  "sure": sure, "kural": kural}
        if n % 20 == 0:
            cikis.write_text(json.dumps(sonuc, ensure_ascii=False), encoding="utf-8")
            print(n, round(time.perf_counter() - t0), "sn", flush=True)
    cikis.write_text(json.dumps(sonuc, ensure_ascii=False), encoding="utf-8")
    print("bitti", round(time.perf_counter() - t0), "sn")
