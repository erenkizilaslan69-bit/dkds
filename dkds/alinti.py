"""Alıntı / eski metin paragraflarını tanıma (v2 iyileştirmesi; kural katmanı).

Edebiyat kitapları edebî metinleri, eski imlalı yazıları, şiirleri ve yazıtları bilerek ÖZGÜN yazımlarıyla basar ("yaştanberi",
"vermeğe", "Tengri͡ teğ"). Yazım analizörü bunlara «bilinmeyen kelime» der; bunlar kitabın hatası değildir.

Bu modül analizi DEĞİŞTİRMEZ: kayıttaki bulgular aynı kalır. Çıkarılmış paragraflara (tür: baslik / etiket / govde / soru / liste) bakıp
hangi paragrafların alıntı olduğunu söyler; panel bu paragraflardaki YAZIM bulgularını «Alıntı metin – özgün yazım olabilir» katmanına
alır (silmez, varsayılan görünümde en sona koyar). PyMuPDF'e bağlı değildir.

Kurallar (biri yeterli; ilk üçü kitabın düzeninden, kalanı metinden gelir):
  1. Metin bloğu: edebî metin, kitapta bir kaynak etiketiyle («Bilge Karasu, Kılavuz», «Kök Türk Yazıtları’ndan») ya da «Yazarın Biyografisi /
     Bilgi Kutusu / Metin ve Türle İlgili Açıklamalar / METİN BİTERKEN...» gibi bir kutu başlığıyla biter. Bu işaretten geriye doğru,
     başlığa (ya da başka bir etikete) ve soru/yönerge paragrafına kadar olan gövde paragrafları alıntıdır.
  2. Paragrafın sonunda parantez içinde kaynak: «(Sait Faik, Alemdağ’da Var Bir Yılan)».
  3. Yazıt transkripsiyonu: birleştirici işaret (tengri͡), «(G 12)» satır numarası, köşeli parantezli eksik harf.
  4. Eski imla: -meğe / -mağa ekleri (bugünkü yazım -meye / -maya).
  5. Büyük harfsiz, noktalamasız dize akışı (şiir: «cazgır vur ha vur vur davul ...»).
  6. Çok yüksek bilinmeyen kelime oranı (≥ 3 farklı kelime ve ≥ %8).
  7. Soru/yönerge paragrafında, en az 5 kelimelik tırnaklı bir parçanın içinde kalan bulgu: soru okunan edebî metinden cümle alıntılar
     («7. Metinde “Gök, hava, toprak, herşey beyaz…” cümlesinde…»). Bu kural bulgu düzeyindedir; paragrafın geri kalanı alıntı sayılmaz.
Ders kitabının kendi anlatımı (başlık, yönerge, soru, biyografi, kutu metni) bu kurallarla alıntı sayılmaz.
"""
from __future__ import annotations

import re
from collections import defaultdict

SONUC_ANAHTARI = "alinti"
KATMAN_METNI = "Alıntı metin – özgün yazım olabilir"

NEDENLER = {
    "blok": "kaynak etiketi ya da kutu başlığıyla biten edebî metin bloğu",
    "kaynak_parantezi": "paragrafın sonunda parantez içinde kaynak",
    "transkripsiyon": "yazıt transkripsiyonu işaretleri",
    "eski_imla": "eski imla eki (-meğe/-mağa)",
    "siir": "büyük harfsiz, noktalamasız dize akışı",
    "yogun_bilinmeyen": "çok yüksek bilinmeyen kelime oranı",
    "tirnak_alintisi": "soru/yönergede okunan metinden tırnaklı alıntı",
    "yapay_zeka": "yapay zekâ: eski metin / ağız / edebî alıntı",
}

_BUYUK = "A-ZÇĞİÖŞÜÂÎÛ"
_KELIME = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")

# Metni bitiren kutu/etiket başlıkları (küçük harfle başlangıç eşleşmesi)
_KUTU_BITIRICI = ("bilgi kutusu", "yazarın biyografisi", "şairin biyografisi", "sanatçının biyografisi", "şair ve yazarın biyografisi",
                  "metin ve türle ilgili", "metin ve tür", "metinde geçen bazı kelime")
_BASLIK_BITIRICI = ("metin biterken",)
# Kaynak etiketi olmayan, kutu/etkinlik başlığı olan sözcükler
_ETIKET_DISI = ("kutu", "hazırlık", "biyografi", "açıklama", "etkinlik", "metin", "sözlük", "ünite", "soru", "değerlendirme", "uygulama",
                "çalışma", "görsel", "kaynak", "tema", "okuma", "dinleme", "yazma", "konuşma", "dil bilgisi", "anlatım", "bölüm", "günümüz",
                "ödev", "proje", "özet", "bilgi", "not", "kavram", "tanım", "örnek", "alıştırma", "sınav", "test", "tablo", "şekil", "harita")

_SORU_BASI = re.compile(r"^\s*(?:\d+\s*[.)]|[a-eçA-E]\s*\))\s")
_YONERGE = re.compile(r"(?:yınız|yiniz|ınız|iniz|unuz|ünüz|sınız|siniz|sunuz|sünüz|yın|yin|yun|yün)\s*[.:?!]?\s*$", re.IGNORECASE)
_YONERGE_IFADE = re.compile(r"\b(?:aşağıdaki|yukarıdaki|verilen)\b|\bokuduğunuz\b|\bmetinde\b|\bmetnin\b|\bsizce\b|\bnasıl\b.*\?\s*$", re.IGNORECASE)

# «(Sait Faik, Alemdağ’da Var Bir Yılan)»: yazar adının bütün sözcükleri büyük harfle başlar (Latince tür adı «(Pinus burutiya, Kızılçam)» değil)
_KAYNAK_PARANTEZ = re.compile(rf"\(\s*(?:[{_BUYUK}][^\W\d_]+\.?\s+){{1,3}}[{_BUYUK}][^\W\d_]+,\s*[{_BUYUK}][^()]{{2,70}}\)\s*$")
_ESKI_IMLA = re.compile(r"\b\w{2,}m[ae]ğ[ae]\b|\b\w{2,}m[aı]ğ[aı]\b", re.IGNORECASE)
# Yazıt transkripsiyonu: bağlayıcı yay işareti (tengri͡) ve «(G 12)» / «(D 3)» satır numaraları. (Yalnızca bu işaretler: çıkarım
# artığı olan ayırıcı işaretler (ö̈ gibi U+0308) transkripsiyon değildir.)
_TRANSKRIPSIYON = re.compile(r"[\u0361\u035c\u0362]|\((?:[GD])\s?\d{1,2}\)")
_CUMLE_NOKTA = re.compile(r"[.!?…:;]")


def _kucuk(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def kaynak_etiketi_mi(p: dict) -> bool:
    """«Ad Soyad, Eser» ya da yalnızca «Ad Soyad» biçiminde kısa etiket (edebî metnin kaynağı)."""
    if p["tur"] != "etiket":
        return False
    m = p["metin"].strip()
    k = _kucuk(m)
    kelimeler = m.split()
    if not 2 <= len(kelimeler) <= 9 or any(c.isdigit() for c in m) or any(a in k for a in _ETIKET_DISI):
        return False
    # Jenerik/kişi adı dışı etiketler: «Dr. Döndü KARACA» (bütün harfi büyük soyadı: künye), tek harf («A B C»), unvan («... Uzmanı»)
    if any(len(w) >= 3 and w.isupper() for w in kelimeler) or any(len(w.strip(".,")) < 2 for w in kelimeler):
        return False
    if re.search(r"(?:uzmanı|tasarımcı\w*|öğretmeni|danışmanı|editörü|yönetmeni)\b", k):
        return False
    if re.search(rf"[{_BUYUK}][^\W\d_]+['’](?:n?dan|n?den|ten|tan)$", m):  # «Kök Türk Yazıtları’ndan»
        return True
    ilk = m.split(",")[0].split()
    if not 2 <= len(ilk) <= 4 or not all(s[0].isupper() for s in ilk):
        return False
    return "," in m or len(kelimeler) <= 3


def _kutu_bitirici_mi(p: dict) -> bool:
    k = _kucuk(p["metin"].strip())
    if p["tur"] == "etiket" and k.startswith(_KUTU_BITIRICI):
        return True
    if p["tur"] == "baslik" and k.startswith(_BASLIK_BITIRICI):
        return True
    return k.startswith("metinde geçen bazı kelime")


def soru_ya_da_yonerge_mi(metin: str) -> bool:
    return bool(_SORU_BASI.match(metin) or _YONERGE.search(metin.strip()) or _YONERGE_IFADE.search(metin))


def _virgullu_kaynak_mi(p: dict) -> bool:
    m = p["metin"].strip()
    return kaynak_etiketi_mi(p) and "," in m[:-1]  # «Ad Soyad, Eser» (sondaki virgül: «Kıymetli Anacığım,» mektup hitabı)


# «Yazar, Eser» biçiminde en az bu kadar kaynak etiketi olan kitap edebî metin kitabıdır (edebiyat12: 65; öbür on kitapta en çok 2:
# «Türk Cumhuriyetleri, Türk Bölgeleri» gibi harita açıklamaları)
EDEBI_KITAP_EN_AZ_KAYNAK = 20


def edebi_kitap_mi(paragraflar: list[dict]) -> bool:
    """Kitapta «Ad Soyad, Eser» biçiminde yeterince kaynak etiketi var mı? Yoksa blok kuralı kapalı kalır: fen/sosyal/Türkçe
    kitaplarındaki «Yağda Çözünen Vitaminler», «Bilgi Kutusu» gibi etiketler kaynak etiketi değil, bölüm başlığıdır."""
    return sum(_virgullu_kaynak_mi(p) for p in paragraflar) >= EDEBI_KITAP_EN_AZ_KAYNAK


def _bitirici_mi(p: dict) -> bool:
    return kaynak_etiketi_mi(p) or _kutu_bitirici_mi(p)


def blok_paragraflari(paragraflar: list[dict]) -> set[tuple[int, int]]:
    """Kural 1: bitirici işaretten geriye doğru edebî metin bloğu. `paragraflar` okuma sırasında (sayfa, paragraf).
    Yalnızca edebî kitaplarda (`edebi_kitap_mi`) çalışır."""
    sirali = sorted(paragraflar, key=lambda p: (p["sayfa"], p["paragraf"]))
    sonuc: set[tuple[int, int]] = set()
    if not edebi_kitap_mi(sirali):
        return sonuc
    for i, bitirici in enumerate(sirali):
        if not _bitirici_mi(bitirici):
            continue
        j = i - 1
        toplanan: list[dict] = []
        while j >= 0 and len(toplanan) < 40 and bitirici["sayfa"] - sirali[j]["sayfa"] <= 2:
            p = sirali[j]
            if p["tur"] == "etiket" and _kucuk(p["metin"].strip()).startswith("bilgi kutusu"):
                if toplanan:
                    toplanan.pop()  # kutunun hemen altındaki paragraf kutunun kendi metni (kitabın anlatımı)
                break
            if p["tur"] not in ("govde", "soru", "liste") or soru_ya_da_yonerge_mi(p["metin"]):
                break
            toplanan.append(p)
            j -= 1
        sonuc.update((p["sayfa"], p["paragraf"]) for p in toplanan)
    return sonuc


def metin_nedenleri(metin: str, bilinmeyen: int = 0) -> list[str]:
    """Kurallar 2-6: yalnızca paragrafın kendi metnine (ve bilinmeyen kelime sayısına) bakar."""
    nedenler = []
    if _KAYNAK_PARANTEZ.search(metin.strip()):
        nedenler.append("kaynak_parantezi")
    if _TRANSKRIPSIYON.search(metin) and len(_TRANSKRIPSIYON.findall(metin)) >= 2:
        nedenler.append("transkripsiyon")
    if _ESKI_IMLA.search(metin):
        nedenler.append("eski_imla")
    kelimeler = _KELIME.findall(metin)
    if (len(kelimeler) >= 15 and not any(c.isupper() for c in metin) and len(_CUMLE_NOKTA.findall(metin)) <= 1
            and re.search(r"[çğıöşü]", metin)):  # İngilizce sözlük maddeleri (küçük harfli tanımlar) şiir değildir
        nedenler.append("siir")
    if kelimeler and bilinmeyen >= 3 and bilinmeyen / len(kelimeler) >= 0.08:
        nedenler.append("yogun_bilinmeyen")  # tek başına yetmez: alinti_paragraflari yalnızca aynı sayfada başka kanıt varsa tutar
    return nedenler


def alinti_paragraflari(paragraflar: list[dict], bulgular: list[dict]) -> dict[tuple[int, int], list[str]]:
    """{(sayfa, paragraf): [neden kodları]}: alıntı sayılan paragraflar (yalnızca kural katmanı). Yalnızca edebî kitaplarda
    (`edebi_kitap_mi`: «Yazar, Eser» biçiminde ≥ 20 kaynak etiketi) çalışır; diğer kitaplarda boş döner. Ölçümde (11 kitap) kuralların
    kapısız hâli fen/kimya/biyoloji kitaplarında terim yoğun ve küçük harfli paragrafları (formül listeleri, Latince adlar) yanlışlıkla
    alıntı sayıyordu."""
    bilinmeyen: dict[tuple[int, int], set[str]] = defaultdict(set)
    for b in bulgular:
        if b["kriter"] == "yazim" and b["tur"] == "bilinmeyen_kelime":
            bilinmeyen[(b["sayfa"], b["paragraf"])].add(b["sorunlu_metin"].lower())
    sonuc: dict[tuple[int, int], list[str]] = {}
    if not edebi_kitap_mi(paragraflar):
        return sonuc  # fen/sosyal/Türkçe kitaplarında katman kapalı: ders kitabının kendi metni alıntı sanılmasın
    blok = blok_paragraflari(paragraflar)
    for p in paragraflar:
        anahtar = (p["sayfa"], p["paragraf"])
        if p["tur"] not in ("govde", "soru", "liste"):
            continue  # başlık ve etiketler kitabın kendi yapısıdır
        nedenler = metin_nedenleri(p["metin"], len(bilinmeyen.get(anahtar, ())))
        if anahtar in blok:
            nedenler.insert(0, "blok")
        if nedenler:
            sonuc[anahtar] = nedenler
    # «yogun_bilinmeyen» tek başına kanıt değildir (fen/biyoloji/kimya kitaplarında terim yoğun paragraflar): yalnızca aynı sayfada
    # başka bir kuralla alıntı sayılan paragraf varsa tutulur (Orhun yazıtı sayfası gibi).
    destekli_sayfalar = {k[0] for k, n in sonuc.items() if any(x != "yogun_bilinmeyen" for x in n)}
    for k in list(sonuc):
        if sonuc[k] == ["yogun_bilinmeyen"] and k[0] not in destekli_sayfalar:
            del sonuc[k]
    return sonuc


_TIRNAKLI = re.compile(r"[“\"]([^”\"“]{10,400})[”\"]")


def tirnak_icinde_mi(metin: str, sozcuk: str, en_az_kelime: int = 5) -> bool:
    """`sozcuk`, metindeki en az `en_az_kelime` kelimelik tırnaklı bir parçanın içinde mi (kural 7)."""
    for m in _TIRNAKLI.finditer(metin):
        parca = m.group(1)
        if len(_KELIME.findall(parca)) >= en_az_kelime and re.search(rf"(?<!\w){re.escape(sozcuk.strip())}(?!\w)", parca):
            return True
    return False


# Alıntı katmanına alınmayan bulgu türleri: «sik_yanlis» (herşey, birşey...) kural tabanlı, bilinen sık yazım yanlışıdır; eski metinde
# bile yazarın değil bugünkü baskının yazımıdır ve doğrulama işaretlerinde 5 işaretin 4'ü gerçek hata çıktı.
MUAF_TURLER = ("sik_yanlis",)


def kayda_uygula(bulgular: list[dict], alintilar: dict[tuple[int, int], list[str]],
                 paragraflar: list[dict] | None = None, muaf_turler: tuple[str, ...] = MUAF_TURLER) -> list[dict]:
    """Alıntı paragraflarındaki YAZIM bulgularına `alinti` (neden kodları) ekler; kayıt değişmez, kopya döner. Hiçbir bulgu atılmaz.
    `paragraflar` verilirse kural 7 (soru/yönerge paragrafındaki tırnaklı alıntı) de bulgu düzeyinde uygulanır."""
    turler = {(p["sayfa"], p["paragraf"]): (p["tur"], p["metin"]) for p in (paragraflar or [])}
    sonuc = []
    for b in bulgular:
        if b["kriter"] == "yazim" and b["tur"] not in muaf_turler:
            nedenler = list(alintilar.get((b["sayfa"], b["paragraf"]), []))
            tur, metin = turler.get((b["sayfa"], b["paragraf"]), (None, ""))
            if (not nedenler and tur in ("soru", "liste") and b["tur"] != "noktalama_oncesi_bosluk" and "metin" in _kucuk(metin)
                    and soru_ya_da_yonerge_mi(metin) and tirnak_icinde_mi(metin, _bulgu_sozcugu(b))):
                nedenler = ["tirnak_alintisi"]
            if nedenler:
                b = {**b, SONUC_ANAHTARI: nedenler}
        sonuc.append(b)
    return sonuc


def _bulgu_sozcugu(b: dict) -> str:
    """Bulgunun sorunlu sözcüğü (\"bir bir\" gibi çok sözcüklüyse ilki)."""
    return (b["sorunlu_metin"].split() or [""])[0].strip(".,;:!?")


def neden_metni(nedenler: list[str]) -> str:
    return "; ".join(NEDENLER.get(n, n) for n in nedenler)
