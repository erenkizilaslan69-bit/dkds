"""olcum.py çıktısından özet tablolar (karışıklık tablosu, gizleme senaryosu, süreler). Kullanım: python ozet.py <sonuc.json>"""
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from dkds import dogrulama  # noqa: E402


def wilson(g, n):
    a, u = dogrulama.wilson_araligi(g, n)
    return f"%{100 * a:.0f}–%{100 * u:.0f}"


def main(yol):
    r = json.loads(Path(yol).read_text(encoding="utf-8"))
    out = []
    w = out.append
    s = r["dogrulama"]
    kesin = [x for x in s if x["kullanici"] in (dogrulama.GERCEK, dogrulama.YANLIS)]
    emin = [x for x in s if x["kullanici"] == dogrulama.EMIN_DEGIL]
    yanitsiz = [x for x in kesin if x["llm"] is None]

    def hata(x):
        return bool(x["llm"] and x["llm"]["hata_mi"])

    def tablo(ad, alt):
        G = [x for x in alt if x["kullanici"] == dogrulama.GERCEK]
        Y = [x for x in alt if x["kullanici"] == dogrulama.YANLIS]
        tp, fn = sum(hata(x) for x in G), sum(not hata(x) for x in G)
        fp, tn = sum(hata(x) for x in Y), sum(not hata(x) for x in Y)
        n = tp + fn + fp + tn
        w(f"\n**{ad}** (işaretli kesin karar: {n}; gerçek {len(G)}, yanlış {len(Y)})\n")
        w("| | LLM: yazım hatası | LLM: hata değil (terim/özel ad/yabancı/eski) |")
        w("|---|---|---|")
        w(f"| Sen: gerçek hata | {tp} (doğru yakalama) | {fn} (**kaçırılan gerçek hata**) |")
        w(f"| Sen: yanlış alarm | {fp} (LLM de hata dedi) | {tn} (doğru: yanlış alarm elendi) |")
        if n:
            w(f"\nDoğru sınıflandırma: {tp + tn}/{n} = %{100 * (tp + tn) / n:.0f} ({wilson(tp + tn, n)}). ")
        once = len(G) / n if n else 0
        w(f"Kesinlik şimdi: {len(G)}/{n} = %{100 * once:.0f} ({wilson(len(G), n)}). " if n else "")
        if tp + fp:
            w(f"LLM «terim/hata değil» diyenleri gizleseydik: kesinlik {tp}/{tp + fp} = %{100 * tp / (tp + fp):.0f} ({wilson(tp, tp + fp)}); "
              f"gösterilen bulgu {n} → {tp + fp}; kaybolan gerçek hata {fn}/{len(G)} (%{100 * fn / len(G):.0f})." if G else "")
        else:
            w(f"LLM hiçbirini hata saymadı: gizleseydik hepsi kaybolurdu (kaybolan gerçek hata {fn}/{len(G)}).")

    w(f"## Doğrulama işaretleriyle karşılaştırma\n\nİşaretli «bilinmeyen kelime» bulguları: {len(s)} (kesin karar {len(kesin)}, «emin değilim» {len(emin)}, LLM yanıtı alınamayan {len(yanitsiz)}).")
    tablo("Hepsi (iki katman)", kesin)
    tablo("İnceleme katmanı (önerisiz)", [x for x in kesin if x["katman"] == "İnceleme"])
    tablo("Önerili katman", [x for x in kesin if x["katman"] == "Önerili"])
    w("\nLLM sınıfı × senin işaretin (kesin kararlar):\n")
    w("| LLM sınıfı | gerçek | yanlış |")
    w("|---|---|---|")
    c = Counter((x["llm"]["ad"] if x["llm"] else "yanıt yok", x["kullanici"]) for x in kesin)
    for k in sorted({k for k, _ in c}):
        w(f"| {k} | {c[(k, 'gercek')]} | {c[(k, 'yanlis')]} |")
    w("\nKaçırılan gerçek hatalar (LLM «hata değil» dedi):\n")
    for x in kesin:
        if x["kullanici"] == "gercek" and not hata(x):
            w(f"- {x['kitap']} s.{x['sayfa']} «{x['kelime']}» → LLM: {x['llm']['ad'] if x['llm'] else 'yanıt yok'}")
    w("\nLLM'in hata dediği ama senin yanlış alarm işaretlediklerin:\n")
    for x in kesin:
        if x["kullanici"] == "yanlis" and hata(x):
            w(f"- {x['kitap']} s.{x['sayfa']} «{x['kelime']}» → LLM: «{x['llm']['dogrusu']}»")

    h = r["hatasiz"]
    yanlis = [x for x in h if x["hatalar"]]
    toplam = sum(len(x["hatalar"] or []) for x in h)
    w(f"\n## Hatasız 30 paragraf\n\nParagraf: {len(h)}; en az bir «hata» bildirilen: **{len(yanlis)}** (%{100 * len(yanlis) / len(h):.0f}, {wilson(len(yanlis), len(h))}); toplam bildirilen {toplam}; yanıt alınamayan {sum(x['hatalar'] is None for x in h)}.\n")
    for x in yanlis:
        for e in x["hatalar"]:
            w(f"- {x['kitap']} s.{x['sayfa']}: «{e['kelime']}» → «{e['dogrusu']}» ({e['neden']})")

    g = r["gecerli"]
    b = sum(x["bulundu"] for x in g)
    d_ = sum(x["dogru_oneri"] for x in g)
    w(f"\n## Geçerli kelimeye dönüşen {len(g)} yapay hata\n\nBulunan: **{b}/{len(g)}** (%{100 * b / len(g):.0f}, {wilson(b, len(g))}); doğru düzeltmeyle: {d_}. Aynı paragraflarda ayrıca bildirilen başka (sahte) hata: {sum(len([e for e in (x['hatalar'] or []) if e['kelime'].lower() != x['sonra'].lower()]) for x in g)}.\n")
    w("| tür | önce → sonra | bulundu | LLM'in dediği |")
    w("|---|---|---|---|")
    for x in g:
        w(f"| {x['tur']} | {x['once']} → {x['sonra']} | {'✅' if x['bulundu'] else '❌'} | {'; '.join(e['kelime'] + '→' + e['dogrusu'] for e in (x['hatalar'] or [])) or '—'} |")

    ay = r["ay"]
    sureler = [x["sure"] for x in h + g] 
    kel = [x["sure"] for x in s]
    w(f"\n## Süre\n\n- Model ilk yükleme (ısınma): {r['isinma_sn']:.1f} sn")
    w(f"- Ay paragrafı («saplanmıştır», fen5 s.{ay['sayfa']}): {ay['sure_ilk']:.1f} sn; bulunan: " + (", ".join(f"«{e['kelime']}» → «{e['dogrusu']}»" for e in ay["hatalar"]) if ay["hatalar"] else "hiçbir şey"))
    w(f"- Paragraf başına «Yapay zekâya sor» ({len(sureler)} istek): ortalama {statistics.mean(sureler):.1f} sn, ortanca {statistics.median(sureler):.1f}, en uzun {max(sureler):.1f}")
    w(f"- Kelime başına görüş ({len(kel)} istek): ortalama {statistics.mean(kel):.1f} sn, ortanca {statistics.median(kel):.1f}, en uzun {max(kel):.1f}")
    print("\n".join(out))


main(sys.argv[1])
