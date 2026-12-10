"""D8 - Batimetri.
Otomatis: SRTM15+ (15 arc-detik, grid yang juga jadi basis GEBCO) via ERDDAP NOAA, tanpa login.
Untuk laporan, sebaiknya tambahkan GEBCO grid resmi dan BATNAS secara manual (lihat README).
"""
import requests
from config import RAW, LON_MIN, LON_MAX, LAT_MIN, LAT_MAX, DOMAIN_STR
from manifest import catat

OUT = RAW / "D8_batimetri"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://coastwatch.pfeg.noaa.gov/erddap/griddap/"
CANDIDATES = [
    ("srtm15plus", f"z[({LAT_MIN}):1:({LAT_MAX})][({LON_MIN}):1:({LON_MAX})]", "SRTM15+ V2 (15 arc-detik)"),
    ("srtm15plus", f"z[({LAT_MAX}):1:({LAT_MIN})][({LON_MIN}):1:({LON_MAX})]", "SRTM15+ V2 (15 arc-detik)"),
    ("etopo180", f"altitude[({LAT_MIN}):1:({LAT_MAX})][({LON_MIN}):1:({LON_MAX})]", "ETOPO1 (1 arc-menit, cadangan)"),
]

target = OUT / "batimetri_srtm15plus.nc"
manual = list(OUT.glob("*.tif")) + list(OUT.glob("*.tiff"))
if manual:
    print("[lewati] batimetri manual sudah ada:", manual[0].name)
elif target.exists():
    print("[lewati] sudah ada:", target.name)
else:
    for ds_id, query, nama in CANDIDATES:
        url = BASE + ds_id + ".nc?" + requests.utils.quote(query, safe="():,")
        print("[unduh]", nama)
        try:
            r = requests.get(url, timeout=120)
        except Exception as e:
            print("   server tidak merespons, lewati:", type(e).__name__)
            continue
        if r.ok and len(r.content) > 10000:
            target = OUT / f"batimetri_{ds_id}.nc"
            target.write_bytes(r.content)
            catat(kode="D8", dataset=nama, produk_id=f"ERDDAP {ds_id}", versi=nama, variabel=query.split("[")[0],
                  domain=DOMAIN_STR, periode="statis", berkas=f"data/raw/D8_batimetri/{target.name}",
                  sumber=url, catatan="cadangan otomatis; laporan pakai GEBCO/BATNAS bila sudah diunduh manual")
            print("   tersimpan:", target.name, round(len(r.content) / 1e6, 1), "MB")
            break
        print("   gagal (HTTP", r.status_code, "), coba alternatif...")
    else:
        print("[info] batimetri otomatis gagal -> pakai GEBCO/BATNAS yang diunduh manual (lihat README)")
