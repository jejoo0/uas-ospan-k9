# K9 · Gelombang internal Laut Sulawesi

UAS Oseanografi Pantai, FITB ITB, Kelompok 9: Izhano Lazaritof (12923006), Khrisna Dimas Erlangga (12923020), Gavra Abrar Puterardya T. (12923058), Ivanogari Febrian Klaudio S. (12923060).

## Arus kuat mendadak tanpa angin di Laut Sulawesi

Tugas Besar Oseanografi Pantai · Kasus 9 (tema B: gelombang internal)
Lokasi: Laut Sulawesi bagian barat, Celah Sibutu → lepas pantai Kalimantan Utara (118–121° BT; 2–5° LU)

**Dashboard:** `https://<username>.github.io/<nama-repo>/` (GitHub Pages, tanpa login).
Semua angka di dashboard dibaca dari berkas di `data/derived/`, yang dihasilkan oleh script di repositori ini.

## Hasil utama

| Hitungan | Hasil | Berkas |
|---|---|---|
| H1 kecepatan fase mode-1 dari N² | GLORYS 2,78 m/s; Argo 2,87 m/s (median, 63 profil); dua lapis 1,8 m/s | `c_mode1_glorys.csv`, `c_mode1_argo_*.csv`, `n2_profil_glorys.csv` |
| H2 jarak antarpaket ÷ periode pasut | 91,6 km ÷ M2 → **2,05 m/s** (2,0–2,3) | `sar_20261111_ringkasan.json`, `sar_20261111_garis_puncak.geojson` |
| H3 kemiringan karakteristik vs dasar | lereng selatan sill superkritis, α = γ/s ≈ 4–5,5 (M2) | `penampang_sibutu_kemiringan.csv` |
| H4 termoklin & w_E | isoterm 20 °C ≈ 130 m; w_E −0,40 m/hari (Feb) s/d +0,26 m/hari (Jul) | `termoklin_bulanan.csv`, `wE_bulanan.csv`, `wE_grid_bulanan.json` |
| H5 arus orbital | 0,6–1,7 m/s (lapisan atas) untuk η = 20–60 m | `arus_orbital.json` |
| Fase di sumber & waktu tiba | paket terbentuk ~3,6 jam setelah arus ke selatan maks di sill; tiba di anjungan ~32 jam kemudian (236 km) | `waktu_tiba_anjungan.json` |
| Arus pasut barotropik M2 | sill 54 cm/s; anjungan 1,3 cm/s | `konstanta_arus_pasut.csv` |
| Angin saat kejadian (ERA5) | 11 Nov 2026: rata-rata 3,6 m/s di anjungan, 4,5 m/s di lokasi paket | `era5_kejadian.json` |

Uji klaim “arus kuat mendadak = arus pasut biasa yang tidak tercatat di tabel pasut”: **benar sebagian**.
Ringkasan lengkap semua angka: `data/derived/ringkasan_hitungan.json`. Ringkasan teknis: `laporan/ringkasan_teknis_kelompok9.pdf`.

## Struktur

```
index.html                 dashboard (Leaflet + Chart.js), dibaca GitHub Pages dari root
data/derived/              data turunan kecil yang dibaca dashboard
data_manifest.csv          produk, ID, versi, domain, periode, tanggal unduh tiap dataset
config.py, manifest.py     domain, periode, titik analisis; pencatat manifest
01–07_*.py                 unduh data mentah (GLORYS, ERA5, Argo, batimetri, pasut, Sentinel-1, indeks iklim)
08_olah_sar.py             garis puncak paket gelombang internal dari citra Sentinel-1 (H2)
08b_puncak_sar_semua.py    garis puncak paket pada setiap tanggal citra yang memperlihatkan paket
09_overlay_sar.py          overlay peta untuk semua citra Sentinel-1 (pemilih tanggal di peta)
10_olah_hitungan.py        H1–H5, fase pasut di sumber, waktu tiba, bukti angin
*.bat                      pintasan Windows (instal, unduh, olah, lihat dashboard)
laporan/                   ringkasan teknis (PDF) dan tabel hasil (XLSX)
```

Data mentah (`data/raw/`, ±0,5 GB) tidak disimpan di repositori. Semuanya bisa diunduh ulang dengan script 01–07 (perlu akun Copernicus Marine dan CDS). Batimetri BATNAS+GEBCO 2026, citra SAR, dan ERA5 per jam saat kejadian diunduh manual; sumbernya tercatat di `data_manifest.csv`.

## Menjalankan ulang

```
python -m pip install -r requirements.txt
python -c "import copernicusmarine; copernicusmarine.login()"   # sekali
python 01_glorys.py ; python 02_era5.py ; python 03_argo.py ; python 05b_pasut_cmems.py ; python 06_sentinel1_cari.py ; python 07_indeks_iklim.py
python 08_olah_sar.py
python 08b_puncak_sar_semua.py
python 09_overlay_sar.py
python 10_olah_hitungan.py
python -m http.server 8000      # lalu buka http://localhost:8000
```

## Publikasi

1. Buat repositori **publik** di GitHub, unggah seluruh isi folder ini.
2. Settings → Pages → Source: *Deploy from a branch*, Branch `main`, folder `/ (root)`.
3. Versi final yang dinilai: tag `v1.0-final` (Releases → Draft a new release → tag `v1.0-final`).

## Yang diisi kelompok

- `data/derived/skenario_h8.json`: `{"judul": "...", "jawaban": "..."}` untuk skenario dari dosen pada H8.
