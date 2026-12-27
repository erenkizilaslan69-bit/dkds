"""Alıntı katmanı ölçümü (v2). `cikti/dogrulama_3kitap.json` YALNIZCA OKUNUR. Kullanım (proje kökünden):
python rapor/alinti_olcum/olcum.py [--yz sonuc_yz.json]"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from dkds import alinti, dogrulama, panel  # noqa: E402

CIKTI = KOK / "cikti"


def yukle(kitap):
    kay = json.loads((CIKTI / f"{kitap}_bulgular.json").read_text(encoding="utf-8"))
    par = json.loads((CIKTI / f"{kitap}_meydan.json").read_text(encoding="utf-8"))["paragraflar"]
    return kay, par


def kitaplar():
    return sorted(p.name[: -len("_bulgular.json")] for p in CIKTI.glob("*_bulgular.json"))


def gorunen_yazim(kay):
    return [b for b in kay["bulgular"] if b["kriter"] == "yazim" and panel.varsayilan_gorunur_mu(b)]


def edebiyat_isaretleri():
    d = json.loads((CIKTI / "dogrulama_3kitap.json").read_text(encoding="utf-8"))["isaretler"]  # yalnızca okuma
    sonuc = []
    for kimlik, v in d.items():
        if v["kitap"] != "edebiyat12":
            continue
        _, s, pa, kriter, tur, *w = kimlik.split("|")
        sonuc.append({"id": kimlik, "sayfa": int(s), "paragraf": int(pa), "kriter": kriter, "tur": tur, "metin": "|".join(w), "karar": v["karar"]})
    return sonuc


def alinti_bulgulari(kitap, ek=None):
    """(kayıt, uygulanmış bulgular): kural katmanı (+ isteğe bağlı ek alıntı paragrafları, ör. yapay zekâ)."""
    kay, par = yukle(kitap)
    a = alinti.alinti_paragraflari(par, kay["bulgular"])
    for k, n in (ek or {}).items():
        a.setdefault(k, []).extend(x for x in n if x not in a.get(k, []))
    return kay, alinti.kayda_uygula(kay["bulgular"], a, par)


def karar_tablosu(isaretler, alinti_kumesi):
    """Yazım işaretleri için: karar × (alıntı tanındı / tanınmadı)."""
    t = defaultdict(lambda: [0, 0])
    for i in isaretler:
        if i["kriter"] != "yazim":
            continue
        t[i["karar"]][0 if (i["sayfa"], i["paragraf"]) in alinti_kumesi else 1] += 1
    return dict(t)


if __name__ == "__main__":
    kay, par = yukle("edebiyat12")
    a = alinti.alinti_paragraflari(par, kay["bulgular"])
    isr = edebiyat_isaretleri()
    print("kural:", karar_tablosu(isr, set(a)))
    for i in isr:
        if i["kriter"] == "yazim":
            print(i["karar"], "ALINTI" if (i["sayfa"], i["paragraf"]) in a else "-     ", i["sayfa"], i["paragraf"], i["tur"], i["metin"][:25], a.get((i["sayfa"], i["paragraf"])))
    y = gorunen_yazim(kay)
    print("görünür yazım:", len(y), "alıntı:", sum((b["sayfa"], b["paragraf"]) in a for b in y))


def isaret_tablosu(ub, isr):
    """Yazım işaretleri × (alıntı katmanında / değil) ve ayrıntı listesi."""
    idx = defaultdict(list)
    for b in ub:
        idx[(b["sayfa"], b["paragraf"], b["tur"], b["sorunlu_metin"])].append(b)
    t = defaultdict(lambda: [0, 0])
    ayr = []
    for i in isr:
        if i["kriter"] != "yazim":
            continue
        b = idx.get((i["sayfa"], i["paragraf"], i["tur"], i["metin"]))
        f = bool(b and b[0].get("alinti"))
        t[i["karar"]][0 if f else 1] += 1
        ayr.append((i["karar"], f, i["sayfa"], i["paragraf"], i["tur"], i["metin"][:22], b[0].get("alinti") if b else None))
    return dict(t), ayr
