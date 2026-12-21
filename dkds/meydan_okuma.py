"""Canlı meydan okuma: tek bir paragrafı mevcut analizörlerle saniyeler içinde denetler.

Sunumda hocanın kendi yazdığı hataları sistemin canlı bulması için. Tüm kitabı yeniden analiz etmez:
- Yazım: `YazimAnalizoru.paragraf_incele` (kurallar + Zeyrek), kitabın kelime sıklıklarıyla.
- Okunabilirlik: metnin Ateşman puanı ve sınıf referansına göre yorumu (tek birim olarak).
- Tutarlılık: düzenlenmiş paragraf kitabın yerine konup kitap olguları yeniden karşılaştırılır (yalın yıllar da açık:
  "1453" → "1435" bulunur); yalnızca bu paragrafa değen YENİ bulgular gösterilir.
Rastgele hata yerleştirme `degerlendirme.py`'deki yerleştirme işlevlerini kullanır ve bulunan/kaçan skoru verir.
"""
from __future__ import annotations

import html
import json
import random
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import degerlendirme as d
from .analiz.okunabilirlik import (
    Birim, OkunabilirlikAnalizoru, _birim, atesman_duzeyi, cumlelere_ayir, kelimeleri_bul, sayi_yaz,
)
from .analiz.tutarlilik import TutarlilikAnalizoru, celisiyor_mu, eslestir
from .analiz.ulusal_metin import ulusal_metin_sayfalari
from .analiz.oneri import oneri_bul
from .analiz.yazim import (
    _KELIME,
    BILINMEYEN_GUVEN,
    KARAKTER_KAYBI_GUVEN,
    YazimAnalizoru,
    _kelimeler,
    denetlenen_paragraflar,
)
from . import gorunum
from .models import Bulgu, Paragraf

EN_AZ_KELIME = 25
EN_COK_KELIME = 110
HATA_SAYISI = (3, 5)  # rastgele yerleştirilen hata sayısı (alt, üst)
TURKCE_KARAKTER_GUVEN = 0.7
KISA_METIN_KELIME = 40  # ana analizde bundan kısa paragraflar komşularıyla birleştirilir
RENKLER = gorunum.VURGU_ARKA_PLANLARI  # metin içi vurgu arka planları (renk şeması dkds/gorunum.py'de)


@dataclass
class KitapBaglami:
    """Bir kitabın canlı denetim için hazırlanmış hâli (bir kez kurulur, çok kez kullanılır)."""

    kitap: str
    sinif: int | None
    paragraflar: list[Paragraf]
    yazim: YazimAnalizoru
    tutarlilik: TutarlilikAnalizoru
    ozgun_tutarlilik_anahtarlari: set
    olgular: list  # özgün metindeki tutarlılık olguları
    okunabilirlik: OkunabilirlikAnalizoru | None
    kitap_oks: float
    uygun: list[Paragraf]  # rastgele getirilebilir paragraflar
    olgulu: list[Paragraf]  # tarih/sayı içeren ve aynı olgusu başka sayfada da geçen paragraflar


@dataclass
class Vurgu:
    bas: int
    son: int
    tur: str  # yazim | tutarlilik | okunabilirlik | bulundu | kacti
    not_: str = ""


@dataclass
class Kart:
    kriter: str
    tur: str
    aciklama: str
    oneri: str | None
    guven: float | None
    sorunlu: str = ""
    ek: str = ""  # ör. "Kitabın 112. sayfasında «MÖ 7500» yazıyor"


@dataclass
class Denetim:
    metin: str
    kartlar: list[Kart] = field(default_factory=list)
    vurgular: list[Vurgu] = field(default_factory=list)
    atesman: dict | None = None  # puan, duzey, p10, ortanca, kelime, yorum
    sure: float = 0.0
    notlar: list[str] = field(default_factory=list)  # tarih/sayı değişti ama bulgu çıkmadıysa nedeni (bilgi kutusu)
    bulgular: list[Bulgu] = field(default_factory=list)  # yazım + okunabilirlik + tutarlılık (eşleştirme için)
    belirsizler: list[Kart] = field(default_factory=list)  # emin olunamayan çiftler: bulgu değildir, sayıya girmez


# ------------------------------------------------------------------ bağlam


def paragraflari_oku(kitap: str, pdf_yolu: Path, onbellek: Path | None = None) -> tuple[list[Paragraf], list[int]]:
    """Kitabın paragrafları ve kopya katmanlı sayfaları. `onbellek` klasörüne JSON yazılır (PDF'ten yeniyse okunur):
    PDF'i yeniden çıkarmak yaklaşık yarım dakika sürer, önbellekle ilk seçimden sonra anında açılır."""
    from .cikarim import pdf_oku

    pdf_yolu = Path(pdf_yolu)
    dosya = Path(onbellek) / f"{kitap}_meydan.json" if onbellek else None
    if dosya and dosya.exists() and dosya.stat().st_mtime >= pdf_yolu.stat().st_mtime:
        try:
            veri = json.loads(dosya.read_text(encoding="utf-8"))
            return [Paragraf(**{**p, "konum": tuple(p["konum"])}) for p in veri["paragraflar"]], veri["kopya"]
        except (ValueError, KeyError, TypeError):
            pass
    sonuc = pdf_oku(pdf_yolu, ocr=False)
    if dosya:
        dosya.parent.mkdir(parents=True, exist_ok=True)
        dosya.write_text(json.dumps({"paragraflar": [p.__dict__ for p in sonuc.paragraflar],
                                     "kopya": sonuc.kopya_katman_sayfalari}, ensure_ascii=False), encoding="utf-8")
    return sonuc.paragraflar, sonuc.kopya_katman_sayfalari


def baglam_olustur(kitap: str, paragraflar: list[Paragraf], sinif: int | None, yazim: YazimAnalizoru | None = None,
                   bulgulu_paragraflar: set[tuple[int, int]] = frozenset(), kopya_sayfalari=()) -> KitapBaglami:
    """Kitap paragraflarından canlı denetim bağlamı kurar (tutarlılık olguları ve okunabilirlik özeti hesaplanır)."""
    yazim = yazim or YazimAnalizoru()
    denetlenen = denetlenen_paragraflar(paragraflar)
    yazim._kitap_kelimeleri = Counter(k for p in denetlenen for k in _kelimeler(p.metin))
    tutarlilik = TutarlilikAnalizoru(yalin_yillar=True)
    sonuc = tutarlilik.incele(paragraflar)
    anahtarlar = {_bulgu_anahtari(b) for b in sonuc.bulgular}
    sayfalar: dict[tuple, set] = {}
    for o in sonuc.olgular:
        if o.varlik and o.alt == o.ust:
            sayfalar.setdefault((o.anahtar, o.boyut), set()).add(o.sayfa)
    olgulu_kimlik = {(o.sayfa, o.paragraf) for o in sonuc.olgular
                     if o.varlik and o.alt == o.ust and len(sayfalar[(o.anahtar, o.boyut)]) >= 2}
    oku = kitap_oks = None
    if sinif:
        oku = OkunabilirlikAnalizoru(sinif)
        ozet = oku.incele(paragraflar, kopya_sayfalari).ozet
        kitap_oks = ozet.get("ortalama_cumle_uzunlugu", 0.0)
    ulusal = ulusal_metin_sayfalari(paragraflar)
    uygun = [p for p in denetlenen if p.tur == "govde" and p.sayfa not in ulusal
             and EN_AZ_KELIME <= len(p.metin.split()) <= EN_COK_KELIME and len(cumlelere_ayir(p.metin)) >= 2
             and (p.sayfa, p.paragraf) not in bulgulu_paragraflar]
    olgulu = [p for p in uygun if (p.sayfa, p.paragraf) in olgulu_kimlik]
    return KitapBaglami(kitap, sinif, paragraflar, yazim, tutarlilik, anahtarlar, sonuc.olgular, oku,
                        kitap_oks or 0.0, uygun, olgulu)


def _bulgu_anahtari(b: Bulgu) -> tuple:
    return (b.sayfa, b.paragraf, b.ilgili_sayfa, b.ilgili_paragraf, b.tur)


def rastgele_paragraf(baglam: KitapBaglami, rng: random.Random, olgulu: bool = False, haric: tuple | None = None) -> Paragraf:
    """Rastgele uygun paragraf; `olgulu`: tarih/sayı içeren (tutarlılık denenebilen) paragraf. `haric`: (sayfa, paragraf)."""
    havuz = baglam.olgulu if olgulu and baglam.olgulu else baglam.uygun
    adaylar = [p for p in havuz if (p.sayfa, p.paragraf) != haric] or havuz
    if not adaylar:
        raise ValueError("Bu kitapta canlı denetim için uygun paragraf yok")
    return rng.choice(adaylar)


# ------------------------------------------------------------------ denetim


def _yazim_bulgulari(baglam: KitapBaglami, p: Paragraf, metin: str) -> list[Bulgu]:
    yeni = Paragraf(sayfa=p.sayfa, paragraf=p.paragraf, metin=metin, konum=p.konum, tur="govde")
    bulgular = baglam.yazim.paragraf_incele(yeni)
    baglam.yazim._alan_terimlerini_isaretle(bulgular)
    _yazilan_karakter_eksikleri(p, metin, bulgular)
    yazilan = _yazilan_kelimeler(p, metin)
    _cumle_basi_bilinmeyenleri(baglam, p, metin, yazilan, bulgular)
    _oneri_ekle(baglam, yazilan, bulgular)
    return [b for b in bulgular if b.guven >= 0.5 and b.tur not in ("karakter_kaybi", "cikarim_sorunu")]


def _yazilan_kelimeler(p: Paragraf, metin: str) -> set[str]:
    """Kullanıcının yazdığı ya da değiştirdiği (özgün paragrafta olmayan) kelimeler, küçük harfle."""
    return set(Counter(_kelimeler(metin)) - Counter(_kelimeler(p.metin)))


def _cumle_basi_bilinmeyenleri(baglam: KitapBaglami, p: Paragraf, metin: str, yazilan: set[str],
                               bulgular: list[Bulgu]) -> None:
    """Cümle başındaki büyük harf özel isim kanıtı değildir: "Arıdndan" da çözümlenmeli.

    Yalnızca canlı sayfada ve yazılan kelimede: kitap analizinde bu kural yanlış alarm veriyor (cümle başındaki yabancı
    adlar ve alan terimleri: "Joule", "Ökaryot"). Cümle ortasındaki büyük harfli kelimelere dokunulmaz."""
    morfoloji = baglam.yazim.morfoloji
    if morfoloji is None:
        return
    raporlanan = {k for b in bulgular for k in _kelimeler(b.sorunlu_metin)}
    for m in _KELIME.finditer(metin):
        kelime = m.group()
        once = metin[: m.start()].rstrip()
        if not (kelime[0].isupper() and kelime[1:].islower()) or (once and not once.endswith((".", "!", "?"))):
            continue
        govde = _kelimeler(kelime)[0]
        if len(govde) <= 2 or govde not in yazilan or govde in raporlanan or morfoloji.gecerli_mi(govde, ozel_isim=True):
            continue
        bulgular.append(Bulgu(sayfa=p.sayfa, paragraf=p.paragraf, kriter="yazim", sorunlu_metin=kelime,
                              aciklama=f"'{govde}' Türkçe kök ve eklere ayrılamadı; yazım hatası olabilir.",
                              guven=BILINMEYEN_GUVEN, oneri=None, konum=p.konum, tur="bilinmeyen_kelime"))


def _oneri_ekle(baglam: KitapBaglami, yazilan: set[str], bulgular: list[Bulgu]) -> None:
    """Yazılan bilinmeyen kelimelere tek işlemlik düzeltme önerisi (bkz. analiz/oneri.py)."""
    for b in bulgular:
        kelimeler = _kelimeler(b.sorunlu_metin)
        if b.tur != "bilinmeyen_kelime" or b.oneri or len(kelimeler) != 1 or kelimeler[0] not in yazilan \
                or "-" in kelimeler[0]:
            continue
        govde = kelimeler[0]
        oneri = oneri_bul(govde, baglam.yazim.morfoloji.gecerli_mi, baglam.yazim._kitap_kelimeleri)
        if oneri is None:
            continue
        if b.sorunlu_metin[0].isupper():
            oneri = ("İ" if oneri[0] == "i" else oneri[0].upper()) + oneri[1:]
        b.oneri = oneri + b.sorunlu_metin[len(govde):]  # kesme işaretli ek korunur


def _yazilan_karakter_eksikleri(p: Paragraf, metin: str, bulgular: list[Bulgu]) -> None:
    """Kullanıcının yazdığı "oldukca" PDF sorunu değil yazım hatasıdır.

    Kitap analizinde Türkçe karakterle geçerli olan çözümsüz kelime «karakter kaybı» (çıkarım sorunu) sayılıp gizlenir.
    Canlı sayfada yalnızca özgün paragrafta OLMAYAN (kullanıcının yazdığı ya da değiştirdiği) kelime için «Türkçe
    karakter eksik olabilir» bulgusuna çevrilir; özgün metindeki yazı tipi kaynaklı olanlar gizli kalır."""
    yazilan = _yazilan_kelimeler(p, metin)
    for b in bulgular:
        kelimeler = _kelimeler(b.sorunlu_metin)
        if b.tur != "karakter_kaybi" or b.guven != KARAKTER_KAYBI_GUVEN or not set(kelimeler) & yazilan:
            continue
        b.tur, b.guven = "turkce_karakter", TURKCE_KARAKTER_GUVEN
        b.aciklama = f"Türkçe karakter eksik olabilir: {b.oneri}"


def _okunabilirlik(baglam: KitapBaglami, p: Paragraf, metin: str):
    """(bilgi sözlüğü, bulgu ya da None). Metin tek birim olarak değerlendirilir."""
    if baglam.okunabilirlik is None:
        return None, None
    birim: Birim = _birim(p.sayfa, [Paragraf(sayfa=p.sayfa, paragraf=p.paragraf, metin=metin, konum=p.konum)])
    if not birim.metrikler.hazir:
        return None, None
    esik = baglam.okunabilirlik.esik_belirle([birim])
    puan = birim.metrikler.atesman
    kelime = len(kelimeleri_bul(metin))
    bilgi = {"puan": puan, "duzey": atesman_duzeyi(puan), "p10": esik.p10, "ortanca": esik.ortanca, "kelime": kelime,
             "oks": birim.metrikler.ortalama_cumle_uzunlugu, "sinif": baglam.sinif}
    zor = puan < esik.p10
    bilgi["yorum"] = (f"Ateşman {sayi_yaz(puan)}: {baglam.sinif}. sınıf kitaplarındaki paragrafların %90'ından daha zor "
                      f"(sınır {sayi_yaz(esik.p10)}, ortanca {sayi_yaz(esik.ortanca)})." if zor else
                      f"Ateşman {sayi_yaz(puan)}: {baglam.sinif}. sınıf için normal aralıkta "
                      f"(sınır {sayi_yaz(esik.p10)}, ortanca {sayi_yaz(esik.ortanca)}).")
    if kelime < KISA_METIN_KELIME:
        bilgi["yorum"] += f" Metin kısa ({kelime} kelime); kitap analizinde komşu paragraflarla birleştirilirdi."
    bulgu = baglam.okunabilirlik._bulgu(birim, esik, baglam.kitap_oks) if zor else None
    return bilgi, bulgu


def _tutarlilik(baglam: KitapBaglami, p: Paragraf, metin: str):
    """Düzenlenmiş paragraf kitabın yerine konarak yeniden karşılaştırılır; paragrafa değen YENİ bulgular döner."""
    degisik = [Paragraf(sayfa=q.sayfa, paragraf=q.paragraf, metin=metin, konum=q.konum, tur=q.tur)
               if (q.sayfa, q.paragraf) == (p.sayfa, p.paragraf) else q for q in baglam.paragraflar]
    sonuc = baglam.tutarlilik.incele(degisik)
    kimlik = (p.sayfa, p.paragraf)
    bulgular = [b for b in sonuc.bulgular
                if kimlik in ((b.sayfa, b.paragraf), (b.ilgili_sayfa, b.ilgili_paragraf))
                and _bulgu_anahtari(b) not in baglam.ozgun_tutarlilik_anahtarlari]
    belirsiz = [x for x in sonuc.belirsizler if kimlik in ((x.a.sayfa, x.a.paragraf), (x.b.sayfa, x.b.paragraf))]
    return bulgular, belirsiz, sonuc


KAYNAK_YOK = ("Bu bilgi kitabın başka bir yerinde geçmiyor; karşılaştırılacak kaynak yok. "
              "Tutarlılık denetimi yalnızca kitap içi çelişkileri bulur.")
BELIRSIZ_NOTU = "Bu değişiklik belirsiz bulundu; ileride yapay zekâ (LLM) desteğiyle değerlendirilecek."


def _degisen_olgu_notlari(baglam: KitapBaglami, p: Paragraf, sonuc, bulgular: list[Bulgu], belirsiz: list) -> list[str]:
    """Kullanıcının değiştirdiği tarih/sayı için tutarlılık bulgusu çıkmadıysa nedenini açıklayan notlar."""
    kimlik = (p.sayfa, p.paragraf)
    once = Counter(o.ifade for o in baglam.olgular if (o.sayfa, o.paragraf) == kimlik)
    sonra = [o for o in sonuc.olgular if (o.sayfa, o.paragraf) == kimlik]
    kalan = Counter(once)
    yeni = []
    for o in sonra:
        if kalan[o.ifade] > 0:
            kalan[o.ifade] -= 1
        else:
            yeni.append(o)
    kaybolan = [i for i, n in kalan.items() for _ in range(n)]
    raporlanan = {b.ifade for b in bulgular if (b.sayfa, b.paragraf) == kimlik} | \
                 {b.ilgili_ifade for b in bulgular if (b.ilgili_sayfa, b.ilgili_paragraf) == kimlik}
    belirsiz_ifadeler = {o.ifade for x in belirsiz for o in (x.a, x.b) if (o.sayfa, o.paragraf) == kimlik}
    notlar: list[str] = []
    for o in yeni:
        etiket = f"«{o.ifade}»: "
        if o.ifade in raporlanan:
            continue
        if o.ifade in belirsiz_ifadeler:
            notlar.append(etiket + BELIRSIZ_NOTU)
            continue
        if not o.varlik:
            notlar.append(etiket + "Cümlede bu bilginin hangi varlığa ait olduğu (özel isim) bulunamadığı için karşılaştırılamadı.")
            continue
        digerleri = [k for k in sonuc.olgular if k.boyut == o.boyut and (k.sayfa, k.paragraf) != kimlik
                     and (k.anahtar == o.anahtar or set(k.anahtarlar) & set(o.anahtarlar))]
        # farklı nicelik türleri (dönme / dolanma gibi) aynı bilgi sayılmaz: kaynak yok demektir
        digerleri = [k for k in digerleri if not (k.tur and o.tur and k.tur != o.tur)]
        if not digerleri:
            notlar.append(etiket + KAYNAK_YOK)
            continue
        tutarli = [k for k in digerleri if not celisiyor_mu(o, k)]
        if tutarli:
            k = tutarli[0]
            notlar.append(etiket + f"Kitabın {k.sayfa}. sayfasındaki «{k.ifade}» ile tutarlı (fark yok ya da yuvarlama "
                                   "toleransı içinde); çelişki yok.")
            continue
        siniflar = [eslestir(o, k) for k in digerleri]
        if any(sinif == "belirsiz" for sinif, _ in siniflar):
            notlar.append(etiket + BELIRSIZ_NOTU)
        else:
            k = digerleri[0]
            notlar.append(etiket + f"Kitaptaki «{k.ifade}» (s.{k.sayfa}) farklı bir nicelik olarak sınıflandı "
                                   f"({siniflar[0][1]}); çelişki sayılmadı.")
    if kaybolan and not yeni:
        notlar.append(f"«{kaybolan[0]}» değiştirildi ve artık tarih ya da ölçü olarak tanınmıyor (yıl 1000-2029 aralığında "
                      "değil ya da ifade bozuldu); karşılaştırılamadı.")
    return notlar


def _bul(metin: str, aranan: str, kullanilan: Counter) -> tuple[int, int] | None:
    """`aranan` ifadenin sıradaki (daha önce vurgulanmamış) geçişinin konumu."""
    if not aranan:
        return None
    sira = kullanilan[aranan]
    desen = re.compile((r"(?<!\w)" if aranan[0].isalnum() else "") + re.escape(aranan) + (r"(?!\w)" if aranan[-1].isalnum() else ""))
    eslesmeler = list(desen.finditer(metin))
    if not eslesmeler:
        return None
    m = eslesmeler[min(sira, len(eslesmeler) - 1)]
    kullanilan[aranan] += 1
    return m.start(), m.end()


def denetle(baglam: KitapBaglami, p: Paragraf, metin: str) -> Denetim:
    """Metni (paragrafın düzenlenmiş hâli) yazım, okunabilirlik ve tutarlılık açısından denetler."""
    baslangic = time.time()
    sonuc = Denetim(metin=metin)
    kullanilan: Counter = Counter()

    for b in sorted(_yazim_bulgulari(baglam, p, metin), key=lambda b: metin.find(b.sorunlu_metin)):
        sonuc.bulgular.append(b)
        konum = _bul(metin, b.sorunlu_metin, kullanilan)
        if konum:
            sonuc.vurgular.append(Vurgu(*konum, "yazim", b.aciklama))
        sonuc.kartlar.append(Kart("yazim", b.tur, b.aciklama, b.oneri, b.guven, b.sorunlu_metin))

    bilgi, bulgu = _okunabilirlik(baglam, p, metin)
    sonuc.atesman = bilgi
    if bulgu:
        sonuc.bulgular.append(bulgu)
        sonuc.kartlar.append(Kart("okunabilirlik", bulgu.tur, bulgu.aciklama, bulgu.oneri, bulgu.guven))

    tutarlilik, belirsiz, tut_sonuc = _tutarlilik(baglam, p, metin)
    sonuc.notlar = _degisen_olgu_notlari(baglam, p, tut_sonuc, tutarlilik, belirsiz) if metin != p.metin else []
    kimlik = (p.sayfa, p.paragraf)
    for b in tutarlilik:
        sonuc.bulgular.append(b)
        benim_ifadem, diger_ifade, diger_sayfa = ((b.ifade, b.ilgili_ifade, b.ilgili_sayfa)
                                                  if (b.sayfa, b.paragraf) == kimlik else (b.ilgili_ifade, b.ifade, b.sayfa))
        konum = _bul(metin, benim_ifadem or "", kullanilan)
        if konum:
            sonuc.vurgular.append(Vurgu(*konum, "tutarlilik", b.aciklama))
        sonuc.kartlar.append(Kart("tutarlilik", b.tur, b.aciklama, b.oneri, b.guven, benim_ifadem or "",
                                  f"Kitabın {diger_sayfa}. sayfasında «{diger_ifade}» yazıyor; burada «{benim_ifadem}»."))
    for x in belirsiz:
        sonuc.belirsizler.append(Kart("tutarlilik", "belirsiz", f"«{x.varlik}» için {x.a.sayfa}. ve {x.b.sayfa}. sayfadaki değerler "
                                  f"(«{x.a.ifade}», «{x.b.ifade}») farklı ama aynı nicelik olup olmadığı anlaşılamadı: {x.neden}.",
                                  "Basılı sayfalarda kontrol edin.", None))
    sonuc.sure = time.time() - baslangic
    return sonuc


# ------------------------------------------------------------------ rastgele hata yerleştirme


@dataclass
class HataSonucu:
    metin: str
    yerlestirmeler: list[d.Yerlestirme]
    vurgular: list[Vurgu] = field(default_factory=list)  # yerleştirilen hatanın metindeki yeri (bulundu/kaçtı)


def rastgele_hata_yerlestir(baglam: KitapBaglami, p: Paragraf, rng: random.Random, adet: int | None = None) -> HataSonucu:
    """Paragrafın ÖZGÜN metnine 3-5 hata yerleştirir (degerlendirme.py işlevleriyle)."""
    adet = adet or rng.randint(*HATA_SAYISI)
    gecerli = baglam.yazim.morfoloji.gecerli_mi if baglam.yazim.morfoloji else None
    metin = p.metin
    yerlestirmeler: list[d.Yerlestirme] = []

    def ekle(tur, kriter, once, sonra, notlar=()):
        yerlestirmeler.append(d.Yerlestirme(baglam.kitap, kriter, tur, p.sayfa, p.paragraf, once, sonra, notlar=list(notlar)))

    cumle_sayisi = len(cumlelere_ayir(metin))
    turler = [t for t in d.YAZIM_TURLERI]
    uzun = cumle_sayisi >= 4 and baglam.okunabilirlik is not None
    if uzun:
        turler.remove("kucuk_harfle_cumle")  # cümle birleştirme cümle başlarını değiştirir
        yeni = d.cumleleri_birlestir(metin, 3)
        if yeni:
            ekle("uzun_cumle_uclu", "okunabilirlik", f"{cumle_sayisi} cümle", f"{len(cumlelere_ayir(yeni))} cümle")
            metin = yeni
    olgu = next((o for o in baglam.olgular if (o.sayfa, o.paragraf) == (p.sayfa, p.paragraf) and o.varlik and o.alt == o.ust
                 and o.varlik_kaynagi == "cumle" and d._SAYI.search(o.ifade) and o.deger
                 and any(q.anahtar == o.anahtar and q.boyut == o.boyut and q.sayfa != o.sayfa for q in baglam.olgular)), None)
    if olgu is not None and not uzun:
        yeni_cumle = d.olgu_cumlesini_degistir(olgu, d.CELISKI_ORANI)
        if yeni_cumle and olgu.cumle in metin:
            metin = metin.replace(olgu.cumle, yeni_cumle, 1)
            ekle("tarih_sayi", "tutarlilik", olgu.ifade, _degisen_ifade(olgu, yeni_cumle), [olgu.varlik])
    yazim_turleri = turler[:]
    rng.shuffle(yazim_turleri)
    hedef = max(adet - len(yerlestirmeler), 0)
    for tur in yazim_turleri:
        if hedef <= 0:
            break
        sonuc = d.yazim_hatasi_yerlestir(metin, tur, rng, gecerli)
        if sonuc is None:
            continue
        yeni_metin, once, sonra, notlar = sonuc
        metin = yeni_metin
        ekle(tur, "yazim", once, sonra, notlar)
        hedef -= 1
    return HataSonucu(metin, yerlestirmeler)


def _degisen_ifade(olgu, yeni_cumle: str) -> str:
    """Yeni cümlede olgunun yerine geçen ifade (ör. «460.800 km»)."""
    bas = olgu.cumle.find(olgu.ifade)
    uzunluk = len(olgu.ifade) + len(yeni_cumle) - len(olgu.cumle)
    return yeni_cumle[bas:bas + uzunluk]


def hata_skoru(baglam: KitapBaglami, p: Paragraf, hata: HataSonucu, denetim: Denetim) -> list[d.Yerlestirme]:
    """Yerleştirilen hataların bulunup bulunmadığını işaretler ve metindeki yerlerini renklendirir."""
    for y in hata.yerlestirmeler:
        y.bulundu = False
    for y in hata.yerlestirmeler:
        for b in denetim.bulgular:
            if y.kriter == "yazim" and d._yazim_eslesir(y, b):
                y.bulundu, y.sonuc = True, f"{b.tur} (güven {b.guven:.2f})"
            elif y.kriter == "okunabilirlik" and b.kriter == "okunabilirlik" and b.tur == "sinif_ustu":
                y.bulundu, y.sonuc = True, f"sınıf üstü (güven {b.guven:.2f})"
            elif y.kriter == "tutarlilik" and b.kriter == "tutarlilik":
                y.bulundu, y.sonuc = True, f"{b.tur} (güven {b.guven:.2f})"
    for y in hata.yerlestirmeler:
        if not y.bulundu:
            y.sonuc = kacma_nedeni(y, denetim)
    kullanilan: Counter = Counter()
    hata.vurgular = []
    for y in hata.yerlestirmeler:
        if y.kriter == "okunabilirlik":
            continue
        konum = _bul(denetim.metin, y.sonra, kullanilan)
        if konum:
            hata.vurgular.append(Vurgu(*konum, "bulundu" if y.bulundu else "kacti", y.sonuc or "bulunamadı"))
    return hata.yerlestirmeler


def kacma_nedeni(y: d.Yerlestirme, denetim: Denetim) -> str:
    """Kaçan yerleştirme için skor tablosundaki açıklama."""
    if y.kriter == "yazim" and "geçerli kelime oldu" in y.notlar:
        return "Kaçtı – geçerli bir kelime oluştu"
    if y.tur == "kelime_tekrari":
        return "Kaçtı – içerik sözcüğü tekrarı ikilemeden ayırt edilemez (yalnızca bağlaç ve yüklem ekli tekrar bulunur)"
    if y.kriter == "tutarlilik":
        return "Kaçtı – " + (denetim.notlar[0].split(": ", 1)[-1] if denetim.notlar else "kitapta karşılaştırılacak çelişen değer bulunamadı")
    if y.kriter == "okunabilirlik":
        return "Kaçtı – Ateşman puanı sınıf eşiğinin altına düşmedi"
    return "Kaçtı – bulgu üretilmedi"


def skor_metni(yerlestirmeler: list[d.Yerlestirme]) -> str:
    bulunan = sum(1 for y in yerlestirmeler if y.bulundu)
    return f"Yerleştirilen {len(yerlestirmeler)} hatadan {bulunan} tanesi bulundu."


YERLESTIRME_ADLARI = {
    "harf_silme": "Harf silme", "harf_degistirme": "Harf değiştirme", "harf_yer_degistirme": "İki harfin yer değiştirmesi",
    "kelime_tekrari": "Kelime tekrarı", "noktalama_oncesi_bosluk": "Noktalamadan önce boşluk",
    "kucuk_harfle_cumle": "Cümleyi küçük harfle başlatma", "tarih_sayi": "Tarih / sayı değiştirme",
    "uzun_cumle_uclu": "Cümleleri birleştirip uzun cümle yapma",
}


# ------------------------------------------------------------------ görüntüleme


def vurgulu_html(metin: str, vurgular: list[Vurgu]) -> str:
    """Metni HTML'e çevirir; vurgulu aralıklar renkli <mark> olur (çakışanlarda ilk gelen kalır)."""
    parcalar, konum = [], 0
    for v in sorted(vurgular, key=lambda v: (v.bas, v.son)):
        if v.bas < konum:
            continue
        parcalar.append(html.escape(metin[konum:v.bas]))
        cizgi = gorunum.VURGU_CIZGILERI.get(v.tur, "#888")
        kesik = "dashed" if v.tur == "kacti" else "solid"  # kaçan hata kesikli çizgiyle ayrışır
        parcalar.append(f'<mark style="background:{RENKLER.get(v.tur, "#eee")};border-bottom:3px {kesik} {cizgi}" '
                        f'title="{html.escape(v.not_, quote=True)}">{html.escape(metin[v.bas:v.son])}</mark>')
        konum = v.son
    parcalar.append(html.escape(metin[konum:]))
    return "".join(parcalar).replace("\n", "<br>")
