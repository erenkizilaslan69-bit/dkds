"""Model karşılaştırma tablosu. Kullanım: python karsilastir.py ad1=sonuc1.json ad2=sonuc2.json ..."""
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from dkds import dogrulama  # noqa: E402


def satir(r):
    kesin = [x for x in r["dogrulama"] if x["kullanici"] in (dogrulama.GERCEK, dogrulama.YANLIS)]
    hata = lambda x: bool(x["llm"] and x["llm"]["hata_mi"])
    G = [x for x in kesin if x["kullanici"] == dogrulama.GERCEK]
    Y = [x for x in kesin if x["kullanici"] == dogrulama.YANLIS]
    tp, tn = sum(hata(x) for x in G), sum(not hata(x) for x in Y)
    h, g = r["hatasiz"], r["gecerli"]
    fp = sum(bool(x["hatalar"]) for x in h)
    ay = r["ay"]["hatalar"] or []
    ay_ok = any(e["dogrusu"].lower() == "saptanmıştır" for e in ay)
    sureler = [x["sure"] for x in r["dogrulama"]] + [x["sure"] for x in h] + [x["sure"] for x in g]
    kel = [x["sure"] for x in r["dogrulama"]]
    par = [x["sure"] for x in h + g]
    yanitsiz = sum(x["llm"] is None for x in r["dogrulama"]) + sum(x["hatalar"] is None for x in h)
    return [f"{tp + tn}/{len(kesin)} (%{100 * (tp + tn) / len(kesin):.0f})", f"{tp}/{len(G)}", f"{tn}/{len(Y)}",
            f"{fp}/{len(h)} (%{100 * fp / len(h):.0f})", f"{sum(x['bulundu'] for x in g)}/{len(g)} (doğru düzeltme {sum(x['dogru_oneri'] for x in g)})",
            f"{'bulundu' if ay_ok else 'bulunamadı'} ({r['ay']['sure_ilk']:.1f} sn)" + ("" if ay_ok or not ay else f"; dediği: {ay[0]['kelime']}→{ay[0]['dogrusu']}"),
            f"{statistics.mean(kel):.1f} / {statistics.mean(par):.1f} sn", f"{statistics.median(sureler):.1f} / {max(sureler):.0f} sn", str(yanitsiz)]


ad = ["İşaretinle uyum (kesin karar)", "Gerçek hatayı «hata» sayan", "Elenen yanlış alarm", "Hatasız 30 paragrafta sahte hata",
      "Geçerli kelimeye dönüşen 20 hata", "Ay paragrafı", "Soru başına ortalama süre (kelime / paragraf)", "Soru başına ortanca / en uzun", "Yanıtsız soru"]
modeller = [a.split("=", 1) for a in sys.argv[1:]]
sat = {m: satir(json.loads(Path(y).read_text(encoding="utf-8"))) for m, y in modeller}
print("| Ölçüt | " + " | ".join(m for m, _ in modeller) + " |")
print("|---|" + "---|" * len(modeller))
for i, a in enumerate(ad):
    print(f"| {a} | " + " | ".join(sat[m][i] for m, _ in modeller) + " |")
