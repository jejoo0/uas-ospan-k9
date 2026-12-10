"""Citra SAR - cari daftar scene Sentinel-1 IW GRD di Laut Sulawesi barat (Copernicus Data Space).
Pencarian katalog TIDAK perlu login. Hasil: daftar scene (CSV) + opsional quicklook (PNG kecil)
untuk menyaring scene yang memperlihatkan paket gelombang internal.
Scene penuh (~1 GB) diunduh manual lewat Copernicus Browser hanya untuk yang terpilih.

Pemakaian:  python 06_sentinel1_cari.py               (daftar saja)
            python 06_sentinel1_cari.py --quicklook 60 (plus 60 quicklook pertama)
"""
import sys
import requests
import pandas as pd
from config import RAW
from manifest import catat

OUT = RAW / "SAR_sentinel1"
OUT.mkdir(parents=True, exist_ok=True)
API = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
POLY = "POLYGON((118 2,121 2,121 5.5,118 5.5,118 2))"
flt = ("Collection/Name eq 'SENTINEL-1' and contains(Name,'IW_GRDH') "
       f"and OData.CSC.Intersects(area=geography'SRID=4326;{POLY}') "
       "and ContentDate/Start gt 2014-10-01T00:00:00.000Z")

rows, url, params = [], API, {"$filter": flt, "$top": "1000", "$orderby": "ContentDate/Start asc"}
while url:
    r = requests.get(url, params=params, timeout=120)
    r.raise_for_status()
    js = r.json()
    for p in js.get("value", []):
        rows.append({"id": p["Id"], "nama": p["Name"], "mulai_utc": p["ContentDate"]["Start"],
                     "satelit": p["Name"][:3], "orbit_arah": "", "ukuran_MB": round((p.get("ContentLength") or 0) / 1e6)})
    url, params = js.get("@odata.nextLink"), None

df = pd.DataFrame(rows)
target = OUT / "daftar_scene_sentinel1.csv"
df.to_csv(target, index=False)
print(f"{len(df)} scene ditemukan ->", target)
if len(df):
    print(df.groupby(df["mulai_utc"].str[:4]).size().to_string())
catat(kode="SAR", dataset="Sentinel-1 IW GRD (daftar scene)", produk_id="SENTINEL-1 IW_GRDH", versi="katalog CDSE OData",
      variabel="backscatter (VV/VH)", domain="118-121E; 2-5.5N", periode="2014-10 s/d sekarang",
      berkas=f"data/raw/SAR_sentinel1/{target.name}", sumber=API, catatan=f"{len(df)} scene")

if "--quicklook" in sys.argv and len(df):
    n = int(sys.argv[sys.argv.index("--quicklook") + 1])
    qdir = OUT / "quicklook"
    qdir.mkdir(exist_ok=True)
    for _, row in df.tail(n).iterrows():  # scene terbaru dulu
        f = qdir / f"{row['mulai_utc'][:19].replace(':', '')}_{row['nama'][:3]}.png"
        if f.exists():
            continue
        try:
            a = requests.get(f"{API}({row['id']})", params={"$expand": "Assets"}, timeout=60).json()
            ql = [x for x in a.get("Assets", []) if x.get("Type") == "QUICKLOOK"]
            if ql:
                img = requests.get(ql[0]["DownloadLink"], timeout=120)
                if img.ok:
                    f.write_bytes(img.content)
                    print("   quicklook:", f.name)
        except Exception as e:
            print("   gagal quicklook:", str(e)[:80])
