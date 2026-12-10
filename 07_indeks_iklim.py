"""D10 - Indeks iklim (opsional): ONI (NOAA CPC) dan DMI (NOAA PSL). Tanpa login."""
import requests
from config import RAW
from manifest import catat

OUT = RAW / "D10_indeks"
OUT.mkdir(parents=True, exist_ok=True)
SRC = {
    "oni_cpc.txt": ("ONI (Nino3.4, ERSSTv5)", "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"),
    "dmi_psl.txt": ("DMI (HadISST)", "https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data"),
}
for fname, (nama, url) in SRC.items():
    try:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        (OUT / fname).write_bytes(r.content)
        catat(kode="D10", dataset=nama, produk_id=fname, versi="versi terbit saat unduh", variabel="indeks bulanan",
              domain="global", periode="seluruh rekaman", berkas=f"data/raw/D10_indeks/{fname}", sumber=url)
        print("[ok]", fname)
    except Exception as e:
        print("[gagal]", fname, e)
