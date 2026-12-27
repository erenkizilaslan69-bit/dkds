"""Demo panelinin (app.py) Streamlit'ten bağımsız işlevleri: kayıt okuma, süzme, sayfa görüntüsü, dışa aktarma.

Ayrı tutulmasının nedeni: bu mantık arayüz olmadan test edilebilir (tests/test_panel.py) ve
app.py yalnızca ekranı kurar.
"""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:  # eski PyMuPDF sürümleri
    import fitz

CIKTI_KLASORU = Path("cikti")
VERI_KLASORU = Path("veri")

KRITER_ADLARI = {"yazim": "Yazım", "okunabilirlik": "Okunabilirlik", "tutarlilik": "Tutarlılık"}
TUR_ADLARI = {
    "tekrar": "Kelime tekrarı", "bilinmeyen_kelime": "Bilinmeyen kelime", "karakter_kaybi": "Karakter kaybı (çıkarım)",
    "cikarim_sorunu": "Olası metin çıkarma sorunu", "tarih_celiskisi": "Tarih çelişkisi",
    "sayisal_celiski": "Sayısal çelişki", "sinif_ustu": "Sınıf düzeyinin üstünde",
    "noktalama_oncesi_bosluk": "Noktalama öncesi boşluk", "noktalama_sonrasi_bosluk": "Noktalama sonrası boşluk",
    "kucuk_harfle_cumle": "Cümle küçük harfle başlıyor", "sik_yanlis": "Sık yapılan yazım yanlışı",
    "bosluklu_tire": "Boşluklu tire", "belirsiz": "Emin olunamadı (LLM'e gider)",
    "ingilizce_yazim": "İngilizce yazım", "nokta_eksik": "Nokta eksik olabilir", "turkce_karakter": "Türkçe karakter eksik olabilir",
}
# Metin çıkarma hatasından kaynaklanması olası bulgu türleri: varsayılan olarak gizlenir
CIKARIM_TURLERI = ("cikarim_sorunu", "karakter_kaybi")
# Panelin varsayılan en düşük güveni. Kitapta 1-2 kez geçen bilinmeyen kelime (gerçek yazım hatası olabilir) 0,5 güvenle
# kalır ve görünür; 3+ kez geçenler (alan terimi olasılığı) yazım analizörü tarafından 0,3'e düşürülür ve gizlenir.
VARSAYILAN_EN_DUSUK_GUVEN = 0.5
SUTUNLAR = ("Kitap", "Sayfa", "Paragraf", "Kriter", "Tür", "Katman", "Sorunlu metin", "Açıklama", "Öneri", "Güven", "İlgili sayfa")

# «Bilinmeyen kelime» bulgularının iki katmanı (hiçbiri gizlenmez; ikisi de varsayılan süzgeçte görünür):
# öneri var → düzeltme önerisi sunulabiliyor (yazım hatası olasılığı yüksek); yok → terim, özel ad ya da yabancı sözcük olabilir.
KATMAN_ONERILI = "Yüksek güven – düzeltme önerisi var"
KATMAN_INCELEME = "İnceleme gerekiyor – terim veya özel ad olabilir"
# v2: edebî alıntı / eski metin paragraflarındaki yazım bulguları (dkds/alinti.py) üçüncü katmandır: silinmez, en sonda görünür.
KATMAN_ALINTI = "Alıntı metin – özgün yazım olabilir"
KATMAN_KISA = {KATMAN_ONERILI: "Önerili", KATMAN_INCELEME: "İnceleme", KATMAN_ALINTI: "Alıntı"}


def kriter_adi(kriter: str) -> str:
    return KRITER_ADLARI.get(kriter, kriter)


def tur_adi(tur: str) -> str:
    return TUR_ADLARI.get(tur, tur or "—")


def katman(b: dict) -> str | None:
    """«Bilinmeyen kelime» bulgusunun katmanı (öneri var / inceleme gerekiyor); başka türde None. `alinti` işaretli (dkds/alinti.py
    ile alıntı paragrafında bulunan) yazım bulguları her türde «alıntı» katmanındadır."""
    if b.get("alinti"):
        return KATMAN_ALINTI
    if b["tur"] != "bilinmeyen_kelime":
        return None
    return KATMAN_ONERILI if b.get("oneri") else KATMAN_INCELEME


def katmana_gore_sirala(bulgular: list[dict]) -> list[dict]:
    """Yüksek güvenli katman önce gelir (öneri var ya da bilinmeyen kelime olmayan bulgular, sonra inceleme katmanı, en sonda alıntı metin);
    katman içinde özgün sıra korunur (kararlı sıralama). Hiçbir bulgu atılmaz."""
    sira = {KATMAN_INCELEME: 1, KATMAN_ALINTI: 2}
    return sorted(bulgular, key=lambda b: sira.get(katman(b), 0))


def katman_sayilari(bulgular: list[dict]) -> dict[str, int]:
    """{katman: bulgu sayısı} (yalnızca «bilinmeyen kelime» bulguları)."""
    sayac = {KATMAN_ONERILI: 0, KATMAN_INCELEME: 0}
    for b in bulgular:
        k = katman(b)
        if k in sayac:
            sayac[k] += 1
    return sayac


def alinti_sayisi(bulgular: list[dict]) -> int:
    """Alıntı katmanındaki (v2) bulgu sayısı."""
    return sum(1 for b in bulgular if katman(b) == KATMAN_ALINTI)


# ------------------------------------------------------------------ kayıtlar


def hazir_kayitlar(klasor: Path = CIKTI_KLASORU) -> dict[str, Path]:
    """cikti/ klasöründeki hazır analiz sonuçları: {kitap adı: yol}. Yalnızca `on_hesapla`/`analiz` çıktıları
    (içinde "bulgular" ve "sinif" olanlar) alınır; ham çıkarım dosyaları (kitap.json) atlanır."""
    kayitlar: dict[str, Path] = {}
    for yol in sorted(Path(klasor).glob("*_bulgular.json")):
        try:
            kayit = json.loads(yol.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(kayit, dict) and "bulgular" in kayit and "sinif" in kayit:
            kayitlar[yol.name[: -len("_bulgular.json")]] = yol
    return kayitlar


def kayit_yukle(yol: Path) -> dict:
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def kitap_etiketi(ad: str, kayit: dict | None = None) -> str:
    sinif = (kayit or {}).get("sinif")
    return f"{ad} ({sinif}. sınıf)" if sinif else ad


def referans_sinifi(sinif: int) -> tuple[int | None, bool]:
    """(okunabilirlikte kullanılacak referans sınıfı, istenen sınıftan farklı mı). Referans yoksa (None, False)."""
    from .analiz.okunabilirlik import OkunabilirlikAnalizoru

    yakin = OkunabilirlikAnalizoru(sinif).referans.en_yakin_sinif(sinif)
    return yakin, yakin is not None and yakin != sinif


def guvenli_kitap_adi(ad: str) -> str:
    """Yüklenen dosya adından kayıt adı: uzantısız, yol ayırıcısız."""
    govde = Path(str(ad).replace("\\", "/")).stem
    govde = "".join(c if c.isalnum() or c in "-_." else "_" for c in govde).strip("._")
    return govde or "kitap"


def analizi_kaydet(kayit: dict, pdf_bayt: bytes, ad: str, cikti: Path, veri: Path, uzerine_yaz: bool = False) -> Path:
    """Yüklenen kitabın analizini hazır analizlere ekler: PDF veri/ klasörüne, kayıt cikti/ klasörüne yazılır.
    Aynı adlı hazır analiz varsa uzerine_yaz olmadan FileExistsError verir."""
    ad = guvenli_kitap_adi(ad)
    hedef = Path(cikti) / f"{ad}_bulgular.json"
    if hedef.exists() and not uzerine_yaz:
        raise FileExistsError(ad)
    veri, cikti = Path(veri), Path(cikti)
    veri.mkdir(parents=True, exist_ok=True)
    cikti.mkdir(parents=True, exist_ok=True)
    kayit = {**kayit, "kaynak": f"{ad}.pdf"}  # panel PDF'i veri/<kaynak> yolundan bulur
    (veri / kayit["kaynak"]).write_bytes(pdf_bayt)
    gecici = hedef.with_suffix(".tmp")
    gecici.write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(hedef)
    return hedef


def pdf_yolu(kayit: dict, klasor: Path = VERI_KLASORU) -> Path | None:
    """Kaydın PDF'i veri/ klasöründeyse yolu, yoksa None."""
    yol = Path(klasor) / kayit.get("kaynak", "")
    return yol if kayit.get("kaynak") and yol.exists() else None


# ------------------------------------------------------------------ süzme ve tablo


def bulgulari_suz(bulgular: list[dict], kriterler=None, turler=None, en_dusuk_guven: float = 0.0,
                  cikarim_sorunlarini_goster: bool = False) -> list[dict]:
    """Kriter, tür ve en düşük güvene göre süzer; çıkarım şüphesi türleri varsayılan olarak gizlidir.
    `kriterler`/`turler` None ise hepsi."""
    sonuc = []
    for b in bulgular:
        if kriterler is not None and b["kriter"] not in kriterler:
            continue
        if turler is not None and b["tur"] not in turler:
            continue
        if b["guven"] < en_dusuk_guven and not _esikten_muaf(b, en_dusuk_guven):
            continue
        if not cikarim_sorunlarini_goster and b["tur"] in CIKARIM_TURLERI:
            continue
        sonuc.append(b)
    return sonuc


# Tutarlılık aday çelişkileri az sayıdadır ve güvenleri farkın büyüklüğünü gösterir (yuvarlama sınırındaki gerçek
# çelişki 0,45: sosyal5 Çatalhöyük); varsayılan ya da daha düşük eşikte güven süzgecinden muaftır. Kullanıcı eşiği
# varsayılanın üstüne çıkarırsa onlara da uygulanır.
ESIKTEN_MUAF_KRITERLER = ("tutarlilik",)


def _esikten_muaf(b: dict, esik: float) -> bool:
    return b["kriter"] in ESIKTEN_MUAF_KRITERLER and esik <= VARSAYILAN_EN_DUSUK_GUVEN


def varsayilan_gorunur_mu(b: dict, esik: float = VARSAYILAN_EN_DUSUK_GUVEN) -> bool:
    """Bulgu panelin varsayılan süzgecinde (ve raporda) görünür mü: çıkarım türü değil ve güveni eşiğin üstünde
    (tutarlılık bulguları eşikten muaf)."""
    return b["tur"] not in CIKARIM_TURLERI and (b["guven"] >= esik or _esikten_muaf(b, esik))


def guven_sayilari(bulgular: list[dict], esik: float = VARSAYILAN_EN_DUSUK_GUVEN) -> tuple[int, int]:
    """(varsayılan süzgeçte görünen, gizli) bulgu sayısı; gizli = düşük güvenli ya da çıkarım şüphesi."""
    gorunen = sum(1 for b in bulgular if varsayilan_gorunur_mu(b, esik))
    return gorunen, len(bulgular) - gorunen


def tablo_satirlari(bulgular: list[dict], kitap: str = "") -> list[dict]:
    """Ekranda ve dışa aktarmada kullanılan Türkçe sütunlu satırlar."""
    return [
        {
            "Kitap": kitap, "Sayfa": b["sayfa"], "Paragraf": b["paragraf"], "Kriter": kriter_adi(b["kriter"]),
            "Tür": tur_adi(b["tur"]), "Katman": KATMAN_KISA.get(katman(b), ""), "Sorunlu metin": b["sorunlu_metin"], "Açıklama": b["aciklama"],
            "Öneri": b.get("oneri") or "", "Güven": round(b["guven"], 2), "İlgili sayfa": b.get("ilgili_sayfa") or "",
        }
        for b in bulgular
    ]


def csv_bayt(satirlar: list[dict]) -> bytes:
    """Excel'in Türkçe karakterleri doğru açması için BOM'lu UTF-8, noktalı virgül ayraçlı CSV."""
    cikti = io.StringIO()
    yazici = csv.DictWriter(cikti, fieldnames=SUTUNLAR, delimiter=";", lineterminator="\r\n")
    yazici.writeheader()
    yazici.writerows(satirlar)
    return cikti.getvalue().encode("utf-8-sig")


def excel_bayt(satirlar: list[dict]) -> bytes:
    import pandas as pd

    cikti = io.BytesIO()
    with pd.ExcelWriter(cikti, engine="openpyxl") as yazar:
        pd.DataFrame(satirlar, columns=list(SUTUNLAR)).to_excel(yazar, sheet_name="Bulgular", index=False)
        sayfa = yazar.sheets["Bulgular"]
        for sutun, genislik in zip("ABCDEFGHIJ", (14, 8, 9, 14, 24, 60, 70, 50, 8, 12)):
            sayfa.column_dimensions[sutun].width = genislik
    return cikti.getvalue()


# ------------------------------------------------------------------ sayfa görüntüsü


@dataclass
class Isaret:
    """Sayfa görüntüsünde işaretlenecek yer: `paragraf` kutusu ve (bulunursa) içindeki `ara` ifadesinin kutuları."""

    sayfa: int
    paragraf: tuple[float, float, float, float] | None = None
    ara: str | None = None  # paragraf içinde ayrıca kalın çerçevelenecek ifade
    baslik: str = ""
    kelimeler: list = field(default_factory=list)  # sayfayi_isaretle doldurur: [(x0, y0, x1, y1)]


def _bosluklari_birlestir(metin: str) -> str:
    return " ".join(metin.split())


def kelime_kutulari(sayfa, paragraf_kutusu, ara: str | None) -> list[tuple[float, float, float, float]]:
    """`ara` ifadesinin sayfadaki konumları (PyMuPDF araması). Paragraf kutusu verilmişse yalnızca onun içinde
    aranır; bulunamazsa boş liste."""
    if not ara:
        return []
    alan = (fitz.Rect(paragraf_kutusu) + (-3, -3, 3, 3)) if paragraf_kutusu else None
    for aday in (_bosluklari_birlestir(ara), ara.replace(" ", " "), ara.rstrip(" .")):
        bulunan = sayfa.search_for(aday, clip=alan) if alan else sayfa.search_for(aday)
        if bulunan:
            return [tuple(r) for r in bulunan]
    return []


def sayfayi_isaretle(belge, isaret: Isaret, olcek: float = 1.5, yakinlastir: bool = False,
                     en_cok_yukseklik: float | None = None, bicim: str = "png") -> bytes:
    """Sayfayı PNG baytlarına çevirir; paragraf konumu kırmızı kutuyla, `ara` bulunduysa o ifade kalın kırmızı
    kutu ve açık renk vurguyla işaretlenir. `yakinlastir` doğruysa yalnızca işaretli bölge (üst-alt 90 pt payla)
    gösterilir. İşaretler geçici açıklama (annotation) olarak eklenir ve çizimden sonra silinir: belge ve PDF
    dosyası değişmez, aynı belgeyle art arda çağrılabilir."""
    sayfa = belge[isaret.sayfa - 1]
    isaret.kelimeler = kelime_kutulari(sayfa, isaret.paragraf, isaret.ara)
    kirmizi = (0.85, 0.05, 0.05)
    eklenen = []
    try:
        if isaret.paragraf:
            kutu = sayfa.add_rect_annot(fitz.Rect(isaret.paragraf) + (-2, -2, 2, 2))
            kutu.set_colors(stroke=kirmizi)
            kutu.set_border(width=1.2)
            kutu.update()
            eklenen.append(kutu)
        for k in isaret.kelimeler:
            vurgu = sayfa.add_highlight_annot(fitz.Rect(k))
            vurgu.set_colors(stroke=(1.0, 0.85, 0.5))
            vurgu.update()
            kutu = sayfa.add_rect_annot(fitz.Rect(k) + (-1.5, -1, 1.5, 1))
            kutu.set_colors(stroke=kirmizi)
            kutu.set_border(width=2.4)
            kutu.update()
            eklenen += [vurgu, kutu]
        kesit = None
        odak = isaret.paragraf or (isaret.kelimeler[0] if isaret.kelimeler else None)
        if yakinlastir and odak:
            r = fitz.Rect(odak)
            ust = max(sayfa.rect.y0, r.y0 - 90)
            alt = min(sayfa.rect.y1, r.y1 + 90)
            if en_cok_yukseklik and alt - ust > en_cok_yukseklik:  # uzun paragraf: üst kısmı (kutu başı görünür)
                alt = ust + en_cok_yukseklik
            kesit = fitz.Rect(sayfa.rect.x0, ust, sayfa.rect.x1, alt)
        resim = sayfa.get_pixmap(matrix=fitz.Matrix(olcek, olcek), clip=kesit, annots=True)
        return resim.tobytes("jpeg", jpg_quality=75) if bicim == "jpeg" else resim.tobytes("png")
    finally:
        for ek in eklenen:
            sayfa.delete_annot(ek)


def acik_belge(kaynak):
    """Yol (str/Path) ya da PDF baytlarıyla PyMuPDF belgesi açar."""
    if isinstance(kaynak, (bytes, bytearray)):
        return fitz.open(stream=bytes(kaynak), filetype="pdf")
    return fitz.open(str(kaynak))


def bulgu_isaretleri(bulgu: dict, ek: list[tuple[int, str]] | None = None,
                     ara: dict[int, str] | None = None) -> list[Isaret]:
    """Bulgunun gösterilecek sayfaları ve kutuları: asıl yer, tutarlılıkta ilgili yer, varsa ek sayfalar.

    `ara`: {sayfa: ifade} ile o sayfada ifade kutusu istenir; verilmezse yazım bulgusunda `sorunlu_metin`
    (kısaysa) aranır. `ek`: paragraf konumu bulguda olmayan, ifadesiyle bulunacak ek sayfalar."""
    ara = ara or {}
    asil_ara = ara.get(bulgu["sayfa"])
    if asil_ara is None and bulgu["kriter"] == "yazim" and len(bulgu["sorunlu_metin"]) <= 40:
        asil_ara = bulgu["sorunlu_metin"]
    isaretler = [Isaret(bulgu["sayfa"], _kutu(bulgu.get("konum")), asil_ara, f"Sayfa {bulgu['sayfa']}")]
    if bulgu.get("ilgili_sayfa"):
        isaretler.append(Isaret(bulgu["ilgili_sayfa"], _kutu(bulgu.get("ilgili_konum")), ara.get(bulgu["ilgili_sayfa"]),
                                f"Sayfa {bulgu['ilgili_sayfa']} (çelişen yer)"))
    for sayfa, ifade in ek or []:
        isaretler.append(Isaret(sayfa, None, ifade, f"Sayfa {sayfa} (destekleyen yer)"))
    return isaretler


def _kutu(konum) -> tuple[float, float, float, float] | None:
    return tuple(konum) if konum else None


# ------------------------------------------------------------------ genel bakış (açılış ekranı)

DEGERLENDIRME_DOSYASI = "degerlendirme.json"  # python -m dkds degerlendir çıktısı; panel yeniden hesaplamaz, bunu okur
HATA_TURU_ADLARI = {
    "harf_silme": "Harf silme", "harf_degistirme": "Harf değiştirme", "harf_yer_degistirme": "İki harfin yeri",
    "kelime_tekrari": "Kelime tekrarı", "noktalama_oncesi_bosluk": "Noktalamadan önce boşluk",
    "kucuk_harfle_cumle": "Küçük harfle cümle", "celiski": "Tarih/sayı çelişkisi",
    "uzun_cumle_tek": "Uzun cümle (tek cümle)", "uzun_cumle_uclu": "Uzun cümle (üçerli)",
}


def degerlendirme_ozeti(yol: Path) -> dict | None:
    """Kaydedilmiş değerlendirme sonucundan (python -m dkds degerlendir) panelin kullandığı özet; dosya yoksa None.

    `satirlar`: hata türü başına bulunma oranı. `yanlis_alarm_orani`: yanlış alarm / (bulunan hata + yanlış alarm); yanlış
    alarm = değiştirilmiş metinde çıkıp hiçbir yerleştirmeye denk gelmeyen yeni bulgular + toleransın içinde kalan değişikliklerin
    ürettiği bulgular."""
    yol = Path(yol)
    if not yol.exists():
        return None
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
        satirlar, yerlestirilen, bulunan, tolerans_alarmi = [], 0, 0, 0
        for r in veri["ozet"]:
            if r["hata_mi"]:
                satirlar.append({"kriter": r["kriter"], "tur": r["tur"], "ad": HATA_TURU_ADLARI.get(r["tur"], r["tur"]),
                                 "yerlestirilen": r["yerlestirilen"], "bulunan": r["bulunan"],
                                 "oran": r["duyarlilik"] * 100})
                yerlestirilen += r["yerlestirilen"]
                bulunan += r["bulunan"]
            else:
                tolerans_alarmi += r["bulunan"]
        alarm = sum(r["yanlis_alarm"] for r in veri["yanlis_alarm"]) + tolerans_alarmi
        return {"tarih": veri.get("tarih"), "tohum": veri.get("tohum"), "kitaplar": veri.get("kitaplar", []),
                "satirlar": satirlar, "yerlestirilen": yerlestirilen, "bulunan": bulunan, "yanlis_alarm": alarm,
                "yanlis_alarm_orani": alarm / (bulunan + alarm) if bulunan + alarm else 0.0}
    except (KeyError, ValueError, TypeError):
        return None


def olcum_notu(ozet: dict) -> str:
    """Başarı grafiğinin altındaki sade açıklama (komut ve dosya yolu içermez)."""
    toplam = ozet["bulunan"] / ozet["yerlestirilen"] * 100 if ozet["yerlestirilen"] else 0
    return (f"Ölçüm: {len(ozet['kitaplar'])} kitabın kopyasına bilinen yerlere yapay hatalar yerleştirildi; "
            f"sistemin bunların kaçını bulduğu sayıldı (toplam %{toplam:.0f}).")


def tutarlilik_notu(ozet: dict | None) -> str:
    """Kriter dağılımındaki Tutarlılık satırının altındaki açıklama; oran kayıtlı değerlendirmeden gelir."""
    metin = ("Kitap içi çelişkiler nadirdir; sistem yalnızca güçlü kanıtı olan çelişkileri gösterir "
             "(ör. Sosyal Bilgiler 5, Çatalhöyük).")
    celiski = next((x for x in (ozet or {}).get("satirlar", []) if x["tur"] == "celiski"), None)
    if celiski:
        metin += f" Test setinde değiştirilen tarih/sayıların %{celiski['oran']:.0f}'{_yuzde_eki(celiski['oran'])} bulundu."
    return metin


def _yuzde_eki(oran: float) -> str:
    """Yüzde değerine gelen iyelik eki: %77'si, %80'i, %64'ü, %90'ı."""
    n = round(oran)
    if n == 100:
        return "ü"
    if n % 10:
        return ["", "i", "si", "ü", "ü", "i", "sı", "si", "i", "u"][n % 10]
    return ["ı", "u", "si", "u", "ı", "si", "ı", "i", "i", "ı"][n // 10]


def genel_istatistik(kayitlar: dict[str, dict]) -> dict:
    """Hazır analizlerin toplamı: kitap, sayfa, ham ve varsayılan süzgeçte görünen bulgu, kitap başına kriter dağılımı."""
    sonuc = {"kitap": len(kayitlar), "sayfa": 0, "ham_bulgu": 0, "bulgu": 0, "dagilim": {}}
    for ad, kayit in kayitlar.items():
        sonuc["sayfa"] += kayit.get("sayfa_sayisi") or 0
        sonuc["ham_bulgu"] += len(kayit["bulgular"])
        gorunen = [b for b in kayit["bulgular"] if varsayilan_gorunur_mu(b)]
        sonuc["bulgu"] += len(gorunen)
        sayac = {k: 0 for k in KRITER_ADLARI}
        for b in gorunen:
            sayac[b["kriter"]] = sayac.get(b["kriter"], 0) + 1
        sonuc["dagilim"][ad] = sayac
    return sonuc
