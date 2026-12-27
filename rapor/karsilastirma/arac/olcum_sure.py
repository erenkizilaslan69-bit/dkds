"""Tek kitabı tam analiz eder; süre (aşama aşama), tepe RAM ve sonucu JSON'a yazar.
Kullanım: python olcum_sure.py <pdf> <çıktı.json> [kayıt.json]
Süre: kitabi_analiz_et çağrısı (metin çıkarma + yazım + okunabilirlik + tutarlılık); yükleme ve rapor indirme dışarıda.
Aşama sınırları ilerleme geri çağrısındaki aşama adlarından alınır."""
import ctypes
import json
import sys
import time
import traceback
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from dkds.is_akisi import kitabi_analiz_et, sinifi_dosya_adindan_bul  # noqa: E402


def tepe_ram_mb() -> float:
    class SAYAC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t)]
    s = SAYAC()
    s.cb = ctypes.sizeof(SAYAC)
    islem = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(SAYAC), wintypes.DWORD]
    ctypes.windll.psapi.GetProcessMemoryInfo(islem, ctypes.byref(s), s.cb)
    return s.PeakWorkingSetSize / 1024 / 1024


def asama(ad: str) -> str:
    if ad.startswith("Yazım analizi"):
        return "yazim"
    if ad.startswith("Okunabilirlik"):
        return "okunabilirlik"
    if ad.startswith("Tutarlılık"):
        return "tutarlilik"
    if ad.startswith("Tamam"):
        return "bitis"
    return "metin_cikarma"


def main() -> int:
    pdf, cikti = Path(sys.argv[1]), Path(sys.argv[2])
    sinif = sinifi_dosya_adindan_bul(pdf)
    gecis: list[tuple[str, float]] = []
    t0 = time.perf_counter()

    def ilerleme(oran: float, ad: str) -> None:
        a = asama(ad)
        if not gecis or gecis[-1][0] != a:
            gecis.append((a, time.perf_counter() - t0))

    sonuc = {"pdf": pdf.name, "sinif": sinif, "hata": None}
    try:
        kayit = kitabi_analiz_et(pdf, sinif, ilerleme=ilerleme)
        toplam = time.perf_counter() - t0
        sure = {}
        for (a, bas), (_, bit) in zip(gecis, gecis[1:] + [("bitis", toplam)]):
            sure[a] = sure.get(a, 0.0) + (bit - bas)
        sonuc.update(toplam=toplam, asamalar=sure, tepe_ram_mb=tepe_ram_mb(), bulgu_sayisi=len(kayit["bulgular"]))
        if len(sys.argv) > 3:
            Path(sys.argv[3]).write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:  # noqa: BLE001  teknik hata kaydedilir, ölçüm betiği çökmez
        sonuc["hata"] = traceback.format_exc()
    Path(cikti).write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
