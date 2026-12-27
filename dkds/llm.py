"""İsteğe bağlı yerel yapay zekâ (LLM) desteği: Ollama'nın yerel HTTP API'si (localhost:11434), ek kütüphane yok.

Kurallar:
- Ana kitap analizi (`is_akisi`, analizörler) bu modülü ÇAĞIRMAZ: bulgu sayıları, test seti ve yanlış alarm LLM'den etkilenmez.
  LLM yalnızca panelde kullanıcı «Yapay zekâ desteği»ni açınca, bulgunun yanında «Yapay zekâ görüşü» olarak çalışır.
- Deterministik: temperature 0, sabit seed (2026); aynı istek aynı cevabı verir. Cevaplar diske önbelleğe yazılır.
- Ollama çalışmıyorsa ya da model yüklü değilse hata verilmez: `durum()` «kullanılamıyor» der, işlevler None döndürür.
- Cevap JSON olmak zorundadır; bozuk ya da beklenen biçimde olmayan cevap sessizce yok sayılır (None).
- Görüş bulguyu silmez ya da gizlemez; yalnızca ek bilgidir.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ADRES = "http://localhost:11434"
YEDEK_MODEL = "qwen2.5:7b"  # istenen model yüklü değilse buna düşülür
MODEL = YEDEK_MODEL  # eski ad (geriye uyum)
# Göreve göre varsayılan model (rapor/llm_olcum/sonuc.md karşılaştırması): kelime görüşünde gemma2:9b en iyi uyum (%81), paragraf taramada
# gemma çok sahte hata verir (%20) ve yalnızca qwen2.5:14b Ay örneğini buldu; tutarlılık da 14b ile.
GOREV_MODELLERI = {"kelime": "gemma2:9b", "tarama": "qwen2.5:14b", "celiski": "qwen2.5:14b"}
GOREV_ADLARI = {"kelime": "kelime görüşü", "tarama": "paragraf tarama", "celiski": "tutarlılık değerlendirmesi"}
TOHUM = 2026
ISTEK_ZAMAN_ASIMI = 120  # sn (ilk istekte model GPU'ya yüklenir)
DURUM_ZAMAN_ASIMI = 2
PROMPT_SURUMU = 5  # istem metni değişince artar (önbellek anahtarına girer)
ONBELLEK_DOSYASI = "llm_onbellek.json"

SINIFLAR = {
    "gecerli_terim": "geçerli terim",
    "ozel_ad": "özel ad",
    "yabanci": "yabancı kelime",
    "eski_yazim": "eski yazım",
    "yazim_hatasi": "yazım hatası",
}
HATA_DEGIL = ("gecerli_terim", "ozel_ad", "yabanci", "eski_yazim")

SISTEM = ("Sen Türkçe ders kitabı editörüsün. Yalnızca geçerli JSON döndür, başka metin yazma. "
          "Emin olmadığın durumda hata bildirme.")

KELIME_ISTEMI = """Aşağıdaki ders kitabı cümlesinde bir kelime, otomatik denetçi tarafından «bilinmeyen kelime» diye işaretlendi.

Kelime: «{kelime}»
Cümle: «{baglam}»

Bu kelime hangisi?
- gecerli_terim: bilim/meslek terimi ya da bileşik adı gibi doğru yazılmış geçerli kelime
- ozel_ad: kişi, yer, eser vb. özel ad
- yabanci: İngilizce vb. yabancı kelime
- eski_yazim: eski imla ya da yazarın özgün/halk ağzı yazımı (alıntıda)
- yazim_hatasi: kesin yazım hatası (harf eksik/fazla/yanlış ya da bitişik-ayrı yazım hatası)

Yazım hatasıysa dogrusu alanına doğru yazımı yaz, değilse boş bırak.
JSON biçimi: {{"sinif": "...", "dogrusu": "...", "aciklama": "en çok bir cümle"}}"""

HATA_ARAMA_ISTEMI = """Aşağıdaki ders kitabı paragrafında yalnızca KELİME YAZIM HATALARINI ara.

Hata sayılır:
1. Kelimede harf eksik, fazla, yanlış ya da iki harf yer değiştirmiş (ör. «yapılmştır» → «yapılmıştır»).
2. Tek harf farkıyla başka bir kelimeye dönüşmüş ve cümlede anlamsız kalan kelime (ör. «sınav sonuçları açıklanmıştır» yerine yanlışlıkla «sınav sonuçları açılanmıştır»
   yazılmışsa «açılanmıştır» → «açıklanmıştır»).

Hata SAYILMAZ (bildirme): ek ekleme/çıkarma (ağaç → ağaçlar), kesme işareti, iki nokta, noktalama, büyük-küçük harf, özel adlar, terimler,
yabancı kelimeler, eş anlamlı kelime tercihi, üslup, anlatım, bölünmüş kelime ya da başlık/etiket biçimi.
«kelime» ile «dogrusu» en çok 2 harf farklı olmalı. Emin değilsen bildirme. Çoğu paragrafta hata yoktur; o zaman hatalar boş listedir.

«kelime» alanına metindeki yanlış yazılmış kelimeyi AYNEN, «dogrusu» alanına farklı olan doğru yazımı yaz. Hata yoksa {{"hatalar": []}} döndür.

Paragraf:
«{metin}»

JSON biçimi: {{"hatalar": [{{"kelime": "...", "dogrusu": "...", "neden": "en çok bir cümle"}}]}}"""

ADAY_DOGRULAMA_ISTEMI = """Aşağıdaki iki cümle yalnızca bir kelimede farklıdır. Hangisi Türkçe yazım ve anlam bakımından doğrudur?

A: «{a}»
B: «{b}»

Yalnızca biri doğru ve diğeri hatalı (yazım hatası ya da anlamsız kelime) ise onu seç. İkisi de doğruysa (ek, eş anlam, üslup farkı) ya da emin değilsen «ikisi» de.
JSON biçimi: {{"dogru": "A|B|ikisi"}}"""

ALINTI_ISTEMI = """Aşağıdaki paragraf bir ders kitabından alınmıştır. Paragrafın türünü belirle:

anlatim: Ders kitabının KENDİ anlatımı (ünite açıklaması, yönerge, soru, bilgi ya da biyografi kutusu, kavram açıklaması, sözlükçe, çağdaş yazı dilinde yazılmış metin).
alinti: Kitabın bilerek ÖZGÜN haliyle verdiği başka bir kaynağa ait metin: eski imlalı ya da eski Türkçeyle yazılmış metin, yazıt, yerel ağızla yazılmış metin ya da mektup, şiir/dize, roman-öykü-deneme gibi edebî eserden bir parça.

Kitabın soru ya da yönergesi bir cümleyi tırnak içinde anıyorsa paragraf yine «anlatim»dir. Emin değilsen «anlatim» de.

Bu paragrafta yazım denetiminin «bilinmeyen kelime» dediği sözcükler: {kelimeler}

Paragraf:
«{metin}»

JSON biçimi: {{"tur": "anlatim|alinti", "aciklama": "en çok bir cümle"}}"""

CELISKI_ISTEMI = """Bir ders kitabında iki yerdeki ifade otomatik denetçi tarafından «olası çelişki» diye işaretlendi ama emin olunamadı.
Gerçek dünyaya göre doğruluğa değil, yalnızca kitabın KENDİ İÇİNDEKİ tutarlılığa bak.

{bilgi}

Bu iki ifade aynı şey hakkında birbiriyle çelişen değerler mi veriyor?
- evet: aynı nesne/olay/koşul için farklı değerler (gerçek çelişki)
- hayir: farklı nesne, koşul ya da nicelik (çelişki değil)
- belirsiz: bu bilgiyle karar verilemiyor
JSON biçimi: {{"celiski": "evet|hayir|belirsiz", "aciklama": "en çok iki cümle"}}"""


# ------------------------------------------------------------------ düşük düzey

def _istek(yol: str, veri: dict | None, zaman_asimi: float) -> dict | None:
    """Ollama'ya istek; her hatada None (ağ, zaman aşımı, bozuk yanıt). Testlerde bu işlev taklit edilir."""
    try:
        govde = json.dumps(veri).encode("utf-8") if veri is not None else None
        r = urllib.request.Request(ADRES + yol, data=govde, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=zaman_asimi) as y:
            return json.loads(y.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return None


def istenen_model(gorev: str) -> str:
    """Görevin istenen modeli: DKDS_LLM_MODEL_<GÖREV> > DKDS_LLM_MODEL (hepsi için) > göreve göre varsayılan."""
    return (os.environ.get(f"DKDS_LLM_MODEL_{gorev.upper()}") or os.environ.get("DKDS_LLM_MODEL") or GOREV_MODELLERI[gorev]).strip()


def _yuklu_adlar() -> list[str] | None:
    """Ollama'daki model adları; Ollama kapalıysa/yanıt anlaşılamıyorsa None."""
    y = _istek("/api/tags", None, DURUM_ZAMAN_ASIMI)
    if not isinstance(y, dict) or not isinstance(y.get("models"), list):
        return None
    return [m.get("name", "") for m in y["models"] if isinstance(m, dict)]


def _yuklu_mu(model: str, adlar: list[str]) -> bool:
    return any(a == model or a == f"{model}:latest" for a in adlar)


def model_sec(gorev: str, adlar: list[str] | None = None) -> tuple[str | None, bool]:
    """(kullanılacak model, yedeğe düşüldü mü). İstenen model yüklü değilse `YEDEK_MODEL`; o da yoksa (None, False).
    `adlar` None ise (liste okunamadı) istenen model olduğu gibi döner."""
    istenen = istenen_model(gorev)
    if adlar is None or _yuklu_mu(istenen, adlar):
        return istenen, False
    if _yuklu_mu(YEDEK_MODEL, adlar):
        return YEDEK_MODEL, True
    return None, False


def modeller() -> dict[str, tuple[str | None, bool]] | None:
    """Görev → (model, yedek mi); Ollama kapalıysa None."""
    adlar = _yuklu_adlar()
    return None if adlar is None else {g: model_sec(g, adlar) for g in GOREV_MODELLERI}


def model_ozeti(secim: dict) -> str:
    """«kelime görüşü: gemma2:9b · paragraf tarama: qwen2.5:14b (yedek: …)» biçiminde kısa özet."""
    parcalar = []
    for g, (m, yedek) in secim.items():
        if m is None:
            parcalar.append(f"{GOREV_ADLARI[g]}: kullanılamıyor (`{istenen_model(g)}` ve `{YEDEK_MODEL}` yüklü değil)")
        elif yedek:
            parcalar.append(f"{GOREV_ADLARI[g]}: {m} (yedek; `{istenen_model(g)}` yüklü değil)")
        else:
            parcalar.append(f"{GOREV_ADLARI[g]}: {m}")
    return " · ".join(parcalar)


def durum() -> tuple[bool, str]:
    """(kullanılabilir mi, kullanıcıya gösterilecek kısa mesaj). Ollama kapalıysa hata fırlatmaz."""
    secim = modeller()
    if secim is None:
        return False, "Yapay zekâ desteği kullanılamıyor (Ollama çalışmıyor); sistem normal çalışıyor."
    if all(m is None for m, _ in secim.values()):
        return False, (f"Yapay zekâ desteği kullanılamıyor (`{YEDEK_MODEL}` ve görev modelleri yüklü değil); sistem normal çalışıyor.")
    return True, "Yapay zekâ desteği hazır (yerel; sıcaklık 0, sabit tohum). " + model_ozeti(secim)


def _model(gorev: str, model: str | None) -> str | None:
    """Açıkça verilen model ya da görevin seçilen modeli (yüklü değilse yedek; hiçbiri yoksa None)."""
    return model or model_sec(gorev, _yuklu_adlar())[0]


def _json_ayikla(metin: str) -> dict | None:
    """Model cevabından JSON nesnesi; bozuksa None."""
    if not isinstance(metin, str):
        return None
    metin = metin.strip()
    try:
        v = json.loads(metin)
    except ValueError:
        m = re.search(r"\{.*\}", metin, re.S)
        if not m:
            return None
        try:
            v = json.loads(m.group(0))
        except ValueError:
            return None
    return v if isinstance(v, dict) else None


SEMALAR = {  # Ollama yapılandırılmış çıktı: model yalnızca bu alanları/değerleri üretebilir
    "kelime": {"type": "object", "required": ["sinif", "dogrusu", "aciklama"], "properties": {
        "sinif": {"type": "string", "enum": list(SINIFLAR)}, "dogrusu": {"type": "string"}, "aciklama": {"type": "string"}}},
    "hata_ara": {"type": "object", "required": ["hatalar"], "properties": {"hatalar": {"type": "array", "items": {
        "type": "object", "required": ["kelime", "dogrusu", "neden"],
        "properties": {"kelime": {"type": "string"}, "dogrusu": {"type": "string"}, "neden": {"type": "string"}}}}}},
    "aday": {"type": "object", "required": ["dogru"], "properties": {"dogru": {"type": "string", "enum": ["A", "B", "ikisi"]}}},
    "alinti": {"type": "object", "required": ["tur", "aciklama"], "properties": {
        "tur": {"type": "string", "enum": ["anlatim", "alinti"]}, "aciklama": {"type": "string"}}},
    "celiski": {"type": "object", "required": ["celiski", "aciklama"], "properties": {
        "celiski": {"type": "string", "enum": ["evet", "hayir", "belirsiz"]}, "aciklama": {"type": "string"}}},
}


def _ascii(x: str) -> str:
    return x.strip().lower().translate(str.maketrans("çğıöşü", "cgiosu")).replace(" ", "_")


def _sor(istem: str, model: str, sema: dict | None = None) -> dict | None:
    veri = {"model": model, "stream": False, "format": sema or "json", "keep_alive": "10m",
            "options": {"temperature": 0, "seed": TOHUM, "num_predict": 400, "top_k": 1},
            "messages": [{"role": "system", "content": SISTEM}, {"role": "user", "content": istem}]}
    y = _istek("/api/chat", veri, ISTEK_ZAMAN_ASIMI)
    if not isinstance(y, dict):
        return None
    mesaj = y.get("message")
    return _json_ayikla(mesaj.get("content") if isinstance(mesaj, dict) else None)


class Onbellek:
    """İstem özetine göre cevap önbelleği (bellekte; `dosya` verilirse diske de yazılır)."""

    def __init__(self, dosya: Path | None = None):
        self.dosya = Path(dosya) if dosya else None
        self.veri: dict[str, dict] = {}
        if self.dosya and self.dosya.exists():
            try:
                v = json.loads(self.dosya.read_text(encoding="utf-8"))
                if isinstance(v, dict):
                    self.veri = v
            except (OSError, ValueError):
                pass

    @staticmethod
    def anahtar(tur: str, istem: str, model: str) -> str:
        return hashlib.sha1(f"{model}|{PROMPT_SURUMU}|{tur}|{istem}".encode("utf-8")).hexdigest()

    def al(self, anahtar: str) -> dict | None:
        return self.veri.get(anahtar)

    def koy(self, anahtar: str, deger: dict) -> None:
        self.veri[anahtar] = deger
        if self.dosya:
            try:
                gecici = self.dosya.with_suffix(".tmp")
                gecici.write_text(json.dumps(self.veri, ensure_ascii=False), encoding="utf-8")
                gecici.replace(self.dosya)
            except OSError:
                pass


def _onbellekli(tur: str, istem: str, onbellek: Onbellek | None, model: str, dogrula, sadece_onbellek: bool = False) -> dict | None:
    anahtar = Onbellek.anahtar(tur, istem, model)
    if onbellek is not None and (hit := onbellek.al(anahtar)) is not None:
        return hit
    if sadece_onbellek:
        return None
    ham = _sor(istem, model, SEMALAR.get(tur))
    sonuc = dogrula(ham) if ham is not None else None
    if sonuc is not None and onbellek is not None:
        onbellek.koy(anahtar, sonuc)
    return sonuc


# ------------------------------------------------------------------ görevler

def _metin(x) -> str:
    return x.strip() if isinstance(x, str) else ""


def kelime_gorusu(kelime: str, baglam: str, onbellek: Onbellek | None = None, model: str | None = None,
                  sadece_onbellek: bool = False) -> dict | None:
    """«Bilinmeyen kelime» için görüş: {"sinif", "ad", "hata_mi", "dogrusu", "aciklama"}; kullanılamıyorsa/bozuksa None."""
    model = _model("kelime", model)
    if model is None:
        return None
    def dogrula(h: dict) -> dict | None:
        sinif = _ascii(_metin(h.get("sinif")))
        sinif = {"yabanci_kelime": "yabanci", "gecerli": "gecerli_terim", "terim": "gecerli_terim", "hata": "yazim_hatasi"}.get(sinif, sinif)
        if sinif not in SINIFLAR:
            return None
        dogrusu = _metin(h.get("dogrusu"))
        hata = sinif == "yazim_hatasi"
        if hata and (not dogrusu or dogrusu.lower() == kelime.lower()):
            dogrusu = ""
        return {"sinif": sinif, "ad": SINIFLAR[sinif], "hata_mi": hata, "dogrusu": dogrusu if hata else "",
                "aciklama": _metin(h.get("aciklama"))}

    return _onbellekli("kelime", KELIME_ISTEMI.format(kelime=kelime, baglam=baglam), onbellek, model, dogrula, sadece_onbellek)


def _mesafe(a: str, b: str) -> int:
    """Damerau-Levenshtein (komşu harf yer değiştirmesi 1 işlem)."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            m = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + m)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


_KELIME_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
_CUMLE_RE = re.compile(r"(?<=[.!?…])\s+")


def _aday_makul_mu(k: str, d: str) -> bool:
    """Kural tabanlı süzgeç: yazım hatası benzeri olmayan öneriler atılır (ek farkı, kesme/iki nokta, uzak kelime, 1-2 harflik kelime)."""
    if len(k) < 4 or not k.isalpha() or not d.isalpha():
        return False  # kesme işareti, iki nokta, boşluk, rakam içeren öneriler yazım hatası değildir
    if k[0].lower() != d[0].lower() or _mesafe(k.lower(), d.lower()) > 2:
        return False
    return True


def paragraf_alinti_mi(metin: str, kelimeler: list[str], onbellek: Onbellek | None = None, model: str | None = None,
                       sadece_onbellek: bool = False) -> dict | None:
    """Paragraf kitabın kendi anlatımı mı, eski metin/ağız/edebî alıntı mı (v2 alıntı katmanı, yapay zekâ adımı).
    {"alinti": bool, "aciklama"}; kullanılamıyorsa/bozuksa None. Kelime görüşünün modelini kullanır."""
    model = _model("kelime", model)
    if model is None:
        return None

    def dogrula(h: dict) -> dict | None:
        t = _ascii(_metin(h.get("tur")))
        return {"alinti": t == "alinti", "aciklama": _metin(h.get("aciklama"))} if t in ("alinti", "anlatim") else None

    istem = ALINTI_ISTEMI.format(kelimeler=", ".join(f"«{k}»" for k in kelimeler[:8]) or "—", metin=" ".join(metin.split())[:900])
    return _onbellekli("alinti", istem, onbellek, model, dogrula, sadece_onbellek)


def hata_ara(metin: str, onbellek: Onbellek | None = None, model: str | None = None, ilerleme=None) -> list[dict] | None:
    """Kural tabanlı sistemin kaçırdığı kelime hatalarını sorar: [{"kelime", "dogrusu", "neden"}]; None = kullanılamıyor/bozuk.
    Üç aşama (yanlış alarmı azaltmak için): (1) kurallı istemle aday listesi; (2) kural süzgeci (kelime metinde geçmeli, «doğrusu»
    farklı, en çok 2 harf uzak, aynı ilk harf, yalnızca harf, ≥ 4 harf); (3) her adaya ikinci bir doğrulama sorusu («evet» şart).
    `ilerleme(metin, oran)`: uzun süren (14B) sorgularda arayüzün ilerleme çubuğunu güncellemesi için isteğe bağlı geri çağrı."""
    model = _model("tarama", model)
    if model is None:
        return None

    def bildir(m: str, o: float) -> None:
        if ilerleme:
            ilerleme(m, o)

    def cumle_bul(kelime: str) -> str:
        for c in _CUMLE_RE.split(" ".join(metin.split())):
            if re.search(rf"(?<!\w){re.escape(kelime)}(?!\w)", c):
                return c
        return " ".join(metin.split())

    def dogrula(h: dict) -> dict | None:
        liste = h.get("hatalar")
        if not isinstance(liste, list):
            return None
        kelimeler = {k.lower() for k in _KELIME_RE.findall(metin)}
        temiz, goruldu, adaylar = [], set(), []
        for x in liste:
            if not isinstance(x, dict):
                continue
            k, d = _metin(x.get("kelime")), _metin(x.get("dogrusu"))
            if not k or not d or k.lower() == d.lower() or k.lower() not in kelimeler or k.lower() in goruldu or not _aday_makul_mu(k, d):
                continue
            goruldu.add(k.lower())
            adaylar.append(x)
        for n, x in enumerate(adaylar, 1):
            k, d = _metin(x.get("kelime")), _metin(x.get("dogrusu"))
            bildir(f"Aday doğrulanıyor ({n}/{len(adaylar)}): «{k}»", 0.4 + 0.6 * (n - 1) / len(adaylar))
            cumle = cumle_bul(k)
            yeni = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", d, cumle, count=1)
            oylar = []
            for hatali_a in (True, False):  # sıra yanlılığını önlemek için iki sırayla sor; ikisinde de «düzeltilmiş» seçilmeli
                a, b = (cumle, yeni) if hatali_a else (yeni, cumle)
                v = _onbellekli("aday", ADAY_DOGRULAMA_ISTEMI.format(a=a, b=b), onbellek, model,
                                lambda y: {"dogru": _metin(y.get("dogru"))} if _metin(y.get("dogru")) in ("A", "B", "ikisi") else None)
                if v is None:
                    return None  # doğrulama yanıtı alınamadı: sonucu güvenilmez say
                oylar.append(v["dogru"] == ("B" if hatali_a else "A"))
            if all(oylar):
                temiz.append({"kelime": k, "dogrusu": d, "neden": _metin(x.get("neden"))})
        return {"hatalar": temiz}

    bildir("Paragraf taranıyor…", 0.05)
    s = _onbellekli("hata_ara", HATA_ARAMA_ISTEMI.format(metin=" ".join(metin.split())), onbellek, model, dogrula)
    bildir("Bitti", 1.0)
    return None if s is None else s["hatalar"]


def celiski_gorusu(bilgi: str, onbellek: Onbellek | None = None, model: str | None = None, sadece_onbellek: bool = False) -> dict | None:
    """Belirsiz tutarlılık adayı için görüş: {"celiski": evet|hayir|belirsiz, "aciklama"}; None = kullanılamıyor/bozuk."""
    model = _model("celiski", model)
    if model is None:
        return None
    def dogrula(h: dict) -> dict | None:
        c = {"evet": "evet", "hayir": "hayir", "belirsiz": "belirsiz"}.get(_ascii(_metin(h.get("celiski"))))
        return None if c is None else {"celiski": c, "aciklama": _metin(h.get("aciklama"))}

    return _onbellekli("celiski", CELISKI_ISTEMI.format(bilgi=bilgi), onbellek, model, dogrula, sadece_onbellek)


def gorus_metni(g: dict | None) -> str:
    """«Yapay zekâ görüşü» etiketli kısa metin (tabloda/kartta gösterilir)."""
    if not g:
        return ""
    if g["hata_mi"]:
        return "Yazım hatası" + (f" → «{g['dogrusu']}»" if g["dogrusu"] else "")
    return g["ad"].capitalize()


def sure_olc(f, *a, **k) -> tuple[object, float]:
    t = time.perf_counter()
    s = f(*a, **k)
    return s, time.perf_counter() - t
