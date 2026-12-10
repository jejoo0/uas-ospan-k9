"""Overlay peta untuk citra Sentinel-1 yang MEMPERLIHATKAN gelombang internal (TIFF analitik Copernicus Browser).

Hanya tanggal yang ada di data/derived/sar/puncak_semua.geojson (hasil 08b) yang dibuatkan overlay.
Citra lain (tanpa gelombang internal) tetap disimpan di data/raw tetapi tidak ditampilkan di dashboard.

Keluaran: data/derived/sar/sar_YYYYMMDD.png  (RGBA, transparan di luar sapuan)
          data/derived/sar/indeks_sar.json   (tanggal, batas, cakupan, layer, berkas sumber)
Untuk satu tanggal yang punya versi linear dan decibel, versi linear dipakai (rentang nilai laut lengkap).
Setiap citra baru dicatat ke data_manifest.csv (sekali).
"""
import csv
import json
import re
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

from config import RAW, DERIVED, MANIFEST
from manifest import catat

SRC = RAW / "SAR_sentinel1"
OUT = DERIVED / "sar"
OUT.mkdir(parents=True, exist_ok=True)
LANGKAH = 2  # perkecil 2x (~220 m/piksel) agar ringan di GitHub Pages

sudah = set()
if MANIFEST.exists():
    with open(MANIFEST, encoding="utf-8") as f:
        sudah = {r.get("berkas", "") for r in csv.DictReader(f)}

PUNCAK = OUT / "puncak_semua.geojson"
tgl_iw = {ft["properties"]["tanggal"] for ft in json.load(open(PUNCAK, encoding="utf-8"))["features"]} if PUNCAK.exists() else None
if tgl_iw is None:
    print("puncak_semua.geojson belum ada: jalankan 08b dulu. Semua citra diproses.")

# hapus overlay lama untuk tanggal tanpa gelombang internal
if tgl_iw is not None:
    for png in OUT.glob("sar_*.png"):
        t = png.stem[4:]
        if f"{t[:4]}-{t[4:6]}-{t[6:]}" not in tgl_iw:
            png.unlink()

per_tanggal = {}
for f in sorted(SRC.glob("*.tif*")):
    m = re.match(r"(\d{4}-\d{2}-\d{2})-.*_VV_-_(linear|decibel)_gamma0", f.name)
    if not m:
        continue
    tgl, jenis = m.groups()
    if tgl_iw is not None and tgl not in tgl_iw:
        continue
    if tgl not in per_tanggal or jenis == "linear":
        per_tanggal[tgl] = (f, jenis)

indeks = []
for tgl, (f, jenis) in sorted(per_tanggal.items()):
    with tifffile.TiffFile(f) as tf:
        pg = tf.pages[0]
        a = pg.asarray().astype(float)
        sx, sy = pg.tags["ModelPixelScaleTag"].value[:2]
        x0, y0 = pg.tags["ModelTiepointTag"].value[3:5]
    b = a[..., 0] if a.ndim == 3 else a
    H, W = b.shape
    ada = np.isfinite(b)
    if jenis == "linear":
        v = np.where(ada & (b > 0), 10 * np.log10(np.where(b > 0, b, 1)), np.nan)
        lo, hi = np.nanpercentile(v, [2, 99])
        g = (v - lo) / (hi - lo)
    else:  # nilai visualisasi 0..1 (laut tenang terpotong ke 0)
        lo, hi = 0.0, max(float(np.nanpercentile(b[ada], 99)) if ada.any() else 1.0, 0.3)
        g = (b - lo) / (hi - lo)
    g = (np.nan_to_num(g, nan=0).clip(0, 1) * 255).astype(np.uint8)
    rgba = np.dstack([g, g, g, np.where(ada, 235, 0).astype(np.uint8)])[::LANGKAH, ::LANGKAH]
    nama = f"sar_{tgl.replace('-', '')}.png"
    Image.fromarray(rgba, "RGBA").save(OUT / nama, optimize=True)
    cak = float(ada.mean())
    laut_terpotong = float(((b == 0) & ada).sum() / max(ada.sum(), 1)) if jenis == "decibel" else 0.0
    indeks.append({"tanggal": tgl, "berkas": f"sar/{nama}", "layer": f"VV {jenis} gamma0",
                   "bounds_latlon": [[y0 - H * sy, x0], [y0, x0 + W * sx]],
                   "cakupan": round(cak, 3), "laut_terpotong": round(laut_terpotong, 3),
                   "sumber": f"data/raw/SAR_sentinel1/{f.name}"})
    print(f"{tgl}  {jenis:8s} cakupan {cak:5.0%}  laut terpotong {laut_terpotong:5.0%}  -> {nama}")
    rel = f"data/raw/SAR_sentinel1/{f.name}"
    if rel not in sudah:
        catat(kode="SAR", dataset=f"Sentinel-1 IW GRDH, VV {jenis} gamma0 (Copernicus Browser, TIFF analitik)",
              produk_id="SENTINEL-1 IW_GRDH (Copernicus Browser)", versi=f"Sentinel Hub layer VV-{jenis}-gamma0",
              variabel="VV backscatter", domain=f"{x0:.2f}-{x0 + W * sx:.2f}E; {y0 - H * sy:.2f}-{y0:.2f}N",
              periode=tgl, berkas=rel, sumber="https://browser.dataspace.copernicus.eu",
              catatan=f"overlay data/derived/sar/{nama}; cakupan {cak:.0%}")

json.dump({"keterangan": "Overlay Sentinel-1 untuk tanggal yang memperlihatkan gelombang internal (lihat puncak_semua.geojson).",
           "citra": indeks}, open(OUT / "indeks_sar.json", "w", encoding="utf-8"), indent=1)
print(f"{len(indeks)} tanggal -> {OUT / 'indeks_sar.json'}")
