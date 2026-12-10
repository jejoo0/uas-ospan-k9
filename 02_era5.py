"""D7 - ERA5 (Copernicus CDS).
Bulanan 2011-2020: u10, v10, msl -> curl tegangan angin -> w_E (hitungan 4).
Per jam di tanggal kejadian: angin + tinggi gelombang -> bukti angin/gelombang permukaan lemah.
Syarat: berkas C:\\Users\\<nama>\\.cdsapirc berisi
    url: https://cds.climate.copernicus.eu/api
    key: <Personal Access Token dari profil CDS>
dan lisensi ERA5 sudah di-accept di halaman dataset (tab Download, bagian bawah).
"""
import datetime as dt
import cdsapi
from config import RAW, LON_MIN, LON_MAX, LAT_MIN, LAT_MAX, DOMAIN_STR, YEAR_START, YEAR_END, EVENT_DATES
from manifest import catat

OUT = RAW / "D7_era5"
OUT.mkdir(parents=True, exist_ok=True)
AREA = [LAT_MAX, LON_MIN, LAT_MIN, LON_MAX]  # N, W, S, E
c = cdsapi.Client()


def ambil(dataset, req, fname, ket):
    target = OUT / fname
    if target.exists():
        print("[lewati] sudah ada:", fname)
        return
    print("[unduh]", dataset, fname)
    req.update({"area": AREA, "data_format": "netcdf", "download_format": "unarchived"})
    c.retrieve(dataset, req, str(target))
    catat(kode="D7", dataset="ERA5", produk_id=dataset, versi="ERA5 (CDS)", variabel=",".join(req["variable"]),
          domain=DOMAIN_STR, periode=ket, berkas=f"data/raw/D7_era5/{fname}",
          sumber="https://cds.climate.copernicus.eu", catatan="cdsapi")


years = [str(y) for y in range(YEAR_START, YEAR_END + 1)]
ambil("reanalysis-era5-single-levels-monthly-means", {
    "product_type": ["monthly_averaged_reanalysis"],
    "variable": ["10m_u_component_of_wind", "10m_v_component_of_wind", "mean_sea_level_pressure"],
    "year": years, "month": [f"{m:02d}" for m in range(1, 13)], "time": ["00:00"],
}, f"era5_bulanan_angin_{YEAR_START}_{YEAR_END}.nc", f"{YEAR_START}-{YEAR_END} bulanan")

for d in EVENT_DATES:
    t = dt.date.fromisoformat(d)
    hari = [t - dt.timedelta(days=1), t, t + dt.timedelta(days=1)]
    base = {"product_type": ["reanalysis"], "year": sorted({str(h.year) for h in hari}),
            "month": sorted({f"{h.month:02d}" for h in hari}), "day": sorted({f"{h.day:02d}" for h in hari}),
            "time": [f"{h:02d}:00" for h in range(24)]}
    ambil("reanalysis-era5-single-levels", dict(base, variable=["10m_u_component_of_wind", "10m_v_component_of_wind"]),
          f"era5_perjam_angin_{d}.nc", f"{d} +-1 hari per jam")
    ambil("reanalysis-era5-single-levels", dict(base, variable=["significant_height_of_combined_wind_waves_and_swell"]),
          f"era5_perjam_gelombang_{d}.nc", f"{d} +-1 hari per jam")

print("Selesai ERA5. Berkas di", OUT)
