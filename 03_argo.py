"""D9 - Profil T/S Argo via argopy (server ERDDAP Ifremer, tanpa login).
Dipakai untuk N2 -> kecepatan fase mode-1, N dekat sill, kedalaman termoklin.
Diunduh per tahun agar tidak timeout. World Ocean Database (CTD) diunduh manual (lihat README).
"""
# Pakai penyimpan sertifikat Windows (memperbaiki SSL CERTIFICATE_VERIFY_FAILED ke erddap.ifremer.fr)
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    print("[info] paket truststore belum ada: python -m pip install truststore")
import argopy
from argopy import DataFetcher
from config import RAW, LON_MIN, LON_MAX, LAT_MIN, LAT_MAX, DOMAIN_STR, YEAR_START
from manifest import catat

OUT = RAW / "D9_argo"
OUT.mkdir(parents=True, exist_ok=True)
try:
    argopy.set_options(api_timeout=300)
except Exception:
    pass

for y in range(YEAR_START, 2026):
    csv = OUT / f"argo_{y}.csv"
    if csv.exists():
        print("[lewati] sudah ada:", csv.name)
        continue
    box = [LON_MIN, LON_MAX, LAT_MIN, LAT_MAX, 0, 2000, f"{y}-01-01", f"{y + 1}-01-01"]
    print("[unduh] Argo", y)
    try:
        f = DataFetcher(src="erddap", mode="standard").region(box)
        df = f.to_dataframe()
    except Exception as e:
        print("   tidak ada data / gagal:", str(e)[:150])
        continue
    df.to_csv(csv, index=False)
    try:
        f.to_xarray().to_netcdf(OUT / f"argo_{y}.nc")
    except Exception as e:
        print("   (NetCDF tidak tersimpan, CSV tetap ada):", str(e)[:100])
    n_prof = df["CYCLE_NUMBER"].astype(str).str.cat(df["PLATFORM_NUMBER"].astype(str)).nunique() if "CYCLE_NUMBER" in df else "?"
    print(f"   {len(df)} titik, ~{n_prof} profil")
    catat(kode="D9", dataset="Argo GDAC (QC standar)", produk_id="argopy DataFetcher src=erddap", versi=f"argopy {argopy.__version__}",
          variabel="TEMP,PSAL,PRES", domain=DOMAIN_STR, periode=str(y), berkas=f"data/raw/D9_argo/{csv.name}",
          sumber="https://erddap.ifremer.fr", catatan=f"{len(df)} titik, ~{n_prof} profil, 0-2000 dbar")

print("Selesai Argo. Berkas di", OUT)
