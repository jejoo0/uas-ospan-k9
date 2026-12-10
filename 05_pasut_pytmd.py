"""D2 - Elevasi & arus pasut barotropik dari model (TPXO9-atlas / FES2022) via pyTMD.
Hasil: deret waktu elevasi (m) dan arus u, v (cm/s) di titik POINTS (config.py), interval 10 menit.
  - bulan referensi (Maret 2020: satu siklus purnama-perbani penuh)
  - +-3 hari sekitar tiap EVENT_DATES
Syarat: berkas model pasut sudah ada di folder tide_models/ (lihat README, perlu registrasi).
Atur nama model lewat variabel lingkungan PYTMD_MODEL bila bukan TPXO9-atlas-v5.
Daftar nama yang valid: python -c "import pyTMD.io; print(pyTMD.io.model.ocean_elevation())"
"""
import os
import datetime as dt
import numpy as np
import pandas as pd
import pyTMD
from pyTMD.compute import tide_elevations, tide_currents
from config import ROOT, RAW, POINTS, EVENT_DATES
from manifest import catat

MODEL_DIR = os.environ.get("PYTMD_DIR", str(ROOT / "tide_models"))
MODEL = os.environ.get("PYTMD_MODEL", "TPXO9-atlas-v5")
OUT = RAW / "D2_pasut"
OUT.mkdir(parents=True, exist_ok=True)
EPOCH = dt.datetime(2000, 1, 1)


def jalankan(start, end, label):
    target = OUT / f"pasut_{MODEL}_{label}.csv"
    if target.exists():
        print("[lewati] sudah ada:", target.name)
        return
    times = pd.date_range(start, end, freq="10min")
    delta = (times - pd.Timestamp(EPOCH)).total_seconds().values
    frames = []
    for name, (lon, lat) in POINTS.items():
        kw = dict(DIRECTORY=MODEL_DIR, MODEL=MODEL, EPSG=4326, EPOCH=(2000, 1, 1, 0, 0, 0),
                  TYPE="time series", TIME="UTC", EXTRAPOLATE=True)
        x, y = np.atleast_1d(lon), np.atleast_1d(lat)
        h = np.ma.filled(tide_elevations(x, y, delta, **kw), np.nan).ravel()
        cur = tide_currents(x, y, delta, **kw)
        u = np.ma.filled(cur["u"], np.nan).ravel()
        v = np.ma.filled(cur["v"], np.nan).ravel()
        frames.append(pd.DataFrame({"waktu_utc": times, "titik": name, "lon": lon, "lat": lat,
                                    "elevasi_m": h, "u_cm_s": u, "v_cm_s": v}))
        print(f"   {name}: amplitudo arus maks ~{np.nanmax(np.hypot(u, v)):.0f} cm/s")
    pd.concat(frames).to_csv(target, index=False)
    catat(kode="D2", dataset=f"Model pasut {MODEL}", produk_id=MODEL, versi=f"pyTMD {pyTMD.__version__}",
          variabel="elevasi, u, v (barotropik)", domain="titik: " + ", ".join(POINTS), periode=f"{start} s/d {end}",
          berkas=f"data/raw/D2_pasut/{target.name}", sumber="TPXO (OSU) / FES (AVISO) via pyTMD", catatan="interval 10 menit")


print("[pasut] model:", MODEL, "| folder:", MODEL_DIR)
jalankan("2020-03-01", "2020-03-31 23:50", "referensi_2020-03")
for d in EVENT_DATES:
    t = dt.datetime.fromisoformat(d)
    jalankan(t - dt.timedelta(days=3), t + dt.timedelta(days=3), f"kejadian_{d}")
print("Selesai pasut. Berkas di", OUT)
