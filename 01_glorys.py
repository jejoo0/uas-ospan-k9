"""D6 - CMEMS GLORYS12 (GLOBAL_MULTIYEAR_PHY_001_030).
Bulanan 2011-2020 seluruh kedalaman -> profil N2 klimatologi, termoklin musiman.
Harian sekitar tanggal kejadian (jika EVENT_DATES diisi) -> bukti model 1/12 deg harian
tidak memuat ledakan arus 10-30 menit.
Syarat: sudah menjalankan `copernicusmarine login` sekali.
"""
import datetime as dt
import copernicusmarine
from config import RAW, LON_MIN, LON_MAX, LAT_MIN, LAT_MAX, DOMAIN_STR, YEAR_START, YEAR_END, EVENT_DATES
from manifest import catat, versi_dari_nc

OUT = RAW / "D6_glorys"
OUT.mkdir(parents=True, exist_ok=True)
MONTHLY_ID = "cmems_mod_glo_phy_my_0.083deg_P1M-m"
DAILY_ID = "cmems_mod_glo_phy_my_0.083deg_P1D-m"
DAILY_ID_INTERIM = "cmems_mod_glo_phy_myint_0.083deg_P1D-m"  # untuk tanggal setelah ~2021


def unduh(dataset_id, start, end, fname, variables):
    target = OUT / fname
    if target.exists():
        print("[lewati] sudah ada:", fname)
        return target
    print("[unduh]", dataset_id, start, "->", end)
    copernicusmarine.subset(
        dataset_id=dataset_id, variables=variables,
        minimum_longitude=LON_MIN, maximum_longitude=LON_MAX,
        minimum_latitude=LAT_MIN, maximum_latitude=LAT_MAX,
        minimum_depth=0, maximum_depth=6000,
        start_datetime=start, end_datetime=end,
        output_directory=str(OUT), output_filename=fname,
    )
    catat(kode="D6", dataset="CMEMS GLORYS12 reanalysis", produk_id=f"GLOBAL_MULTIYEAR_PHY_001_030 / {dataset_id}",
          versi=versi_dari_nc(target) or "default terbaru saat unduh", variabel=",".join(variables),
          domain=DOMAIN_STR, periode=f"{start} s/d {end}", berkas=f"data/raw/D6_glorys/{fname}",
          sumber="https://data.marine.copernicus.eu", catatan="copernicusmarine.subset")
    return target


# 1) Bulanan per tahun (tiap berkas ~40-50 MB)
for y in range(YEAR_START, YEAR_END + 1):
    unduh(MONTHLY_ID, f"{y}-01-01T00:00:00", f"{y}-12-31T23:59:59",
          f"glorys_bulanan_{y}.nc", ["thetao", "so", "uo", "vo", "zos", "mlotst"])

# 2) Harian +-3 hari sekitar tiap tanggal kejadian
for d in EVENT_DATES:
    t = dt.date.fromisoformat(d)
    a, b = t - dt.timedelta(days=3), t + dt.timedelta(days=3)
    ds_id = DAILY_ID if t < dt.date(2021, 6, 1) else DAILY_ID_INTERIM
    try:
        unduh(ds_id, f"{a}T00:00:00", f"{b}T23:59:59", f"glorys_harian_{d}.nc", ["thetao", "so", "uo", "vo"])
    except Exception as e:
        print("[info] reanalisis belum mencakup", d, "-> pakai analysis-forecast harian (GLOBAL_ANALYSISFORECAST_PHY_001_024)")
        for ds_af, vars_af, tag in [("cmems_mod_glo_phy-cur_anfc_0.083deg_P1D-m", ["uo", "vo"], "arus"),
                                     ("cmems_mod_glo_phy-thetao_anfc_0.083deg_P1D-m", ["thetao"], "suhu"),
                                     ("cmems_mod_glo_phy-so_anfc_0.083deg_P1D-m", ["so"], "salinitas")]:
            try:
                unduh(ds_af, f"{a}T00:00:00", f"{b}T23:59:59", f"cmems_anfc_harian_{tag}_{d}.nc", vars_af)
            except Exception as e2:
                print("[gagal]", ds_af, str(e2)[:150])

print("Selesai GLORYS. Berkas di", OUT)
