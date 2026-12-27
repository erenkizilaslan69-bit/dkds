"""Hızlı deney: yalnızca Ay + hatasız 30 + geçerli-kelime 20 (olcum.py işlevleriyle)."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import olcum
from dkds import llm
o = llm.Onbellek(Path(sys.argv[2]) if len(sys.argv) > 2 else None)
llm.kelime_gorusu("deneme", "Bu bir deneme.", None)
r = {"isinma_sn": 0.0}
for ad, f in (("ay", olcum.ay_paragrafi), ("hatasiz", olcum.hatasiz_olc), ("gecerli", olcum.gecerli_kelime_hatalari)):
    t = time.perf_counter(); r[ad] = f(o); print(ad, round(time.perf_counter() - t, 1), flush=True)
Path(sys.argv[1]).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
h = r["hatasiz"]; g = r["gecerli"]
print("hatasiz paragraf yanlis alarm:", sum(bool(x["hatalar"]) for x in h), "/", len(h), "; toplam:", sum(len(x["hatalar"] or []) for x in h), "yanitsiz:", sum(x["hatalar"] is None for x in h))
print("gecerli bulundu:", sum(x["bulundu"] for x in g), "/", len(g), "dogru oneri:", sum(x["dogru_oneri"] for x in g))
print("ay:", r["ay"]["hatalar"], round(r["ay"]["sure_ilk"], 1))
for x in h:
    for e in x["hatalar"] or []: print(" FP", x["kitap"], x["sayfa"], e)
