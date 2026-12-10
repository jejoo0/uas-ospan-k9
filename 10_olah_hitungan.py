"""Olah data mentah -> angka & berkas turunan untuk dashboard (data/derived/).

Hitungan wajib kasus 9 (slide 11):
  H1  kecepatan fase gelombang internal mode-1 dari profil N2 (GLORYS + Argo)
  H2  jarak antarpaket di citra / periode pasut  (dari sar_20261111_ringkasan.json)
  H3  kemiringan karakteristik internal tide vs kemiringan dasar di Celah Sibutu
  H4  kedalaman termoklin musiman dan w_E dari curl angin (GLORYS + ERA5)
  H5  orde besaran arus orbital gelombang internal dari amplitudo wajar
  +   fase pasut di sumber saat paket terbentuk & perkiraan waktu tiba di anjungan
  +   bukti angin/gelombang permukaan saat kejadian (ERA5 per jam), arus pasut di anjungan

Setiap bagian berdiri sendiri: kalau satu gagal, bagian lain tetap jalan.
Jalankan: python 10_olah_hitungan.py   (atau klik 10_olah_hitungan.bat)
"""
import json
import math
import traceback
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from config import RAW, DERIVED, POINTS

DERIVED.mkdir(parents=True, exist_ok=True)
G = 9.81
OMEGA = 7.2921e-5
T_M2 = 12.4206012 * 3600.0
T_K1 = 23.9344696 * 3600.0
W_M2 = 2 * math.pi / T_M2
W_K1 = 2 * math.pi / T_K1
SILL = POINTS["sill_sibutu"]
ANJ = POINTS["anjungan_kaltara"]
BASIN_BOX = dict(lon=(119.0, 120.5), lat=(3.0, 4.5))   # cekungan dalam, lintasan paket
CARD_BOX = dict(lon=(118.0, 121.0), lat=(2.0, 5.0))    # domain kartu
MUSIM = {"DJF": [12, 1, 2], "MAM": [3, 4, 5], "JJA": [6, 7, 8], "SON": [9, 10, 11]}
RINGKASAN = {}


def simpan_json(obj, nama):
    with open(DERIVED / nama, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False, default=float)
    print("   ->", nama)


def jarak_km(p, q):
    lon1, lat1, lon2, lat2 = map(math.radians, (p[0], p[1], q[0], q[1]))
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def bagian(judul):
    def deco(fn):
        def run():
            print(f"\n=== {judul} ===")
            try:
                fn()
            except Exception:
                print("[gagal]", judul)
                traceback.print_exc()
        return run
    return deco


# ----------------------------------------------------------------------------- GLORYS
def buka_glorys():
    files = sorted((RAW / "D6_glorys").glob("glorys_bulanan_*.nc"))
    if not files:
        raise FileNotFoundError("berkas GLORYS bulanan tidak ada")
    ds = xr.concat([xr.open_dataset(f) for f in files], dim="time")
    return ds


def profil_N2(T, S, z, lon, lat, potensial=True):
    """T (potential temp, degC), S (practical salinity), z (m, positif ke bawah) -> N2 di titik tengah."""
    import gsw
    p = gsw.p_from_z(-z, lat)
    SA = gsw.SA_from_SP(S, p, lon, lat)
    CT = gsw.CT_from_pt(SA, T) if potensial else gsw.CT_from_t(SA, T, p)
    N2, p_mid = gsw.Nsquared(SA, CT, p, lat)
    z_mid = -gsw.z_from_p(p_mid, lat)
    return np.asarray(N2), np.asarray(z_mid)


def kecepatan_mode(z_mid, N2, H, n_mode=2, dz=10.0):
    """Masalah nilai eigen w'' + N2/c2 w = 0, w(0)=w(-H)=0 (rigid lid). Kembalikan c mode 1..n (m/s)."""
    from scipy.linalg import eigh
    ok = np.isfinite(N2) & np.isfinite(z_mid)
    zz, nn = z_mid[ok], N2[ok]
    zg = np.arange(dz, H, dz)
    n2 = np.interp(zg, zz, nn, left=nn[0], right=nn[-1])
    n2 = np.clip(n2, 1e-9, None)
    n = len(zg)
    A = (np.diag(np.full(n, 2.0)) - np.diag(np.ones(n - 1), 1) - np.diag(np.ones(n - 1), -1)) / dz**2
    lam = eigh(A, np.diag(n2), eigvals_only=True, subset_by_index=[0, n_mode - 1])
    return [float(1 / math.sqrt(l)) for l in lam]


def kedalaman_termoklin(z, T):
    """Kedalaman gradien suhu maksimum dan isoterm 20 degC."""
    T = np.asarray(T, float)
    ok = np.isfinite(T)
    z, T = np.asarray(z)[ok], T[ok]
    dT = -np.gradient(T, z)
    sel = z < 400
    z_grad = float(z[sel][np.argmax(dT[sel])]) if sel.sum() > 3 else float("nan")
    z20 = float(np.interp(20.0, T[::-1], z[::-1])) if T.min() < 20 < T.max() else float("nan")
    return z_grad, z20


@bagian("H1 + H4a: N2, kecepatan fase mode-1, termoklin musiman (GLORYS)")
def h1_glorys():
    ds = buka_glorys()
    box = ds.sel(longitude=slice(*BASIN_BOX["lon"]), latitude=slice(*BASIN_BOX["lat"]))
    T = box["thetao"].mean(["latitude", "longitude"], skipna=True)
    S = box["so"].mean(["latitude", "longitude"], skipna=True)
    z = ds["depth"].values
    lon0, lat0 = np.mean(BASIN_BOX["lon"]), np.mean(BASIN_BOX["lat"])
    # kedalaman dasar: lapisan terdalam yang masih berisi data di rata-rata kotak
    H = float(z[np.where(np.isfinite(T.isel(time=0).values))[0].max()])
    baris, prof = [], []
    kelompok = {"Tahunan": list(range(1, 13)), **MUSIM, "November": [11]}
    bulan = T["time"].dt.month
    for nama, bl in kelompok.items():
        Tm = T.where(bulan.isin(bl), drop=True).mean("time").values
        Sm = S.where(bulan.isin(bl), drop=True).mean("time").values
        N2, zm = profil_N2(Tm, Sm, z, lon0, lat0)
        c = kecepatan_mode(zm, N2, H)
        zg, z20 = kedalaman_termoklin(z, Tm)
        i = np.nanargmax(N2)
        # pendekatan dua lapis: h1 = kedalaman N2 maks, g' dari beda densitas atas/bawah
        import gsw
        p = gsw.p_from_z(-z, lat0)
        SA = gsw.SA_from_SP(Sm, p, lon0, lat0)
        CT = gsw.CT_from_pt(SA, Tm)
        rho = gsw.rho(SA, CT, 0)
        h1 = float(zm[i])
        up = np.isfinite(rho) & (z < h1)
        lo = np.isfinite(rho) & (z > h1) & (z < 1000)
        gprime = G * (np.nanmean(rho[lo]) - np.nanmean(rho[up])) / 1025.0
        c2l = math.sqrt(gprime * h1 * (H - h1) / H)
        baris.append(dict(kelompok=nama, sumber="GLORYS12 bulanan 2011-2020, rata-rata kotak cekungan",
                          H_m=round(H), c1_m_s=round(c[0], 3), c2_m_s=round(c[1], 3),
                          c_dua_lapis_m_s=round(c2l, 3), h1_m=round(h1, 1), g_aksen=round(gprime, 4),
                          z_N2maks_m=round(h1, 1), N_maks_cph=round(math.sqrt(max(N2[i], 0)) * 3600 / (2 * math.pi), 2),
                          z_gradT_maks_m=round(zg, 1), z_isoterm20_m=round(z20, 1)))
        for zz, nn in zip(zm, N2):
            if zz <= 1500 and np.isfinite(nn):
                prof.append(dict(kelompok=nama, sumber="GLORYS", z_m=round(float(zz), 1), N2_s2=float(nn),
                                 N_cph=round(math.sqrt(max(nn, 0)) * 3600 / (2 * math.pi), 3)))
        print(f"   {nama}: c1={c[0]:.2f} m/s, c2={c[1]:.2f} m/s, dua-lapis={c2l:.2f}, termoklin(N2 maks)={h1:.0f} m, Z20={z20:.0f} m")
    pd.DataFrame(baris).to_csv(DERIVED / "c_mode1_glorys.csv", index=False)
    pd.DataFrame(prof).to_csv(DERIVED / "n2_profil_glorys.csv", index=False)
    print("   -> c_mode1_glorys.csv, n2_profil_glorys.csv")
    RINGKASAN["H1_glorys"] = {b["kelompok"]: b for b in baris}

    # H4a: siklus bulanan termoklin (Z20, gradien maks) & MLD rata-rata domain kartu
    card = ds.sel(longitude=slice(*CARD_BOX["lon"]), latitude=slice(*CARD_BOX["lat"]))
    Tc = card["thetao"].mean(["latitude", "longitude"], skipna=True)
    mld = card["mlotst"].mean(["latitude", "longitude"], skipna=True) if "mlotst" in card else None
    rows = []
    for m in range(1, 13):
        Tm = Tc.where(Tc["time"].dt.month == m, drop=True)
        z20s = [kedalaman_termoklin(z, Tm.isel(time=k).values)[1] for k in range(Tm.sizes["time"])]
        zg = kedalaman_termoklin(z, Tm.mean("time").values)[0]
        r = dict(bulan=m, z_isoterm20_m=round(float(np.nanmean(z20s)), 1), z20_std_m=round(float(np.nanstd(z20s)), 1),
                 z_gradT_maks_m=round(zg, 1))
        if mld is not None:
            r["mld_m"] = round(float(mld.where(mld["time"].dt.month == m, drop=True).mean()), 1)
        rows.append(r)
    pd.DataFrame(rows).to_csv(DERIVED / "termoklin_bulanan.csv", index=False)
    print("   -> termoklin_bulanan.csv")
    RINGKASAN["H4_termoklin"] = rows


@bagian("H1b: N2 dan c mode-1 dari Argo (0-2000 dbar, bagian dalam disambung GLORYS)")
def h1_argo():
    files = sorted((RAW / "D9_argo").glob("argo_*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    for c in ("PRES_QC", "TEMP_QC", "PSAL_QC"):
        if c in df:
            df = df[df[c].isin([1, 2])]
    df["TIME"] = pd.to_datetime(df["TIME"])
    df["prof"] = df["PLATFORM_NUMBER"].astype(str) + "_" + df["CYCLE_NUMBER"].astype(str)
    # hanya profil di cekungan dalam (bujur/lintang domain kartu, kedalaman > 2000 m via GLORYS)
    df = df[(df.LONGITUDE.between(*CARD_BOX["lon"])) & (df.LATITUDE.between(*CARD_BOX["lat"]))]
    zstd = np.arange(5, 2001, 5.0)
    gl = buka_glorys()
    gbox = gl.sel(longitude=slice(*BASIN_BOX["lon"]), latitude=slice(*BASIN_BOX["lat"]))
    zg = gl["depth"].values
    Tg_all = gbox["thetao"].mean(["latitude", "longitude"], skipna=True)
    Sg_all = gbox["so"].mean(["latitude", "longitude"], skipna=True)
    H = float(zg[np.where(np.isfinite(Tg_all.isel(time=0).values))[0].max()])
    import gsw
    rows, prof_rows = [], []
    for pid, g in df.groupby("prof"):
        g = g.sort_values("PRES")
        if g.PRES.max() < 1000 or g.PRES.min() > 20 or len(g) < 30:
            continue
        lon0, lat0, t0 = g.LONGITUDE.mean(), g.LATITUDE.mean(), g.TIME.iloc[0]
        z = -gsw.z_from_p(g.PRES.values, lat0)
        zmax = min(z.max(), 2000)
        zz = zstd[zstd <= zmax]
        T = np.interp(zz, z, g.TEMP.values)
        S = np.interp(zz, z, g.PSAL.values)
        # sambung bagian dalam dari klimatologi GLORYS bulan yang sama
        m = t0.month
        Tg = Tg_all.where(Tg_all["time"].dt.month == m, drop=True).mean("time").values
        Sg = Sg_all.where(Sg_all["time"].dt.month == m, drop=True).mean("time").values
        okg = np.isfinite(Tg) & (zg > zz.max())
        zf = np.concatenate([zz, zg[okg]])
        # Argo = suhu in situ; konversi ke potensial agar seragam
        p = gsw.p_from_z(-zz, lat0)
        Tpot = gsw.pt0_from_t(gsw.SA_from_SP(S, p, lon0, lat0), T, p)
        Tf = np.concatenate([Tpot, Tg[okg]])
        Sf = np.concatenate([S, Sg[okg]])
        N2, zm = profil_N2(Tf, Sf, zf, lon0, lat0)
        c = kecepatan_mode(zm, N2, H)
        zgr, z20 = kedalaman_termoklin(zz, Tpot)
        musim = [k for k, v in MUSIM.items() if m in v][0]
        rows.append(dict(profil=pid, waktu=str(t0), bulan=m, musim=musim, lon=round(lon0, 3), lat=round(lat0, 3),
                         c1_m_s=round(c[0], 3), z_N2maks_m=round(float(zm[np.nanargmax(N2[zm < 1000])]), 1),
                         z_isoterm20_m=round(z20, 1)))
    out = pd.DataFrame(rows)
    out.to_csv(DERIVED / "c_mode1_argo_per_profil.csv", index=False)
    ringk = out.groupby("musim").agg(n_profil=("c1_m_s", "size"), c1_median=("c1_m_s", "median"),
                                     c1_p10=("c1_m_s", lambda x: x.quantile(.1)), c1_p90=("c1_m_s", lambda x: x.quantile(.9)),
                                     z20_median=("z_isoterm20_m", "median")).reset_index()
    ringk.to_csv(DERIVED / "c_mode1_argo_musiman.csv", index=False)
    print(ringk.to_string(index=False))
    print(f"   {len(out)} profil Argo dipakai -> c_mode1_argo_per_profil.csv, c_mode1_argo_musiman.csv")
    RINGKASAN["H1_argo"] = dict(n_profil=int(len(out)), c1_median=float(out.c1_m_s.median()),
                                c1_p10=float(out.c1_m_s.quantile(.1)), c1_p90=float(out.c1_m_s.quantile(.9)),
                                per_musim=ringk.to_dict("records"))


# ----------------------------------------------------------------------------- batimetri
def baca_batimetri():
    import tifffile
    f = sorted((RAW / "D8_batimetri").glob("*.tif*"))[0]
    with tifffile.TiffFile(f) as tf:
        pg = tf.pages[0]
        a = pg.asarray().astype(float)
        sx, sy = pg.tags["ModelPixelScaleTag"].value[:2]
        tp = pg.tags["ModelTiepointTag"].value
        nod = pg.tags["GDAL_NODATA"].value if "GDAL_NODATA" in pg.tags else None
    if nod is not None:
        a[a == float(nod)] = np.nan
    x0, y0 = tp[3], tp[4]
    lon = x0 + (np.arange(a.shape[1]) + 0.5) * sx
    lat = y0 - (np.arange(a.shape[0]) + 0.5) * sy
    return a, lon, lat, f.name


@bagian("H3: kemiringan karakteristik internal tide vs kemiringan dasar di Celah Sibutu")
def h3():
    z, lon, lat, nama = baca_batimetri()
    # penampang dari sill ke arah penjalaran paket (SAR: ~145 deg) dan ke arah anjungan
    ds = buka_glorys()
    pt = ds.sel(longitude=SILL[0], latitude=SILL[1] - 0.3, method="nearest")  # lereng selatan sill
    zg = ds["depth"].values
    Tm = pt["thetao"].mean("time").values
    Sm = pt["so"].mean("time").values
    ok = np.isfinite(Tm)
    N2, zm = profil_N2(Tm[ok], Sm[ok], zg[ok], SILL[0], SILL[1] - 0.3)
    f = 2 * OMEGA * math.sin(math.radians(SILL[1]))
    hasil = {}
    # catatan: garis lurus sill->anjungan (227 deg) melintasi paparan dangkal P. Sibutu, jadi dipakai arah selatan
    for arah_nama, brg in (("tenggara_arah_paket_SAR", 145.0), ("selatan_menuju_cekungan", 180.0)):
        rows = []
        for km in np.arange(0, 80.1, 1.0):
            dlat = km / 111.0 * math.cos(math.radians(brg))
            dlon = km / 111.0 * math.sin(math.radians(brg)) / math.cos(math.radians(SILL[1]))
            lo_, la_ = SILL[0] + dlon, SILL[1] + dlat
            i = int(np.argmin(abs(lat - la_)))
            j = int(np.argmin(abs(lon - lo_)))
            rows.append(dict(jarak_km=float(km), lon=lo_, lat=la_, kedalaman_m=float(-z[i, j])))
        pr = pd.DataFrame(rows)
        pr["kedalaman_m"] = pr["kedalaman_m"].rolling(3, center=True, min_periods=1).mean()
        pr["gamma"] = np.gradient(pr["kedalaman_m"], pr["jarak_km"] * 1000).__abs__()
        Nb = np.sqrt(np.clip(np.interp(pr["kedalaman_m"], zm, N2), 1e-10, None))
        pr["N_dasar_rad_s"] = Nb
        for nm, w in (("M2", W_M2), ("K1", W_K1)):
            s = np.sqrt(np.clip((w**2 - f**2) / (Nb**2 - w**2), 0, None))
            pr[f"s_{nm}"] = s
            pr[f"alpha_{nm}"] = pr["gamma"] / s
        pr["arah"] = arah_nama
        hasil[arah_nama] = pr
        crit = pr[(pr.kedalaman_m > 150) & (pr.kedalaman_m < 3000)]
        j = crit["gamma"].idxmax()
        print(f"   {arah_nama}: kemiringan dasar maks={crit.gamma.max():.3f} di {crit.loc[j,'jarak_km']:.0f} km "
              f"(kedalaman {crit.loc[j,'kedalaman_m']:.0f} m); s_M2={crit.loc[j,'s_M2']:.3f}, alpha_M2={crit.loc[j,'alpha_M2']:.1f}; "
              f"s_K1={crit.loc[j,'s_K1']:.3f}, alpha_K1={crit.loc[j,'alpha_K1']:.1f}")
        RINGKASAN.setdefault("H3", {})[arah_nama] = dict(
            gamma_maks=float(crit.gamma.max()), jarak_km=float(crit.loc[j, "jarak_km"]), kedalaman_m=float(crit.loc[j, "kedalaman_m"]),
            s_M2=float(crit.loc[j, "s_M2"]), alpha_M2=float(crit.loc[j, "alpha_M2"]),
            s_K1=float(crit.loc[j, "s_K1"]), alpha_K1=float(crit.loc[j, "alpha_K1"]),
            gamma_median_150_3000m=float(crit.gamma.median()), frac_superkritis_M2=float((crit.alpha_M2 > 1).mean()))
    pd.concat(hasil.values()).round(5).to_csv(DERIVED / "penampang_sibutu_kemiringan.csv", index=False)
    RINGKASAN["H3"]["f_rad_s"] = f
    RINGKASAN["H3"]["sumber_batimetri"] = nama
    print("   -> penampang_sibutu_kemiringan.csv")

    # PNG batimetri untuk peta dashboard
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import colors
    st = max(1, z.shape[1] // 900)
    zz = z[::st, ::st]
    norm = colors.Normalize(vmin=-5500, vmax=0)
    rgba = (matplotlib.colormaps["Blues_r"](norm(zz)) * 255).astype(np.uint8)
    rgba[..., 3] = np.where(np.isfinite(zz) & (zz < 0), 200, 0)
    from PIL import Image
    Image.fromarray(rgba).save(DERIVED / "batimetri.png", optimize=True)
    dlon, dlat = lon[1] - lon[0], lat[0] - lat[1]
    simpan_json({"bounds_latlon": [[float(lat[-1] - dlat / 2), float(lon[0] - dlon / 2)],
                                   [float(lat[0] + dlat / 2), float(lon[-1] + dlon / 2)]],
                 "vmin_m": -5500, "vmax_m": 0, "colormap": "Blues_r", "sumber": nama}, "batimetri_bounds.json")


# ----------------------------------------------------------------------------- ERA5
def buka_era5(pola):
    f = sorted((RAW / "D7_era5").glob(pola))
    if not f:
        raise FileNotFoundError(pola)
    ds = xr.open_dataset(f[0])
    if "valid_time" in ds.dims or "valid_time" in ds.coords:
        ds = ds.rename({"valid_time": "time"})
    return ds.sortby("latitude")


@bagian("H4b: w_E (Ekman pumping) dari curl tegangan angin ERA5")
def h4_we():
    ds = buka_era5("era5_bulanan_angin_*.nc")
    u, v = ds["u10"], ds["v10"]
    U = np.sqrt(u**2 + v**2)
    rho_a, cd = 1.22, 1.3e-3
    tx, ty = rho_a * cd * U * u, rho_a * cd * U * v
    lat = ds["latitude"].values
    lon = ds["longitude"].values
    R = 6371e3
    dy = np.deg2rad(np.gradient(lat)) * R
    dx = np.deg2rad(np.gradient(lon))[None, :] * R * np.cos(np.deg2rad(lat))[:, None]
    f = 2 * OMEGA * np.sin(np.deg2rad(lat))[:, None]
    rho_w = 1025.0
    we = []
    for k in range(ds.sizes["time"]):
        X = (tx.isel(time=k).values / f)
        Y = (ty.isel(time=k).values / f)
        curl = np.gradient(Y, axis=1) / dx - np.gradient(X, axis=0) / dy[:, None]
        we.append(curl / rho_w)
    we = np.array(we) * 86400.0  # m/hari, positif = upwelling
    t = pd.to_datetime(ds["time"].values)
    m = t.month
    clim = np.array([np.nanmean(we[m == k], axis=0) for k in range(1, 13)])
    # rata-rata domain kartu
    sel_lat = (lat >= CARD_BOX["lat"][0]) & (lat <= CARD_BOX["lat"][1])
    sel_lon = (lon >= CARD_BOX["lon"][0]) & (lon <= CARD_BOX["lon"][1])
    rows = []
    for k in range(12):
        box = clim[k][np.ix_(sel_lat, sel_lon)]
        tm = np.sqrt(tx**2 + ty**2).isel(time=(m == k + 1)).mean("time").values[np.ix_(sel_lat, sel_lon)]
        uu = float(u.isel(time=(m == k + 1)).mean().values)
        vv = float(v.isel(time=(m == k + 1)).mean().values)
        rows.append(dict(bulan=k + 1, wE_m_hari=round(float(np.nanmean(box)), 4), wE_m_bulan=round(float(np.nanmean(box)) * 30, 2),
                         tau_N_m2=round(float(np.nanmean(tm)), 4), u10_m_s=round(uu, 2), v10_m_s=round(vv, 2)))
    pd.DataFrame(rows).to_csv(DERIVED / "wE_bulanan.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))
    # grid per bulan untuk peta (pemilih waktu); buang baris dekat ekuator (f -> 0)
    grid = {"lon": [round(float(x), 3) for x in lon[sel_lon]], "lat": [round(float(y), 3) for y in lat[sel_lat]],
            "satuan": "m/hari (positif = upwelling)", "bulan": {}}
    for k in range(12):
        box = clim[k][np.ix_(sel_lat, sel_lon)]
        grid["bulan"][str(k + 1)] = [[None if not np.isfinite(x) else round(float(x), 4) for x in r] for r in box]
    simpan_json(grid, "wE_grid_bulanan.json")
    RINGKASAN["H4_wE"] = rows
    print("   -> wE_bulanan.csv")


@bagian("Bukti angin & gelombang permukaan saat kejadian (ERA5 per jam)")
def angin_kejadian():
    from config import EVENT_DATES
    # baca SEMUA berkas ERA5 harian/per jam di folder D7_era5 (nama bebas), kecuali klimatologi bulanan
    seri = {"angin": [], "gelombang": []}
    for f in sorted((RAW / "D7_era5").glob("*.nc")):
        if "bulanan" in f.name:
            continue
        try:
            ds = xr.open_dataset(f)
        except Exception as e:
            print("   lewati", f.name, e)
            continue
        ren = {k: "time" for k in ("valid_time", "date") if k in ds.dims or k in ds.coords}
        ds = ds.rename(ren).sortby("latitude")
        if ds["time"].dtype.kind not in "M":
            ds["time"] = pd.to_datetime(ds["time"].values.astype(str))
        for dim in [d_ for d_ in ds.dims if d_ not in ("time", "latitude", "longitude")]:
            ds = ds.isel({dim: 0})
        if "u10" in ds and "v10" in ds:
            seri["angin"].append(ds[["u10", "v10"]])
        if "swh" in ds:
            seri["gelombang"].append(ds[["swh"]])
        print("   baca", f.name, "->", [v for v in ds.data_vars], str(pd.to_datetime(ds["time"].values[0]))[:16],
              "s/d", str(pd.to_datetime(ds["time"].values[-1]))[:16])
    gab = {k: xr.concat(v, "time").sortby("time") for k, v in seri.items() if v}
    # klimatologi November untuk pembanding
    clim = None
    try:
        mon = buka_era5("era5_bulanan_angin_*.nc")
        nov = mon.where(pd.to_datetime(mon["time"].values).month == 11, drop=True)
        clim = nov
    except Exception:
        pass
    out = {}
    for d in EVENT_DATES:
        t0 = pd.Timestamp(d)
        rec = {}
        for jenis, ds in gab.items():
            w = ds.sel(time=slice(t0 - pd.Timedelta(days=1), t0 + pd.Timedelta(days=2) - pd.Timedelta(seconds=1)))
            if w.sizes["time"] == 0:
                continue
            for nama, (lo_, la_) in (("sill_sibutu", SILL), ("anjungan_kaltara", ANJ), ("paket_SAR", (120.0, 3.8))):
                p = w.sel(longitude=lo_, latitude=la_, method="nearest")
                t = pd.to_datetime(p["time"].values)
                if jenis == "angin":
                    val = np.sqrt(p["u10"] ** 2 + p["v10"] ** 2).values
                    key = "kecepatan_angin_m_s"
                else:
                    val = p["swh"].values
                    key = "Hs_m"
                r = dict(waktu=[str(x) for x in t], nilai=[None if not np.isfinite(x) else round(float(x), 2) for x in val],
                         maks=float(np.nanmax(val)), rata=float(np.nanmean(val)))
                if jenis == "angin" and clim is not None:
                    pc = clim.sel(longitude=lo_, latitude=la_, method="nearest")
                    r["klimatologi_nov_vektor_rata_m_s"] = float(np.sqrt(pc["u10"].mean() ** 2 + pc["v10"].mean() ** 2))
                rec.setdefault(nama, {})[key] = r
        if rec:
            out[d] = rec
            for nama, r in rec.items():
                s = ", ".join(f"{k}: rata {v['rata']:.1f}, maks {v['maks']:.1f}" for k, v in r.items())
                print(f"   {d} {nama}: {s}")
    if out:
        simpan_json(out, "era5_kejadian.json")
        RINGKASAN["angin_kejadian"] = {d: {n: {k: dict(rata=v["rata"], maks=v["maks"]) for k, v in r.items()} for n, r in rr.items()} for d, rr in out.items()}
    else:
        print("   (berkas ERA5 harian/per jam belum ada di data/raw/D7_era5)")


# ----------------------------------------------------------------------------- pasut & waktu tiba
@bagian("Pasut: arus pasut barotropik di titik-titik, fase di sumber, waktu tiba di anjungan")
def pasut_dan_tiba():
    k = pd.read_csv(RAW / "D2_pasut" / "konstanta_harmonik_arus_pasut_cmems.csv")
    tab = k[k.konstituen.isin(["M2", "S2", "K1", "O1", "N2", "K2", "P1"])].copy()
    tab.to_csv(DERIVED / "konstanta_arus_pasut.csv", index=False)
    amp = tab.pivot_table(index="titik", columns="konstituen", values="sumbu_mayor_m_s")
    print(amp.round(3).to_string())
    RINGKASAN["arus_pasut_mayor_m_s"] = amp.round(4).to_dict("index")

    # deret waktu referensi + residu + spektrum untuk stasiun virtual
    ref = sorted((RAW / "D2_pasut").glob("prediksi_arus_pasut_cmems_referensi_*.csv"))
    if ref:
        r = pd.read_csv(ref[0], parse_dates=["waktu_utc"])
        r.to_csv(DERIVED / "deret_arus_pasut_referensi.csv", index=False)
    # data mentah per jam (model) di sill -> mentah, harmonik, residu, spektrum
    nc = RAW / "D2_pasut" / "cmems_arus_pasut_utide_vtide_2024Q1.nc"
    if nc.exists():
        ds = xr.open_dataset(nc).squeeze(drop=True)
        rows, spek = [], {}
        for nama in ("sill_sibutu", "lereng_selatan_sibutu", "anjungan_kaltara"):
            lo_, la_ = POINTS[nama]
            p = ds.sel(longitude=lo_, latitude=la_, method="nearest")
            t = pd.to_datetime(p["time"].values)
            u, v = p["utide"].values.astype(float), p["vtide"].values.astype(float)
            if np.all(np.isnan(u)):
                continue
            import utide
            c = utide.solve(t.to_pydatetime(), u, v, lat=la_, method="ols", conf_int="none", verbose=False)
            rc = utide.reconstruct(t.to_pydatetime(), c, verbose=False)
            for i in range(len(t)):
                rows.append(dict(waktu_utc=t[i], titik=nama, u_mentah=u[i], v_mentah=v[i], u_harmonik=rc.u[i], v_harmonik=rc.v[i],
                                 u_residu=u[i] - rc.u[i], v_residu=v[i] - rc.v[i]))
            sp = np.abs(np.fft.rfft(np.nan_to_num(u - np.nanmean(u)))) ** 2 + np.abs(np.fft.rfft(np.nan_to_num(v - np.nanmean(v)))) ** 2
            fr = np.fft.rfftfreq(len(u), d=1.0)  # siklus per jam
            spek[nama] = dict(frek_cph=[round(float(x), 5) for x in fr[1:]], daya=[float(x) for x in sp[1:]])
        dd = pd.DataFrame(rows)
        dd.round(4).to_csv(DERIVED / "deret_arus_pasut_mentah_harmonik_residu.csv", index=False)
        simpan_json(spek, "spektrum_arus_pasut.json")
        # lag-korelasi arus sejajar sumbu (komponen v) sill vs lereng selatan
        try:
            a = dd[dd.titik == "sill_sibutu"].set_index("waktu_utc")["v_mentah"]
            b = dd[dd.titik == "lereng_selatan_sibutu"].set_index("waktu_utc")["v_mentah"]
            lags = list(range(-12, 13))
            cor = [float(a.corr(b.shift(L))) for L in lags]
            simpan_json(dict(lag_jam=lags, korelasi=cor, keterangan="v sill vs v lereng selatan (b digeser L jam)"), "lagkorelasi_sill_lereng.json")
        except Exception:
            pass

    # fase pasut di sumber saat paket terbentuk (dari citra SAR) & waktu tiba
    sar = json.load(open(DERIVED / "sar_20261111_ringkasan.json", encoding="utf-8"))
    gj = json.load(open(DERIVED / "sar_20261111_garis_puncak.geojson", encoding="utf-8"))
    t_obs = pd.Timestamp("2026-11-11 21:41")
    c_obs = sar["c_terukur_bila_M2_m_s"]["median"]
    ev = sorted((RAW / "D2_pasut").glob("prediksi_arus_pasut_cmems_kejadian_2026-11-11.csv"))
    pr = pd.read_csv(ev[0], parse_dates=["waktu_utc"]) if ev else None
    sill_ts = pr[pr.titik == "sill_sibutu"].set_index("waktu_utc") if pr is not None else None
    garis = []
    for f_ in gj["features"]:
        co = np.array(f_["geometry"]["coordinates"])
        dmin = min(jarak_km(SILL, q) for q in co)
        tgen = t_obs - pd.Timedelta(seconds=dmin * 1000 / c_obs)
        rec = dict(garis=f_["properties"]["garis"], jarak_dari_sill_km=round(dmin, 1), waktu_terbentuk_utc=str(tgen.round("min")))
        if sill_ts is not None:
            ii = int(np.argmin(np.abs((sill_ts.index - tgen).total_seconds())))
            u_, v_ = float(sill_ts.u_m_s.iloc[ii]), float(sill_ts.v_m_s.iloc[ii])
            rec.update(u_sill_m_s=round(u_, 3), v_sill_m_s=round(v_, 3), kecepatan_sill_m_s=round(math.hypot(u_, v_), 3),
                       arah_arus_sill_deg=round(math.degrees(math.atan2(u_, v_)) % 360))
            # posisi fase: jam sejak arus ke selatan (v<0) maksimum terdekat sebelumnya
            win = sill_ts[(sill_ts.index <= tgen) & (sill_ts.index > tgen - pd.Timedelta(hours=13))]
            if len(win):
                tmax = win["v_m_s"].idxmin()
                rec["jam_setelah_arus_selatan_maks"] = round((tgen - tmax).total_seconds() / 3600, 1)
        garis.append(rec)
        print("  ", rec)
    # lintasan laut dalam (garis lurus melintasi paparan dangkal P. Sibutu): sill -> (119.6E, 4.2N) -> anjungan
    WP = (119.60, 4.20)
    d_lurus = jarak_km(SILL, ANJ)
    d_anj = jarak_km(SILL, WP) + jarak_km(WP, ANJ)
    fase = [g["jam_setelah_arus_selatan_maks"] for g in garis if "jam_setelah_arus_selatan_maks" in g and g["garis"] in ("B", "C")]
    fase_ref = float(np.mean(fase)) if fase else 0.0
    tiba = []
    if sill_ts is not None:
        v = sill_ts["v_m_s"]
        # puncak arus ke selatan (minimum v lokal) dalam rentang prediksi
        mins = v[(v.shift(1) > v) & (v.shift(-1) > v) & (v < -0.1)]
        for t_pk, val in mins.items():
            t_gen = t_pk + pd.Timedelta(hours=fase_ref)
            for c_ in (c_obs,):
                t_arr = t_gen + pd.Timedelta(seconds=d_anj * 1000 / c_)
                tiba.append(dict(puncak_arus_selatan_sill_utc=str(t_pk), v_puncak_m_s=round(float(val), 3),
                                 paket_terbentuk_utc=str(t_gen.round("min")), perkiraan_tiba_anjungan_utc=str(t_arr.round("min")),
                                 perkiraan_tiba_anjungan_wita=str((t_arr + pd.Timedelta(hours=8)).round("min"))))
    out = dict(waktu_citra_utc=str(t_obs), c_terukur_m_s=c_obs, jarak_sill_anjungan_km=round(d_anj, 1),
               jarak_garis_lurus_km=round(d_lurus, 1), titik_belok_lintasan=list(WP),
               waktu_tempuh_sill_anjungan_jam=round(d_anj * 1000 / c_obs / 3600, 1), garis=garis,
               fase_rata_jam_setelah_arus_selatan_maks=round(fase_ref, 1), prakiraan_tiba=tiba,
               asumsi="Paket menjalar dari sill ke anjungan dengan kecepatan terukur (SAR) lewat laut dalam (sill -> 119.6E 4.2N -> anjungan, kedalaman min ~200 m), karena garis lurus melintasi paparan dangkal P. Sibutu; sektor barat daya tidak teramati langsung pada citra 2026-11-11.")
    simpan_json(out, "waktu_tiba_anjungan.json")
    RINGKASAN["waktu_tiba"] = {k: v for k, v in out.items() if k != "prakiraan_tiba"}


@bagian("H5: orde besaran arus orbital gelombang internal")
def h5():
    g = RINGKASAN.get("H1_glorys", {}).get("November") or RINGKASAN.get("H1_glorys", {}).get("Tahunan")
    c = json.load(open(DERIVED / "sar_20261111_ringkasan.json", encoding="utf-8"))["c_terukur_bila_M2_m_s"]["median"]
    h1 = g["h1_m"] if g else 100.0
    H = g["H_m"] if g else 4000.0
    rows = []
    for eta in (20, 40, 60, 80):
        # dua lapis: u_atas ~ c * eta / h1 ; u_bawah ~ c * eta / (H - h1)
        rows.append(dict(amplitudo_m=eta, u_lapisan_atas_m_s=round(c * eta / h1, 2), u_lapisan_bawah_m_s=round(c * eta / (H - h1), 3)))
    out = dict(c_m_s=c, h1_m=h1, H_m=H, rumus="u ≈ c·η/h1 (lapisan atas), u ≈ c·η/(H−h1) (lapisan bawah), model dua lapis",
               tabel=rows)
    simpan_json(out, "arus_orbital.json")
    print(pd.DataFrame(rows).to_string(index=False))
    RINGKASAN["H5"] = out


def main():
    for fn in (h1_glorys, h1_argo, h3, h4_we, angin_kejadian, pasut_dan_tiba, h5):
        fn()
    try:
        sar = json.load(open(DERIVED / "sar_20261111_ringkasan.json", encoding="utf-8"))
        RINGKASAN["H2"] = dict(jarak_antarpaket_km=sar["jarak_antarpaket_B_C_km"], c_terukur_M2_m_s=sar["c_terukur_bila_M2_m_s"],
                               c_terukur_K1_m_s=sar["c_terukur_bila_K1_m_s"])
    except Exception:
        pass
    RINGKASAN["dibuat"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    simpan_json(RINGKASAN, "ringkasan_hitungan.json")
    print("\nSELESAI. Semua angka ada di data/derived/ringkasan_hitungan.json")


if __name__ == "__main__":
    main()
