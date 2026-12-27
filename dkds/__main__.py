"""Komut satırı.

    python -m dkds <pdf> [-o cikti.json] [--ocr-kapali]      metin çıkarma
    python -m dkds analiz <pdf> [--sinif 5] [-o bulgular.json]
                                                             yazım analizi; --sinif verilirse
                                                             okunabilirlik analizi de yapılır
    python -m dkds on_hesapla [pdf ...]                      veri/ klasöründeki PDF'lerin tam analizini cikti/ klasörüne kaydeder
    python -m dkds rapor <pdf> [--sinif 5] [-o rapor.pdf]  kitap denetim raporu (PDF)
    python -m dkds degerlendir [-k fen5 ...] [--tohum 2026]   hata yerleştirilmiş test setiyle ölçüm
    python -m dkds referans -k 3 <pdf> -k 5 <pdf> ... [-o referans.json]
                                                             sınıf başına okunabilirlik referansı üretir
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import asdict
from datetime import date
from pathlib import Path

from .cikarim import pdf_oku


def cikar(argumanlar: list[str]) -> int:
    ayrac = argparse.ArgumentParser(
        prog="dkds", description="DKDS – PDF'ten sayfa ve paragraf bilgisiyle metin çıkarır."
    )
    ayrac.add_argument("pdf", type=Path, help="İncelenecek PDF dosyası")
    ayrac.add_argument("-o", "--cikti", type=Path, help="Sonucun yazılacağı JSON dosyası")
    ayrac.add_argument("--ocr-kapali", action="store_true", help="Taranmış sayfalarda OCR yapma")
    ayrac.add_argument("--ornek", type=int, default=3, help="Ekrana basılacak örnek paragraf sayısı")
    arg = ayrac.parse_args(argumanlar)

    if not arg.pdf.exists():
        print(f"Dosya bulunamadı: {arg.pdf}", file=sys.stderr)
        return 1

    sonuc = pdf_oku(arg.pdf, ocr=not arg.ocr_kapali)

    cikti = arg.cikti or Path("cikti") / f"{arg.pdf.stem}.json"
    _json_yaz(cikti, sonuc.sozluk())

    ocr_sayisi = sum(1 for p in sonuc.paragraflar if p.ocr)
    print(f"Kaynak       : {sonuc.kaynak}")
    print(f"Sayfa sayısı : {sonuc.sayfa_sayisi}")
    print(f"Paragraf     : {len(sonuc.paragraflar)} (OCR ile okunan: {ocr_sayisi})")
    _uyarilari_yaz(sonuc.uyarilar)

    if arg.ornek and sonuc.paragraflar:
        print("\nÖrnek paragraflar:")
        for p in sonuc.paragraflar[: arg.ornek]:
            kisa = p.metin if len(p.metin) <= 200 else p.metin[:200] + "…"
            print(f"  [s.{p.sayfa} ¶{p.paragraf}] {kisa}")

    print(f"\nSonuç kaydedildi: {cikti}")
    return 0


def analiz(argumanlar: list[str]) -> int:
    from .is_akisi import OkunamayanPdfHatasi, analiz_calistir, analiz_kaydi, okunabilirligi_denetle

    ayrac = argparse.ArgumentParser(
        prog="dkds analiz", description="DKDS – PDF'te yazım, okunabilirlik ve tutarlılık analizi yapar."
    )
    ayrac.add_argument("pdf", type=Path, help="İncelenecek PDF dosyası")
    ayrac.add_argument("-o", "--cikti", type=Path, help="Bulguların yazılacağı JSON dosyası")
    ayrac.add_argument("--ocr-kapali", action="store_true", help="Taranmış sayfalarda OCR yapma")
    ayrac.add_argument("--sinif", type=int, choices=range(1, 13), metavar="1-12",
                       help="Kitabın sınıf düzeyi; verilirse okunabilirlik analizi de yapılır")
    arg = ayrac.parse_args(argumanlar)

    if not arg.pdf.exists():
        print(f"Dosya bulunamadı: {arg.pdf}", file=sys.stderr)
        return 1

    try:
        sonuc = pdf_oku(arg.pdf, ocr=not arg.ocr_kapali)
        okunabilirligi_denetle(sonuc)
    except (OkunamayanPdfHatasi, ValueError, RuntimeError) as hata:
        print(f"Hata: {hata}", file=sys.stderr)
        return 1
    bulgular, okunabilirlik, tutarlilik = analiz_calistir(sonuc, arg.sinif)

    cikti = arg.cikti or Path("cikti") / f"{arg.pdf.stem}_bulgular.json"
    _json_yaz(cikti, analiz_kaydi(sonuc, bulgular, okunabilirlik, tutarlilik, arg.sinif))

    paragraf_turu = {(p.sayfa, p.paragraf): p.tur for p in sonuc.paragraflar}
    print(f"Kaynak  : {sonuc.kaynak}")
    print(f"Bulgu   : {len(bulgular)}")
    _ozet_yaz("Kriter", Counter(b.kriter for b in bulgular))
    _ozet_yaz("Bulgu türü", Counter(b.tur for b in bulgular))
    _ozet_yaz("Paragraf türü", Counter(paragraf_turu[(b.sayfa, b.paragraf)] for b in bulgular))
    if okunabilirlik:
        _okunabilirlik_ozeti_yaz(okunabilirlik.ozet)
    else:
        print("\nOkunabilirlik analizi için kitabın sınıfını verin: --sinif 5")
    _tutarlilik_ozeti_yaz(tutarlilik.ozet, tutarlilik.bulgular)
    _uyarilari_yaz(sonuc.uyarilar)
    print(f"\nBulgular kaydedildi: {cikti}")
    return 0


def on_hesapla(argumanlar: list[str]) -> int:
    """veri/ klasöründeki bütün PDF'leri analiz edip sonuçları cikti/ klasörüne kaydeder (panel anında açsın diye)."""
    import time

    from .is_akisi import OkunamayanPdfHatasi, kitabi_analiz_et, sinifi_dosya_adindan_bul

    ayrac = argparse.ArgumentParser(
        prog="dkds on_hesapla", description="DKDS – klasördeki bütün PDF'lerin tam analizini önceden hesaplar."
    )
    ayrac.add_argument("--veri", type=Path, default=Path("veri"), help="PDF klasörü (varsayılan: veri)")
    ayrac.add_argument("--cikti", type=Path, default=Path("cikti"), help="Sonuç klasörü (varsayılan: cikti)")
    ayrac.add_argument("pdf", nargs="*", type=Path, help="Yalnızca bu PDF'ler (verilmezse klasörün hepsi)")
    arg = ayrac.parse_args(argumanlar)

    pdfler = arg.pdf or sorted(arg.veri.glob("*.pdf"))
    if not pdfler:
        print(f"PDF bulunamadı: {arg.veri}", file=sys.stderr)
        return 1
    atlanan = 0
    for pdf in pdfler:
        sinif = sinifi_dosya_adindan_bul(pdf)
        baslangic = time.time()
        print(f"{pdf.name} (sınıf {sinif or 'bilinmiyor'}) analiz ediliyor...", flush=True)
        try:
            kayit = kitabi_analiz_et(pdf, sinif)
        except OkunamayanPdfHatasi as hata:
            print(f"  ATLANDI: {hata}", file=sys.stderr, flush=True)
            atlanan += 1
            continue
        yol = arg.cikti / f"{pdf.stem}_bulgular.json"
        _json_yaz(yol, kayit)
        sayac = Counter(b["kriter"] for b in kayit["bulgular"])
        print(f"  {len(kayit['bulgular'])} bulgu {dict(sayac)}; {time.time() - baslangic:.0f} sn -> {yol}", flush=True)
    return 1 if atlanan else 0


def rapor(argumanlar: list[str]) -> int:
    """Kitap denetim raporu (PDF): kapak, özet, kriter başına bulgular (sayfa kırpıntılı), yöntem ve sınırlamalar."""
    from .is_akisi import kitabi_analiz_et
    from .rapor import rapor_olustur

    ayrac = argparse.ArgumentParser(prog="dkds rapor", description="DKDS – kitap denetim raporunu PDF olarak üretir.")
    ayrac.add_argument("pdf", type=Path, help="İncelenecek PDF dosyası")
    ayrac.add_argument("--sinif", type=int, choices=range(1, 13), metavar="1-12",
                       help="Kitabın sınıf düzeyi; verilirse okunabilirlik analizi de yapılır")
    ayrac.add_argument("-o", "--cikti", type=Path, help="Rapor dosyası (varsayılan: cikti/<kitap>_rapor.pdf)")
    ayrac.add_argument("--hazir", action="store_true",
                       help="cikti/<kitap>_bulgular.json varsa (on_hesapla çıktısı) analizi yeniden yapmadan onu kullan")
    arg = ayrac.parse_args(argumanlar)

    if not arg.pdf.exists():
        print(f"Dosya bulunamadı: {arg.pdf}", file=sys.stderr)
        return 1
    hazir = Path("cikti") / f"{arg.pdf.stem}_bulgular.json"
    if arg.hazir and hazir.exists():
        kayit = json.loads(hazir.read_text(encoding="utf-8"))
        print(f"Hazır analiz kullanılıyor: {hazir}")
    else:
        print(f"{arg.pdf.name} analiz ediliyor...", flush=True)
        kayit = kitabi_analiz_et(arg.pdf, arg.sinif)
    cikti = arg.cikti or Path("cikti") / f"{arg.pdf.stem}_rapor.pdf"
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.write_bytes(rapor_olustur(kayit, arg.pdf))
    print(f"Rapor kaydedildi: {cikti}")
    return 0


def degerlendir(argumanlar: list[str]) -> int:
    """Hata yerleştirilmiş test seti ile duyarlılık ve yanlış alarm ölçümü (bkz. degerlendirme.py)."""
    from . import degerlendirme as d
    from .analiz.yazim import YazimAnalizoru

    ayrac = argparse.ArgumentParser(prog="dkds degerlendir",
                                    description="DKDS – kitap kopyalarına hata yerleştirip analizörlerin başarısını ölçer.")
    ayrac.add_argument("-k", "--kitap", action="append", metavar="AD[:SINIF]",
                       help="veri/AD.pdf (varsayılan: fen5, sosyalbilgiler5, turkce5; sınıf verilmezse 5)")
    ayrac.add_argument("--tohum", type=int, default=d.TOHUM, help=f"Rastgele tohum (varsayılan {d.TOHUM})")
    ayrac.add_argument("-o", "--cikti", type=Path, default=Path("cikti") / "degerlendirme.json")
    arg = ayrac.parse_args(argumanlar)

    kitaplar = [(k.split(":")[0], int(k.split(":")[1]) if ":" in k else 5) for k in arg.kitap] if arg.kitap else d.KITAPLAR
    yazim = YazimAnalizoru()
    sonuclar = []
    for ad, sinif in kitaplar:
        pdf = Path("veri") / f"{ad}.pdf"
        if not pdf.exists():
            print(f"Dosya bulunamadı: {pdf}", file=sys.stderr)
            return 1
        print(f"{ad}: metin çıkarılıyor ve hatalar yerleştiriliyor...", flush=True)
        cikarim = pdf_oku(pdf, ocr=False)
        sonuclar.append(d.kitabi_degerlendir(ad, cikarim.paragraflar, sinif, arg.tohum, yazim, cikarim.kopya_katman_sayfalari))

    tablo = d.ozet_tablosu(sonuclar)
    print(f"\nDuyarlılık (tohum {arg.tohum}; görünür = panelin varsayılan süzgecinde de görünen):")
    print(f"  {'kriter':<14}{'hata türü':<26}{'yerleş.':>8}{'bulunan':>9}{'duyarlılık':>12}{'görünür':>9}")
    for r in tablo:
        if not r["hata_mi"]:
            continue
        print(f"  {r['kriter']:<14}{r['tur']:<26}{r['yerlestirilen']:>8}{r['bulunan']:>9}"
              f"{r['duyarlilik']:>11.0%} {r['gorunur_oran']:>8.0%}")
    print("\nYanlış alarm (değiştirilmiş metinde çıkan, hiçbir yerleştirmeye denk gelmeyen yeni bulgu):")
    for r in d.yanlis_alarm_tablosu(sonuclar):
        print(f"  {r['kriter']:<14} özgün metinde {r['ozgun_bulgu']:>4} bulgu; yeni yanlış alarm {r['yanlis_alarm']}"
              + (f"  örnek: {r['ornekler'][:2]}" if r["ornekler"] else ""))
    for r in tablo:
        if not r["hata_mi"]:
            print(f"  {r['kriter']:<14} {r['tur']}: {r['yerlestirilen']} toleransın içinde değişiklik, "
                  f"{r['bulunan']} tanesi bulgu üretti (yanlış alarm)")
    print("\nKaçırılanlar (nedenine göre):")
    nedenler = Counter()
    ornekler: dict = {}
    for s in sonuclar:
        for y in s.yerlestirmeler:
            if y.hata_mi and not y.bulundu:
                neden = y.notlar[0] if y.kriter == "yazim" and y.notlar else y.sonuc.split(":")[0]
                nedenler[(y.kriter, y.tur, neden)] += 1
                ornekler.setdefault((y.kriter, y.tur, neden), []).append(f"{s.kitap} s.{y.sayfa} «{y.once[:30]}» → «{y.sonra[:40]}»")
    for (kriter, tur, neden), sayi in nedenler.most_common():
        print(f"  {sayi:>3}  {kriter}/{tur}: {neden}")
        for o in ornekler[(kriter, tur, neden)][:2]:
            print(f"         {o}")

    _json_yaz(arg.cikti, {
        "tarih": date.today().isoformat(), "tohum": arg.tohum, "kitaplar": [k for k, _ in kitaplar], "ozet": tablo,
        "yanlis_alarm": d.yanlis_alarm_tablosu(sonuclar),
        "yerlestirmeler": [asdict(y) for s in sonuclar for y in s.yerlestirmeler],
    })
    print(f"\nAyrıntılar kaydedildi: {arg.cikti}")
    return 0


def _tutarlilik_ozeti_yaz(ozet: dict, bulgular: list) -> None:
    print("\nTutarlılık özeti (tarih ve sayısal olgular):")
    print(f"  Olgu            : {ozet['olgu_sayisi']} (tarih {ozet['tarih_olgusu']}, sayısal {ozet['sayisal_olgu']}; "
          f"varlıkla eşleşen {ozet['varlikli_olgu']}, eşleşmeyen {ozet['varliksiz_olgu']}; "
          f"referans yıl {ozet['referans_yili']})")
    print(f"  Varlık          : {ozet['varlik_sayisi']} (birden çok sayfada geçen {ozet['birden_cok_sayfadaki_varlik']})")
    print(f"  Aday çelişki    : {ozet['aday_celiski']} (tarih {ozet['aday_tarih']}, sayısal {ozet['aday_sayisal']})")
    print(f"  Belirsiz        : {ozet['belirsiz']} (zayıf {ozet['belirsiz_zayif']}); aynı nicelik olup olmadığı "
          f"anlaşılamayan çiftler, JSON'da tutarlilik_belirsiz")
    for b in bulgular:
        print(f"   s.{b.sayfa} ↔ s.{b.ilgili_sayfa}  güven {b.guven:.2f}  {b.aciklama}")


def _okunabilirlik_ozeti_yaz(ozet: dict) -> None:
    from .analiz.okunabilirlik import sayi_yaz

    etiketler = {"cumle_isaretsiz": "cümle sonu işareti olmayan paragraf", "sozluk": "sözlükçe paragrafı",
                 "form": "form/künye paragrafı",
                 "kisa_sayfa": "sayfada 40 kelimelik gövde metni olmayan paragraf"}
    print(f"\nOkunabilirlik özeti ({ozet['sinif']}. sınıf kitabı):")
    print(f"  Değerlendirilen : {ozet['birim_sayisi']} metin birimi, {ozet['kelime']} kelime, {ozet['cumle']} cümle")
    if ozet["atlanan"]:
        atlanan = ", ".join(f"{etiketler.get(ad, ad)}: {sayi}" for ad, sayi in ozet["atlanan"].items())
        print(f"  Atlanan         : {atlanan}")
    if "atesman" not in ozet:
        return
    print(f"  Ateşman         : {sayi_yaz(ozet['atesman']['puan'])} ({ozet['atesman']['duzey']} düzeyi)")
    print(f"  Bezirci-Yılmaz  : {sayi_yaz(ozet['bezirci_yilmaz']['puan'], 2)} ({ozet['bezirci_yilmaz']['duzey']})")
    print(f"  Ort. cümle      : {sayi_yaz(ozet['ortalama_cumle_uzunlugu'])} kelime, "
          f"kelime başına {sayi_yaz(ozet['hece_kelime'], 2)} hece")
    d = ozet["atesman_dagilimi"]
    print(f"  Birim Ateşman   : medyan {sayi_yaz(d['medyan'])}, ortalama {sayi_yaz(d['ortalama'])} "
          f"(std {sayi_yaz(d['std'])}), %10-%90 aralığı {sayi_yaz(d['p10'])}–{sayi_yaz(d['p90'])}")
    r = ozet.get("referans")
    if r and r["yontem"] == "sinif_referansi":
        kaynak = ("komşu sınıflardan ara değer" if r["ara_deger"]
                  else f"{', '.join(r['kitaplar'])}; {r['birim_sayisi']} birim")
        fark = f"{r['medyan_farki']:+.1f}".replace(".", ",")
        if r.get("yakin_referans"):
            print(f"  Referans sınıfı : {r['istenen_sinif']}. sınıf için referans yok; en yakın referans sınıfı "
                  f"olan {r['sinif']}. sınıf kullanıldı")
        print(f"  Referans        : {r['sinif']}. sınıf kitapları ({kaynak}): %10 sınırı {sayi_yaz(r['p10'])}, "
              f"ortanca {sayi_yaz(r['ortanca'])}; bu kitabın ortancası referanstan {fark} puan farklı")
    elif r:
        print(f"  Referans        : {r['sinif']}. sınıf için referans tablosu yok; kitabın kendi %10 sınırı "
              f"{sayi_yaz(r['p10'])} kullanıldı")
    print(f"  İşaretlenen     : {ozet['isaretlenen_birim']} / {ozet['birim_sayisi']} birim "
          f"(%{ozet['isaretlenen_oran'] * 100:.0f})")
    if ozet.get("cikarim_suphesi_birim"):
        print(f"  Çıkarım şüphesi : {ozet['cikarim_suphesi_birim']} birim (Ateşman < 0 ya da tekrarlayan kelime dizisi) "
              "ölçüme katılmadı; olası metin çıkarma sorunu olarak raporlandı")
    if r and r["yontem"] == "sinif_referansi" and ozet["isaretlenen_oran"] > 0.25:
        # (sayıya Türkçe ek getirmemek için "%40'ı" gibi bir ifade kurulmuyor)
        print(f"  ! Uyarı: {r['sinif']}. sınıf referansının %10 diliminin altına düşen birim oranı "
              f"%{ozet['isaretlenen_oran'] * 100:.0f} (beklenen ≈ %10): kitap, sınıf düzeyinin genelinde üstünde.")
    print(f"  En zor {len(ozet['en_zor_paragraflar'])} paragraf (Ateşman puanı düşük = zor):")
    for sira, p in enumerate(ozet["en_zor_paragraflar"], start=1):
        paragraf = f"¶{p['paragraflar'][0]}" + (f"–{p['paragraflar'][-1]}" if len(p["paragraflar"]) > 1 else "")
        print(f"   {sira:>2}. s.{p['sayfa']} {paragraf}  Ateşman {sayi_yaz(p['atesman'])} ({p['atesman_duzeyi']}), "
              f"B-Y {sayi_yaz(p['bezirci_yilmaz'])}, {p['kelime']} kelime, cümle {sayi_yaz(p['ortalama_cumle_uzunlugu'])}")
        print(f"       {p['metin']}")


def referans(argumanlar: list[str]) -> int:
    from .analiz.okunabilirlik import OLCUM_SURUMU, birimleri_olustur
    from .analiz.referans import VARSAYILAN_YOL, SinifVerisi, referans_kaydet, referans_olustur

    ayrac = argparse.ArgumentParser(
        prog="dkds referans",
        description="DKDS – kitaplardan sınıf başına okunabilirlik referans tablosu (referans.json) üretir.",
    )
    ayrac.add_argument("-k", "--kitap", nargs=2, action="append", required=True, metavar=("SINIF", "PDF"),
                       help="Bir kitabın sınıfı ve PDF'i; her kitap için tekrarlanır (aynı sınıfa birden çok kitap verilebilir)")
    ayrac.add_argument("-o", "--cikti", type=Path, default=VARSAYILAN_YOL, help=f"Varsayılan: {VARSAYILAN_YOL}")
    ayrac.add_argument("--ocr-kapali", action="store_true", help="Taranmış sayfalarda OCR yapma")
    arg = ayrac.parse_args(argumanlar)

    veriler: dict[int, SinifVerisi] = {}
    for sinif_metni, pdf in arg.kitap:
        if not sinif_metni.isdigit() or not 1 <= int(sinif_metni) <= 12:
            print(f"Geçersiz sınıf: {sinif_metni} (1-12 arası olmalı)", file=sys.stderr)
            return 1
        if not Path(pdf).exists():
            print(f"Dosya bulunamadı: {pdf}", file=sys.stderr)
            return 1
        sonuc = pdf_oku(pdf, ocr=not arg.ocr_kapali)
        birimler, _ = birimleri_olustur(sonuc.paragraflar, sonuc.kopya_katman_sayfalari)
        veri = veriler.setdefault(int(sinif_metni), SinifVerisi())
        for b in birimler:
            if b.olculebilir:
                veri.atesman.append(b.metrikler.atesman)
                veri.bezirci_yilmaz.append(b.metrikler.bezirci_yilmaz)
        veri.kitaplar.append(Path(pdf).name)
        suphe = sum(1 for b in birimler if b.metrikler.hazir and b.suphe)
        print(f"  {sinif_metni}. sınıf: {Path(pdf).name} -> {len(birimler) - suphe} birim"
              + (f" ({suphe} olası çıkarım sorunu dışarıda bırakıldı)" if suphe else ""))

    aciklama = (
        "Sınıf başına paragraf (birim) bazında Ateşman ve Bezirci-Yılmaz puanlarının ortancası, %10 ve %90 "
        "dilimleri. Ateşman'da düşük puan, Bezirci-Yılmaz'da yüksek puan zordur. Ara_deger=true olan sınıflar "
        "komşu sınıflardan doğrusal ara değerdir. olcum_surumu, referansı üreten okunabilirlik.py ölçümünün "
        "sürümüdür; ölçüm değişirse referans yeniden üretilmelidir. Üretim: python -m dkds referans -k SINIF PDF ..."
    )
    ref = referans_olustur(veriler, OLCUM_SURUMU, aciklama)
    referans_kaydet(ref, arg.cikti)

    print(f"\n{'sınıf':>6} {'birim':>6}  {'Ateşman %10':>11} {'ortanca':>8} {'%90':>6}   {'B-Y %10':>7} {'ortanca':>8} {'%90':>6}")
    for no, r in ref.siniflar.items():
        etiket = "ara" if r.ara_deger else str(r.birim_sayisi)
        print(f"{no:>6} {etiket:>6}  {r.atesman.p10:>11.1f} {r.atesman.ortanca:>8.1f} {r.atesman.p90:>6.1f}   "
              f"{r.bezirci_yilmaz.p10:>7.1f} {r.bezirci_yilmaz.ortanca:>8.1f} {r.bezirci_yilmaz.p90:>6.1f}")
    print(f"\nReferans kaydedildi: {arg.cikti}")
    return 0


def _json_yaz(yol: Path, veri) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")


def _ozet_yaz(baslik: str, sayac: Counter) -> None:
    print(f"\n{baslik}:")
    for ad, sayi in sayac.most_common():
        print(f"  {ad:<26} {sayi:>5}")


def _uyarilari_yaz(uyarilar: list[str]) -> None:
    print(f"Uyarı        : {len(uyarilar)}")
    for u in uyarilar[:10]:
        print(f"  - {u}")
    if len(uyarilar) > 10:
        print(f"  ... ve {len(uyarilar) - 10} uyarı daha (JSON dosyasında)")


def sayfa_listesi(metin: list[str]) -> list[int]:
    """["5", "10-12", "40,41"] -> [5, 10, 11, 12, 40, 41] (sıralı, yinelenmeyen)."""
    sayfalar: set[int] = set()
    for parca in ",".join(metin).replace(" ", ",").split(","):
        if not parca:
            continue
        if "-" in parca:
            bas, son = parca.split("-", 1)
            sayfalar.update(range(int(bas), int(son) + 1))
        else:
            sayfalar.add(int(parca))
    return sorted(sayfalar)


def sayfa_bulgulari(argumanlar: list[str]) -> int:
    """Verilen sayfalardaki BÜTÜN bulguları (gizliler dahil) görünür/gizli işaretiyle listeler (kayıtlı analizden)."""
    from . import panel

    ayrac = argparse.ArgumentParser(
        prog="dkds sayfa_bulgulari", description="DKDS – kayıtlı analizde verilen sayfalardaki bütün bulguları listeler "
        "(gizliler dahil; her satırda görünür/gizli işareti).")
    ayrac.add_argument("kitap", help="Kitap adı (cikti/<kitap>_bulgular.json), ör. kimya11")
    ayrac.add_argument("sayfalar", nargs="+", help="Sayfa listesi: 5 10-12 40,41")
    ayrac.add_argument("--cikti", type=Path, default=Path("cikti"), help="Sonuç klasörü (varsayılan: cikti)")
    ayrac.add_argument("--json", action="store_true", help="Çıktıyı JSON olarak yaz")
    arg = ayrac.parse_args(argumanlar)
    yol = arg.cikti / f"{arg.kitap}_bulgular.json"
    if not yol.exists():
        print(f"Kayıtlı analiz yok: {yol} (önce: python -m dkds on_hesapla veri/{arg.kitap}.pdf)", file=sys.stderr)
        return 1
    try:
        sayfalar = sayfa_listesi(arg.sayfalar)
    except ValueError:
        print("Sayfa listesi geçersiz; örnek: 5 10-12 40,41", file=sys.stderr)
        return 1
    kayit = panel.kayit_yukle(yol)
    secilen = [b for b in kayit["bulgular"] if b["sayfa"] in set(sayfalar)]
    secilen.sort(key=lambda b: (b["sayfa"], b["paragraf"]))
    satirlar = [{"sayfa": b["sayfa"], "paragraf": b["paragraf"], "gorunur": panel.varsayilan_gorunur_mu(b),
                 "kriter": b["kriter"], "tur": b["tur"], "katman": panel.KATMAN_KISA.get(panel.katman(b), ""),
                 "guven": round(b["guven"], 2), "sorunlu_metin": b["sorunlu_metin"], "aciklama": b["aciklama"],
                 "oneri": b.get("oneri") or ""} for b in secilen]
    if arg.json:
        print(json.dumps(satirlar, ensure_ascii=False, indent=1))
        return 0
    gorunur = sum(1 for s in satirlar if s["gorunur"])
    print(f"{arg.kitap}: {len(sayfalar)} sayfa istendi; {len(satirlar)} bulgu ({gorunur} görünür, {len(satirlar) - gorunur} gizli)")
    bulunan = {s["sayfa"] for s in satirlar}
    for sayfa in sayfalar:
        if sayfa not in bulunan:
            print(f"\n[sayfa {sayfa}] bulgu yok")
    onceki = None
    for s in satirlar:
        if s["sayfa"] != onceki:
            print(f"\n[sayfa {s['sayfa']}]")
            onceki = s["sayfa"]
        katman = f" [{s['katman']}]" if s["katman"] else ""
        oneri = f" -> öneri: {s['oneri']}" if s["oneri"] else ""
        print(f"  {'GÖRÜNÜR' if s['gorunur'] else 'gizli  '} p{s['paragraf']} {s['kriter']}/{s['tur']}{katman} güven {s['guven']}: "
              f"«{s['sorunlu_metin']}»{oneri}\n          {s['aciklama']}")
    return 0


def main() -> int:
    argumanlar = sys.argv[1:]
    if argumanlar and argumanlar[0] == "sayfa_bulgulari":
        return sayfa_bulgulari(argumanlar[1:])
    if argumanlar and argumanlar[0] == "analiz":
        return analiz(argumanlar[1:])
    if argumanlar and argumanlar[0] == "rapor":
        return rapor(argumanlar[1:])
    if argumanlar and argumanlar[0] == "degerlendir":
        return degerlendir(argumanlar[1:])
    if argumanlar and argumanlar[0] == "on_hesapla":
        return on_hesapla(argumanlar[1:])
    if argumanlar and argumanlar[0] == "referans":
        return referans(argumanlar[1:])
    return cikar(argumanlar)


if __name__ == "__main__":
    sys.exit(main())
