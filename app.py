"""DKDS – Ders Kitabı Denetim Sistemi: Streamlit demo paneli.

Başlatma: DKDS_Baslat.bat (çift tıkla) ya da `streamlit run app.py`.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from collections import Counter
from pathlib import Path

import streamlit as st

from dkds import alinti, dogrulama, gorunum, llm
from dkds import meydan_okuma as md
from dkds import panel
from dkds.is_akisi import OkunamayanPdfHatasi, kitabi_analiz_et, sinifi_dosya_adindan_bul
from dkds.one_cikan import ONE_CIKANLAR, one_cikani_bul

KOK = Path(__file__).resolve().parent
# Klasörler ortam değişkeniyle değiştirilebilir (testler geçici klasör kullanır)
CIKTI = Path(os.environ.get("DKDS_CIKTI", KOK / "cikti"))
VERI = Path(os.environ.get("DKDS_VERI", KOK / "veri"))

VARSAYILAN_KITAP = "fen5"  # panel açılışında seçili hazır kitap (yoksa listenin ilki)

st.set_page_config(page_title="DKDS – Ders Kitabı Denetim Sistemi", page_icon="📘", layout="wide")
st.markdown(gorunum.css(), unsafe_allow_html=True)  # tema (.streamlit/config.toml) + ortak kart/üst bant/yazı tipi stilleri


# ------------------------------------------------------------------ yardımcılar


@st.cache_data(ttl=10, show_spinner=False)
def _yz_durum() -> tuple[bool, str]:
    return llm.durum()


@st.cache_data(ttl=10, show_spinner=False)
def _yz_modeller() -> dict | None:
    return llm.modeller()


@st.cache_resource(show_spinner=False)
def _yz_onbellek(yol: str) -> llm.Onbellek:
    return llm.Onbellek(Path(yol))


def _yz_onbellegi() -> llm.Onbellek:
    return _yz_onbellek(str(CIKTI / llm.ONBELLEK_DOSYASI))


def yz_destegi() -> None:
    """Kenar çubuğunda «Yapay zekâ desteği» anahtarı (varsayılan kapalı). Ollama yoksa «kullanılamıyor» der, panel normal çalışır.
    Sonuç `st.session_state["yz_hazir"]`da: anahtar açık VE Ollama/model hazır."""
    st.sidebar.markdown('<div class="dk-yan-baslik">Yapay zekâ desteği</div>', unsafe_allow_html=True)
    acik = st.sidebar.toggle("🤖 Yapay zekâ desteği (isteğe bağlı)", value=False, key="ai_destek",
                             help="Yerel Ollama modeliyle bulgulara ek görüş verir. Kitap analizini ve bulgu sayılarını değiştirmez; "
                                  "hiçbir bulguyu gizlemez. İnternet gerekmez.")
    hazir = False
    st.session_state["yz_secim"] = {}
    if acik:
        hazir, mesaj = _yz_durum()
        (st.sidebar.caption if hazir else st.sidebar.warning)(mesaj)
        if hazir:
            st.session_state["yz_secim"] = _yz_modeller() or {}
    st.session_state["yz_hazir"] = hazir


def _yz_model(gorev: str) -> str | None:
    """Görev için panelin kullandığı model (yedeğe düşüldüyse yedek); yoksa None."""
    return (st.session_state.get("yz_secim") or {}).get(gorev, (None, False))[0]


def _yz_model_notu(gorev: str) -> str:
    m, yedek = (st.session_state.get("yz_secim") or {}).get(gorev, (None, False))
    return f"Model: {m}" + (" (yedek)" if yedek else "") if m else ""


def _yz_hazir() -> bool:
    return bool(st.session_state.get("yz_hazir"))


@st.cache_data(show_spinner=False)
def _paragraf_metinleri(kitap: str, degisim: float) -> dict:
    return dogrulama.paragraf_metinleri(CIKTI, kitap)


def _yz_inceleme_mi(b: dict) -> bool:
    """İnceleme katmanı: önerisiz «bilinmeyen kelime» (yapay zekâ görüşü yalnızca bunlar için istenir)."""
    return panel.katman(b) == panel.KATMAN_INCELEME


def _yz_baglam(kitap: str, b: dict) -> str:
    yol = CIKTI / f"{kitap}_meydan.json"
    metinler = _paragraf_metinleri(kitap, yol.stat().st_mtime) if yol.exists() else {}
    return dogrulama.baglam_cumlesi(metinler.get((b["sayfa"], b["paragraf"])), b["sorunlu_metin"], 400) or b["sorunlu_metin"]


def _yz_kelime_gorusu(kitap: str, b: dict, sadece_onbellek: bool = False) -> dict | None:
    return llm.kelime_gorusu(b["sorunlu_metin"], _yz_baglam(kitap, b), _yz_onbellegi(), model=_yz_model("kelime"),
                             sadece_onbellek=sadece_onbellek)


@st.cache_data(show_spinner=False)
def _alinti_veri(kitap: str, degisim: float, _bulgular: list) -> tuple[dict, list]:
    """(kural katmanının alıntı paragrafları, bulgu içeren paragraf listesi). Paragraflar `<kitap>_meydan.json`dan."""
    yol = CIKTI / f"{kitap}_meydan.json"
    par = json.loads(yol.read_text(encoding="utf-8"))["paragraflar"]
    return alinti.alinti_paragraflari(par, _bulgular), par


def alinti_katmani(kayit: dict, kitap_adi: str) -> tuple[list[dict], dict]:
    """Bulgular + v2 alıntı katmanı: (alıntı işaretli bulgular, bilgi). Kitabın `<kitap>_meydan.json` önbelleği yoksa kayıt olduğu gibi döner.
    Yapay zekâ açıksa ve önceden sorulmuş cevap varsa («yapay zekâ ile alıntıları ayıkla»), o paragraflar da eklenir. Bulgu atılmaz."""
    yol = CIKTI / f"{kitap_adi}_meydan.json"
    if not yol.exists():
        return kayit["bulgular"], {}
    kural, par = _alinti_veri(kitap_adi, yol.stat().st_mtime, kayit["bulgular"])
    adaylar = {}  # yapay zekâya sorulabilecek paragraflar: kuralın alıntı saymadığı, görünür bilinmeyen kelime içerenler
    metinler = {(p["sayfa"], p["paragraf"]): p["metin"] for p in par}
    for b in kayit["bulgular"]:
        a = (b["sayfa"], b["paragraf"])
        if b["kriter"] == "yazim" and b["tur"] == "bilinmeyen_kelime" and panel.varsayilan_gorunur_mu(b) and a not in kural and a in metinler:
            adaylar.setdefault(a, []).append(b["sorunlu_metin"])
    ek, bekleyen = {}, []
    if _yz_hazir():
        for a, kel in adaylar.items():
            g = llm.paragraf_alinti_mi(metinler[a], kel, _yz_onbellegi(), _yz_model("kelime"), sadece_onbellek=True)
            if g is None:
                bekleyen.append(a)
            elif g["alinti"]:
                ek[a] = ["yapay_zeka"]
    birlesik = {**kural, **ek}
    return alinti.kayda_uygula(kayit["bulgular"], birlesik, par), {"kural": len(kural), "yz": len(ek), "bekleyen": bekleyen,
                                                                   "adaylar": adaylar, "metinler": metinler}


def _yz_gorus_kutusu(g: dict | None) -> None:
    if g is None:
        st.caption("🤖 Yapay zekâ görüş veremedi (yanıt alınamadı ya da biçimi bozuktu); bulgu olduğu gibi duruyor.")
        return
    (st.warning if g["hata_mi"] else st.info)(
        f"**🤖 Yapay zekâ görüşü:** {llm.gorus_metni(g)}" + (f" — {g['aciklama']}" if g["aciklama"] else "")
        + f"\n\nBu görüş bir model tahminidir; yanılabilir ve bulguyu silmez. {_yz_model_notu('kelime')}")


@st.cache_data(show_spinner=False)
def _kayit(yol: str, degisim: float) -> dict:
    """Hazır analiz kaydı (dosya değişince `degisim` değiştiği için önbellek yenilenir)."""
    return panel.kayit_yukle(Path(yol))


@st.cache_data(show_spinner=False, max_entries=64)
def _gorsel_yoldan(pdf_yolu: str, sayfa: int, paragraf, ara, olcek: float, yakin: bool) -> tuple[bytes, int]:
    """Her çağrıda belge yeniden açılır: işaret çizimi bellekteki kopyaya yapılır, önbellekteki belge kirlenmez."""
    belge = panel.acik_belge(pdf_yolu)
    try:
        isaret = panel.Isaret(sayfa, paragraf, ara)
        resim = panel.sayfayi_isaretle(belge, isaret, olcek, yakin)
        return resim, len(isaret.kelimeler)
    finally:
        belge.close()


def _gorsel(kaynak, isaret: panel.Isaret, yakin: bool, olcek: float = 1.5) -> tuple[bytes, int]:
    if isinstance(kaynak, (bytes, bytearray)):  # yüklenen PDF
        belge = panel.acik_belge(kaynak)
        try:
            resim = panel.sayfayi_isaretle(belge, isaret, olcek, yakin)
            return resim, len(isaret.kelimeler)
        finally:
            belge.close()
    return _gorsel_yoldan(str(kaynak), isaret.sayfa, isaret.paragraf, isaret.ara, olcek, yakin)


def _pdf_kaynagi(kayit: dict):
    """Sayfa görüntüsü için PDF: yüklenmişse baytları, hazır kitapsa veri/ klasöründeki yolu (yoksa None)."""
    yuklenen = st.session_state.get("yuklenen")
    if yuklenen and yuklenen["kayit"] is kayit:
        return yuklenen["bayt"]
    return panel.pdf_yolu(kayit, VERI)


def bulgu_detayi(kayit: dict, bulgu: dict, anahtar: str, ek=None, ara=None) -> None:
    """Bulgu ayrıntısını kriter renkli şeritli bir kartın içinde gösterir."""
    with st.container(border=True, key=f"kart-{bulgu['kriter']}-d-{anahtar}"):
        _bulgu_detayi_icerik(kayit, bulgu, anahtar, ek, ara)


def _bulgu_detayi_icerik(kayit: dict, bulgu: dict, anahtar: str, ek=None, ara=None) -> None:
    """Bulgunun sayfasını kırmızı kutuyla gösterir; yanında açıklama ve öneri. Tutarlılıkta ilgili sayfalar yan yana."""
    kaynak = _pdf_kaynagi(kayit)
    isaretler = panel.bulgu_isaretleri(bulgu, ek, ara)
    cok_sayfa = len(isaretler) > 1

    st.markdown(f"**{panel.kriter_adi(bulgu['kriter'])} · {panel.tur_adi(bulgu['tur'])}** — "
                f"sayfa {bulgu['sayfa']}, paragraf {bulgu['paragraf']} · güven %{round(bulgu['guven'] * 100)}")
    if bulgu["tur"] in panel.CIKARIM_TURLERI:
        st.warning("Bu bulgu kitaptaki bir hatadan çok metin çıkarma sorunu olabilir; basılı sayfaya bakın.")
    yakin = st.toggle("Yalnızca işaretli bölgeyi göster (yakınlaştır)", value=cok_sayfa, key=f"yakin_{anahtar}")

    def metinler(yan_yana: bool = False) -> None:
        """Sorunlu metin, açıklama, öneri: yan yana (çok sayfalı) ya da alt alta."""
        kolonlar = st.columns(3) if yan_yana else [st.container()] * 3
        with kolonlar[0]:
            st.markdown("**Sorunlu metin**")
            st.info(bulgu["sorunlu_metin"])
        with kolonlar[1]:
            st.markdown("**Açıklama**")
            st.write(bulgu["aciklama"])
        with kolonlar[2]:
            if bulgu.get("oneri"):
                st.markdown("**Öneri**")
                st.success(bulgu["oneri"])
            st.progress(min(max(bulgu["guven"], 0.0), 1.0), text=f"Güven: {bulgu['guven']:.2f}")

    if kaynak is None:
        st.warning(f"Sayfa görüntüsü için PDF bulunamadı ({kayit.get('kaynak', '?')} veri/ klasöründe olmalı).")
        metinler()
        return

    if cok_sayfa:
        metinler(yan_yana=True)
        sutunlar = st.columns(len(isaretler))
        for sutun, isaret in zip(sutunlar, isaretler):
            with sutun:
                resim, bulunan = _gorsel(kaynak, isaret, yakin)
                st.image(resim, caption=isaret.baslik, width="stretch")
    else:
        sol, sag = st.columns([3, 2])
        with sol:
            resim, bulunan = _gorsel(kaynak, isaretler[0], yakin)
            st.image(resim, caption=isaretler[0].baslik, width="stretch")
        with sag:
            metinler()


def ozet_goster(kayit: dict) -> None:
    bulgular = kayit["bulgular"]
    esik = panel.VARSAYILAN_EN_DUSUK_GUVEN
    yuksek_liste = [b for b in bulgular if panel.varsayilan_gorunur_mu(b, esik)]
    yuksek, dusuk = panel.guven_sayilari(bulgular, esik)
    sayac = Counter(b["kriter"] for b in yuksek_liste)
    gizli = Counter(b["kriter"] for b in bulgular if not panel.varsayilan_gorunur_mu(b, esik))

    dil = kayit.get("dil_ozeti")
    if dil:
        st.info(f"Kitabın %{dil['ingilizce_oran'] * 100:.0f}'i İngilizce ({dil['ingilizce_paragraf']} paragraf"
                + (f", {dil['karisik_paragraf']} karışık" if dil["karisik_paragraf"] else "")
                + "). Bu kısımlar Türkçe kriterlerle (Türkçe yazım, okunabilirlik, tutarlılık) denetlenmedi; "
                  "İngilizce paragraflarda yalnızca «İngilizce yazım» denetimi yapıldı.")
    st.subheader("Kriter başına bulgu sayısı")
    st.markdown(f"**{yuksek} yüksek güvenli**, {dusuk} düşük güvenli ya da olası çıkarım sorunu (varsayılan olarak gizli) "
                f"— toplam {len(bulgular)}.")
    sutunlar = st.columns(4)
    sutunlar[0].metric("Yüksek güvenli bulgu", yuksek, f"{dusuk} gizli" if dusuk else None, delta_color="off")
    for sutun, kriter in zip(sutunlar[1:], ("yazim", "okunabilirlik", "tutarlilik")):
        sutun.metric(panel.kriter_adi(kriter), sayac.get(kriter, 0),
                     f"{gizli[kriter]} gizli" if gizli.get(kriter) else None, delta_color="off")
    st.caption(f"Yüksek güvenli: güven ≥ {esik:.2f}. Düşük güvenliler çoğunlukla kitapta 3 ya da daha fazla kez geçen «bilinmeyen "
               "kelime»lerdir (alan terimi olabilir) ve metin çıkarma şüphesidir; Bulgular sekmesinde «Tüm bulguları "
               "göster» ile açılır. Tutarlılık aday çelişkileri güvenlerinden bağımsız gösterilir (güven farkın büyüklüğüdür; "
               "yuvarlama sınırındaki gerçek çelişki 0,45 alır).")

    kat = panel.katman_sayilari(yuksek_liste)
    if any(kat.values()):
        st.markdown(f"**«Bilinmeyen kelime» iki katmanda:** {kat[panel.KATMAN_ONERILI]} bulgu **{panel.KATMAN_ONERILI.lower()}** "
                    f"(yazım hatası olasılığı yüksek), {kat[panel.KATMAN_INCELEME]} bulgu **{panel.KATMAN_INCELEME.lower()}**. "
                    "İkisi de görünür; hiçbiri gizlenmez.")
    turler = sorted({b["tur"] for b in bulgular}, key=lambda t: -sum(1 for b in bulgular if b["tur"] == t))
    if turler:
        import pandas as pd

        tablo = pd.DataFrame(
            {"Yüksek güvenli": [sum(1 for b in yuksek_liste if b["tur"] == t) for t in turler],
             "Düşük güvenli (gizli)": [sum(1 for b in bulgular if b["tur"] == t and not panel.varsayilan_gorunur_mu(b, esik))
                                       for t in turler]},
            index=[panel.tur_adi(t) for t in turler])
        st.bar_chart(tablo, horizontal=True, height=60 + 34 * len(turler), color=["#2e7d32", "#9e9e9e"])

    st.subheader("Okunabilirlik")
    oku = kayit.get("okunabilirlik_ozeti")
    if oku and not oku.get("atesman"):
        st.info("Ölçülecek yeterli gövde metni bulunamadığı için (birim sayısı "
                f"{oku.get('birim_sayisi', 0)}) kitabın okunabilirlik puanı hesaplanamadı.")
    elif oku:
        a, b = st.columns(2)
        a.metric("Ateşman okunabilirlik puanı", f"{oku['atesman']['puan']:.1f}", oku["atesman"]["duzey"],
                 delta_color="off", help="Yüksek puan = kolay metin. Türkçe ders kitaplarında ortalama 45-55 arasıdır.")
        b.metric("Bezirci-Yılmaz puanı", f"{oku['bezirci_yilmaz']['puan']:.1f}", oku["bezirci_yilmaz"]["duzey"],
                 delta_color="off", help="Yüksek puan = zor metin (okuyucunun sınıf düzeyine yakın bir ölçü).")
        ref = oku.get("referans", {})
        if ref.get("yakin_referans"):
            st.warning(f"**{ref['istenen_sinif']}. sınıf için referans yok; en yakın referans sınıfı olan "
                       f"{ref['sinif']}. sınıf kullanıldı.** Okunabilirlik bu sınıfın dağılımıyla karşılaştırıldı.")
        if ref.get("yontem") == "sinif_referansi":
            kaynak = "komşu sınıflardan ara değer" if ref.get("ara_deger") else ", ".join(ref.get("kitaplar", []))
            st.write(
                f"**Sınıf referansı ({ref['sinif']}. sınıf; {kaynak}):** referansın ortanca Ateşman puanı "
                f"{ref['ortanca']:.1f}, %10'luk zor dilim sınırı {ref['p10']:.1f}. Bu kitabın ortancası referanstan "
                f"{ref['medyan_farki']:+.1f} puan farklı (artı = referanstan kolay).")
        else:
            st.write(f"{ref.get('sinif')}. sınıf için referans tablosu yok; kitabın kendi %10'luk sınırı "
                     f"({ref.get('p10', 0):.1f}) kullanıldı.")
        st.write(f"**İşaretlenen birim:** {oku['isaretlenen_birim']} / {oku['birim_sayisi']} "
                 f"(%{oku['isaretlenen_oran'] * 100:.1f}; kitabın sınıfındaki kitaplarda beklenen ≈ %10).")
    else:
        st.info("Bu analizde sınıf düzeyi verilmediği için okunabilirlik hesaplanmadı.")

    st.subheader("Tutarlılık (kitap içi çelişkiler)")
    tut = kayit.get("tutarlilik_ozeti")
    if tut:
        a, b, c = st.columns(3)
        a.metric("Bulunan olgu (tarih + ölçü)", tut["olgu_sayisi"], f"{tut['varlikli_olgu']} tanesi bir varlıkla eşleşti",
                 delta_color="off")
        b.metric("Aday çelişki", tut["aday_celiski"])
        c.metric("Belirsiz çift", tut["belirsiz"], "LLM adımına gidecek" if tut["belirsiz"] else None, delta_color="off")
    belirsiz = kayit.get("tutarlilik_belirsiz") or []
    if belirsiz:
        with st.expander(f"Belirsiz tutarlılık adayları ({len(belirsiz)}) – bulgu sayılmaz; isteğe bağlı yapay zekâ ile değerlendirilebilir"):
            for n, x in enumerate(belirsiz):
                st.markdown(f"**{n + 1}. {x.get('varlik') or 'varlık belli değil'}** ({x.get('boyut', '')}) — {x.get('neden', '')}")
                st.write(f"Sayfa {x['sayfa_1']}: «{x['cumle_1']}»  \nSayfa {x['sayfa_2']}: «{x['cumle_2']}»")
                _yz_celiski_dugmesi(f"ozet_{n}_{kayit.get('kaynak', '')}",
                                    f"Varlık: {x.get('varlik')} ({x.get('boyut')}). Denetçinin çekincesi: {x.get('neden')}.\n"
                                    f"1) Sayfa {x['sayfa_1']}: «{x['cumle_1']}» (ifade: {x['ifade_1']})\n"
                                    f"2) Sayfa {x['sayfa_2']}: «{x['cumle_2']}» (ifade: {x['ifade_2']})")
    uyarilar = kayit.get("uyarilar") or []
    if uyarilar:
        with st.expander(f"Çıkarım uyarıları ({len(uyarilar)})"):
            for u in uyarilar:
                st.write("• " + u)


def bulgular_sekmesi(kayit: dict, kitap_adi: str) -> None:
    bulgular = kayit["bulgular"]
    alinti_acik = st.checkbox("Alıntı / eski metin katmanını ayır (v2)", value=True, key=f"f_alinti_{kitap_adi}",
                              help="Edebî alıntı, eski imla, şiir ve yazıt paragraflarındaki yazım bulguları kitabın hatası olmayabilir: "
                                   "silinmez, «Alıntı metin – özgün yazım olabilir» katmanında en sonda listelenir.")
    alinti_bilgi: dict = {}
    if alinti_acik:
        bulgular, alinti_bilgi = alinti_katmani(kayit, kitap_adi)
    kriterler = sorted({b["kriter"] for b in bulgular})
    turler = sorted({b["tur"] for b in bulgular})
    # Süzgeç araçlarının anahtarı kitaba özeldir: kitap değişince yeni araçlar o kitabın türleriyle kurulur
    # (aynı anahtar kalırsa tarayıcı önceki kitabın seçili türlerini gösterip yanlış süzgeç sunar)
    k = lambda ad: f"{ad}_{kitap_adi}"  # noqa: E731
    hepsi = st.checkbox("Tüm bulguları göster (düşük güvenli ve olası metin çıkarma sorunları dahil)", value=False,
                        key=k("f_hepsi"), help="Kapalıyken yalnızca yüksek güvenli bulgular listelenir.")
    f1, f2, f3, f4 = st.columns([2, 3, 2, 2])
    secili_kriter = f1.multiselect("Kriter", kriterler, default=kriterler, format_func=panel.kriter_adi, key=k("f_kriter"))
    secili_tur = f2.multiselect("Bulgu türü", turler, default=[t for t in turler if t not in panel.CIKARIM_TURLERI],
                                format_func=panel.tur_adi, key=k("f_tur"), disabled=hepsi)
    en_dusuk = f3.slider("En düşük güven", 0.0, 1.0, panel.VARSAYILAN_EN_DUSUK_GUVEN, 0.05, key=k("f_guven"), disabled=hepsi,
                         help="Kitapta 1-2 kez geçen bilinmeyen kelime 0,50 güvenlidir (görünür); 3+ kez geçenler alan terimi olabilir ve 0,30 güvenle gizlenir.")
    cikarim = f4.checkbox("Olası metin çıkarma sorunlarını göster", value=False, key=k("f_cikarim"), disabled=hepsi,
                          help="Çıkarım sorunu ve karakter kaybı türleri kitap hatası olmayabilir; varsayılan olarak gizli.")
    if hepsi:
        suzulen = panel.bulgulari_suz(bulgular, secili_kriter, None, 0.0, True)
    else:
        suzulen = panel.bulgulari_suz(bulgular, secili_kriter, secili_tur, en_dusuk, cikarim)
    suzulen = panel.katmana_gore_sirala(suzulen)  # önce yüksek güvenli katman; hiçbir bulgu atılmaz
    satirlar = panel.tablo_satirlari(suzulen, kitap_adi)

    st.write(f"**{len(suzulen)}** bulgu gösteriliyor (toplam {len(bulgular)}).")
    kat = panel.katman_sayilari(suzulen)
    n_alinti = panel.alinti_sayisi(suzulen)
    if n_alinti:
        st.caption(f"**{panel.KATMAN_ALINTI}**: {n_alinti} bulgu tablonun en sonunda (silinmedi). Kural: kaynak etiketli edebî metin bloğu, eski imla "
                   f"(-meğe/-mağa), şiir/dize, yazıt transkripsiyonu" + (f"; yapay zekâ ek olarak {alinti_bilgi['yz']} paragrafı işaretledi." if alinti_bilgi.get("yz") else "."))
    if any(kat.values()):
        st.caption(f"«Bilinmeyen kelime» katmanları: **{panel.KATMAN_ONERILI}** {kat[panel.KATMAN_ONERILI]}, "
                   f"**{panel.KATMAN_INCELEME}** {kat[panel.KATMAN_INCELEME]}. Tabloda yüksek güvenli katman önce gelir; ikisi de görünür.")
    if not hepsi and len(suzulen) < len(bulgular):
        st.caption(f"{len(bulgular) - len(suzulen)} bulgu süzgeç nedeniyle gizli (çoğu düşük güvenli «bilinmeyen kelime»); "
                   "hepsini görmek için «Tüm bulguları göster»i işaretleyin.")
    ind1, ind2, _ = st.columns([1, 1, 4])
    ind1.download_button("CSV indir", panel.csv_bayt(satirlar), file_name=f"{kitap_adi}_bulgular.csv",
                         mime="text/csv", disabled=not satirlar, key="indir_csv")
    ind2.download_button("Excel indir", panel.excel_bayt(satirlar) if satirlar else b"",
                         file_name=f"{kitap_adi}_bulgular.xlsx", disabled=not satirlar, key="indir_excel",
                         mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if not satirlar:
        st.info("Bu süzgeçle bulgu yok. Süzgeçleri gevşetin.")
        return

    yz = _yz_hazir() and kitap_adi in panel.hazir_kayitlar(CIKTI)
    if yz and alinti_acik and alinti_bilgi.get("bekleyen"):
        bek = alinti_bilgi["bekleyen"]
        if st.button(f"🤖 Yapay zekâ ile alıntıları ayıkla ({len(bek)} paragraf)", key="yz_alinti",
                     help="Bilinmeyen kelime içeren ve kuralın alıntı saymadığı paragraflar için yapay zekâya «kitabın kendi anlatımı mı, eski metin/ağız/edebî alıntı mı?» diye sorar."):
            m = _yz_model("kelime")
            cubuk = st.progress(0.0, text=f"Yapay zekâ ({m}) paragrafları okuyor… (ilk soruda model yüklenir)")
            baslangic = time.perf_counter()
            for n, a in enumerate(bek, 1):
                llm.paragraf_alinti_mi(alinti_bilgi["metinler"][a], alinti_bilgi["adaylar"][a], _yz_onbellegi(), m)
                kalan = (time.perf_counter() - baslangic) / n * (len(bek) - n)
                cubuk.progress(n / len(bek), text=f"🤖 {m}: {n}/{len(bek)} · kalan ≈ {kalan:.0f} sn")
            cubuk.empty()
            st.rerun()
    gosterilen = [{k: v for k, v in s.items() if k != "Kitap"} for s in satirlar]
    if yz:
        uygun = [i for i, b in enumerate(suzulen) if _yz_inceleme_mi(b)]
        bekleyen = [i for i in uygun if _yz_kelime_gorusu(kitap_adi, suzulen[i], True) is None]
        if bekleyen and st.button(f"🤖 Yapay zekâ görüşlerini getir ({len(bekleyen)} inceleme katmanı bulgusu)", key="yz_toplu"):
            m = _yz_model("kelime")
            cubuk = st.progress(0.0, text=f"Yapay zekâ ({m}) görüşleri alınıyor… (ilk soruda model yüklenir)")
            baslangic = time.perf_counter()
            for n, i in enumerate(bekleyen, 1):
                _yz_kelime_gorusu(kitap_adi, suzulen[i])
                gecen = time.perf_counter() - baslangic
                kalan = gecen / n * (len(bekleyen) - n)
                cubuk.progress(n / len(bekleyen), text=f"🤖 {m}: {n}/{len(bekleyen)} · kalan ≈ {kalan:.0f} sn")
            cubuk.empty()
        for i, s in enumerate(gosterilen):
            g = _yz_kelime_gorusu(kitap_adi, suzulen[i], True) if i in set(uygun) else None
            s["Yapay zekâ görüşü"] = llm.gorus_metni(g)
    secim = st.dataframe(gosterilen, on_select="rerun", selection_mode="single-row", hide_index=True,
                         width="stretch", height=320, key="bulgu_tablosu",
                         column_config={"Güven": st.column_config.NumberColumn(format="%.2f"),
                                        "Sorunlu metin": st.column_config.TextColumn(width="medium"),
                                        "Açıklama": st.column_config.TextColumn(width="large")})
    satir = secim.selection.rows
    st.divider()
    if not satir:
        st.info("Ayrıntıyı görmek için tablodan bir satır seçin: sayfa görüntüsünde bulgu kırmızı kutuyla işaretlenir.")
        return
    bulgu_detayi(kayit, suzulen[satir[0]], f"tablo_{satir[0]}_{kitap_adi}")
    if suzulen[satir[0]].get("alinti"):
        st.info(f"**{panel.KATMAN_ALINTI}.** Bu paragraf alıntı ya da eski metin olarak tanındı ({alinti.neden_metni(suzulen[satir[0]]['alinti'])}). "
                "Kitap bu yazımı bilerek özgün haliyle basmış olabilir; yine de basılı sayfaya bakın. Bulgu silinmedi.")
    if yz and _yz_inceleme_mi(suzulen[satir[0]]):
        with st.spinner("Yapay zekâ görüşü alınıyor…"):
            _yz_gorus_kutusu(_yz_kelime_gorusu(kitap_adi, suzulen[satir[0]]))


def one_cikanlar_sekmesi() -> None:
    st.write("Doğrulanmış örnekler: her biri basılı sayfayla karşılaştırıldı. Birine tıklayınca ilgili sayfa açılır.")
    hazir = panel.hazir_kayitlar(CIKTI)
    secili = st.session_state.get("one_cikan")
    for satir in (ONE_CIKANLAR[:3], ONE_CIKANLAR[3:]):
        for sutun, oge in zip(st.columns(3), satir):
            with sutun:
                if st.button(oge.baslik, key=f"oc_{oge.anahtar}", disabled=oge.kitap not in hazir, width="stretch",
                             type="primary" if oge.anahtar == secili else "secondary"):
                    st.session_state["one_cikan"] = secili = oge.anahtar
    if not secili:
        st.info("Yukarıdan bir örnek seçin.")
        return
    oge = next(o for o in ONE_CIKANLAR if o.anahtar == secili)
    st.divider()
    st.subheader(oge.baslik)
    st.write(oge.anlatim)
    kayit = _kayit(str(hazir[oge.kitap]), hazir[oge.kitap].stat().st_mtime)
    bulgu = one_cikani_bul(kayit["bulgular"], oge)
    if bulgu is None:
        st.error("Bu örnek şu anki analiz sonucunda bulunamadı (analiz kodu değişmiş olabilir).")
        return
    bulgu_detayi(kayit, bulgu, f"oc_{oge.anahtar}", ek=list(oge.ek), ara=oge.ara)


# ------------------------------------------------------------------ canlı meydan okuma


@st.cache_resource(show_spinner=False)
def _yazim_analizoru():
    from dkds.analiz.yazim import YazimAnalizoru

    return YazimAnalizoru()


@st.cache_resource(show_spinner=False)
def _meydan_baglami(kitap: str, kayit_yolu: str, degisim: float):
    """Kitabın canlı denetim bağlamı (ilk seferde paragraflar PDF'ten okunur ve önbelleğe yazılır, sonra anında)."""
    kayit = panel.kayit_yukle(Path(kayit_yolu))
    pdf = panel.pdf_yolu(kayit, VERI)
    if pdf is None:
        return None
    paragraflar, kopya = md.paragraflari_oku(kitap, pdf, CIKTI)
    bulgulu = {(b["sayfa"], b["paragraf"]) for b in kayit["bulgular"] if b["kriter"] == "yazim"}
    return md.baglam_olustur(kitap, paragraflar, kayit.get("sinif"), _yazim_analizoru(), bulgulu, kopya)


def _md_baglam(kitap: str):
    yol = panel.hazir_kayitlar(CIKTI)[kitap]
    return _meydan_baglami(kitap, str(yol), yol.stat().st_mtime)


def _md_paragraf_ayarla(baglam, p) -> None:
    st.session_state["md_p"] = (p.sayfa, p.paragraf)
    st.session_state["md_metin"] = p.metin
    st.session_state.pop("md_sonuc", None)
    st.session_state.pop("md_hata", None)


def _md_yeni(kitap: str) -> None:
    import random

    baglam = _md_baglam(kitap)
    if baglam is None:
        return
    _md_paragraf_ayarla(baglam, md.rastgele_paragraf(baglam, random.Random(), st.session_state.get("md_olgulu", False),
                                                     st.session_state.get("md_p")))


def _md_ozgun(kitap: str) -> None:
    baglam = _md_baglam(kitap)
    _md_paragraf_ayarla(baglam, _md_paragraf(baglam))


def _md_paragraf(baglam):
    sayfa, no = st.session_state["md_p"]
    return next(q for q in baglam.paragraflar if (q.sayfa, q.paragraf) == (sayfa, no))


def _md_hata_yerlestir(kitap: str) -> None:
    import random

    baglam = _md_baglam(kitap)
    p = _md_paragraf(baglam)
    hata = md.rastgele_hata_yerlestir(baglam, p, random.Random())
    st.session_state["md_metin"] = hata.metin
    denetim = md.denetle(baglam, p, hata.metin)
    md.hata_skoru(baglam, p, hata, denetim)
    st.session_state["md_sonuc"] = denetim
    st.session_state["md_hata"] = hata


def _md_denetle(kitap: str) -> None:
    baglam = _md_baglam(kitap)
    st.session_state["md_sonuc"] = md.denetle(baglam, _md_paragraf(baglam), st.session_state["md_metin"])
    st.session_state.pop("md_hata", None)  # elle düzenlenmiş metinde yerleştirme skoru anlamsız


def meydan_okuma_sekmesi() -> None:
    st.write("Bir kitaptan paragraf getirin, metne kendi hatalarınızı yazın (harf silin, tarihi değiştirin, kelimeyi tekrarlayın, "
             "çok uzun cümle kurun) ve **Denetle**ye basın: yalnızca bu metin mevcut modüllerle birkaç saniyede denetlenir. "
             "Tutarlılık, metindeki tarih ve sayıları kitabın geri kalanındaki olgularla karşılaştırır.")
    hazir = panel.hazir_kayitlar(CIKTI)
    if not hazir:
        st.info("Önce `python -m dkds on_hesapla` ile hazır analizleri üretin.")
        return
    adlar = list(hazir)
    kitap = st.selectbox("Kitap", adlar, index=adlar.index(VARSAYILAN_KITAP) if VARSAYILAN_KITAP in adlar else 0,
                         key="md_kitap")
    if st.session_state.get("md_yuklu") != kitap:  # kitap değişince paragraf sıfırlanır
        for anahtar in ("md_p", "md_metin", "md_sonuc", "md_hata"):
            st.session_state.pop(anahtar, None)
        st.session_state["md_yuklu"] = kitap
    with st.spinner("Kitap bağlamı hazırlanıyor (ilk seferde yarım dakikaya kadar sürebilir)…"):
        baglam = _md_baglam(kitap)
    if baglam is None:
        st.warning(f"{kitap} için PDF veri/ klasöründe bulunamadı; canlı denetim PDF metni gerektirir.")
        return
    if not baglam.uygun:
        st.warning("Bu kitapta canlı denetim için uygun paragraf bulunamadı.")
        return
    if "md_p" not in st.session_state:
        _md_yeni(kitap)
    p = _md_paragraf(baglam)

    d1, d2, d3, d4 = st.columns([1, 1, 1, 1.4])
    d1.button("Başka paragraf getir", key="md_yeni", on_click=_md_yeni, args=(kitap,), width="stretch")
    d2.button("Özgün metne dön", key="md_ozgun", on_click=_md_ozgun, args=(kitap,), width="stretch")
    d3.checkbox("Tarih/sayı içeren paragraf", key="md_olgulu", help="Tutarlılık denenebilen (aynı olgu kitapta başka "
                f"sayfada da geçen) {len(baglam.olgulu)} paragraftan getirir.")
    d4.caption(f"{kitap} · s.{p.sayfa}, paragraf {p.paragraf}")
    st.text_area("Metin (düzenleyin)", key="md_metin", height=190)
    b1, b2, _ = st.columns([1, 1.4, 2])
    b1.button("Denetle", type="primary", key="md_denetle", on_click=_md_denetle, args=(kitap,), width="stretch")
    b2.button("🎲 Rastgele hata yerleştir", key="md_hata_yerlestir", on_click=_md_hata_yerlestir, args=(kitap,),
              width="stretch", help="Paragrafın özgün metnine değerlendirme setindeki yerleştiricilerle 3-5 hata koyar ve denetler.")

    _md_yz_bolumu()
    denetim = st.session_state.get("md_sonuc")
    if denetim is None:
        return
    hata = st.session_state.get("md_hata")
    if denetim.metin != st.session_state["md_metin"]:
        st.caption("Metin denetimden sonra değişti; güncel sonuç için yeniden «Denetle»ye basın.")
    st.divider()
    st.caption(f"Denetim {denetim.sure:.2f} saniyede bitti (yalnızca bu metin; kitap yeniden analiz edilmedi).")
    vurgular = (hata.vurgular if hata else []) + denetim.vurgular
    st.markdown(f'<div class="dk-metin">{md.vurgulu_html(denetim.metin, vurgular)}</div>', unsafe_allow_html=True)
    st.markdown(gorunum.kriter_gostergesi() + (
        '<span class="dk-gosterge" style="background:#2B8A3E"></span>yerleştirilen ve bulunan hata'
        '<span class="dk-gosterge" style="background:#fff;border:2px dashed #C92A2A"></span>yerleştirilen ama kaçan hata' if hata else ""),
        unsafe_allow_html=True)
    if denetim.atesman:
        a = denetim.atesman
        c1, c2 = st.columns([1, 3])
        c1.metric("Ateşman puanı", f"{a['puan']:.1f}", a["duzey"], delta_color="off")
        c2.write(a["yorum"])
    if hata:
        _md_skor_tablosu(hata)
    for not_ in denetim.notlar:  # tarih/sayı değişti ama tutarlılık bulgusu çıkmadı: sessiz kalma, nedenini söyle
        st.info("**Tutarlılık notu.** " + not_)
    st.subheader(f"Bulgular ({len(denetim.kartlar)})")
    if not denetim.kartlar:
        st.success("Bu metinde yazım, tutarlılık ya da okunabilirlik bulgusu yok.")
    _md_kartlar(denetim.kartlar, "")
    if denetim.belirsizler:  # bulgu sayılmaz; varsayılan olarak kapalı
        with st.expander(f"Belirsiz adaylar ({len(denetim.belirsizler)}) – isteğe bağlı yapay zekâ ile değerlendirilebilir"):
            _md_kartlar(denetim.belirsizler, "belirsiz-")


def _md_yz_bolumu() -> None:
    """«Yapay zekâya sor»: kural tabanlı sistemin kaçırabileceği kelime hatalarını (ör. saplanmıştır → saptanmıştır) sorar."""
    yz = _yz_hazir()
    sor = st.button("🤖 Yapay zekâya sor", key="md_yz_sor", disabled=not yz,
                    help="Kural tabanlı denetimin kaçırabileceği hataları yerel yapay zekâya sorar (birkaç saniye sürer). "
                         + ("" if yz else "Kenar çubuğundan «Yapay zekâ desteği»ni açın."))
    metin = st.session_state.get("md_metin", "")
    if sor and yz:
        model = _yz_model("tarama")
        cubuk = st.progress(0.0, text=f"Yapay zekâ ({model}) metni okuyor… 14B gibi büyük modeller ilk soruda yüklenirken 30 sn'den uzun sürebilir.")

        def ilerleme(mesaj: str, oran: float) -> None:
            cubuk.progress(min(max(oran, 0.0), 1.0), text=f"🤖 {model}: {mesaj}")

        hatalar, sure = llm.sure_olc(llm.hata_ara, metin, _yz_onbellegi(), model, ilerleme)
        cubuk.empty()
        st.session_state["md_yz"] = {"metin": metin, "hatalar": hatalar, "sure": sure, "model": model, "not": _yz_model_notu("tarama")}
    sonuc = st.session_state.get("md_yz")
    if not sonuc or not yz:
        return
    if sonuc["metin"] != metin:
        st.caption("Metin değişti; güncel görüş için yeniden «Yapay zekâya sor»a basın.")
        return
    if sonuc["hatalar"] is None:
        st.caption("🤖 Yapay zekâ görüş veremedi (yanıt alınamadı ya da biçimi bozuktu).")
    elif not sonuc["hatalar"]:
        st.info(f"**🤖 Yapay zekâ görüşü:** hata bulunamadı ({sonuc['sure']:.1f} sn). Bu bir model tahminidir; yanılabilir. {sonuc.get('not', '')}")
    else:
        satirlar = "\n".join(f"- «{h['kelime']}» → «{h['dogrusu']}»" + (f" ({h['neden']})" if h["neden"] else "") for h in sonuc["hatalar"])
        st.warning(f"**🤖 Yapay zekâ görüşü** ({sonuc['sure']:.1f} sn): kural tabanlı sistemin görmediği olası hatalar:\n\n{satirlar}\n\n"
                   f"Bu bir model tahminidir; yanılabilir. {sonuc.get('not', '')}")


def _yz_celiski_dugmesi(anahtar: str, bilgi: str) -> None:
    """Belirsiz tutarlılık adayı için «Yapay zekâ ile değerlendir» düğmesi ve görüşü."""
    yz = _yz_hazir()
    sakla = st.session_state.setdefault("yz_celiski", {})
    if st.button("🤖 Yapay zekâ ile değerlendir", key=f"yzc_{anahtar}", disabled=not yz,
                 help=None if yz else "Kenar çubuğundan «Yapay zekâ desteği»ni açın."):
        with st.spinner(f"Yapay zekâ ({_yz_model('celiski')}) değerlendiriyor… büyük modelde 10-30 sn sürebilir."):
            sakla[anahtar] = llm.celiski_gorusu(bilgi, _yz_onbellegi(), model=_yz_model("celiski"))
        sakla[anahtar] = sakla[anahtar] or {"celiski": None}
        sakla[anahtar]["not"] = _yz_model_notu("celiski")
    g = sakla.get(anahtar)
    if g and yz:
        if g["celiski"] is None:
            st.caption("🤖 Yapay zekâ görüş veremedi (yanıt alınamadı ya da biçimi bozuktu).")
        else:
            ad = {"evet": "çelişki olabilir", "hayir": "çelişki değil", "belirsiz": "karar verilemedi"}[g["celiski"]]
            st.info(f"**🤖 Yapay zekâ görüşü:** {ad}" + (f" — {g['aciklama']}" if g.get("aciklama") else "") + f"\n\nModel tahminidir; bulgu sayılmaz. {g.get('not', '')}")


def _md_kartlar(kartlar: list, onek: str) -> None:
    for sira, kart in enumerate(kartlar):
        with st.container(border=True, key=f"kart-{kart.kriter}-{onek}{sira}"):
            ust, orta = st.columns([1, 4])
            ust.markdown(f"**{panel.kriter_adi(kart.kriter)}**  \n{panel.tur_adi(kart.tur)}")
            if kart.guven is not None:
                ust.progress(min(max(kart.guven, 0.0), 1.0), text=f"Güven {kart.guven:.2f}")
            if kart.sorunlu and kart.kriter != "okunabilirlik":
                orta.markdown(f"**Sorunlu metin:** `{kart.sorunlu}`")
            if kart.ek:
                orta.info(kart.ek)
            orta.write(kart.aciklama)
            if kart.oneri:
                orta.success(kart.oneri)
            if onek:  # belirsiz tutarlılık adayı: yapay zekâ ile değerlendirilebilir
                with orta:
                    _yz_celiski_dugmesi(f"md_{sira}", f"İfade: {kart.sorunlu}\n{kart.ek}\n{kart.aciklama}")


def _md_skor_tablosu(hata) -> None:
    st.subheader(md.skor_metni(hata.yerlestirmeler))
    bulunan = sum(1 for y in hata.yerlestirmeler if y.bulundu)
    toplam = len(hata.yerlestirmeler)
    renk = "#2B8A3E" if bulunan == toplam else "#C92A2A" if bulunan == 0 else gorunum.LACIVERT
    st.markdown(f'<div class="dk-skor" style="--renk:{renk}"><span class="dk-skor-sayi">{bulunan}/{toplam}</span>'
                f'<span class="dk-skor-yazi">hata bulundu</span></div>', unsafe_allow_html=True)
    satirlar = []
    for y in hata.yerlestirmeler:
        renk = md.RENKLER["bulundu" if y.bulundu else "kacti"]
        durum = "✅ Bulundu" if y.bulundu else "❌ Kaçtı"
        neden = y.sonuc or "—"
        cizgi = gorunum.VURGU_CIZGILERI["bulundu" if y.bulundu else "kacti"]
        satirlar.append(f'<tr style="background:{renk};--renk:{cizgi}"><td>{durum}</td><td>{md.YERLESTIRME_ADLARI.get(y.tur, y.tur)}</td>'
                        f"<td><code>{md.html.escape(str(y.once))}</code></td><td><code>{md.html.escape(str(y.sonra))}</code></td>"
                        f"<td>{md.html.escape(str(neden))}</td></tr>")
    st.markdown('<table class="dk-tablo"><tr><th>Durum</th><th>Hata</th><th>Önce</th><th>Sonra</th>'
                "<th>Sonuç / neden</th></tr>" + "".join(satirlar) + "</table>", unsafe_allow_html=True)


# ------------------------------------------------------------------ kenar çubuğu: kitap seçimi


# ------------------------------------------------------------------ doğrulama (gerçek kitaplarda doğruluk)


@st.cache_data(show_spinner=False)
def _dogrulama_ornegi(imza: tuple) -> list[dict]:
    """Kararlı örneklem (analiz dosyaları değişince `imza` değişir): önceki örneklemin ve işaretlerin hâlâ görünen bulguları
    kalır, eksik yer sabit tohumla tamamlanır; kimlikler dogrulama.json'da saklanır (işaretler yer değiştirmez)."""
    hazir = panel.hazir_kayitlar(CIKTI)
    return dogrulama.ornek_getir(dogrulama.dosya_yolu(CIKTI), {ad: panel.kayit_yukle(yol) for ad, yol in hazir.items()})


def _dogrulama_imza() -> tuple:
    return tuple((ad, yol.stat().st_mtime) for ad, yol in panel.hazir_kayitlar(CIKTI).items())


def _dogrulama_kisayollari() -> None:
    """1 / 2 / 3 tuşları görünen kararların düğmelerini tıklatır (gizli sekmelerdeki düğmelere ve yazı alanlarına dokunmaz)."""
    st.iframe(
        """<script>
        const d = window.parent.document;
        if (window.parent.__dkdsDogrulama) d.removeEventListener('keydown', window.parent.__dkdsDogrulama);
        window.parent.__dkdsDogrulama = (e) => {
          if (e.ctrlKey || e.altKey || e.metaKey || !['1','2','3'].includes(e.key)) return;
          const t = e.target && e.target.tagName;
          if (t === 'INPUT' || t === 'TEXTAREA' || (e.target && e.target.isContentEditable)) return;
          const dugme = [...d.querySelectorAll('button')].find(b => b.offsetParent !== null && b.innerText.trim().startsWith(e.key + ' ·'));
          if (dugme) { e.preventDefault(); dugme.click(); }
        };
        d.addEventListener('keydown', window.parent.__dkdsDogrulama);
        </script>""", height=1)


def _dogrulama_sonuc_goster(ornek: list[dict], isaretler: dict) -> None:
    sonuc = dogrulama.sonuc_hesapla(ornek, isaretler)
    genel = sonuc["genel"]
    if not genel["kesin"]:
        st.info("Henüz «Gerçek hata» ya da «Yanlış alarm» işareti yok; sonuçlar ilk işaretlemeden sonra görünür.")
        return
    kutular = [
        gorunum.kart("Genel doğruluk", dogrulama.yuzde(genel["oran"]), f"{genel['gercek']} gerçek / {genel['kesin']} kesin karar"),
        gorunum.kart("%95 güven aralığı", dogrulama.aralik_metni(genel), "Wilson yöntemi"),
        gorunum.kart("İncelenen", f"{sonuc['incelenen']} / {sonuc['ornek']}", f"{genel['emin_degil']} bulgu «emin değilim»"),
    ]
    st.markdown('<div class="dk-sayilar">' + "".join(kutular) + "</div>", unsafe_allow_html=True)
    st.caption("Doğruluk = Gerçek hata / (Gerçek hata + Yanlış alarm). «Emin değilim» hesaba girmez. Örneklem küçük olduğu için "
               "oranın yanında %95 güven aralığı verilir; işaretlenen sayı arttıkça aralık daralır.")

    def tablo(satirlar: dict, ad: str, adlandir=lambda x: x) -> None:
        st.markdown(f"**{ad}**")
        st.dataframe([{ad: adlandir(k), "Gerçek": s["gercek"], "Yanlış": s["yanlis"], "Emin değil": s["emin_degil"],
                       "Doğruluk": dogrulama.yuzde(s["oran"]), "%95 aralık": dogrulama.aralik_metni(s)}
                      for k, s in satirlar.items()], hide_index=True, width="stretch")

    sol, sag = st.columns(2, gap="large")
    with sol:
        tablo(sonuc["kriter"], "Kriter", panel.kriter_adi)
    with sag:
        tablo(sonuc["kitap"], "Kitap")
    katmanlar = dict(sonuc["katman"])
    katmanlar["Düzeltme önerisi sunulan tüm yazım bulguları"] = sonuc["oneri_var"]
    tablo(katmanlar, "Katman (bilinmeyen kelime)")
    st.caption("Katman: «bilinmeyen kelime» bulguları, düzeltme önerisi bulunabiliyorsa yüksek güven katmanında, bulunamıyorsa "
               "inceleme katmanındadır. Son satır, düzeltme önerisi olan her yazım bulgusudur (bilinmeyen kelime, sık yanlış, tekrar...).")

    st.markdown("**Yanlış alarmlar, türe göre** (hangi kuralın düzeltilmesi gerektiğini gösterir)")
    if sonuc["yanlis_turler"]:
        st.markdown(_cubuklar([(f"{panel.kriter_adi(x['kriter'])} · {x['ad']}", x["yanlis"] / sonuc["yanlis_turler"][0]["yanlis"] * 100,
                                gorunum.KRITER_RENKLERI.get(x["kriter"], gorunum.LACIVERT),
                                f"{x['yanlis']} kez yanlış" + (f" ({x['gercek']} gerçek)" if x["gercek"] else ""))
                               for x in sonuc["yanlis_turler"]]), unsafe_allow_html=True)
    else:
        st.success("İşaretlenen bulgular arasında yanlış alarm yok.")


def dogrulama_sekmesi() -> None:
    st.subheader("Gerçek kitaplarda doğruluk ölçümü")
    mod = st.radio("Mod", ["Örneklem (tabakalı ≈100 bulgu)", "Kitap seç, bütün bulguları işaretle"], horizontal=True,
                   key="dg_mod", label_visibility="collapsed")
    if mod.startswith("Kitap"):
        _dogrulama_kitap_modu()
        return
    ornek = _dogrulama_ornegi(_dogrulama_imza())
    if not ornek:
        st.info("Hazır analiz yok. Önce `python -m dkds on_hesapla` komutunu çalıştırın.")
        return
    yol = dogrulama.dosya_yolu(CIKTI)
    kitap_yazisi = dogrulama.kitap_sayisi_yazisi(len({o["kitap"] for o in ornek}))
    _isaretleme_arayuzu(ornek, yol, "dg_sira",
                        f"{kitap_yazisi} varsayılan süzgeçte görünen bulgularından tabakalı rastgele örneklem ({len(ornek)} bulgu, "
                        f"sabit tohum {dogrulama.TOHUM}: herkes aynı örneklemi görür). Her bulguyu basılı sayfaya bakarak "
                        "işaretleyin; işaretler kaydedilir, panel kapanıp açılınca kaldığınız yerden devam edersiniz.")


def _dogrulama_kitap_modu() -> None:
    """Seçilen kitabın varsayılan süzgeçte görünen BÜTÜN bulgularını sayfa sırasıyla işaretletir; işaretler ayrı dosyada
    (`dogrulama_3kitap.json`) tutulur ve 100'lük örneklemin işaretlerine karışmaz."""
    hazir = panel.hazir_kayitlar(CIKTI)
    if not hazir:
        st.info("Hazır analiz yok. Önce `python -m dkds on_hesapla` komutunu çalıştırın.")
        return
    kitap = st.selectbox("Kitap", list(hazir), key="dgk_kitap")
    kayit = _kayit(str(hazir[kitap]), hazir[kitap].stat().st_mtime)
    tabakali, evren = False, {}
    on_deg = dogrulama.on_degerlendirme_oku(kitap) if kitap == dogrulama.TABAKALI_KITAP else {}
    if on_deg:
        tabakali = st.radio("Kapsam", ["Tabakalı örneklem (ön değerlendirmeye göre)", "Bütün bulgular"], key=f"dgk_kapsam_{kitap}",
                            horizontal=True) != "Bütün bulgular"
    if tabakali:
        ornek, evren = dogrulama.tabakali_kitap_ornegi(kitap, kayit, on_deg)
        aciklama = (f"{kitap}: tabakalı örneklem ({len(ornek)} bulgu): ön değerlendirmesi «olası gerçek» ya da «belirsiz» olan "
                    f"{evren[dogrulama.TABAKA_KESIN]} bulgunun hepsi + «olası yanlış alarm» olan {evren[dogrulama.TABAKA_YANLIS]} "
                    f"bulgudan sabit tohumla (2026) rastgele {len(ornek) - evren[dogrulama.TABAKA_KESIN]} tanesi, sayfa sırasıyla. "
                    f"İşaretler `{dogrulama.KITAP_DOSYASI}` dosyasında tutulur.")
    else:
        ornek = dogrulama.kitap_bulgulari(kitap, kayit)
        aciklama = (f"{kitap}: varsayılan süzgeçte görünen bütün bulgular ({len(ornek)}), sayfa sırasıyla. İşaretler "
                    f"`{dogrulama.KITAP_DOSYASI}` dosyasında tutulur (100'lük örneklemin işaretlerinden ayrıdır).")
    if not ornek:
        st.info("Bu kitapta varsayılan süzgeçte görünen bulgu yok.")
        return
    yol = dogrulama.dosya_yolu(CIKTI, dogrulama.KITAP_DOSYASI)
    _isaretleme_arayuzu(ornek, yol, f"dgk_sira_{kitap}" + ("_t" if tabakali else ""), aciklama, sonuc_goster=False)
    st.divider()
    st.subheader("Sonuç (bu kitap)")
    isaretler = dogrulama.isaretleri_oku(yol)
    if tabakali:  # tabakalı örneklemde ağırlıksız genel oran yanıltıcı olur; yalnızca ağırlıklı tahmin gösterilir
        _tabakali_sonuc_goster(ornek, isaretler, evren)
    else:
        _dogrulama_sonuc_goster(ornek, isaretler)


def _tabakali_sonuc_goster(ornek: list[dict], isaretler: dict, evren: dict) -> None:
    """Tabakalı örneklemde kitap kesinliğinin ağırlıklı tahmini ve yöntemi."""
    s = dogrulama.agirlikli_kesinlik(ornek, isaretler, evren)
    st.markdown("**Kitap kesinliği tahmini (tabakalı, ağırlıklı)**")
    if s["oran"] is None:
        st.info("Her iki tabakada da en az birer «Gerçek hata» / «Yanlış alarm» işareti gelince tahmin görünür.")
    else:
        t1, t2 = dogrulama.TABAKA_KESIN, dogrulama.TABAKA_YANLIS
        kutular = [
            gorunum.kart("Tahmini kesinlik", dogrulama.yuzde(s["oran"]), f"%95 aralık %{s['alt'] * 100:.0f} – %{s['ust'] * 100:.0f}"),
            gorunum.kart("Tabaka 1 (gerçek+belirsiz)", dogrulama.yuzde(s["tabaka_orani"][t1]),
                         f"{s['sayac'][t1][dogrulama.GERCEK]} gerçek / {s['sayac'][t1][dogrulama.YANLIS]} yanlış · N={evren[t1]}"),
            gorunum.kart("Tabaka 2 (yanlış alarm örneği)", dogrulama.yuzde(s["tabaka_orani"][t2]),
                         f"{s['sayac'][t2][dogrulama.GERCEK]} gerçek / {s['sayac'][t2][dogrulama.YANLIS]} yanlış · N={evren[t2]}"),
        ]
        st.markdown('<div class="dk-sayilar">' + "".join(kutular) + "</div>", unsafe_allow_html=True)
        if s["eksik"]:
            st.warning("Bazı örneklem bulguları henüz işaretlenmedi; tahmin işaretlenenlerle hesaplandı, işaretleme bitince değişir.")
    st.caption(dogrulama.YONTEM_METNI)


def _isaretleme_arayuzu(ornek: list[dict], yol, sira_anahtari: str, aciklama: str, sonuc_goster: bool = True) -> None:
    isaretler = dogrulama.isaretleri_oku(yol)
    kimlikler = {o["id"] for o in ornek}
    yapilan = sum(1 for k in isaretler if k in kimlikler)
    st.caption(aciklama)
    st.progress(yapilan / len(ornek), text=f"{yapilan} / {len(ornek)} bulgu işaretlendi")
    gorunmeyen = dogrulama.gorunmeyen_isaret_sayisi(ornek, isaretler)
    if gorunmeyen:
        st.caption(f"{gorunmeyen} işaret artık görünmeyen bulgulara ait (kural değişikliğiyle elendi); dosyada durur, "
                   "doğruluk hesabına girmez.")

    if sira_anahtari not in st.session_state:
        st.session_state[sira_anahtari] = dogrulama.ilk_isaretsiz(ornek, isaretler)
    sira = min(max(st.session_state[sira_anahtari], 0), len(ornek) - 1)
    oge = ornek[sira]
    b = oge["bulgu"]
    karar = isaretler.get(oge["id"], {}).get("karar")

    def git(yeni: int) -> None:
        st.session_state[sira_anahtari] = min(max(yeni, 0), len(ornek) - 1)

    def kaydet(secim: str) -> None:
        dogrulama.isaretle(yol, oge, secim)
        tum = dogrulama.isaretleri_oku(yol)
        sonraki = next((i for i in list(range(sira + 1, len(ornek))) + list(range(0, sira)) if ornek[i]["id"] not in tum), None)
        git(sonraki if sonraki is not None else sira)

    ust = st.columns([1, 5, 1])
    ust[0].button("← Önceki", on_click=git, args=(sira - 1,), disabled=sira == 0, key="dg_onceki")
    ust[1].markdown(f"**Bulgu {sira + 1} / {len(ornek)}** · {oge['kitap']} · "
                    + (f"işaretin: **{dogrulama.KARARLAR[karar]}**" if karar else "henüz işaretlenmedi"))
    ust[2].button("Sonraki →", on_click=git, args=(sira + 1,), disabled=sira == len(ornek) - 1, key="dg_sonraki")

    d1, d2, d3 = st.columns(3)
    for sutun, anahtar, etiket in zip((d1, d2, d3), (dogrulama.GERCEK, dogrulama.YANLIS, dogrulama.EMIN_DEGIL), ("1", "2", "3")):
        sutun.button(f"{etiket} · {dogrulama.KARARLAR[anahtar]}", on_click=kaydet, args=(anahtar,), key=f"dg_{anahtar}",
                     type="primary" if karar == anahtar else "secondary", width="stretch")
    st.caption("Klavye: 1 = Gerçek hata, 2 = Yanlış alarm, 3 = Emin değilim (işaretledikten sonra sıradaki işaretsiz bulguya geçilir).")
    _dogrulama_kisayollari()

    hazir = panel.hazir_kayitlar(CIKTI)
    kayit = _kayit(str(hazir[oge["kitap"]]), hazir[oge["kitap"]].stat().st_mtime)
    with st.container(border=True, key=f"kart-{b['kriter']}-d-dogrulama"):
        st.markdown(f"**{panel.kriter_adi(b['kriter'])} · {panel.tur_adi(b['tur'])}** — sayfa {b['sayfa']}, paragraf "
                    f"{b['paragraf']} · güven %{round(b['guven'] * 100)}")
        sol, sag = st.columns([3, 2])
        with sag:
            paragraflar = dogrulama.paragraf_metinleri(CIKTI, oge["kitap"])
            cumle = dogrulama.baglam_cumlesi(paragraflar.get((b["sayfa"], b["paragraf"])), b["sorunlu_metin"])
            st.markdown("**Sorunlu metin**")
            st.info(b["sorunlu_metin"] if len(b["sorunlu_metin"]) <= 300 else b["sorunlu_metin"][:300] + "…")
            st.markdown("**Bağlam cümlesi**")
            st.write(cumle or "(paragraf metni önbellekte yok; sayfa görüntüsüne bakın)")
            st.markdown("**Sistemin açıklaması**")
            st.write(b["aciklama"])
            if b.get("oneri"):
                st.markdown("**Öneri**")
                st.success(b["oneri"])
            if b.get("ilgili_ifade") or b.get("ilgili_sayfa"):
                st.markdown(f"**Çelişen yer:** sayfa {b.get('ilgili_sayfa')}" + (f" — {b['ilgili_ifade']}" if b.get("ilgili_ifade") else ""))
        with sol:
            kaynak = panel.pdf_yolu(kayit, VERI)
            if kaynak is None:
                st.warning(f"Sayfa görüntüsü için PDF bulunamadı ({kayit.get('kaynak', '?')} veri/ klasöründe olmalı).")
            else:
                yakin = st.toggle("Yalnızca işaretli bölgeyi göster (yakınlaştır)", value=True, key="dg_yakin")
                for isaret in panel.bulgu_isaretleri(b):
                    resim, _ = _gorsel(kaynak, isaret, yakin)
                    st.image(resim, caption=isaret.baslik, width="stretch")


    if sonuc_goster:
        st.divider()
        st.subheader("Sonuç")
        _dogrulama_sonuc_goster(ornek, isaretler)


# ------------------------------------------------------------------ genel bakış (açılış)


def _sayi(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _buyuk_sayi(baslik: str, deger: str, alt: str) -> str:
    return gorunum.kart(baslik, deger, alt)


def _cubuklar(satirlar: list[tuple[str, float, str, str]]) -> str:
    return gorunum.cubuklar(satirlar)


def _sekmeye_git_dugmesi(etiket_parcasi: str) -> None:
    """Streamlit sekmeyi koddan seçemediği için tarayıcıda ilgili sekme düğmesine tıklatır."""
    st.iframe(
        f"""<button style="padding:8px 18px;font-size:15px;border-radius:6px;border:0;background:#1B365D;color:#fff;font-family:Segoe UI,Arial,sans-serif;cursor:pointer"
        onclick="const t=[...window.parent.document.querySelectorAll('[role=tab]')].find(x=>x.innerText.includes('{etiket_parcasi}'));
        if(t)t.click();">Canlı Meydan Okuma'ya git →</button>""", height=50)


def genel_bakis_sekmesi() -> None:
    hazir = panel.hazir_kayitlar(CIKTI)
    kayitlar = {ad: _kayit(str(yol), yol.stat().st_mtime) for ad, yol in hazir.items()}
    ist = panel.genel_istatistik(kayitlar)
    deg = panel.degerlendirme_ozeti(CIKTI / panel.DEGERLENDIRME_DOSYASI)

    alarm = f"%{deg['yanlis_alarm_orani'] * 100:.1f}".replace(".", ",") if deg else "—"
    kutular = [
        _buyuk_sayi("Analiz edilen kitap", _sayi(ist["kitap"]), "ders kitabı PDF'i"),
        _buyuk_sayi("Toplam sayfa", _sayi(ist["sayfa"]), "metni çıkarılıp denetlendi"),
        _buyuk_sayi("Toplam bulgu", _sayi(ist["bulgu"]), f"varsayılan süzgeçte; ham {_sayi(ist['ham_bulgu'])}"),
        _buyuk_sayi("Test setinde yanlış alarm", alarm, "Yapay hata yerleştirilen metinlerde ölçülmüştür." if deg else "değerlendirme sonucu yok"),
    ]
    d_ornek = _dogrulama_ornegi(_dogrulama_imza())
    d_isaret = dogrulama.isaretleri_oku(dogrulama.dosya_yolu(CIKTI))
    karti = dogrulama.genel_bakis_karti(d_ornek, d_isaret)
    if karti:  # doğrulama yapılmadıysa kart görünmez
        kutular.append(_buyuk_sayi("Gerçek kitaplarda doğruluk", karti[0], karti[1]))
    oneri_karti = dogrulama.oneri_karti(d_ornek, d_isaret)
    if oneri_karti:
        kutular.append(_buyuk_sayi("Öneri sunulan bulgularda doğruluk", oneri_karti[0], oneri_karti[1]))
    st.markdown('<div class="dk-sayilar">' + "".join(kutular) + "</div>", unsafe_allow_html=True)

    sol, sag = st.columns(2, gap="large")
    with sol:
        st.subheader("Başarı ölçümü")
        if deg:
            satirlar = [(x["ad"], x["oran"], gorunum.KRITER_RENKLERI.get(x["kriter"], gorunum.LACIVERT),
                         f"%{x['oran']:.0f} ({x['bulunan']}/{x['yerlestirilen']})") for x in deg["satirlar"]]
            st.markdown(_cubuklar(satirlar) + f'<div style="margin-top:6px;font-size:.9rem">{gorunum.kriter_gostergesi()}</div>',
                        unsafe_allow_html=True)
            if any(x["tur"] == "kelime_tekrari" for x in deg["satirlar"]):
                st.caption("**Kelime tekrarı:** İçerik sözcüğü tekrarları (ör. 'yavaş yavaş') ikilemelerle karışmaması için bilerek "
                           "işaretlenmez; yalnızca 've ve' gibi tekrarlar ile yüklem tekrarları aranır.")
            st.caption(panel.olcum_notu(deg))
        else:
            st.info("Değerlendirme sonucu yok. `python -m dkds degerlendir` komutunu bir kez çalıştırın; sonuç kaydedilir.")
    with sag:
        st.subheader("Bulguların kriterlere dağılımı")
        toplam = {k: sum(d.get(k, 0) for d in ist["dagilim"].values()) for k in panel.KRITER_ADLARI}
        en_cok = max(toplam.values(), default=0) or 1
        renkler = gorunum.KRITER_RENKLERI
        st.markdown(_cubuklar([(panel.KRITER_ADLARI[k], v / en_cok * 100, renkler.get(k, "#888"), _sayi(v))
                               for k, v in toplam.items()]), unsafe_allow_html=True)
        st.caption(panel.tutarlilik_notu(deg))
        st.caption(f"{ist['kitap']} hazır kitabın varsayılan süzgeçte görünen bulguları.")

    st.subheader("Sistem nasıl çalışır")
    adimlar = [("1", "PDF", "Ders kitabı PDF olarak yüklenir"),
               ("2", "Metin çıkarma", "Sayfalar okunur, temizlenir, paragraflara ayrılır"),
               ("3", "3 kriter", "Yazım · sınıf düzeyi · kitap içi tutarlılık"),
               ("4", "Rapor", "Sayfa ve paragraf gösterilir, PDF/Excel çıktısı")]
    kartlar = [f'<div class="dk-kart"><div class="dk-kart-baslik">Adım {no}</div>'
               f'<div style="font-size:1.25rem;font-weight:700;color:#10213D">{ad}</div><div class="dk-kart-alt">{aciklama}</div></div>'
               for no, ad, aciklama in adimlar]
    st.markdown('<div class="dk-sira">' + '<div class="dk-ok">→</div>'.join(kartlar) + "</div>", unsafe_allow_html=True)

    st.markdown("&nbsp;")
    with st.container(border=True):
        st.markdown("#### 🎯 Canlı Meydan Okuma'yı deneyin")
        st.write("Bir kitaptan paragraf getirin, metne kendi hatalarınızı yazın (harf silin, tarihi değiştirin, kelimeyi "
                 "tekrarlayın) ve sistemin saniyeler içinde bulmasını izleyin.")
        _sekmeye_git_dugmesi("Canlı Meydan")


def kitabi_sec() -> tuple[dict | None, str]:
    st.sidebar.markdown('<div class="dk-yan-marka">📘 DKDS<small>Ders Kitabı Denetim Sistemi</small></div>', unsafe_allow_html=True)
    st.sidebar.markdown('<div class="dk-yan-baslik">Kitap kaynağı</div>', unsafe_allow_html=True)
    kaynak = st.sidebar.radio("Kitap kaynağı", ["Hazır analiz", "Yeni PDF yükle"], key="kaynak_turu", label_visibility="collapsed")
    if kaynak == "Hazır analiz":
        hazir = panel.hazir_kayitlar(CIKTI)
        if not hazir:
            st.sidebar.error("cikti/ klasöründe hazır analiz yok. Önce `python -m dkds on_hesapla` çalıştırın.")
            return None, ""
        adlar = list(hazir)
        etiketler = {ad: panel.kitap_etiketi(ad, _kayit(str(yol), yol.stat().st_mtime)) for ad, yol in hazir.items()}
        varsayilan = adlar.index(VARSAYILAN_KITAP) if VARSAYILAN_KITAP in adlar else 0  # sunumda fen5 ile açılır
        st.sidebar.markdown('<div class="dk-yan-baslik">Kitap seçimi</div>', unsafe_allow_html=True)
        ad = st.sidebar.selectbox("Kitap", adlar, label_visibility="collapsed", index=varsayilan, format_func=etiketler.get, key="hazir_kitap")
        return _kayit(str(hazir[ad]), hazir[ad].stat().st_mtime), ad

    st.sidebar.markdown('<div class="dk-yan-baslik">PDF yükleme</div>', unsafe_allow_html=True)
    dosya = st.sidebar.file_uploader("PDF dosyası", type="pdf", key="pdf_yukle")
    tahmin = sinifi_dosya_adindan_bul(dosya.name) if dosya else None
    sinif = st.sidebar.selectbox("Kitabın sınıf düzeyi", list(range(1, 13)), index=(tahmin or 5) - 1, key=f"sinif_{dosya.name if dosya else ''}",
                                 help="Okunabilirlik, kitabı bu sınıfın referans dağılımıyla karşılaştırır.")
    yakin, farkli = panel.referans_sinifi(sinif)
    if farkli:
        st.sidebar.caption(f"ℹ️ {sinif}. sınıf için referans yok; okunabilirlikte en yakın referans sınıfı olan {yakin}. sınıf kullanılacak.")
    if st.sidebar.button("Analiz et", type="primary", disabled=dosya is None, key="analiz_et"):
        bayt = dosya.getvalue()
        cubuk = st.sidebar.progress(0.0, text="Başlıyor…")
        hata = None
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
            yol = Path(gecici) / (panel.guvenli_kitap_adi(dosya.name) + ".pdf")
            yol.write_bytes(bayt)
            try:
                kayit = kitabi_analiz_et(yol, sinif, ilerleme=lambda oran, ad: cubuk.progress(min(max(oran, 0.0), 1.0), text=ad))
            except OkunamayanPdfHatasi as e:
                hata = str(e)
            except Exception as e:  # beklenmeyen hata: panel çökmesin
                hata = f"Analiz sırasında beklenmeyen bir hata oluştu: {type(e).__name__}: {e}"
        cubuk.empty()
        if hata:
            st.session_state.pop("yuklenen", None)
            st.session_state["yukleme_hatasi"] = hata
        else:
            st.session_state.pop("yukleme_hatasi", None)
            st.session_state.pop("kaydedilen", None)
            st.session_state["yuklenen"] = {"kayit": kayit, "bayt": bayt, "ad": panel.guvenli_kitap_adi(dosya.name)}
    if st.session_state.get("yukleme_hatasi"):
        st.sidebar.error(st.session_state["yukleme_hatasi"])
    yuklenen = st.session_state.get("yuklenen")
    if yuklenen:
        return yuklenen["kayit"], yuklenen["ad"]
    st.sidebar.info("PDF seçip sınıfı belirleyin, sonra «Analiz et»e basın. Büyük kitapta 20-60 saniye sürer.")
    return None, ""


def yukleneni_kaydet_dugmesi(kayit: dict) -> None:
    """Yüklenen kitabın analizini hazır analizlere ekler (PDF veri/, kayıt cikti/ klasörüne)."""
    yuklenen = st.session_state.get("yuklenen")
    if not yuklenen or yuklenen["kayit"] is not kayit:
        return
    ad = yuklenen["ad"]
    if st.session_state.get("kaydedilen") == ad:
        st.success(f"«{ad}» hazır analizlere eklendi. Soldan «Hazır analiz» seçip açabilirsiniz.")
        return
    var = (CIKTI / f"{ad}_bulgular.json").exists()
    uzerine = True
    if var:
        uzerine = st.checkbox(f"«{ad}» adlı bir hazır analiz zaten var; üzerine yazılsın", key=f"uzerine_{ad}")
    if st.button("Bu analizi kaydet", key=f"kaydet_{ad}", disabled=not uzerine,
                 help="PDF veri/, analiz sonucu cikti/ klasörüne yazılır; sonra «Hazır analiz» listesinde görünür."):
        panel.analizi_kaydet(kayit, yuklenen["bayt"], ad, CIKTI, VERI, uzerine_yaz=var)
        st.session_state["kaydedilen"] = ad
        st.rerun()


def rapor_dugmesi(kayit: dict, kitap_adi: str) -> None:
    """Kitap denetim raporu: önce hazırlanır (birkaç saniye), sonra PDF olarak indirilir."""
    from dkds.rapor import rapor_olustur

    anahtar = f"rapor_{kitap_adi}"
    sol, sag = st.columns([1, 3])
    if sol.button("PDF raporu hazırla", key=f"rapor_hazirla_{kitap_adi}"):
        with st.spinner("Rapor hazırlanıyor (sayfa görüntüleri kırpılıyor)…"):
            try:
                st.session_state[anahtar] = rapor_olustur(kayit, _pdf_kaynagi(kayit), kitap_adi)
            except FileNotFoundError as hata:  # Türkçe karakterli yazı tipi bulunamadı
                st.error(str(hata))
    if st.session_state.get(anahtar):
        sag.download_button("Raporu PDF olarak indir", st.session_state[anahtar], file_name=f"{kitap_adi}_rapor.pdf",
                            mime="application/pdf", key=f"rapor_indir_{kitap_adi}", type="primary")


def main() -> None:
    kayit, kitap_adi = kitabi_sec()
    yz_destegi()
    st.markdown(gorunum.ust_bant(kitap_adi if kayit else None, kayit.get("sinif") if kayit else None,
                                 len(panel.hazir_kayitlar(CIKTI))), unsafe_allow_html=True)
    sekme_genel, sekme_ozet, sekme_bulgu, sekme_one, sekme_meydan, sekme_dogrulama = st.tabs(
        ["🏠 Genel Bakış", "📊 Özet", "🔎 Bulgular", "⭐ Öne çıkan bulgular", "🎯 Canlı Meydan Okuma", "✅ Doğrulama"])
    with sekme_genel:
        genel_bakis_sekmesi()
    with sekme_one:
        one_cikanlar_sekmesi()
    with sekme_meydan:
        meydan_okuma_sekmesi()
    with sekme_dogrulama:
        dogrulama_sekmesi()
    if kayit is None:
        with sekme_ozet:
            st.info("Soldan bir kitap seçin ya da yeni bir PDF yükleyin.")
        return
    with sekme_ozet:
        st.header(f"{kayit.get('kaynak', kitap_adi)} – {kayit.get('sayfa_sayisi', '?')} sayfa")
        okunamayan = kayit.get("okunamayan_sayfalar") or []
        if okunamayan:
            gosterilen = ", ".join(str(s) for s in okunamayan[:30]) + (" …" if len(okunamayan) > 30 else "")
            st.warning(f"**{len(okunamayan)} sayfa okunamadı** (metin katmanı yok, yalnızca görüntü; {kayit.get('sayfa_sayisi', '?')} "
                       f"sayfanın {len(okunamayan)} tanesi): sayfa {gosterilen}. Bu sayfalar analize girmedi "
                       "(kapak ve tam sayfa görseller için beklenir; metin sayfasıysa metni seçilebilir bir PDF ya da Tesseract OCR gerekir).")
        yukleneni_kaydet_dugmesi(kayit)
        rapor_dugmesi(kayit, kitap_adi)
        ozet_goster(kayit)
    with sekme_bulgu:
        bulgular_sekmesi(kayit, kitap_adi)


main()
