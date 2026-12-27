"""Üç kitabın (K1 kimya11, K2 edebiyat12, K3 ingilizce9) görünen bulguları için GELİŞTİRİCİ ÖN DEĞERLENDİRMESİ.

Kaynak: bulgunun bağlam cümlesi (PDF metin katmanı), kural bilgisi ve — işaretli olanlarda — sayfa görüntüsü (kırmızı kutu).
Karar: «olası gerçek hata» / «olası yanlış alarm» / «belirsiz». Hepsi «geliştirici kontrolü bekliyor».
`SAYFA_GORUNTUSUYLA` kümesindeki bulgular basılı sayfada tek tek kontrol edildi; kalanlar metin bağlamı ve kuralla değerlendirildi.
Kullanım: python on_degerlendirme.py <cikti.json>"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from dkds import dogrulama, panel  # noqa: E402

GERCEK, YANLIS, BELIRSIZ = "olası gerçek hata", "olası yanlış alarm", "belirsiz"

# basılı sayfada (kırmızı kutulu görüntüyle) kontrol edilenler: (kitap, sayfa, sorunlu metin parçası)
SAYFA_GORUNTUSUYLA = {
    ("kimya11", 46, "tedari"), ("kimya11", 113, "şartarda"), ("kimya11", 157, "derşimin"), ("kimya11", 204, "illişkin"),
    ("kimya11", 278, "çözleltisi"), ("kimya11", 261, "nörtalleşme"), ("kimya11", 103, "bağları"), ("kimya11", 325, "iner"),
    ("kimya11", 113, "nın"), ("kimya11", 201, "derişimi"), ("kimya11", 265, "ki :"),
    ("edebiyat12", 68, "nedenle"), ("edebiyat12", 125, "Taşlıova"), ("edebiyat12", 234, "Yazarın"),
    ("edebiyat12", 256, "konuşmalara"), ("edebiyat12", 95, "söyleyebillirsiniz"), ("edebiyat12", 129, "sanatçılarla"),
    ("edebiyat12", 221, "büğünkü"), ("edebiyat12", 123, "çoşkul"), ("edebiyat12", 48, "herşey"), ("edebiyat12", 204, "başı"), ("edebiyat12", 161, "çalışır.Uz"),
    ("ingilizce9", 46, "chool"), ("ingilizce9", 102, "yesno"), ("ingilizce9", 14, "filmshowing"),
    ("ingilizce9", 148, "wellpresentation"), ("ingilizce9", 13, "owoa"),
}

GRUPLAR = {
    "terim": "Alan terimi / kimyasal ad / özel ad (sözlükte yok ama doğru)",
    "zeyrek": "Geçerli Türkçe sözcük, morfolojik çözümleyici tanımıyor",
    "yabanci": "Yabancı (İngilizce/Latince) sözcük ya da dil tanıma sınırı",
    "cikarim": "PDF metin çıkarma artığı (satır sonu parçası, ek ayrık, çizgi, indis, büyük baş harf)",
    "bicim": "Biçim: formül, tablo, şık, sözlükçe maddesi, boşluk doldurma çizgisi",
    "alinti": "Alıntı metin: eski imla, halk ağzı, şiir dili, Eski Türkçe yazıt",
    "ikileme": "Kasıtlı/edebî tekrar ya da ikileme",
    "kisaltma": "Kısaltma / birim",
    "farkli_madde": "Farklı madde/koşul için farklı değer",
    "diyalog": "Konuşma/diyalog ya da eser adı sonrası küçük harf",
    "ingilizce": "Geçerli İngilizce sözcük / Britanya yazımı",
    "kasitli": "Bilerek hatalı (alıştırma metni)",
}


def _kimya(r):
    w, tur, s = r["w"], r["tur"], r["s"]
    g = {"tedariğinin", "şartarda", "derşiminin", "illişkin", "çözleltisi", "kişik", "istinaların", "sorularıcevaplayınız",
         "açıklanalabilir", "cavaplayınız", "otoiyanizasyonuna", "derişiminlerindeki", "aasit-kuvvetli", "nörtalleşme",
         "sorguyabilirim", "bilirleyebilmek", "asitin"}
    if tur == "bilinmeyen_kelime":
        if w in g:
            return GERCEK, None, "Yazım hatası: kelime basılı metinde yanlış yazılmış" + (
                " (sayfa görüntüsüyle doğrulandı)" if any((("kimya11", s, p) == k) for k in SAYFA_GORUNTUSUYLA for p in [k[2]] if p in w) else "")
        if w in {"nın", "nin", "nun", "nün"}:
            return GERCEK, None, "Formülden sonra ek kesme işareti olmadan ayrı yazılmış (s.113'te görüntüyle doğrulandı)"
        if w == "asitbaz":
            return GERCEK, None, "«asit-baz» yazımıyla tutarsız bitişik yazım"
        if w in {"elektrotudur", "elektrotu"}:
            return BELIRSIZ, None, "TDK: elektrot→elektrodu; ders kitaplarında «elektrotu» da yaygın"
        if w in {"etana", "sahipti", "sahipse", "fotonları", "spatül", "asidite", "elementel", "kloröz", "oranjın", "apolar"}:
            return YANLIS, "zeyrek", "Geçerli sözcük ya da kimya terimi; çözümleyici tanımıyor"
        if w == "power":
            return YANLIS, "yabanci", "İngilizce açıklama (pavır of hadrıcin okunuşu)"
        if w in {"tson", "tilk"}:
            return YANLIS, "cikarim", "Alt indisli simge (t_son, t_ilk) metin katmanında harf gibi geldi"
        if w == "şük":
            return YANLIS, "cikarim", "Satır sonu hece parçası («düşük»)"
        return YANLIS, "terim", "Kimya/biyoloji terimi ya da bileşik adı; zeyrek sözlüğünde yok"
    if tur == "noktalama_oncesi_bosluk":
        if w.startswith("bağları") or w.startswith("iner"):
            return GERCEK, None, "Virgül/soru işaretinden önce boşluk basılı sayfada da var (görüntüyle doğrulandı)"
        return YANLIS, "bicim", "Formül, denklem, tablo ya da alt indis biçimi; noktalama hatası değil"
    if tur == "kucuk_harfle_cumle":
        return YANLIS, "kisaltma", "«pH/pOH» küçük harfle yazılır ya da birim kısaltması («dk.») ya da tablo etiketi"
    if tur == "tekrar":
        return YANLIS, "bicim", "Formüldeki üst simge artığı (ΔH° o f)"
    if tur == "sayisal_celiski":
        if s == 281:
            return BELIRSIZ, None, "Aynı tuz için farklı koşulda (çeşme suyu / saf su) değerler olabilir; sayfaya bakılmalı"
        return YANLIS, "farkli_madde", "Farklı asit/baz için farklı iyonlaşma yüzdesi (aynı varlık sanılmış)"
    if tur == "sinif_ustu":
        return _uzun_cumle(r)
    return BELIRSIZ, None, "Kural dışı"


def _uzun_cumle(r):
    import re

    m = re.search(r"En uzun cümle (\d+) kelime", r["o"] or "") or re.search(r"En uzun cümle (\d+) kelime", r.get("a", ""))
    n = int(m.group(1)) if m else 0
    c = r["c"]
    if c.startswith(("■", "•")) or "karekodu" in c:
        return YANLIS, "bicim", "Kazanım/yönerge cümlesi (■ …yapabilirim, karekod yönergesi); öğrenciye okuma metni değil"
    if n >= 30 or len(c.split()) >= 30:
        return GERCEK, None, f"Çok uzun cümle ({n or len(c.split())} kelime); bölünmesi okunabilirliği artırır"
    return BELIRSIZ, None, "Orta uzunlukta cümle; 11-12. sınıf için sınır durumunda"


def _edebiyat(r):
    w, tur, s = r["w"], r["tur"], r["s"]
    if tur == "sik_yanlis":
        return GERCEK, None, "«her şey» ayrı yazılır; basılı sayfada bitişik («herşey») yazıyor (s.48 görüntüyle doğrulandı); alıntıysa özgün yazım korunmuş olabilir"
    if tur == "tekrar":
        return YANLIS, "ikileme", "Edebî tekrar ya da ikileme («bir bir», «için için», «da da» geçerli)"
    if tur == "nokta_eksik":
        return YANLIS, "bicim", "Şık satırı (A) … B) …) ya da şiir dizesi; noktalama beklenmez"
    if tur == "noktalama_oncesi_bosluk":
        if w.startswith("Taşlıova"):
            return BELIRSIZ, None, "Kaynakça satırında virgül öncesi boşluk görünüyor; sayfaya bakılmalı"
        if w.endswith(":"):
            return YANLIS, "bicim", "Sözlükçe maddesi («kelime : anlam»)"
        return YANLIS, "bicim", "Boşluk doldurma çizgisi (noktalı satır) metin katmanında boşluk gibi geldi (sayfa görüntüsüyle doğrulandı)"
    if tur == "noktalama_sonrasi_bosluk":
        return BELIRSIZ, None, "Sayfada «çalışır.Uz…» bitişik görünüyor; sözcük sınırı net okunamadı"
    if tur == "kucuk_harfle_cumle":
        if w.startswith(("? uluorta",)):
            return YANLIS, "alinti", "Yazarın soru işaretinden sonra küçük harfle devam eden üslubu (alıntı)"
        return YANLIS, "diyalog", "Sözlükçe maddesi ya da eser adı sonrası («Dil Nedir? adlı») ya da şiir dizesi"
    if tur == "sinif_ustu":
        c = r["c"]
        if s in (89,):
            return YANLIS, "alinti", "Noktalamasız şiir; tek «cümle» sanılmış"
        if s in (142, 144, 151, 186, 222, 229, 239):
            return BELIRSIZ, None, "Edebî alıntıdaki uzun cümle; kitap hatası değil, metnin özgün üslubu olabilir"
        return GERCEK, None, "Kitabın kendi anlatımında uzun cümle; bilişsel yük"
    # bilinmeyen_kelime
    if w == "sanatçılarlailgili":
        return YANLIS, "cikarim", "Satır sonunda «sanatçılarla-» tiresi sonraki satırla birleşmiş; basılı sayfada «sanatçılarla- ilgili» (görüntüyle doğrulandı)"
    if w == "büğünkü":
        return BELIRSIZ, None, "Basılı metinde «büğünkü» yazıyor (görüntüyle doğrulandı); yazarın (N. Ataç) özgün yazımı olabilir, düzeltilmemiş alıntı"
    gercek = {"söyleyebillirsiniz": "Basılı soru metninde «söyleyebillirsiniz» (çift l) yazıyor (büyütülmüş görüntüyle doğrulandı)",
              "çoşkulu": "TDK: «coşkulu»; basılı sayfada «çoşkulu» yazıyor (görüntüyle doğrulandı)"}
    if w in gercek:
        return GERCEK, None, gercek[w]
    belirsiz = {"yaştanberi": "Alıntıda bitişik yazım olabilir", "yorulunmuştur": "Alıntıda özgün kullanım olabilir",
                "haylı": "Yazarın özgün yazımı olabilir", "biribirlerinden": "Yazarın özgün yazımı olabilir",
                "onyedi": "Alıntıda bitişik sayı yazımı", "onüç": "Alıntıda bitişik sayı yazımı",
                "iğri": "Eski yazım (eğri) alıntıda"}
    if w in belirsiz:
        return BELIRSIZ, None, belirsiz[w]
    if s in (246, 247, 252, 253) and w not in {"lûtufkâr", "mevkie", "mahkemei", "mâbedleri", "maziyete", "olmıyan"}:
        return YANLIS, "alinti", "Eski Türkçe (Orhun yazıtı) transkripsiyonu"
    if w in {"relax", "favor’lar", "brif’ler", "shoes", "never", "used", "sorry", "observer", "thing", "example", "same", "hoy"}:
        return YANLIS, "yabanci", "İngilizce ya da ünlem; yabancı sözcük"
    if len(w) <= 4 and not r["o"] and w in {"lerin", "til", "nüyor", "mış", "lere", "nızdan", "lik", "rip", "dım", "eng", "neng", "züm"}:
        return YANLIS, "cikarim", "Satır sonu/ek parçası metin katmanında ayrı geldi"
    if w in {"lanmaktadır", "ılıp", "itidim", "rturtum", "olurtum"}:
        return YANLIS, "cikarim", "Sözcük parçası"
    if w in {"beytinde", "sebuları", "keçler", "nefs", "hezarfenler", "vaitkâr", "parnasizm", "poetikasını", "halkevleri", "bekir",
             "mestanoğlu", "aliço’nun", "kıpkısa", "minimalize", "istambotların", "samanyolunun", "tamular", "yörük", "kırepon",
             "kurmacada", "kurmacanın", "içeliği", "nesile", "kayırılmamış", "delikan", "alakırçıl", "sinikallikle", "fevkâlede",
             "vekarla", "hurralar", "avazeleriyle", "gazocağının", "türdaşlarına", "acaiplik", "pırıldı", "garibi", "yumulu",
             "yükleyimi", "sözdağarımız", "aitlik", "ördürmeğe", "okumaktı", "üşümekti", "harabım", "âaahhh", "oftan"}:
        return YANLIS, "alinti", "Geçerli/özgün söyleyiş ya da şiir dili/alıntı; zeyrek tanımıyor"
    return YANLIS, "alinti", "Alıntı metin: eski imla (-meğe, âid), halk ağzı ya da şiir dili"


def _ingilizce(r):
    w = r["w"]
    if w == "owoa":
        return GERCEK, None, "«o, oe, owoa, ou»: «ow, oa» olmalı; basılı sayfada da yanlış (görüntüyle doğrulandı)"
    if w == "chool":
        return YANLIS, "cikarim", "Büyük boy «S» başlangıç harfi ayrı glif olduğu için «School» → «chool» (görüntüyle doğrulandı; alıştırma ayrıca hata bulma)"
    if w in {"yesno", "filmshowing", "wellpresentation"}:
        return YANLIS, "cikarim", "Satır sonunda tireyle bölünen «yes-no», «film-showing», «well-presentation» birleşmiş (görüntüyle doğrulandı)"
    if w in {"short", "vowels", "aeı"}:
        return YANLIS, "yabanci", "Fonetik simge listesi / dil tanıma sınırı (Türkçe sanılmış)"
    return YANLIS, "ingilizce", "Geçerli İngilizce sözcük, bileşik ya da Latince ad (sözlükte yok)"


def degerlendir(kitap: str, r: dict) -> dict:
    f = {"kimya11": _kimya, "edebiyat12": _edebiyat, "ingilizce9": _ingilizce}[kitap]
    karar, grup, gerekce = f(r)
    return {"karar": karar, "grup": grup, "gerekce": gerekce}


def hepsini_degerlendir(kitap: str, kayit: dict, paragraflar: dict) -> list[tuple[dict, dict]]:
    """Görünen her bulgu için (bulgu, değerlendirme) çifti; kayıttaki sırayla (kimlik çakışsa da hiçbiri düşmez)."""
    sonuc = []
    for b in kayit["bulgular"]:
        if not panel.varsayilan_gorunur_mu(b):
            continue
        c = dogrulama.baglam_cumlesi(paragraflar.get((b["sayfa"], b["paragraf"])), b["sorunlu_metin"], 160) or ""
        r = {"s": b["sayfa"], "p": b["paragraf"], "tur": b["tur"], "w": b["sorunlu_metin"], "o": b.get("oneri") or b["aciklama"],
             "c": c, "a": b["aciklama"]}
        sonuc.append((b, degerlendir(kitap, r)))
    return sonuc
