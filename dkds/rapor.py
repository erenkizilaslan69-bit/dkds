"""Kitap denetim raporu (PDF): kapak, özet, kriter başına bulgular (sayfa kırpıntısıyla), yöntem ve sınırlamalar.

PyMuPDF'in Story (HTML → PDF) aracıyla üretilir; Türkçe harfler (ı, ş, ğ, İ) için sistemdeki bir TTF yazı tipi
rapora gömülür (bkz. yazi_tipi_bul). Rapor DKDS'nin kendi raporudur: kurum logosu ya da resmî görünüm kullanılmaz.
"""
from __future__ import annotations

import html
import io
import os
from collections import Counter
from datetime import date
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:
    import fitz

from . import panel

EN_COK_BULGU = 50  # kriter başına rapora giren en çok bulgu
KRITER_SIRASI = ("yazim", "okunabilirlik", "tutarlilik")
KIRPINTI_OLCEK = 1.2
KIRPINTI_EN_COK_YUKSEKLIK = 320  # pt; uzun paragrafın üst kısmı gösterilir
TEK_GENISLIK = 470  # rapordaki kırpıntı genişliği (pt)
CIFT_GENISLIK = 228
EN_COK_SAYFA = 2000  # Story yerleşimi için güvenlik sınırı

# Aranan TTF yazı tipleri (normal, kalın). DKDS_YAZI_TIPI ortam değişkeni normal yazı tipinin yolunu verebilir.
_YAZI_TIPLERI = (
    # Segoe UI önce: Arial'da ";" ve "·" glifleri başka kod noktalarına da eşli, metin geri okunurken U+037E / U+A78F çıkıyor
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
)

YONTEM = (
    ("Yazım ve dil hataları",
     "Kesin kurallar (noktalamadan önce/sonra boşluk, cümlenin küçük harfle başlaması, bağlaç ya da yüklem ekli sözcük "
     "tekrarı, boşluklu tire, sık yapılan yanlışlar) ve morfolojik çözümleme (zeyrek): Türkçe kök ve eklere ayrılamayan "
     "kelime «bilinmeyen kelime» olarak işaretlenir. Türkçe harf kaybı (ş→s gibi) metin çıkarma sorunu olarak ayrılır."),
    ("Sınıf düzeyine uygunluk (okunabilirlik)",
     "Gövde paragrafları en az 40 kelimelik birimlere ayrılır; her birimin Ateşman ve Bezirci-Yılmaz puanı hesaplanır. "
     "Ateşman puanı, kitabın sınıfındaki MEB ders kitaplarından çıkarılan referans dağılımın %10'luk zor diliminin "
     "altındaysa birim sınıf düzeyinin üstünde sayılır."),
    ("Kitap içi tutarlılık",
     "Tarih («MÖ 7500», «9 500 yıl önce») ve birimli sayılar («384.000 km», «-174 °C») bulunur, ortak birime çevrilir ve "
     "aynı varlık (özel isim) için farklı sayfalarda yuvarlama toleransını aşan değerler aday çelişki olarak bildirilir. "
     "Aynı nicelik olup olmadığından emin olunamayan çiftler rapora girmez (sonraki aşamada LLM ile değerlendirilecek)."),
)

SINIRLAMALAR = (
    "Bulgular otomatik üretilmiştir ve insan denetimi için öneridir; her bulgu basılı sayfayla karşılaştırılmalıdır.",
    "Raporda yalnızca yüksek güvenli bulgular (güven ≥ 0,5) yer alır. Kitapta 3 ya da daha fazla kez geçen bilinmeyen "
    "kelimeler alan terimi olabileceği için (ör. «ökaryot») düşük güvenlidir ve rapora girmez.",
    "Metin çıkarma kaynaklı olabilecek bulgular (dekoratif yazı tiplerinde Türkçe harf kaybı, kopya metin katmanı, iç içe "
    "geçmiş satırlar) rapora alınmaz; panelde «Tüm bulguları göster» ile görülebilir.",
    "Morfolojik denetim bağlam bilmez: yanlış yazımı başka geçerli bir kelimeye dönüşen hatalar (ör. «kutularının» → "
    "«kutlarının») bulunamaz. İkilemeler bilinçli olarak işaretlenmez.",
    "Okunabilirlik referansı sınıf başına bir-iki kitaptan çıkarılmıştır; ders etkisi (fen / sosyal bilgiler) bir sınıf adımı "
    "kadar büyüktür. Formüller kelime ve hece uzunluğuna bakar, anlam güçlüğünü ölçmez.",
    "Tutarlılık yalnızca tarih ve birimli sayılarla sınırlıdır; zamirle anlatılan ya da öznesi olmayan cümlelerde varlık "
    "her zaman bulunamaz, tür sözlüğünde olmayan nicelikler karşılaştırılmaz.",
    "Bu rapordaki ölçüler hata yerleştirilmiş test setiyle değerlendirilmiştir (python -m dkds degerlendir); sonuçlar "
    "proje belgelerindedir.",
)

CSS = """
@font-face {font-family: R; src: url(r.ttf);}
@font-face {font-family: R; src: url(rb.ttf); font-weight: bold;}
body {font-family: R; font-size: 9.5pt; line-height: 1.3;}
h1 {font-size: 22pt; margin-top: 160px;}
h2 {font-size: 14pt; margin-top: 14px; border-bottom: 1px solid #888;}
h3 {font-size: 11pt; margin-top: 10px;}
p {margin: 2px 0px;}
.k {font-size: 8.5pt; color: #444;}
.b {margin-top: 12px; padding-top: 6px; border-top: 1px solid #ccc;}
.m {color: #8a1010;}
.not {color: #555; font-size: 9pt;}
td, th {border: 1px solid #999; padding: 3px; font-size: 9pt;}
"""


def yazi_tipi_bul() -> tuple[Path, Path]:
    """Gömülecek (normal, kalın) TTF yazı tipi yolları; bulunamazsa açıklayıcı hata."""
    ozel = os.environ.get("DKDS_YAZI_TIPI")
    if ozel and Path(ozel).exists():
        return Path(ozel), Path(os.environ.get("DKDS_KALIN_YAZI_TIPI", ozel))
    for normal, kalin in _YAZI_TIPLERI:
        if Path(normal).exists():
            return Path(normal), Path(kalin) if Path(kalin).exists() else Path(normal)
    raise FileNotFoundError("Rapor için Türkçe harfleri içeren bir TTF yazı tipi bulunamadı (Arial ya da DejaVu Sans). "
                            "DKDS_YAZI_TIPI ortam değişkeniyle bir .ttf dosyası verin.")


def _e(metin) -> str:
    # ASCII tire, gömülü yazı tipinin eşlemesinde metin olarak geri okunurken yumuşak tireye (U+00AD) dönüşüyor ve
    # kopyalanınca kayboluyordu ("-174 °C"); U+2010 (tire) aynı görünür ve doğru geri okunur
    return html.escape(str(metin or "")).replace("-", "‐")


def _sayi(deger: float, basamak: int = 1) -> str:
    return f"{deger:.{basamak}f}".replace(".", ",")


def rapor_bulgulari(kayit: dict) -> dict[str, list[dict]]:
    """Rapora girecek bulgular: varsayılan süzgeç (güven ≥ 0,5, çıkarım türü değil), kriter başına sayfa sırasıyla."""
    gorunen = panel.bulgulari_suz(kayit["bulgular"], en_dusuk_guven=panel.VARSAYILAN_EN_DUSUK_GUVEN)
    sonuc: dict[str, list[dict]] = {k: [] for k in KRITER_SIRASI}
    for b in gorunen:
        sonuc.setdefault(b["kriter"], []).append(b)
    for liste in sonuc.values():
        # önce yüksek güvenli katman (öneri var), sonra inceleme katmanı; her katmanda sayfa sırası
        liste.sort(key=lambda b: (panel.katman(b) == panel.KATMAN_INCELEME, b["sayfa"], b["paragraf"]))
    return sonuc


def _kapak(kayit: dict, kitap_adi: str, tarih: date) -> str:
    sinif = kayit.get("sinif")
    return (
        "<h1>DKDS – Ders Kitabı Denetim Raporu</h1>"
        f"<p style='font-size:14pt'><b>{_e(kitap_adi)}</b></p>"
        f"<p>Kaynak dosya: {_e(kayit.get('kaynak'))}</p>"
        f"<p>Sınıf düzeyi: {_e(f'{sinif}. sınıf' if sinif else 'belirtilmedi')}</p>"
        f"<p>Sayfa sayısı: {_e(kayit.get('sayfa_sayisi', '?'))}</p>"
        f"<p>Rapor tarihi: {tarih.strftime('%d.%m.%Y')}</p>"
        "<p style='margin-top:40px' class='not'>Bu rapor otomatik olarak üretilmiştir; bulgular insan denetimi için "
        "öneridir. Rapor, DKDS (Ders Kitabı Denetim Sistemi) adlı öğrenci projesinin çıktısıdır.</p>"
    )


def _ozet(kayit: dict, gruplar: dict[str, list[dict]]) -> str:
    satirlar = ""
    hepsi = Counter(b["kriter"] for b in kayit["bulgular"])
    for kriter in KRITER_SIRASI:
        satirlar += (f"<tr><td>{_e(panel.kriter_adi(kriter))}</td><td>{len(gruplar.get(kriter, []))}</td>"
                     f"<td>{hepsi.get(kriter, 0)}</td></tr>")
    parca = ["<h2>Özet</h2>",
             "<table><tr><th>Kriter</th><th>Yüksek güvenli bulgu</th><th>Tüm bulgular</th></tr>" + satirlar + "</table>",
             "<p class='not'>Yüksek güvenli: güven ≥ 0,5 ve metin çıkarma sorunu olmayan bulgular; tutarlılık aday çelişkileri güvenden bağımsız alınır (raporda bunlar yer alır).</p>"]
    katmanlar = panel.katman_sayilari([b for ls in gruplar.values() for b in ls])
    if any(katmanlar.values()):
        parca.append(f"<p>«Bilinmeyen kelime» bulguları iki katmandadır; önce yüksek güvenli katman listelenir. "
                     f"<b>{_e(panel.KATMAN_ONERILI)}:</b> {katmanlar[panel.KATMAN_ONERILI]} bulgu. "
                     f"<b>{_e(panel.KATMAN_INCELEME)}:</b> {katmanlar[panel.KATMAN_INCELEME]} bulgu. "
                     "İkisi de rapora girer; ikinci katman yabancı sözcük, alan terimi ya da özel ad olabilir.</p>")
    oku = kayit.get("okunabilirlik_ozeti")
    parca.append("<h3>Okunabilirlik</h3>")
    if oku and oku.get("atesman"):
        parca.append(f"<p>Ateşman puanı: <b>{_sayi(oku['atesman']['puan'])}</b> ({_e(oku['atesman']['duzey'])}); "
                     f"Bezirci-Yılmaz puanı: <b>{_sayi(oku['bezirci_yilmaz']['puan'])}</b> "
                     f"({_e(oku['bezirci_yilmaz']['duzey'])}).</p>")
        ref = oku.get("referans", {})
        if ref.get("yontem") == "sinif_referansi":
            parca.append(
                f"<p>{ref['sinif']}. sınıf referansı: ortanca Ateşman {_sayi(ref['ortanca'])}, %10'luk zor dilim sınırı "
                f"{_sayi(ref['p10'])}. Kitabın ortancası referanstan {_sayi(ref['medyan_farki'])} puan farklı "
                "(artı: referanstan kolay).</p>")
        elif ref:
            parca.append(f"<p>{_e(ref.get('sinif'))}. sınıf için referans yok; kitabın kendi %10 sınırı "
                         f"({_sayi(ref.get('p10', 0))}) kullanıldı.</p>")
        parca.append(f"<p>İşaretlenen birim: {oku['isaretlenen_birim']} / {oku['birim_sayisi']} "
                     f"(%{_sayi(oku['isaretlenen_oran'] * 100)}; kitabın sınıfındaki kitaplarda beklenen yaklaşık %10).</p>")
    elif oku:
        parca.append("<p>Ölçülecek yeterli gövde metni bulunamadığı için okunabilirlik puanı hesaplanamadı.</p>")
    else:
        parca.append("<p>Sınıf düzeyi verilmediği için okunabilirlik analizi yapılmadı.</p>")
    tut = kayit.get("tutarlilik_ozeti")
    parca.append("<h3>Kitap içi tutarlılık</h3>")
    if tut:
        parca.append(f"<p>Bulunan olgu (tarih ve birimli sayı): {tut['olgu_sayisi']} (bir varlıkla eşleşen "
                     f"{tut['varlikli_olgu']}); aday çelişki: <b>{tut['aday_celiski']}</b>; emin olunamayan çift: "
                     f"{tut['belirsiz']} (rapora girmez).</p>")
    return "".join(parca)


def _kirpinti(belge, isaret: panel.Isaret, arsiv, ad: str) -> str | None:
    if belge is None or not (1 <= isaret.sayfa <= belge.page_count):
        return None
    resim = panel.sayfayi_isaretle(belge, isaret, KIRPINTI_OLCEK, yakinlastir=True,
                                   en_cok_yukseklik=KIRPINTI_EN_COK_YUKSEKLIK, bicim="jpeg")
    arsiv.add(resim, ad)
    return ad


def _bulgu_html(b: dict, belge, arsiv, sira: int) -> str:
    parca = [f"<div class='b'><p class='k'>Sayfa {b['sayfa']}, paragraf {b['paragraf']} – "
             f"{_e(panel.tur_adi(b['tur']))} – güven {_sayi(b['guven'], 2)}"
             + (f" – {_e(panel.katman(b))}" if panel.katman(b) else "")
             + (f" – ilgili sayfa {b['ilgili_sayfa']}" if b.get("ilgili_sayfa") else "") + "</p>",
             f"<p><b>Sorunlu metin:</b> <span class='m'>{_e(b['sorunlu_metin'])}</span></p>",
             f"<p><b>Açıklama:</b> {_e(b['aciklama'])}</p>"]
    if b.get("oneri"):
        parca.append(f"<p><b>Öneri:</b> {_e(b['oneri'])}</p>")
    isaretler = panel.bulgu_isaretleri(b)
    resimler = [(i, _kirpinti(belge, i, arsiv, f"g{sira}_{n}.jpg")) for n, i in enumerate(isaretler)]
    resimler = [(i, ad) for i, ad in resimler if ad]
    if len(resimler) == 1:
        i, ad = resimler[0]
        parca.append(f"<p><img src='{ad}' width='{TEK_GENISLIK}'/></p><p class='k'>{_e(i.baslik)}</p>")
    elif len(resimler) > 1:
        hucre = "".join(f"<td><img src='{ad}' width='{CIFT_GENISLIK}'/><br/><span class='k'>{_e(i.baslik)}</span></td>"
                        for i, ad in resimler[:2])
        parca.append(f"<table><tr>{hucre}</tr></table>")
    parca.append("</div>")
    return "".join(parca)


def rapor_bolumleri(kayit: dict, belge, arsiv, kitap_adi: str, tarih: date) -> list[str]:
    """Raporun bölümleri (HTML); her bölüm yeni sayfada başlar. Sayfa kırma CSS ile değil bölümlere ayırarak yapılır:
    Story'de sayfanın ilk öğesindeki "page-break-before" sonsuz döngüye girer."""
    gruplar = rapor_bulgulari(kayit)
    sonuc = [_kapak(kayit, kitap_adi, tarih), _ozet(kayit, gruplar)]
    sira = 0
    for kriter in KRITER_SIRASI:
        liste = gruplar.get(kriter, [])
        # başlıkta parantez yok: Segoe UI Bold "(" glifini geri okumada U+FD3E'ye eşliyor
        bolumler = [f"<h2>Bulgular – {_e(panel.kriter_adi(kriter))}: {len(liste)} bulgu</h2>"]
        sonuc_bolum = bolumler
        if not liste:
            bolumler.append("<p>Bu kriterde yüksek güvenli bulgu yok.</p>")
            sonuc.append("".join(bolumler))
            continue
        if len(liste) > EN_COK_BULGU:
            bolumler.append(f"<p class='not'>Bu kriterde {len(liste)} yüksek güvenli bulgu var; raporda sayfa sırasıyla ilk "
                            f"{EN_COK_BULGU} tanesi yer alıyor. Tamamı panelden ya da CSV/Excel çıktısından görülebilir.</p>")
        if belge is None:
            bolumler.append("<p class='not'>Kitap PDF'i bulunamadığı için sayfa görüntüleri eklenmedi.</p>")
        for b in liste[:EN_COK_BULGU]:
            sira += 1
            bolumler.append(_bulgu_html(b, belge, arsiv, sira))
        sonuc.append("".join(sonuc_bolum))
    yontem = ["<h2>Yöntem</h2>"]
    for baslik, metin in YONTEM:
        yontem.append(f"<h3>{_e(baslik)}</h3><p>{_e(metin)}</p>")
    yontem.append("<h2>Bilinen sınırlamalar</h2><ul>" + "".join(f"<li>{_e(s)}</li>" for s in SINIRLAMALAR) + "</ul>")
    sonuc.append("".join(yontem))
    return sonuc


def rapor_olustur(kayit: dict, pdf_kaynagi=None, kitap_adi: str | None = None, tarih: date | None = None) -> bytes:
    """Kayıttan (is_akisi.kitabi_analiz_et çıktısı) rapor PDF'i üretir ve baytlarını döndürür.

    `pdf_kaynagi`: kitabın PDF yolu ya da baytları (sayfa kırpıntıları için); None ise rapor görüntüsüz üretilir."""
    normal, kalin = yazi_tipi_bul()
    arsiv = fitz.Archive()
    arsiv.add(normal.read_bytes(), "r.ttf")
    arsiv.add(kalin.read_bytes(), "rb.ttf")
    belge = panel.acik_belge(pdf_kaynagi) if pdf_kaynagi is not None else None
    try:
        kitap_adi = kitap_adi or Path(kayit.get("kaynak", "kitap")).stem
        bolumler = rapor_bolumleri(kayit, belge, arsiv, kitap_adi, tarih or date.today())
    finally:
        if belge is not None:
            belge.close()
    akis = io.BytesIO()
    yazar = fitz.DocumentWriter(akis)
    kagit = fitz.paper_rect("a4")
    alan = kagit + (50, 50, -50, -60)
    sayfa = 0
    for icerik in bolumler:  # her bölüm yeni sayfada
        hikaye = fitz.Story(html=icerik, user_css=CSS, archive=arsiv)
        devam = 1
        while devam:
            sayfa += 1
            if sayfa > EN_COK_SAYFA:
                raise RuntimeError("Rapor yerleşimi bitmedi (sayfa sınırı aşıldı).")
            aygit = yazar.begin_page(kagit)
            devam, _ = hikaye.place(alan)
            hikaye.draw(aygit)
            yazar.end_page()
    yazar.close()
    # sayfa numaraları ve alt bilgi
    rapor = fitz.open(stream=akis.getvalue(), filetype="pdf")
    yazi = fitz.Font(fontbuffer=normal.read_bytes())
    for i, s in enumerate(rapor, start=1):
        if i == 1:
            continue
        s.wrap_contents()  # Story sayfasının koordinat dönüşümü alt bilgiye geçmesin (yoksa ters ve üstte çıkıyor)
        yazici = fitz.TextWriter(s.rect)
        yazici.append((50, s.rect.height - 30), f"DKDS denetim raporu – {kitap_adi} – sayfa {i} / {rapor.page_count}",
                      font=yazi, fontsize=8)
        yazici.write_text(s, color=(0.4, 0.4, 0.4))
    sonuc = rapor.tobytes(garbage=3, deflate=True)
    rapor.close()
    return sonuc
