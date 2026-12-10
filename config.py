"""Konfigurasi bersama untuk semua script unduh. Ubah di sini saja."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"          # data mentah besar -> JANGAN di-commit ke GitHub
DERIVED = ROOT / "data" / "derived"  # hasil olahan kecil -> di-commit, dibaca dashboard
MANIFEST = ROOT / "data_manifest.csv"

# Domain kartu kasus 9: 118-121 BT; 2-5 LU.
# Domain unduh sedikit lebih luas supaya Celah Sibutu (~5 LU) dan sisi Laut Sulu ikut.
LON_MIN, LON_MAX = 117.0, 122.0
LAT_MIN, LAT_MAX = 1.0, 7.0
DOMAIN_STR = f"{LON_MIN}-{LON_MAX}E; {LAT_MIN}-{LAT_MAX}N"

# Periode klimatologi 10 tahun (seluruhnya ada di GLORYS multiyear)
YEAR_START, YEAR_END = 2011, 2020

# Tanggal kejadian (UTC), format "YYYY-MM-DD".
# ISI SETELAH menemukan citra SAR/sunglint yang memperlihatkan paket gelombang internal,
# lalu jalankan ulang 01_glorys.py, 02_era5.py, 05_pasut_pytmd.py.
EVENT_DATES = ["2026-11-04", "2026-11-11"]  # S1D 2026-11-04 ~21:49 UTC (lintasan barat) dan 2026-11-11 21:41 UTC (lintasan timur)

# Titik penting (lon, lat). Kedalaman dari BATNAS+GEBCO 2026 (data/raw/D8_batimetri).
POINTS = {
    "sill_sibutu": (119.60, 4.85),            # ~246 m, sill Celah Sibutu (sumber paket)
    "lereng_selatan_sibutu": (119.48, 4.51),  # ~1470 m, lereng curam selatan sill (hitungan 3)
    "tengah_laut_sulawesi": (119.50, 3.80),   # ~3700 m, lintasan paket di cekungan
    "anjungan_kaltara": (118.25, 3.60),       # ~316 m, tepi paparan lepas pantai Kaltara, ~205 km dari sill
}
