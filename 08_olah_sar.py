"""Olah citra Sentinel-1 (Copernicus Browser, analytical TIFF 32-bit, layer VV linear gamma0)
-> garis puncak paket gelombang internal, jarak antarpaket, kecepatan terukur (hitungan wajib H2).

Masukan : data/raw/SAR_sentinel1/2026-11-11-..._VV_-_linear_gamma0.tiff  (S1D, 2026-11-11 21:41 UTC)
Keluaran: data/derived/sar_20261111_garis_puncak.geojson   garis puncak A, B, C
          data/derived/sar_20261111_ringkasan.json         jarak antarpaket, c terukur, arah
          data/derived/sar_20261111_vv.png (+ _bounds.json) overlay peta dashboard
          data/derived/sar_20261111_peta_puncak.png        gambar ringkas

Metode: VV linear -> dB; daratan (> -8 dB) dibuang; tapis lolos-tinggi (dikurangi rata-rata Gaussian
sigma 40 piksel ~4 km) supaya pita terang paket menonjol; piksel > persentil 97 diambil dalam koridor
6 km dari garis panduan yang ditandai secara visual (A, B, C); tiap puncak dicocokkan kurva polinomial
orde 2. Jarak antarpaket = median jarak terdekat titik-titik kurva C ke kurva B.
Kecepatan terukur = jarak / periode M2 (12,42 jam) atau K1 (23,93 jam).
"""
import json
import math
from pathlib import Path

import numpy as np
import tifffile
from scipy import ndimage as nd
from PIL import Image

from config import RAW, DERIVED, POINTS

DERIVED.mkdir(parents=True, exist_ok=True)
SRC = sorted((RAW / "SAR_sentinel1").glob("2026-11-11*linear_gamma0*.tif*"))[0]
SCENE = "S1D_IW_GRDH_1SDV_20261111T214102_20261111T214127_005425_00A5AA_509C"
T_OBS = "2026-11-11T21:41Z"
T_M2, T_K1 = 12.4206012 * 3600, 23.9344696 * 3600
SILL = POINTS["sill_sibutu"]

# Garis panduan (bujur, lintang) hasil penandaan visual pada citra; hanya membatasi koridor pencarian 6 km.
PANDUAN = {
    "A": [(120.007, 4.744), (119.947, 4.583), (119.887, 4.422)],
    "B": [(120.490, 4.643), (120.188, 4.479), (120.007, 4.302), (119.786, 4.071)],
    "C": [(120.289, 3.409), (120.007, 3.258), (119.585, 3.078)],
}
KX = 111.32 * math.cos(math.radians(4.0))
KY = 110.57

with tifffile.TiffFile(SRC) as tf:
    pg = tf.pages[0]
    a = pg.asarray().astype(float)
    sx, sy = pg.tags["ModelPixelScaleTag"].value[:2]
    x0, y0 = pg.tags["ModelTiepointTag"].value[3:5]
b = a[..., 0] if a.ndim == 3 else a
H, W = b.shape
valid = np.isfinite(b) & (b > 0)
db = np.where(valid, 10 * np.log10(np.where(valid, b, 1)), np.nan)
laut = valid & (db <= -8)
f = np.where(laut, db, np.nan)
isi = np.where(np.isnan(f), np.nanmedian(f), f)
hp = nd.gaussian_filter(isi - nd.gaussian_filter(isi, 40), 1.5)

rr, cc = np.where(laut & (hp > np.nanpercentile(hp[laut], 97)))
LON = x0 + cc * sx
LAT = y0 - rr * sy


def jarak_ke_garis(G):
    best = np.full(LON.shape, 1e9)
    X, Y = LON * KX, LAT * KY
    for (ax, ay), (bx, by) in zip(G[:-1], G[1:]):
        A = np.array([ax * KX, ay * KY]); B = np.array([bx * KX, by * KY])
        t = np.clip(((X - A[0]) * (B[0] - A[0]) + (Y - A[1]) * (B[1] - A[1])) / np.sum((B - A) ** 2), 0, 1)
        best = np.minimum(best, np.hypot(X - (A[0] + t * (B[0] - A[0])), Y - (A[1] + t * (B[1] - A[1]))))
    return best


kurva = {}
for k, g in PANDUAN.items():
    G = np.array(g)
    sel = jarak_ke_garis(G) < 6
    x, y = LON[sel], LAT[sel]
    tukar = np.ptp(G[:, 1]) * KY > np.ptp(G[:, 0]) * KX  # garis hampir utara-selatan: lon = f(lat)
    if tukar:
        x, y = y, x
    keep = np.ones_like(x, bool)
    for _ in range(5):
        p = np.polyfit(x[keep], y[keep], 2)
        res = np.abs(y - np.polyval(p, x))
        keep = res < max(0.01, 2.5 * np.median(res[keep]))
    xs = np.linspace(np.percentile(x[keep], 1), np.percentile(x[keep], 99), 20)
    ys = np.polyval(p, xs)
    kurva[k] = np.c_[ys, xs] if tukar else np.c_[xs, ys]
    print(f"puncak {k}: {keep.sum()} piksel, lon {kurva[k][:,0].min():.2f}-{kurva[k][:,0].max():.2f}, lat {kurva[k][:,1].min():.2f}-{kurva[k][:,1].max():.2f}")


def panjang(co):
    return float(np.sum(np.hypot(np.diff(co[:, 0]) * KX, np.diff(co[:, 1]) * KY)))


def pisah(c1, c2):
    d = [np.min(np.hypot((c1[:, 0] - q[0]) * KX, (c1[:, 1] - q[1]) * KY)) for q in c2]
    return float(np.median(d)), float(np.min(d)), float(np.max(d))


def arah(co):
    i = len(co) // 2
    dx = (co[i + 1, 0] - co[i - 1, 0]) * KX; dy = (co[i + 1, 1] - co[i - 1, 1]) * KY
    b = math.degrees(math.atan2(dx, dy)) % 360
    menjauh = math.degrees(math.atan2((co[i, 0] - SILL[0]) * KX, (co[i, 1] - SILL[1]) * KY)) % 360
    return min([(b + 90) % 360, (b - 90) % 360], key=lambda c: abs(((c - menjauh + 180) % 360) - 180))


info = {k: dict(panjang_km=round(panjang(v)), arah_penjalaran_deg=round(arah(v))) for k, v in kurva.items()}
med, mn, mx = pisah(kurva["B"], kurva["C"])
ab = pisah(kurva["A"], kurva["B"])
ringkasan = {
    "scene": SCENE, "waktu_utc": T_OBS, "sumber_berkas": f"data/raw/SAR_sentinel1/{SRC.name}",
    "garis": info,
    "jarak_antarpaket_B_C_km": {"median": round(med, 1), "min": round(mn, 1), "maks": round(mx, 1)},
    "c_terukur_bila_M2_m_s": {"median": round(med * 1e3 / T_M2, 2), "min": round(mn * 1e3 / T_M2, 2), "maks": round(mx * 1e3 / T_M2, 2)},
    "c_terukur_bila_K1_m_s": {"median": round(med * 1e3 / T_K1, 2)},
    "jarak_A_B_km": {"median": round(ab[0], 1), "min": round(ab[1], 1), "maks": round(ab[2], 1)},
    "metode": __doc__.split("Metode:")[1].strip(),
    "catatan": "Garis A berjarak ~31 km dari B (terlalu dekat untuk paket M2 berurutan): kemungkinan paket baru terbentuk dekat sumber. "
               "Bulatan terang di ~119,78 BT; 3,37 LU adalah sel hujan, bukan gelombang internal. Sektor barat daya (arah anjungan) di luar sapuan citra ini.",
}
json.dump(ringkasan, open(DERIVED / "sar_20261111_ringkasan.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
fitur = [{"type": "Feature", "properties": {"garis": k, "tanggal_utc": T_OBS, **info[k]},
          "geometry": {"type": "LineString", "coordinates": [[round(float(p), 4), round(float(q), 4)] for p, q in co]}}
         for k, co in kurva.items()]
json.dump({"type": "FeatureCollection", "features": fitur}, open(DERIVED / "sar_20261111_garis_puncak.geojson", "w"), indent=1)

lo, hi = np.nanpercentile(hp[laut], [1, 99.5])
g = (((hp - lo) / (hi - lo)).clip(0, 1) * 255).astype(np.uint8)
Image.fromarray(np.dstack([g, g, g, np.where(laut, 255, 0).astype(np.uint8)]), "RGBA").save(DERIVED / "sar_20261111_vv.png", optimize=True)
json.dump({"bounds_latlon": [[y0 - H * sy, x0], [y0, x0 + W * sx]],
           "sumber": f"{SCENE}, VV linear gamma0 (Copernicus Browser); ditampilkan dB lolos-tinggi"},
          open(DERIVED / "sar_20261111_vv_bounds.json", "w"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(6.2, 7.6), dpi=150)
ax.imshow(np.where(laut, (hp - lo) / (hi - lo), np.nan).clip(0, 1), cmap="gray", extent=[x0, x0 + W * sx, y0 - H * sy, y0])
warna = {"A": "#f5b800", "B": "#1fb6ff", "C": "#ff5a5a"}
for k, co in kurva.items():
    ax.plot(co[:, 0], co[:, 1], color=warna[k], lw=2, label=f"Puncak {k}")
ax.plot(*SILL, "^", color="lime", ms=9, label="Sill Sibutu")
ax.plot(*POINTS["anjungan_kaltara"], "s", color="orange", ms=7, label="Anjungan (di luar citra)")
ax.set_xlim(118.2, 120.5); ax.set_ylim(3.0, 5.5)
ax.set_xlabel("Bujur (°BT)"); ax.set_ylabel("Lintang (°LU)"); ax.set_facecolor("#222")
ax.set_title(f"Sentinel-1D VV, {T_OBS}\nJarak antarpaket B–C ≈ {med:.0f} km → c ≈ {med*1e3/T_M2:.2f} m/s (M2)", fontsize=10)
ax.legend(loc="lower left", fontsize=7)
plt.tight_layout(); plt.savefig(DERIVED / "sar_20261111_peta_puncak.png")
print(json.dumps({k: ringkasan[k] for k in ("garis", "jarak_antarpaket_B_C_km", "c_terukur_bila_M2_m_s", "jarak_A_B_km")}, indent=1))
