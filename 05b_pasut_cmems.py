"""D2 (jalur cadangan, tanpa AVISO/TPXO) - arus pasut barotropik dari CMEMS.
Dataset global analysis-forecast 'merged-uv' per jam memuat komponen arus pasut (utide, vtide).
Langkah:
  1) unduh utide/vtide per jam, 3 bulan (2024-01..03), seluruh domain (~80 MB)
     -> bisa juga untuk peta elips arus pasut di Celah Sibutu;
  2) analisis harmonik (UTide) di tiap titik POINTS -> tabel konstituen (M2, S2, K1, O1, ...);
  3) prediksi arus pasut tiap 10 menit untuk bulan referensi dan tiap EVENT_DATES
     (pasut bisa diprediksi ke tanggal kapan pun dari konstanta harmonik).
Syarat: sudah `copernicusmarine login` (sama dengan GLORYS).
"""
import datetime as dt
import numpy as np
import pandas as pd
import xarray as xr
import copernicusmarine
import utide
from config import RAW, LON_MIN, LON_MAX, LAT_MIN, LAT_MAX, DOMAIN_STR, POINTS, EVENT_DATES
from manifest import catat, versi_dari_nc

OUT = RAW / "D2_pasut"
OUT.mkdir(parents=True, exist_ok=True)
DATASET_ID = "cmems_mod_glo_phy_anfc_merged-uv_PT1H-i"
START, END = "2024-01-01T00:00:00", "2024-03-31T23:00:00"
FNAME = "cmems_arus_pasut_utide_vtide_2024Q1.nc"
nc = OUT / FNAME

# 1) Unduh
if not nc.exists():
    print("[unduh]", DATASET_ID)
    try:
        copernicusmarine.subset(
            dataset_id=DATASET_ID, variables=["utide", "vtide"],
            minimum_longitude=LON_MIN, maximum_longitude=LON_MAX,
            minimum_latitude=LAT_MIN, maximum_latitude=LAT_MAX,
            start_datetime=START, end_datetime=END,
            output_directory=str(OUT), output_filename=FNAME,
        )
    except Exception as e:
        raise SystemExit(f"[gagal] {e}\n-> cek ID/variabel: copernicusmarine describe --contains merged-uv")
    catat(kode="D2", dataset="CMEMS global analysis-forecast, komponen arus pasut",
          produk_id=f"GLOBAL_ANALYSISFORECAST_PHY_001_024 / {DATASET_ID}",
          versi=versi_dari_nc(nc) or "default terbaru saat unduh", variabel="utide,vtide (m/s, per jam)",
          domain=DOMAIN_STR, periode=f"{START} s/d {END}", berkas=f"data/raw/D2_pasut/{FNAME}",
          sumber="https://data.marine.copernicus.eu", catatan="pengganti TPXO/FES selama akun AVISO belum aktif")

# 2) Analisis harmonik per titik
ds = xr.open_dataset(nc).squeeze(drop=True)
t = pd.to_datetime(ds["time"].values)
coef_rows, models = [], {}
for name, (lon, lat) in POINTS.items():
    p = ds.sel(longitude=lon, latitude=lat, method="nearest")
    u, v = p["utide"].values.astype(float), p["vtide"].values.astype(float)
    if np.all(np.isnan(u)):
        print(f"   {name}: titik jatuh di darat/tanpa data, geser koordinatnya di config.py")
        continue
    c = utide.solve(t.to_pydatetime(), u, v, lat=lat, method="ols", conf_int="linear", verbose=False)
    models[name] = (c, lat, lon)
    for i, cn in enumerate(c.name):
        coef_rows.append({"titik": name, "lon": float(p.longitude), "lat": float(p.latitude), "konstituen": cn,
                          "frek_cph": c.aux.frq[i], "sumbu_mayor_m_s": c.Lsmaj[i], "sumbu_minor_m_s": c.Lsmin[i],
                          "inklinasi_deg": c.theta[i], "fase_g_deg": c.g[i]})
    m2 = list(c.name).index("M2") if "M2" in c.name else None
    k1 = list(c.name).index("K1") if "K1" in c.name else None
    print(f"   {name}: M2 mayor={c.Lsmaj[m2]*100:.0f} cm/s, K1 mayor={c.Lsmaj[k1]*100:.0f} cm/s" if m2 is not None and k1 is not None else f"   {name}: selesai")
coef_csv = OUT / "konstanta_harmonik_arus_pasut_cmems.csv"
pd.DataFrame(coef_rows).to_csv(coef_csv, index=False)
print("[ok]", coef_csv.name)


# 3) Prediksi 10 menit
def prediksi(start, end, label):
    tt = pd.date_range(start, end, freq="10min")
    frames = []
    for name, (c, lat, lon) in models.items():
        r = utide.reconstruct(tt.to_pydatetime(), c, verbose=False)
        frames.append(pd.DataFrame({"waktu_utc": tt, "titik": name, "lon": lon, "lat": lat,
                                    "u_m_s": r.u, "v_m_s": r.v, "kecepatan_m_s": np.hypot(r.u, r.v)}))
    f = OUT / f"prediksi_arus_pasut_cmems_{label}.csv"
    pd.concat(frames).to_csv(f, index=False)
    print("[ok]", f.name)


prediksi("2020-03-01", "2020-03-31 23:50", "referensi_2020-03")
for d in EVENT_DATES:
    t0 = dt.datetime.fromisoformat(d)
    prediksi(t0 - dt.timedelta(days=3), t0 + dt.timedelta(days=3), f"kejadian_{d}")
print("Selesai. Berkas di", OUT)
