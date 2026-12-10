"""Pencatat otomatis ke data_manifest.csv (produk, ID, versi, domain, periode, tanggal unduh)."""
import csv
import datetime
from config import MANIFEST

FIELDS = ["kode", "dataset", "produk_id", "versi", "variabel", "domain",
          "periode", "berkas", "sumber", "tanggal_unduh", "catatan"]


def versi_dari_nc(path):
    """Ambil atribut global yang memuat kata 'version'/'source' dari berkas NetCDF."""
    try:
        import xarray as xr
        with xr.open_dataset(path) as ds:
            keys = [k for k in ds.attrs if any(s in k.lower() for s in ("version", "source", "product"))]
            return "; ".join(f"{k}={ds.attrs[k]}" for k in keys)[:300]
    except Exception as e:  # noqa
        return ""


def catat(**row):
    row.setdefault("tanggal_unduh", datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    baru = not MANIFEST.exists()
    with open(MANIFEST, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if baru:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FIELDS})
