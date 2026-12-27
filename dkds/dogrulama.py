"""Gerçek kitaplardaki bulguların doğruluğunun (precision) elle ölçümü.

Hazır analizdeki kitapların varsayılan süzgeçte görünen bulgularından sabit tohumlu (2026) tabakalı bir örneklem seçilir; kullanıcı her
bulguyu «Gerçek hata» / «Yanlış alarm» / «Emin değilim» diye işaretler, işaretler `cikti/dogrulama.json`'a yazılır.
Bu modül arayüzden bağımsızdır (Streamlit ve PyMuPDF'e bağlı değil): örneklem, kayıt, Wilson aralığı ve sonuç tabloları.
"""
from __future__ import annotations

import json
import math
import random
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from . import panel

DOGRULAMA_DOSYASI = "dogrulama.json"
KITAP_DOSYASI = "dogrulama_3kitap.json"  # «Kitap seç, bütün bulguları işaretle» modunun işaretleri
TOHUM = 2026
ORNEKLEM_BUYUKLUGU = 100
GERCEK, YANLIS, EMIN_DEGIL = "gercek", "yanlis", "emin_degil"
KARARLAR = {GERCEK: "Gerçek hata", YANLIS: "Yanlış alarm", EMIN_DEGIL: "Emin değilim"}


# ------------------------------------------------------------------ örneklem


_SAYI_YAZISI = {1: "Bir", 2: "İki", 3: "Üç", 4: "Dört", 5: "Beş", 6: "Altı", 7: "Yedi", 8: "Sekiz", 9: "Dokuz", 10: "On"}


def kitap_sayisi_yazisi(n: int) -> str:
    """"Altı kitabın", "Sekiz kitabın"...: örneklemin geldiği kitap sayısına göre cümle başı ("Yedi kitabın")."""
    return f"{_SAYI_YAZISI.get(n, str(n))} kitabın"


def bulgu_kimligi(kitap: str, b: dict) -> str:
    return f"{kitap}|{b['sayfa']}|{b['paragraf']}|{b['kriter']}|{b['tur']}|{b['sorunlu_metin']}"


def _kontenjanlar(boyutlar: dict[tuple, int], toplam: int) -> dict[tuple, int]:
    """Her tabakaya (kitap, kriter) orantılı pay; boş olmayan her tabakadan en az 1 bulgu. Toplam ≈ `toplam`."""
    N = sum(boyutlar.values())
    if N <= toplam:
        return dict(boyutlar)
    kota = {t: n * toplam / N for t, n in boyutlar.items()}
    pay = {t: max(1, int(k)) for t, k in kota.items()}
    sirali = sorted(kota, key=lambda t: (-(kota[t] - int(kota[t])), t))
    i = 0
    while sum(pay.values()) < toplam:  # en büyük kalanlara birer tane daha
        pay[sirali[i % len(sirali)]] += 1
        i += 1
    while sum(pay.values()) > toplam:  # fazlayı en çok payı olan tabakadan al (en az 1 kalır)
        en_buyuk = max((t for t in pay if pay[t] > 1), key=lambda t: (pay[t] - kota[t], pay[t], t), default=None)
        if en_buyuk is None:
            break
        pay[en_buyuk] -= 1
    return {t: min(p, boyutlar[t]) for t, p in pay.items()}


def ornekle(kayitlar: dict[str, dict], toplam: int = ORNEKLEM_BUYUKLUGU, tohum: int = TOHUM) -> list[dict]:
    """Varsayılan süzgeçte görünen bulgulardan tabakalı rastgele örneklem: [{"id", "kitap", "bulgu"}]. Aynı girdi ve tohum
    herkese aynı örneklemi verir; sıra karıştırılmıştır (işaretlerken aynı kriter arka arkaya gelmesin)."""
    tabakalar: dict[tuple, list[dict]] = defaultdict(list)
    gorulen: set[str] = set()
    for kitap in sorted(kayitlar):
        for b in kayitlar[kitap]["bulgular"]:
            kimlik = bulgu_kimligi(kitap, b)
            if panel.varsayilan_gorunur_mu(b) and kimlik not in gorulen:
                gorulen.add(kimlik)
                tabakalar[(kitap, b["kriter"])].append({"id": kimlik, "kitap": kitap, "bulgu": b})
    kontenjan = _kontenjanlar({t: len(v) for t, v in tabakalar.items()}, toplam)
    secilen: list[dict] = []
    for t in sorted(tabakalar):
        secilen += random.Random(f"{tohum}|{t[0]}|{t[1]}").sample(tabakalar[t], kontenjan[t])
    random.Random(f"{tohum}|sira").shuffle(secilen)
    return secilen


# ------------------------------------------------------------------ kayıt


def dosya_yolu(klasor: Path, ad: str = DOGRULAMA_DOSYASI) -> Path:
    return Path(klasor) / ad


def kitap_bulgulari(kitap: str, kayit: dict) -> list[dict]:
    """Bir kitabın varsayılan süzgeçte görünen BÜTÜN bulguları (örneklemsiz), sayfa sırasıyla: [{"id", "kitap", "bulgu"}].
    İşaretleri `KITAP_DOSYASI`nda tutulur (100'lük örneklemin işaretlerinden ayrı)."""
    ogeler = gorunen_bulgular({kitap: kayit})
    return sorted(ogeler.values(), key=lambda o: (o["bulgu"]["sayfa"], o["bulgu"]["paragraf"], o["id"]))


def isaretleri_oku(yol: Path) -> dict[str, dict]:
    """{bulgu kimliği: {"karar", "kitap", "kriter", "tur", "zaman"}}; dosya yoksa ya da bozuksa boş."""
    try:
        veri = json.loads(Path(yol).read_text(encoding="utf-8"))
        return {k: v for k, v in veri["isaretler"].items() if v.get("karar") in KARARLAR}
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {}


def ornek_kimlikleri_oku(yol: Path) -> list[str]:
    """Dosyada saklanan örneklem kimlikleri (yoksa ya da bozuksa boş)."""
    try:
        idler = json.loads(Path(yol).read_text(encoding="utf-8")).get("ornek", [])
        return [i for i in idler if isinstance(i, str)]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def _yaz(yol: Path, isaretler: dict[str, dict], ornek: list[str]) -> None:
    """Geçici dosyaya yazıp yer değiştirir (yarım dosya kalmaz). İşaretler ve örneklem kimlikleri birlikte yazılır:
    biri değişirken öbürü kaybolmasın."""
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".json.tmp")
    gecici.write_text(json.dumps({"tohum": TOHUM, "ornek": ornek, "isaretler": isaretler}, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    gecici.replace(yol)


def isaretle(yol: Path, oge: dict, karar: str) -> dict[str, dict]:
    """Örneklem öğesini işaretler ve dosyaya yazar. Aynı öğe yeniden işaretlenirse karar güncellenir (üzerine yazılır)."""
    if karar not in KARARLAR:
        raise ValueError(f"Bilinmeyen karar: {karar}")
    isaretler = isaretleri_oku(yol)
    isaretler[oge["id"]] = {"karar": karar, "kitap": oge["kitap"], "kriter": oge["bulgu"]["kriter"],
                            "tur": oge["bulgu"]["tur"], "zaman": datetime.now().isoformat(timespec="seconds")}
    _yaz(yol, isaretler, ornek_kimlikleri_oku(yol))
    return isaretler


def isareti_sil(yol: Path, kimlik: str) -> dict[str, dict]:
    isaretler = isaretleri_oku(yol)
    if isaretler.pop(kimlik, None) is not None:
        _yaz(yol, isaretler, ornek_kimlikleri_oku(yol))
    return isaretler


# ------------------------------------------------------------------ kararlı örneklem


def gorunen_bulgular(kayitlar: dict[str, dict]) -> dict[str, dict]:
    """{bulgu kimliği: {"id", "kitap", "bulgu"}}: varsayılan süzgeçte görünen bulgular (kitap sırasıyla)."""
    sonuc: dict[str, dict] = {}
    for kitap in sorted(kayitlar):
        for b in kayitlar[kitap]["bulgular"]:
            kimlik = bulgu_kimligi(kitap, b)
            if panel.varsayilan_gorunur_mu(b) and kimlik not in sonuc:
                sonuc[kimlik] = {"id": kimlik, "kitap": kitap, "bulgu": b}
    return sonuc


def kararli_ornek(kayitlar: dict[str, dict], isaretler: dict[str, dict], onceki: list[str],
                  toplam: int = ORNEKLEM_BUYUKLUGU, tohum: int = TOHUM) -> list[dict]:
    """Analiz değişince (kural güncellemesi) örneklem baştan çekilmez: önceki örneklemin hâlâ görünen bulguları ve hâlâ
    görünen işaretli bulgular KALIR (işaret emeği boşa gitmez, işaretlenecek bulgular yer değiştirmez); eksik kalan yer
    tabakalı rastgele (sabit tohumlu) tamamlanır. Önceki örneklem yoksa işaretli bulgular + tamamlama."""
    dizin = gorunen_bulgular(kayitlar)
    if not onceki:  # ilk kez: örneklem sabit tohumlu tabakalı çekimdir (aynı kitaplarla herkes aynısını görür)
        onceki = [o["id"] for o in ornekle(kayitlar, toplam, tohum)]
    kalan = [i for i in onceki if i in dizin]
    kalan += [i for i in isaretler if i in dizin and i not in set(kalan)]
    eksik = toplam - len(kalan)
    if eksik > 0:
        havuz = {k: v for k, v in dizin.items() if k not in set(kalan)}
        tabakalar: dict[tuple, list[dict]] = defaultdict(list)
        for oge in havuz.values():
            tabakalar[(oge["kitap"], oge["bulgu"]["kriter"])].append(oge)
        if tabakalar:
            kontenjan = _kontenjanlar({t: len(v) for t, v in tabakalar.items()}, min(eksik, len(havuz)))
            yeni: list[dict] = []
            for t in sorted(tabakalar):
                yeni += random.Random(f"{tohum}|tamamla|{len(kalan)}|{t[0]}|{t[1]}").sample(tabakalar[t], kontenjan[t])
            random.Random(f"{tohum}|tamamla-sira|{len(kalan)}").shuffle(yeni)
            kalan += [o["id"] for o in yeni]
    return [dizin[i] for i in kalan]


def ornek_getir(yol: Path, kayitlar: dict[str, dict], toplam: int = ORNEKLEM_BUYUKLUGU) -> list[dict]:
    """Panelin örneklemi: dosyadaki kimliklerden kararlı örneklemi kurar, değiştiyse kimlikleri dosyaya yazar."""
    isaretler = isaretleri_oku(yol)
    onceki = ornek_kimlikleri_oku(yol)
    ornek = kararli_ornek(kayitlar, isaretler, onceki, toplam)
    idler = [o["id"] for o in ornek]
    if idler != onceki and ornek:
        _yaz(yol, isaretler, idler)
    return ornek


def gorunmeyen_isaret_sayisi(ornek: list[dict], isaretler: dict[str, dict]) -> int:
    """Güncel örneklemde olmayan işaretler (bulgu kural değişikliğiyle artık görünmüyor); hesaba katılmaz ama silinmez."""
    kimlikler = {o["id"] for o in ornek}
    return sum(1 for k in isaretler if k not in kimlikler)


def ilk_isaretsiz(ornek: list[dict], isaretler: dict[str, dict]) -> int:
    """Kaldığın yer: işaretlenmemiş ilk öğenin sırası (hepsi işaretliyse sonuncu)."""
    for i, oge in enumerate(ornek):
        if oge["id"] not in isaretler:
            return i
    return max(len(ornek) - 1, 0)


# ------------------------------------------------------------------ sonuç


def wilson_araligi(gercek: int, toplam: int, z: float = 1.96) -> tuple[float, float]:
    """Oran için %95 Wilson güven aralığı (toplam 0 ise (0, 1))."""
    if toplam <= 0:
        return 0.0, 1.0
    p = gercek / toplam
    payda = 1 + z * z / toplam
    merkez = (p + z * z / (2 * toplam)) / payda
    yaricap = z * math.sqrt(p * (1 - p) / toplam + z * z / (4 * toplam * toplam)) / payda
    return max(0.0, merkez - yaricap), min(1.0, merkez + yaricap)


def _satir(sayac: dict[str, int]) -> dict:
    gercek, yanlis = sayac.get(GERCEK, 0), sayac.get(YANLIS, 0)
    kesin = gercek + yanlis
    alt, ust = wilson_araligi(gercek, kesin)
    return {"gercek": gercek, "yanlis": yanlis, "emin_degil": sayac.get(EMIN_DEGIL, 0), "kesin": kesin,
            "oran": gercek / kesin if kesin else None, "alt": alt, "ust": ust}


def sonuc_hesapla(ornek: list[dict], isaretler: dict[str, dict]) -> dict:
    """Güncel örneklemdeki işaretlerden: genel, kritere ve kitaba göre doğruluk (+ Wilson aralığı) ve yanlış alarmların
    (kriter, tür) dağılımı. Doğruluk = Gerçek / (Gerçek + Yanlış); «Emin değilim» paydaya girmez, ayrıca sayılır."""
    genel: dict[str, int] = defaultdict(int)
    katmanlar: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    oneri_var: dict[str, int] = defaultdict(int)
    kriter: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    kitap: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    turler: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for oge in ornek:
        kayit = isaretler.get(oge["id"])
        if not kayit:
            continue
        karar, b = kayit["karar"], oge["bulgu"]
        genel[karar] += 1
        if panel.katman(b):
            katmanlar[panel.katman(b)][karar] += 1
        if b.get("oneri") and b["kriter"] == "yazim":  # düzeltme önerisi yalnızca yazımda anlamlı (okunabilirlik önerisi tavsiyedir)
            oneri_var[karar] += 1
        kriter[b["kriter"]][karar] += 1
        kitap[oge["kitap"]][karar] += 1
        turler[(b["kriter"], b["tur"])][karar] += 1
    yanlis_turler = sorted(
        ({"kriter": k, "tur": t, "ad": panel.tur_adi(t), "yanlis": s[YANLIS], "gercek": s[GERCEK],
          "emin_degil": s[EMIN_DEGIL]} for (k, t), s in turler.items() if s[YANLIS]),
        key=lambda x: (-x["yanlis"], x["kriter"], x["tur"]))
    return {"ornek": len(ornek), "incelenen": sum(genel.values()), "genel": _satir(genel),
            "katman": {k: _satir(katmanlar[k]) for k in (panel.KATMAN_ONERILI, panel.KATMAN_INCELEME)},
            "oneri_var": _satir(oneri_var),
            "kriter": {k: _satir(v) for k, v in sorted(kriter.items())},
            "kitap": {k: _satir(v) for k, v in sorted(kitap.items())}, "yanlis_turler": yanlis_turler}


def yuzde(oran: float | None, ondalik: int = 0) -> str:
    return "—" if oran is None else f"%{oran * 100:.{ondalik}f}".replace(".", ",")


def aralik_metni(satir: dict) -> str:
    return "—" if satir["oran"] is None else f"{yuzde(satir['alt'])} – {yuzde(satir['ust'])}"


def genel_bakis_karti(ornek: list[dict], isaretler: dict[str, dict]) -> tuple[str, str] | None:
    """Genel Bakış kartı için (değer, alt yazı); kesin karar (Gerçek/Yanlış) yoksa None (kart gösterilmez)."""
    sonuc = sonuc_hesapla(ornek, isaretler)
    genel = sonuc["genel"]
    if not genel["kesin"]:
        return None
    return yuzde(genel["oran"]), f"{sonuc['incelenen']} bulgu incelendi; %95 aralık {aralik_metni(genel)}"


def oneri_karti(ornek: list[dict], isaretler: dict[str, dict]) -> tuple[str, str] | None:
    """Genel Bakış'ta «öneri sunulan bulgularda doğruluk» kartı (değer, alt yazı); öneri sunulan bulguda kesin karar yoksa None."""
    satir = sonuc_hesapla(ornek, isaretler)["oneri_var"]
    if not satir["kesin"]:
        return None
    return yuzde(satir["oran"]), f"öneri sunulan {satir['kesin']} bulgudan {satir['gercek']} gerçek; %95 aralık {aralik_metni(satir)}"


# ------------------------------------------------------------------ bağlam cümlesi

_CUMLE_SONU = re.compile(r"(?<=[.!?…])\s+(?=[A-ZÇĞİÖŞÜ0-9\"“(])")


def paragraf_metinleri(klasor: Path, kitap: str) -> dict[tuple[int, int], str]:
    """`<kitap>_meydan.json` önbelleğinden {(sayfa, paragraf): metin}; önbellek yoksa boş."""
    try:
        veri = json.loads((Path(klasor) / f"{kitap}_meydan.json").read_text(encoding="utf-8"))
        return {(p["sayfa"], p["paragraf"]): p["metin"] for p in veri["paragraflar"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def baglam_cumlesi(paragraf: str | None, sorunlu: str, en_cok: int = 400) -> str | None:
    """Sorunlu metni içeren cümle; bulunamazsa paragrafın başı; paragraf yoksa None."""
    if not paragraf:
        return None
    aranan = " ".join(sorunlu.split())
    duz = " ".join(paragraf.split())
    for cumle in _CUMLE_SONU.split(duz):
        if aranan and aranan in cumle:
            return cumle if len(cumle) <= en_cok else cumle[:en_cok].rstrip() + "…"
    return duz if len(duz) <= en_cok else duz[:en_cok].rstrip() + "…"


# ------------------------------------------------------------------ K2 için tabakalı örneklem (ön değerlendirmeye göre)

ON_DEGERLENDIRME_YOLU = Path(__file__).resolve().parent.parent / "rapor" / "karsilastirma" / "on_degerlendirme.json"
TABAKALI_KITAP = "edebiyat12"
YANLIS_ORNEK_SAYISI = 40
ON_YANLIS = "olası yanlış alarm"
TABAKA_KESIN, TABAKA_YANLIS = "gercek_belirsiz", "yanlis"
TABAKA_ADLARI = {TABAKA_KESIN: "Olası gerçek + belirsiz (hepsi)", TABAKA_YANLIS: "Olası yanlış alarm (rastgele örnek)"}


def on_degerlendirme_oku(kitap: str, yol: Path | None = None) -> dict[tuple, str]:
    """{(sayfa, paragraf, tür, sorunlu metin): ön değerlendirme kararı}; dosya ya da kitap yoksa boş."""
    try:
        veri = json.loads(Path(yol or ON_DEGERLENDIRME_YOLU).read_text(encoding="utf-8"))
        return {(r["sayfa"], r["paragraf"], r["tur"], r["sorunlu_metin"]): r["karar"] for r in veri.get(kitap, [])}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def tabakali_kitap_ornegi(kitap: str, kayit: dict, on_deg: dict[tuple, str], yanlis_sayisi: int = YANLIS_ORNEK_SAYISI,
                          tohum: int = TOHUM) -> tuple[list[dict], dict[str, int]]:
    """Kitabın görünen bulgularından tabakalı örneklem: «olası gerçek» ve «belirsiz» ön değerlendirmeli bulguların HEPSİ
    (tabaka 1, sayım) + «olası yanlış alarm» olanlardan sabit tohumla rastgele `yanlis_sayisi` tane (tabaka 2).
    Ön değerlendirmesi bulunmayan bulgu tabaka 2'ye (yanlış alarm havuzuna) girer. Dönüş: (öğeler sayfa sırasıyla, her öğede
    "tabaka" anahtarı; {tabaka: evren büyüklüğü})."""
    ogeler = kitap_bulgulari(kitap, kayit)
    kesin, yanlis = [], []
    for o in ogeler:
        b = o["bulgu"]
        karar = on_deg.get((b["sayfa"], b["paragraf"], b["tur"], b["sorunlu_metin"]), ON_YANLIS)
        (yanlis if karar == ON_YANLIS else kesin).append(o)
    secilen = random.Random(tohum).sample(sorted(yanlis, key=lambda o: o["id"]), min(yanlis_sayisi, len(yanlis)))
    secilen_idler = {o["id"] for o in secilen}
    sonuc = []
    for o in ogeler:
        if o in kesin:
            sonuc.append({**o, "tabaka": TABAKA_KESIN})
        elif o["id"] in secilen_idler:
            sonuc.append({**o, "tabaka": TABAKA_YANLIS})
    return sonuc, {TABAKA_KESIN: len(kesin), TABAKA_YANLIS: len(yanlis)}


def agirlikli_kesinlik(ornek: list[dict], isaretler: dict[str, dict], evren: dict[str, int]) -> dict:
    """Tabakalı örneklemden kitabın kesinliğini (Gerçek / (Gerçek + Yanlış), «Emin değilim» dışarıda) tahmin eder.

    Her tabakada işaretlenen kesin kararlardan oran p_h bulunur; kitap kesinliği evren büyüklüğüyle ağırlıklı ortalamadır:
    P = Σ N_h·p_h / Σ N_h. Tabaka 1 sayımdır (tüm bulgular işaretlenince p_1 tam), tabaka 2 örneklemdir. Aralık: tabaka 2
    oranının %95 Wilson aralığı aynı ağırlıkla P'ye taşınır (tabaka 1 işaretlenmişse belirsizlik yalnızca tabaka 2'den gelir;
    sonlu evren düzeltmesi uygulanmaz, aralık biraz geniş kalır)."""
    sayac = {t: {GERCEK: 0, YANLIS: 0, EMIN_DEGIL: 0, "isaretsiz": 0} for t in evren}
    for o in ornek:
        k = isaretler.get(o["id"], {}).get("karar")
        sayac[o["tabaka"]][k if k in KARARLAR else "isaretsiz"] += 1
    toplam = sum(evren.values())
    p, alt, ust, tamam = {}, 0.0, 0.0, True
    for t, n_h in evren.items():
        g, y = sayac[t][GERCEK], sayac[t][YANLIS]
        kesin = g + y
        if not kesin:
            return {"sayac": sayac, "evren": evren, "oran": None, "alt": None, "ust": None, "tabaka_orani": {}, "eksik": True}
        p[t] = g / kesin
        a, u = wilson_araligi(g, kesin) if t == TABAKA_YANLIS else (p[t], p[t])
        alt += n_h * a
        ust += n_h * u
        tamam = tamam and sayac[t]["isaretsiz"] == 0
    oran = sum(evren[t] * p[t] for t in evren) / toplam
    return {"sayac": sayac, "evren": evren, "oran": oran, "alt": alt / toplam, "ust": ust / toplam, "tabaka_orani": p,
            "eksik": not tamam}


YONTEM_METNI = (
    "Yöntem: bulgular ön değerlendirmeye göre iki tabakaya ayrıldı. Tabaka 1 («olası gerçek» + «belirsiz») küçük olduğu için "
    "hepsi işaretlenir (sayım). Tabaka 2 («olası yanlış alarm») büyük olduğu için sabit tohumla (2026) rastgele 40 bulgu "
    "işaretlenir. Her tabakada kesinlik p = Gerçek / (Gerçek + Yanlış) bulunur («Emin değilim» dışarıda). Kitap kesinliği "
    "tabakaların TÜM bulgu sayısıyla (N) ağırlıklı ortalamadır: P = (N1·p1 + N2·p2) / (N1 + N2); yani 40'lık örneklemdeki oran "
    "tabakanın tamamına yaygınlaştırılır. %95 aralık, p2'nin Wilson aralığının aynı ağırlıkla P'ye çevrilmesiyle bulunur "
    "(p1 sayım olduğundan belirsizlik yalnızca tabaka 2'den gelir; sonlu evren düzeltmesi yok, aralık biraz geniş kalır). "
    "Sınır: tabakalama, ön değerlendirmenin (geliştirici + yapay zekâ) isabetine bağlıdır; ön değerlendirmede «yanlış» denen "
    "bulgular arasında gerçek hata çıkarsa p2 bunu yansıtır, ama tabaka 1 dışındaki gerçek hatalar için örneklem yalnızca 40 bulgudur."
)
