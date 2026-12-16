"""Panelin görünümü: renkler, ortak CSS ve küçük HTML parçaları. Çözümleme mantığı içermez."""
from __future__ import annotations

import html

LACIVERT = "#1B365D"  # tek vurgu rengi
KRITER_RENKLERI = {"yazim": "#F08C00", "okunabilirlik": "#1C7ED6", "tutarlilik": "#E03131"}  # turuncu / mavi / kırmızı
# Metin içi vurgu: açık arka plan + aynı renkte alt çizgi (koyu metin üstünde yüksek kontrast)
VURGU_ARKA_PLANLARI = {"yazim": "#FFE3B8", "okunabilirlik": "#CFE4FA", "tutarlilik": "#FFD0D0",
                       "bulundu": "#C3F0CA", "kacti": "#FFE0E0"}
VURGU_CIZGILERI = {**KRITER_RENKLERI, "bulundu": "#2B8A3E", "kacti": "#C92A2A"}

# Yazı tipi: Inter kuruluysa o, yoksa Windows/macOS/Linux sistem yazı tipi (internet gerekmez; Türkçe harfler tam desteklenir).
YAZI_TIPI = '"Inter","Segoe UI","Helvetica Neue",Arial,"Noto Sans",system-ui,sans-serif'

CSS = """
<style>
html, body, .stApp, .stApp *:not([data-testid="stIconMaterial"]):not([class*="material-symbols"]):not(code):not(pre):not(kbd) {
  font-family: __YAZI__ !important;
}
/* Streamlit'in menüsü, Deploy düğmesi ve alt bilgisi */
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDeployButton"], [data-testid="stStatusWidget"],
[data-testid="stDecoration"], [data-testid="stAppDeployButton"], [data-testid="stMainMenu"] { display: none !important; visibility: hidden !important; }
[data-testid="stHeader"] { background: transparent !important; height: 2.2rem; }
.stMainBlockContainer, [data-testid="stMainBlockContainer"] { padding-top: 1.2rem !important; padding-bottom: 2rem !important; max-width: 1500px; }

/* Üst bant */
.dk-bant { background: __LACIVERT__; color: #fff; border-radius: 10px; padding: 12px 22px; margin: 0 0 14px;
  display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; box-shadow: 0 1px 4px rgba(16,33,61,.25); }
.dk-bant-baslik { font-size: 1.45rem; font-weight: 700; letter-spacing: .2px; }
.dk-bant-alt { font-size: 1.05rem; color: #DCE6F5; }
.dk-bant-alt b { color: #fff; }
.dk-bant-genel { display: none; }
.stApp:has([role="tab"]:first-of-type[aria-selected="true"]) .dk-bant:has(.dk-bant-genel) .dk-bant-kitap { display: none; }
.stApp:has([role="tab"]:first-of-type[aria-selected="true"]) .dk-bant-genel { display: block; }

/* Ortak kart: yuvarlatılmış köşe, ince kenarlık, hafif gölge, solda kriter renginde şerit */
.dk-kart, [class*="st-key-kart-"], [data-testid="stMetric"] {
  background: #fff; border: 1px solid #D3DBE8 !important; border-left: 6px solid var(--renk, __LACIVERT__) !important;
  border-radius: 10px !important; box-shadow: 0 1px 4px rgba(16,33,61,.12); }
.dk-kart { padding: 14px 18px; }
[class*="st-key-kart-"] { padding: 14px 18px 8px; margin-bottom: 10px; }
[data-testid="stMetric"] { padding: 12px 16px; }
[class*="st-key-kart-yazim-"] { --renk: __YAZIM__; }
[class*="st-key-kart-okunabilirlik-"] { --renk: __OKUNABILIRLIK__; }
[class*="st-key-kart-tutarlilik-"] { --renk: __TUTARLILIK__; }
.dk-kart-baslik { font-size: 1rem; color: #24334F; }
.dk-kart-deger { font-size: 2.6rem; font-weight: 800; line-height: 1.15; color: #10213D; }
.dk-kart-alt { font-size: .95rem; color: #2E3D59; }
/* Gri açıklama notları: projektörde okunabilsin */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: #2E3D59 !important; opacity: 1 !important; font-size: 1rem !important; }

/* Başlıklar, sekmeler */
h1, h2, h3 { color: __LACIVERT__; }
[data-baseweb="tab-list"] { gap: 6px; }
[role="tab"], [role="tab"] p { font-size: 1.1rem !important; font-weight: 600; }
[role="tab"] { padding: 6px 10px !important; border-radius: 8px 8px 0 0; }
[role="tab"][aria-selected="true"] { background: #E3EAF5; box-shadow: inset 0 -3px 0 __LACIVERT__; }
[role="tab"][aria-selected="true"], [role="tab"][aria-selected="true"] p { color: __LACIVERT__ !important; font-weight: 700; }
[data-baseweb="tab-highlight"] { background-color: __LACIVERT__ !important; height: 3px !important; }

/* Kenar çubuğu */
[data-testid="stSidebar"] { border-right: 1px solid #D3DBE8; }
.dk-yan-baslik { font-size: .8rem; font-weight: 700; letter-spacing: 1.2px; text-transform: uppercase; color: __LACIVERT__;
  border-bottom: 2px solid __LACIVERT__; padding-bottom: 4px; margin: 18px 0 8px; }
.dk-yan-marka { font-size: 1.5rem; font-weight: 800; color: __LACIVERT__; }
.dk-yan-marka small { display: block; font-size: .85rem; font-weight: 500; color: #4A5A75; }

/* Canlı Meydan Okuma: metin kutusu, vurgular, skor */
.dk-metin { background: #fff; border: 1px solid #D3DBE8; border-radius: 10px; padding: 16px 20px; line-height: 2.0; font-size: 1.15rem;
  box-shadow: 0 1px 4px rgba(16,33,61,.12); }
.dk-metin mark { color: #10213D; padding: 1px 4px; border-radius: 4px; border-bottom: 3px solid var(--cizgi, #888); font-weight: 600; }
.dk-skor { display: flex; align-items: baseline; gap: 14px; margin: 6px 0 10px; }
.dk-skor-sayi { font-size: 4rem; font-weight: 800; line-height: 1; color: var(--renk, __LACIVERT__); }
.dk-skor-yazi { font-size: 1.6rem; font-weight: 600; color: #10213D; }
.dk-tablo { width: 100%; border-collapse: separate; border-spacing: 0 6px; font-size: 1.05rem; }
.dk-tablo th { text-align: left; font-size: .85rem; text-transform: uppercase; letter-spacing: .6px; color: #3B4A63; padding: 4px 12px; }
.dk-tablo td { padding: 10px 12px; vertical-align: top; }
.dk-tablo td:first-child { border-left: 6px solid var(--renk); border-radius: 8px 0 0 8px; font-weight: 700; white-space: nowrap; }
.dk-tablo td:last-child { border-radius: 0 8px 8px 0; }
.dk-tablo code { background: rgba(16,33,61,.07); padding: 1px 5px; border-radius: 4px; }

/* Genel Bakış çubukları */
.dk-cubuk-satir { display: flex; align-items: center; gap: 10px; margin: 7px 0; font-size: 1rem; }
.dk-cubuk-ad { width: 165px; line-height: 1.25; flex: none; }
.dk-cubuk-yol { flex: 1; background: #E3E9F2; border-radius: 6px; height: 22px; min-width: 60px; }
.dk-cubuk-dolu { height: 22px; border-radius: 6px; }
.dk-cubuk-deger { width: 112px; font-size: .95rem; flex: none; text-align: right; font-weight: 600; }
.dk-sira { display: flex; gap: 8px; align-items: stretch; flex-wrap: wrap; }
.dk-sira > .dk-kart { flex: 1; min-width: 170px; }
.dk-ok { align-self: center; font-size: 1.5rem; color: #6B7C99; }
.dk-sayilar { display: flex; gap: 14px; flex-wrap: wrap; margin: 6px 0 18px; }
.dk-sayilar > .dk-kart { flex: 1; min-width: 190px; }
.dk-gosterge { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin: 0 4px 0 12px; vertical-align: -1px; }
</style>
"""


def css() -> str:
    return (CSS.replace("__YAZI__", YAZI_TIPI).replace("__LACIVERT__", LACIVERT)
            .replace("__YAZIM__", KRITER_RENKLERI["yazim"]).replace("__OKUNABILIRLIK__", KRITER_RENKLERI["okunabilirlik"])
            .replace("__TUTARLILIK__", KRITER_RENKLERI["tutarlilik"]))


def ust_bant(kitap: str | None, sinif, kitap_sayisi: int = 0) -> str:
    if kitap:
        alt = f"Kitap: <b>{html.escape(str(kitap))}</b>" + (f" · <b>{html.escape(str(sinif))}. sınıf</b>" if sinif else "")
    else:
        alt = "Kitap seçilmedi"
    # Sekmeler tarayıcıda değişir (sayfa yeniden çalışmaz): iki yazı da basılır, hangisinin görüneceğini CSS seçer.
    ozet = f'<div class="dk-bant-alt dk-bant-genel"><b>{kitap_sayisi} kitabın özeti</b></div>' if kitap_sayisi else ""
    return (f'<div class="dk-bant"><div class="dk-bant-baslik">DKDS – Ders Kitabı Denetim Sistemi</div>'
            f'<div class="dk-bant-alt dk-bant-kitap">{alt}</div>{ozet}</div>')


def kart(baslik: str, deger: str, alt: str, renk: str = LACIVERT) -> str:
    return (f'<div class="dk-kart" style="--renk:{renk}"><div class="dk-kart-baslik">{baslik}</div>'
            f'<div class="dk-kart-deger">{deger}</div><div class="dk-kart-alt">{alt}</div></div>')


def cubuklar(satirlar: list[tuple[str, float, str, str]]) -> str:
    """(ad, yüzde 0-100, renk, sağdaki yazı) satırlarından yatay çubuk grafik."""
    return "".join(
        f'<div class="dk-cubuk-satir"><div class="dk-cubuk-ad">{ad}</div><div class="dk-cubuk-yol">'
        f'<div class="dk-cubuk-dolu" style="width:{max(yuzde, 0.8):.1f}%;background:{renk}"></div></div>'
        f'<div class="dk-cubuk-deger">{yazi}</div></div>' for ad, yuzde, renk, yazi in satirlar)


def kriter_gostergesi() -> str:
    adlar = {"yazim": "Yazım", "okunabilirlik": "Okunabilirlik", "tutarlilik": "Tutarlılık"}
    return "".join(f'<span class="dk-gosterge" style="background:{KRITER_RENKLERI[k]}"></span>{a}' for k, a in adlar.items())
