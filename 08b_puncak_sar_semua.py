"""Garis puncak paket gelombang internal untuk SEMUA tanggal citra yang memperlihatkan paket.

Tanggal dan garis panduan dipilih dari pemeriksaan visual citra (VV, tapis lolos-tinggi). Tanggal tanpa paket
gelombang internal yang jelas TIDAK dimasukkan. Garis panduan hanya membatasi koridor pencarian (5 km);
posisi akhir puncak = kurva polinomial orde 2 melalui piksel terang (> persentil 97) di koridor itu.

Keluaran: data/derived/sar/puncak_semua.geojson (properti: tanggal, garis, keyakinan, keterangan)
11 Nov 2026 diambil dari data/derived/sar_20261111_garis_puncak.geojson (hasil 08_olah_sar.py).
"""
import json
import math
import re

import numpy as np
import tifffile
from scipy import ndimage as nd

from config import RAW, DERIVED

SRC = RAW / "SAR_sentinel1"
OUT = DERIVED / "sar"
OUT.mkdir(parents=True, exist_ok=True)
KX, KY = 111.32 * math.cos(math.radians(4.0)), 110.57

# tanggal -> daftar (garis, keyakinan, keterangan, garis panduan [(bujur, lintang), ...])
PANDUAN = {
    "2026-08-24": [
        ("A", "tinggi", "Gelombang internal berbentuk lengkung di mulut utara Celah Sibutu, bergerak ke arah Laut Sulu",
         [(119.30, 5.36), (119.38, 5.44), (119.47, 5.48)]),
        ("B", "tinggi", "Gelombang internal lengkung kedua, lebih dekat ke sumbernya di Celah Sibutu",
         [(119.33, 5.10), (119.40, 5.15), (119.48, 5.17), (119.55, 5.15)]),
        ("C", "sedang", "Garis gelombang internal panjang di sebelah selatan Celah Sibutu, bergerak ke tenggara",
         [(119.68, 4.20), (119.80, 4.30), (119.92, 4.40), (119.99, 4.50), (120.04, 4.62)]),
    ],
    "2026-08-31": [
        ("A", "tinggi", "Garis gelombang internal yang paling depan, panjang dan jelas, bergerak ke tenggara",
         [(119.85, 3.10), (120.05, 3.22), (120.25, 3.34), (120.50, 3.55)]),
        ("B", "tinggi", "Gelombang-gelombang kecil yang mengikuti di belakang garis A",
         [(120.22, 3.00), (120.35, 3.12), (120.50, 3.24)]),
    ],
    "2026-11-04": [
        ("A", "sedang", "Satu garis gelombang internal melengkung di selatan Celah Sibutu",
         [(119.60, 3.95), (119.66, 4.10), (119.71, 4.25), (119.76, 4.38)]),
    ],
}


def baca(tgl):
    f = sorted(SRC.glob(f"{tgl}-*linear_gamma0*.tif*")) or sorted(SRC.glob(f"{tgl}-*decibel_gamma0*.tif*"))
    f = f[0]
    with tifffile.TiffFile(f) as tf:
        pg = tf.pages[0]
        a = pg.asarray().astype(float)
        sx, sy = pg.tags["ModelPixelScaleTag"].value[:2]
        x0, y0 = pg.tags["ModelTiepointTag"].value[3:5]
    b = a[..., 0] if a.ndim == 3 else a
    ada = np.isfinite(b)
    if "linear" in f.name:
        v = np.where(ada & (b > 0), 10 * np.log10(np.where(b > 0, b, 1)), np.nan)
        laut = np.isfinite(v) & (v <= -8)
    else:
        v = b
        laut = ada & (b <= 0.45)
    isi = np.where(laut, v, np.nanmedian(v[laut]))
    hp = nd.gaussian_filter(isi - nd.gaussian_filter(isi, 30), 1.2)
    return hp, laut, x0, y0, sx, sy, f.name


def kurva(hp, laut, x0, y0, sx, sy, G):
    G = np.array(G)
    c1, c2 = int((G[:, 0].min() - 0.08 - x0) / sx), int((G[:, 0].max() + 0.08 - x0) / sx)
    r1, r2 = int((y0 - G[:, 1].max() - 0.08) / sy), int((y0 - G[:, 1].min() + 0.08) / sy)
    r1, c1 = max(r1, 0), max(c1, 0)
    sub, msk = hp[r1:r2, c1:c2], laut[r1:r2, c1:c2]
    rr, cc = np.where(msk & (sub > np.nanpercentile(sub[msk], 97)))
    lon, lat = x0 + (cc + c1) * sx, y0 - (rr + r1) * sy
    best = np.full(lon.shape, 1e9)
    X, Y = lon * KX, lat * KY
    for (ax, ay), (bx, by) in zip(G[:-1], G[1:]):
        A = np.array([ax * KX, ay * KY]); B = np.array([bx * KX, by * KY])
        t = np.clip(((X - A[0]) * (B[0] - A[0]) + (Y - A[1]) * (B[1] - A[1])) / np.sum((B - A) ** 2), 0, 1)
        best = np.minimum(best, np.hypot(X - (A[0] + t * (B[0] - A[0])), Y - (A[1] + t * (B[1] - A[1]))))
    sel = best < 5
    x, y = lon[sel], lat[sel]
    tukar = np.ptp(G[:, 1]) * KY > np.ptp(G[:, 0]) * KX
    if tukar:
        x, y = y, x
    keep = np.ones_like(x, bool)
    for _ in range(5):
        p = np.polyfit(x[keep], y[keep], 2)
        res = np.abs(y - np.polyval(p, x))
        keep = res < max(0.01, 2.5 * np.median(res[keep]))
    xs = np.linspace(np.percentile(x[keep], 2), np.percentile(x[keep], 98), 16)
    ys = np.polyval(p, xs)
    co = np.c_[ys, xs] if tukar else np.c_[xs, ys]
    panjang = float(np.sum(np.hypot(np.diff(co[:, 0]) * KX, np.diff(co[:, 1]) * KY)))
    return co, panjang, int(keep.sum())


fitur = []
for tgl, garis in PANDUAN.items():
    hp, laut, x0, y0, sx, sy, nama = baca(tgl)
    for g, yakin, ket, G in garis:
        co, L, n = kurva(hp, laut, x0, y0, sx, sy, G)
        print(f"{tgl} {g}: {n} piksel, panjang {L:.0f} km, keyakinan {yakin}")
        fitur.append({"type": "Feature",
                      "properties": {"tanggal": tgl, "garis": g, "keyakinan": yakin, "panjang_km": round(L), "keterangan": ket,
                                     "sumber": f"data/raw/SAR_sentinel1/{nama}"},
                      "geometry": {"type": "LineString", "coordinates": [[round(float(a), 4), round(float(b), 4)] for a, b in co]}})

g11 = DERIVED / "sar_20261111_garis_puncak.geojson"
if g11.exists():
    for f in json.load(open(g11, encoding="utf-8"))["features"]:
        p = f["properties"]
        fitur.append({"type": "Feature", "geometry": f["geometry"],
                      "properties": {"tanggal": "2026-11-11", "garis": p["garis"], "keyakinan": "tinggi", "panjang_km": p.get("panjang_km"),
                                     "keterangan": f"Gelombang internal {p['garis']}, bergerak ke arah {p.get('arah_penjalaran_deg')}°; dipakai untuk hitungan H2",
                                     "sumber": "data/derived/sar_20261111_garis_puncak.geojson"}})

json.dump({"type": "FeatureCollection",
           "keterangan": "Hanya tanggal yang memperlihatkan gelombang internal; tanggal lain sengaja tidak ditandai.",
           "features": fitur}, open(OUT / "puncak_semua.geojson", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
tgl_ada = sorted({f["properties"]["tanggal"] for f in fitur})
print(f"{len(fitur)} garis puncak pada {len(tgl_ada)} tanggal: {', '.join(tgl_ada)}")
