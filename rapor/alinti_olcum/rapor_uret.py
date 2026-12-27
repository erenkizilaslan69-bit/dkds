"""Alıntı katmanı ölçüm raporu (sonuc.md). Kullanım: python rapor_uret.py <yz_sonuc.json> <cikis.md>
`cikti/dogrulama_3kitap.json` yalnızca okunur."""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import olcum  # noqa: E402
from dkds import alinti, llm  # noqa: E402

yz = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
cikis = Path(sys.argv[2])
out = []
w = out.append


def yz_kume(kitap):
    return {(int(k.split("|")[1]), int(k.split("|")[2])) for k, v in yz.items() if k.startswith(kitap + "|") and v["yz"]}


def pct(a, b):
    return f"{a}/{b} (%{100 * a / b:.0f})" if b else f"{a}/0"


# ---------------------------------------------------------------- K2 işaretleri
kay, par = olcum.yukle("edebiyat12")
isr = olcum.edebiyat_isaretleri()
yazim_isr = [i for i in isr if i["kriter"] == "yazim"]
n_ok = Counter(i["karar"] for i in isr)
yz_ed = yz_kume("edebiyat12")


def hesapla(ek=None, muaf=alinti.MUAF_TURLER, tirnak=True):
    a = alinti.alinti_paragraflari(par, kay["bulgular"])
    for k in (ek or {}):
        a.setdefault(k, []).append("yapay_zeka")
    ub = alinti.kayda_uygula(kay["bulgular"], a, par if tirnak else None, muaf)
    t, ayr = olcum.isaret_tablosu(ub, isr)
    return ub, t, ayr


ub_k, t_k, ayr_k = hesapla()
ub_kz, t_kz, ayr_kz = hesapla({k: 1 for k in yz_ed})
ub_z, t_z, _ = hesapla({k: 1 for k in yz_ed}, tirnak=True)
# yalnızca yapay zekâ (kural katmanı kapalı): kural paragraflarını boş bırak
def yalniz_yz():
    ub = alinti.kayda_uygula(kay["bulgular"], {k: ["yapay_zeka"] for k in yz_ed}, None)
    return olcum.isaret_tablosu(ub, isr)[0]
t_y = yalniz_yz()
_, t_muafsiz, _ = hesapla(muaf=())


def satir(ad, t):
    y, g = t.get("yanlis", [0, 0]), t.get("gercek", [0, 0])
    return f"| {ad} | {pct(y[0], sum(y))} | {pct(g[0], sum(g))} |"


w("## Alıntı / eski metin katmanı (v2) ölçümü\n")
w(f"edebiyat12 (K2): `dogrulama_3kitap.json` yalnızca okundu. {len(isr)} işaret: {dict(n_ok)}; bunların {len(yazim_isr)}'i YAZIM bulgusu "
  f"(katman yalnızca yazım bulgularına uygulanır; {len(isr) - len(yazim_isr)} okunabilirlik «sınıf üstü» işareti kapsam dışı).\n")
w("### 1. İşaretlerinle karşılaştırma (yazım bulguları)\n")
w("| Yöntem | Yanlış alarmdan alıntı olarak tanınan | Gerçek hatadan yanlışlıkla alıntı sayılan |")
w("|---|---|---|")
w(satir("Yalnızca kural katmanı", t_k))
w(satir("Yalnızca yapay zekâ (gemma2:9b)", t_y))
w(satir("Kural + yapay zekâ", t_kz))
w(satir("(Karşılaştırma) kural, `sik_yanlis` muafiyeti olmadan", t_muafsiz))
w("")
w("Tanınmayan yanlış alarmlar (kural + yapay zekâ), ve gerçek hata işaretlerinin durumu:\n")
for karar, f, s, pa, tur, mt, ned in ayr_kz:
    if karar == "gercek" or not f:
        w(f"- {karar} · {'ALINTI' if f else 'alıntı değil'} · s.{s} p{pa} {tur} «{mt}» {ned or ''}")
w("")

# ---------------------------------------------------------------- ön değerlendirme
onv = json.loads(Path(olcum.KOK / "rapor/karsilastirma/on_degerlendirme.json").read_text(encoding="utf-8"))["edebiyat12"]
ref = {(x["sayfa"], x["paragraf"], x["tur"], x["sorunlu_metin"]): x for x in onv}
idx = {(b["sayfa"], b["paragraf"], b["tur"], b["sorunlu_metin"]): b for b in ub_kz}
idx_k = {(b["sayfa"], b["paragraf"], b["tur"], b["sorunlu_metin"]): b for b in ub_k}
w("### 2. Geliştirici ön değerlendirmesiyle karşılaştırma (351 görünür bulgu; elle verilmiş tahmin, işaret değil)\n")
w("| Ön değerlendirme | bulgu | kural alıntı dedi | kural + yapay zekâ alıntı dedi |")
w("|---|---|---|---|")
gr = defaultdict(lambda: [0, 0, 0])
for k, x in ref.items():
    b = idx.get(k)
    ad = x["karar"] + (f" / {x['grup']}" if x["grup"] else "")
    gr[ad][0] += 1
    gr[ad][1] += bool(idx_k.get(k, {}).get("alinti"))
    gr[ad][2] += bool(b and b.get("alinti"))
for ad, (n, a, c) in sorted(gr.items()):
    w(f"| {ad} | {n} | {a} | {c} |")
w("")

# ---------------------------------------------------------------- diğer kitaplar
w("### 3. Diğer 10 kitapta alıntı katmanına geçen yazım bulguları (varsayılan süzgeçte görünen)\n")
w("| kitap | görünen yazım bulgusu | kural | kural + yapay zekâ | yapay zekânın işaretlediği paragraf / sorulan |")
w("|---|---|---|---|---|")
ornekler = []
for k in olcum.kitaplar():
    if k == "edebiyat12":
        continue
    kk, pp = olcum.yukle(k)
    kural = alinti.alinti_paragraflari(pp, kk["bulgular"])
    ek = yz_kume(k)
    ub = alinti.kayda_uygula(kk["bulgular"], {**kural, **{a: ["yapay_zeka"] for a in ek}}, pp)
    gor = [b for b in ub if b["kriter"] == "yazim" and olcum.panel.varsayilan_gorunur_mu(b)]
    sorulan = sum(1 for x in yz if x.startswith(k + "|"))
    nk = sum(1 for b in gor if (b["sayfa"], b["paragraf"]) in kural)
    nz = sum(1 for b in gor if b.get("alinti"))
    w(f"| {k} | {len(gor)} | {nk} | {nz} | {len(ek)} / {sorulan} |")
    idxp = {(x["sayfa"], x["paragraf"]): x for x in pp}
    for b in gor:
        if b.get("alinti"):
            ornekler.append((k, b, idxp[(b["sayfa"], b["paragraf"])]))
w("")
w("Yapay zekânın «alıntı» dediği paragraflardaki bulgular (hepsi; ders kitabının kendi metni mi diye elle bakılacak):\n")
for k, b, pr in ornekler:
    aciklama = yz.get(f"{k}|{b['sayfa']}|{b['paragraf']}", {}).get("aciklama", "")
    w(f"- {k} s.{b['sayfa']} p{b['paragraf']} [{pr['tur']}] «{b['sorunlu_metin'][:30]}» — {pr['metin'][:110]!r} — YZ: {aciklama[:90]}")
w("")

# ---------------------------------------------------------------- yapay zekâ süresi
sure = [v["sure"] for v in yz.values()]
if sure:
    import statistics
    w(f"### 4. Yapay zekâ adımı\n\n{len(yz)} paragraf soruldu; ortalama {statistics.mean(sure):.1f} sn, ortanca {statistics.median(sure):.1f} sn, en uzun {max(sure):.0f} sn.\n")
    # kural ↔ yz uyumu (edebiyat12)
    ed = {k: v for k, v in yz.items() if k.startswith("edebiyat12|")}
    uy = Counter((v["kural"], bool(v["yz"])) for v in ed.values())
    w(f"edebiyat12'de sorulan {len(ed)} paragraf: kural alıntı & YZ alıntı {uy[(True, True)]}, kural alıntı & YZ anlatım {uy[(True, False)]}, "
      f"kural alıntı değil & YZ alıntı {uy[(False, True)]}, ikisi de değil {uy[(False, False)]}.\n")
cikis.write_text("\n".join(out), encoding="utf-8")
print("\n".join(out))
