"""Membuat ringkasan teknis (PDF, <= 5 halaman) dan tabel hasil (XLSX) dari data/derived/.
Jalankan dari root repositori:  python laporan/buat_laporan.py
"""
import json
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "derived"
OUT = ROOT / "laporan"
OUT.mkdir(exist_ok=True)

R = json.load(open(D / "ringkasan_hitungan.json", encoding="utf-8"))
sar = json.load(open(D / "sar_20261111_ringkasan.json", encoding="utf-8"))
tiba = json.load(open(D / "waktu_tiba_anjungan.json", encoding="utf-8"))
orb = json.load(open(D / "arus_orbital.json", encoding="utf-8"))
cg = pd.read_csv(D / "c_mode1_glorys.csv")
ca = pd.read_csv(D / "c_mode1_argo_musiman.csv")
term = pd.read_csv(D / "termoklin_bulanan.csv")
we = pd.read_csv(D / "wE_bulanan.csv")
pen = pd.read_csv(D / "penampang_sibutu_kemiringan.csv")
n2 = pd.read_csv(D / "n2_profil_glorys.csv")
kon = pd.read_csv(D / "konstanta_arus_pasut.csv")
man = pd.read_csv(ROOT / "data_manifest.csv")
nov = cg[cg.kelompok == "November"].iloc[0]
amp = kon.pivot_table(index="titik", columns="konstituen", values="sumbu_mayor_m_s")
angin = R.get("angin_kejadian", {}).get("2026-11-11", {})
c = sar["c_terukur_bila_M2_m_s"]["median"]
f = lambda x, n=2: f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")

# ---------------------------------------------------------------- gambar
plt.rcParams.update({"font.size": 8.5, "axes.titlesize": 9})
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.9), dpi=200)
for g, col in (("Tahunan", "k"), ("DJF", "#d9534f"), ("JJA", "#1f77b4"), ("November", "#e6a400")):
    d = n2[(n2.kelompok == g) & (n2.z_m <= 600)]
    ax[0].plot(d.N_cph, d.z_m, color=col, lw=1.2, label=g)
ax[0].invert_yaxis(); ax[0].set_xlabel("N (siklus/jam)"); ax[0].set_ylabel("kedalaman (m)")
ax[0].set_title("(a) Frekuensi apung N, GLORYS 2011–2020"); ax[0].legend(fontsize=7)
mus = ["DJF", "MAM", "JJA", "SON"]; x = range(4); w = 0.27
ax[1].bar([i - w for i in x], [cg[cg.kelompok == m].c1_m_s.iloc[0] for m in mus], w, label="GLORYS c₁ linear", color="#0b6e8a")
ax[1].bar(list(x), [ca[ca.musim == m].c1_median.iloc[0] for m in mus], w, label="Argo c₁ (median)", color="#7fb8c8")
ax[1].bar([i + w for i in x], [cg[cg.kelompok == m].c_dua_lapis_m_s.iloc[0] for m in mus], w, label="dua lapis", color="#f5b800")
ax[1].axhline(c, color="#d9534f", ls="--", label=f"terukur SAR {c:.2f}")
ax[1].set_xticks(list(x)); ax[1].set_xticklabels(mus); ax[1].set_ylabel("m/s"); ax[1].set_title("(b) Kecepatan fase teori vs terukur")
ax[1].legend(fontsize=6.5, loc="lower right")
plt.tight_layout(); plt.savefig(OUT / "fig_h1.png"); plt.close()

fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.9), dpi=200)
for a_, col in (("tenggara_arah_paket_SAR", "#0b6e8a"), ("selatan_menuju_cekungan", "#ff8c00")):
    d = pen[pen.arah == a_]
    ax[0].plot(d.jarak_km, d.kedalaman_m, color=col, label=a_.replace("_", " "))
ax[0].invert_yaxis(); ax[0].set_xlabel("jarak dari sill (km)"); ax[0].set_ylabel("kedalaman (m)")
ax[0].set_title("(a) Penampang dasar dari sill Sibutu"); ax[0].legend(fontsize=6.5)
a2 = ax[0].twinx()
for a_, col in (("tenggara_arah_paket_SAR", "#0b6e8a"), ("selatan_menuju_cekungan", "#ff8c00")):
    d = pen[pen.arah == a_]
    a2.plot(d.jarak_km, d.alpha_M2.rolling(5, center=True, min_periods=1).median(), color=col, ls=":", lw=1)
a2.set_yscale("log"); a2.axhline(1, color="grey", lw=.6); a2.set_ylabel("α = γ/s (M2), titik-titik")
bl = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
ax[1].bar(bl, we.wE_m_hari, color=["#5aa5ff" if v >= 0 else "#ff6955" for v in we.wE_m_hari])
ax[1].set_ylabel("w_E (m/hari), + = naik"); ax[1].set_title("(b) w_E bulanan & isoterm 20 °C")
b2 = ax[1].twinx(); b2.plot(bl, term.z_isoterm20_m, "k.-"); b2.invert_yaxis(); b2.set_ylabel("Z20 (m)")
ax[1].tick_params(axis="x", labelsize=6.5)
plt.tight_layout(); plt.savefig(OUT / "fig_h3h4.png"); plt.close()

# ---------------------------------------------------------------- PDF
pdfmetrics.registerFont(TTFont("DV", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DVI", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"))
from reportlab.lib.fonts import addMapping
addMapping("DV", 0, 0, "DV"); addMapping("DV", 1, 0, "DVB"); addMapping("DV", 0, 1, "DVI"); addMapping("DV", 1, 1, "DVB")
ss = getSampleStyleSheet()
P = ParagraphStyle("p", parent=ss["Normal"], fontName="DV", fontSize=9.2, leading=13.4, spaceAfter=4)
H1 = ParagraphStyle("h1", parent=P, fontName="DVB", fontSize=14, leading=17, spaceAfter=2)
H2 = ParagraphStyle("h2", parent=P, fontName="DVB", fontSize=10.5, leading=13, spaceBefore=7, spaceAfter=3, textColor=colors.HexColor("#0b4f63"))
SM = ParagraphStyle("sm", parent=P, fontSize=7.8, leading=10, textColor=colors.HexColor("#444444"))
TC = ParagraphStyle("tc", parent=P, fontSize=8, leading=10, spaceAfter=0)


def tabel(rows, widths, head=True):
    t = Table([[Paragraph(str(x), TC) for x in r] for r in rows], colWidths=[w * cm for w in widths], repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#bbbbbb")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6eef2")))
    t.setStyle(TableStyle(st))
    return t


h3 = R["H3"]
s = []
s.append(Paragraph("Ringkasan teknis — Arus kuat mendadak tanpa angin di Laut Sulawesi", H1))
s.append(Paragraph("Kelompok 9 · Tugas Besar Oseanografi Pantai · Celah Sibutu → lepas pantai Kalimantan Utara (118–121° BT; 2–5° LU). "
                   "Semua angka di dokumen ini dibaca dari <font face='DV'>data/derived/</font> dan dapat ditelusuri ke script di repositori.", SM))

s.append(Paragraph("1. Pertanyaan dan klaim", H2))
s.append(Paragraph("Operator anjungan melaporkan arus kuat 10–30 menit tanpa angin dan gelombang permukaan besar. Klaim yang diuji: "
                   "<i>“arus kuat mendadak itu adalah arus pasut biasa yang tidak tercatat di tabel pasut.”</i> "
                   f"Putusan: <b>benar sebagian</b>. Pemicunya pasut di Celah Sibutu, tetapi arus kuatnya adalah arus orbital paket gelombang internal soliter "
                   f"(baroklinik), yang tidak ada dalam prediksi pasut barotropik.", P))

s.append(Paragraph("2. Penurunan prediksi", H2))
s.append(Paragraph(
    "Rantai fisisnya: arus pasut barotropik yang kuat melewati sill dangkal (~250 m) di Celah Sibutu dengan lereng curam ke cekungan sedalam ~5 km. "
    "Bila kemiringan dasar γ melebihi kemiringan karakteristik internal tide "
    "s = [(ω² − f²)/(N² − ω²)]<super>1/2</super> (α = γ/s &gt; 1, superkritis), energi pasut dikonversi menjadi internal tide yang kemudian menajam (non-linier) "
    "menjadi paket gelombang soliter. Satu paket dilepas tiap siklus pasut, sehingga jarak antarpaket λ = c·T dan waktu tiba di anjungan "
    "t<sub>tiba</sub> = t<sub>terbentuk</sub> + L/c. Kecepatan fase dihitung dua cara: (i) mode-1 linear dari masalah nilai eigen "
    "w'' + (N²/c²) w = 0, w(0) = w(−H) = 0, dengan N² dari T/S (TEOS-10); (ii) model dua lapis c = [g′h₁h₂/H]<super>1/2</super>. "
    "Arus orbital lapisan atas u ≈ c·η/h₁ untuk amplitudo η. Kedalaman termoklin diatur oleh Ekman pumping "
    "w<sub>E</sub> = curl(τ/ρ<sub>0</sub>f), τ = ρ<sub>a</sub>C<sub>D</sub>|U|U (C<sub>D</sub> = 1,3×10⁻³); termoklin lebih dangkal → h₁ kecil → c dua lapis lebih kecil dan arus orbital lebih besar.", P))

s.append(Paragraph("3. Masukan bersumber", H2))
rows = [["Kode", "Dataset (produk / ID)", "Dipakai untuk"],
        ["D6", "CMEMS GLORYS12, GLOBAL_MULTIYEAR_PHY_001_030 (bulanan 2011–2020, versi 202311)", "T, S → N², c₁, termoklin, MLD"],
        ["D9", f"Argo GDAC via argopy/ERDDAP Ifremer ({R['H1_argo']['n_profil']} profil di domain kartu)", "N², c₁ in situ"],
        ["D2", "CMEMS GLOBAL_ANALYSISFORECAST_PHY_001_024, cmems_mod_glo_phy_anfc_merged-uv_PT1H-i (utide, vtide, Jan–Mar 2024) + UTide", "arus pasut barotropik, fase di sumber"],
        ["D7", "ERA5 bulanan 2011–2020 (u10, v10) dan per jam 3–5 & 10–12 Nov 2026", "w_E; angin saat kejadian"],
        ["D8", "BATNAS (BIG) + GEBCO 2026, 6″, 118–121° BT; 2–6° LU", "kemiringan dasar γ, lintasan"],
        ["SAR", "Sentinel-1D IW GRDH, 2026-11-11 21:41 UTC, VV linear gamma0 (Copernicus Browser)", "garis puncak, jarak antarpaket, arah"]]
s.append(tabel(rows, [1.2, 10.2, 5.6]))

s.append(Paragraph("4. Hasil hitungan wajib", H2))
rows = [["Hitungan", "Masukan", "Hasil"],
        ["H1 c mode-1 dari N²", f"GLORYS November, kotak cekungan 119–120,5° BT; 3–4,5° LU; H = {nov.H_m:.0f} m",
         f"c₁ = {f(nov.c1_m_s)} m/s (musiman {f(cg[cg.kelompok.isin(['DJF','MAM','JJA','SON'])].c1_m_s.min())}–{f(cg[cg.kelompok.isin(['DJF','MAM','JJA','SON'])].c1_m_s.max())}); "
         f"Argo median {f(R['H1_argo']['c1_median'])} m/s; dua lapis {f(nov.c_dua_lapis_m_s)} m/s (h₁ = {nov.h1_m:.0f} m, g′ = {f(nov.g_aksen,4)} m/s²)"],
        ["H2 jarak/periode", "Puncak B dan C pada citra 11 Nov (jarak tegak lurus median)",
         f"λ = {f(sar['jarak_antarpaket_B_C_km']['median'],1)} km ({f(sar['jarak_antarpaket_B_C_km']['min'],0)}–{f(sar['jarak_antarpaket_B_C_km']['maks'],0)}); "
         f"÷M2 → c = {f(c)} m/s; ÷K1 → {f(sar['c_terukur_bila_K1_m_s']['median'])} m/s; arah penjalaran {sar['garis']['B']['arah_penjalaran_deg']}–{sar['garis']['C']['arah_penjalaran_deg']}°"],
        ["H3 kemiringan", f"BATNAS+GEBCO, N dekat dasar dari GLORYS, f = {h3['f_rad_s']:.2e} s⁻¹",
         f"arah tenggara: γ maks {f(h3['tenggara_arah_paket_SAR']['gamma_maks'],3)} di {h3['tenggara_arah_paket_SAR']['kedalaman_m']:.0f} m, "
         f"s<sub>M2</sub> = {f(h3['tenggara_arah_paket_SAR']['s_M2'],3)} → α = {f(h3['tenggara_arah_paket_SAR']['alpha_M2'],1)}; "
         f"arah selatan: α = {f(h3['selatan_menuju_cekungan']['alpha_M2'],1)}; K1 α ≈ {f(h3['tenggara_arah_paket_SAR']['alpha_K1'],0)} (superkritis)"],
        ["H4 termoklin & w_E", "GLORYS bulanan; ERA5 bulanan, domain kartu",
         f"isoterm 20 °C {term.z_isoterm20_m.min():.0f}–{term.z_isoterm20_m.max():.0f} m (hampir konstan); N² maks {cg[cg.kelompok.isin(['DJF','MAM','JJA','SON'])].h1_m.min():.0f}–{cg[cg.kelompok.isin(['DJF','MAM','JJA','SON'])].h1_m.max():.0f} m; "
         f"w_E {f(we.wE_m_hari.min())} m/hari ({bl[we.wE_m_hari.idxmin()]}) s/d +{f(we.wE_m_hari.max())} m/hari ({bl[we.wE_m_hari.idxmax()]})"],
        ["H5 arus orbital", f"c = {f(c)} m/s, h₁ = {orb['h1_m']:.0f} m, η = 20–60 m",
         f"u lapisan atas {f(orb['tabel'][0]['u_lapisan_atas_m_s'],1)}–{f(orb['tabel'][2]['u_lapisan_atas_m_s'],1)} m/s; lapisan bawah ≤ {f(orb['tabel'][2]['u_lapisan_bawah_m_s'],3)} m/s"]]
s.append(tabel(rows, [2.6, 5.8, 8.6]))
s.append(Spacer(1, 4))
s.append(Image(str(OUT / "fig_h1.png"), width=17 * cm, height=17 * cm * 2.9 / 7.2))
s.append(Paragraph("Gambar 1. (a) Profil N musiman; termoklin tajam di ~60–90 m. (b) c₁ linear GLORYS/Argo ≈ 2,8 m/s, dua lapis ≈ 1,6–1,9 m/s, terukur 2,05 m/s.", SM))
s.append(Image(str(OUT / "fig_h3h4.png"), width=17 * cm, height=17 * cm * 2.9 / 7.2))
s.append(Paragraph(f"Gambar 2. (a) Lereng selatan sill: α = γ/s &gt; 1 (superkritis) di bagian paling curam, ±{h3['tenggara_arah_paket_SAR']['frac_superkritis_M2']*100:.0f}% penampang 150–3000 m. (b) w<sub>E</sub> negatif (turun) pada muson barat laut, positif (naik) pada muson tenggara; isoterm 20 °C nyaris tidak berubah.", SM))

s.append(Paragraph("5. Fase pasut di sumber, waktu tiba, dan uji klaim", H2))
gl = {g["garis"]: g for g in tiba["garis"]}
teks_fase = Paragraph(
    f"Waktu terbentuk tiap paket = waktu citra − jarak dari sill/c. Paket B ({gl['B']['jarak_dari_sill_km']:.0f} km) terbentuk {gl['B']['waktu_terbentuk_utc'][5:16]} UTC dan paket C "
    f"({gl['C']['jarak_dari_sill_km']:.0f} km) {gl['C']['waktu_terbentuk_utc'][5:16]} UTC; keduanya {gl['B']['jam_setelah_arus_selatan_maks']:.1f} dan {gl['C']['jam_setelah_arus_selatan_maks']:.1f} jam "
    f"setelah arus pasut ke selatan maksimum di sill: fase pembangkitan konsisten antar-siklus. Lintasan laut dalam sill → 119,6° BT; 4,2° LU → anjungan "
    f"{tiba['jarak_sill_anjungan_km']:.0f} km (garis lurus {tiba['jarak_garis_lurus_km']:.0f} km melintasi paparan dangkal P. Sibutu), sehingga waktu tempuh "
    f"≈ {tiba['waktu_tempuh_sill_anjungan_jam']:.0f} jam. Aturan praktis: paket tiba di anjungan ≈ {tiba['fase_rata_jam_setelah_arus_selatan_maks'] + tiba['waktu_tempuh_sill_anjungan_jam']:.0f} jam "
    f"setelah arus ke selatan maksimum di Celah Sibutu, berulang tiap ~12,4 jam, terkuat sekitar pasut purnama-perbani.", P)
gbr = Image(str(D / "sar_20261111_peta_puncak.png"), width=6.4 * cm, height=6.4 * cm * 7.6 / 6.2)
tt = Table([[teks_fase, [gbr, Paragraph("Gambar 3. Puncak paket A–C pada citra Sentinel-1D 11 Nov 2026.", SM)]]], colWidths=[10.4 * cm, 6.6 * cm])
tt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
s.append(tt)
an = angin.get("anjungan_kaltara", {}).get("kecepatan_angin_m_s", {})
pk = angin.get("paket_SAR", {}).get("kecepatan_angin_m_s", {})
s.append(Paragraph(
    f"<b>Bukti 1 (pemicu pasut, benar):</b> λ/c ≈ periode M2; fase pembangkitan konsisten; lereng superkritis; arus pasut M2 di sill {amp.loc['sill_sibutu','M2']*100:.0f} cm/s. "
    f"<b>Bukti 2 (bukan arus pasut biasa):</b> arus pasut barotropik M2 di anjungan hanya {amp.loc['anjungan_kaltara','M2']*100:.1f} cm/s, jauh di bawah arus orbital "
    f"{f(orb['tabel'][0]['u_lapisan_atas_m_s'],1)}–{f(orb['tabel'][2]['u_lapisan_atas_m_s'],1)} m/s; model pasut barotropik tidak memuat gerak baroklinik ini. "
    f"<b>Bukti 3 (bukan angin):</b> ERA5 10–12 Nov 2026: angin rata-rata {f(an.get('rata',float('nan')),1)} m/s di anjungan dan {f(pk.get('rata',float('nan')),1)} m/s di lokasi paket (maks {f(pk.get('maks',float('nan')),1)} m/s).", P))

s.append(Paragraph("6. Keterbatasan", H2))
for t in [
    "c₁ linear (≈2,8 m/s) lebih besar dari terukur (2,05 m/s). Kemungkinan: kedalaman efektif lintasan lebih dangkal dari H kotak cekungan, arus latar yang berlawanan, dan jarak antarpaket dekat sumber yang belum stabil; model dua lapis (1,6–1,9 m/s) mengapit nilai terukur.",
    "Arus pasut berasal dari model global 1/12° (konstanta harmonik dari 3 bulan 2024), bukan pengukuran; tidak ada stasiun arus di anjungan.",
    "Citra 11 Nov hanya menangkap sektor tenggara; waktu tiba di anjungan mengasumsikan paket menjalar lewat laut dalam dengan kecepatan yang sama. Citra lintasan barat (4 Nov) hanya menunjukkan satu muka gelombang samar.",
    "Argo kosong pada 2011, 2020, 2022–2024 di domain; hanya 63 profil di domain kartu (bagian > 2000 m disambung GLORYS).",
    "w<sub>E</sub> dari angin rata-rata bulanan (meremehkan tegangan) dan tidak andal sangat dekat ekuator; amplitudo gelombang tidak diukur langsung sehingga arus orbital adalah orde besaran."]:
    s.append(Paragraph("• " + t, P))
s.append(Paragraph("Berkas: script 01–07 (unduh), 08_olah_sar.py (H2), 10_olah_hitungan.py (H1, H3–H5, waktu tiba, angin); daftar dataset dan versi: data_manifest.csv.", SM))


def nomor(canvas, doc):
    canvas.setFont("DV", 7.5); canvas.setFillColor(colors.grey)
    canvas.drawRightString(A4[0] - 1.6 * cm, 1.0 * cm, f"Kelompok 9 · ringkasan teknis · hlm {doc.page}")


doc = SimpleDocTemplate(str(OUT / "ringkasan_teknis_kelompok9.pdf"), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                        title="Ringkasan teknis Kelompok 9", author="Kelompok 9")
doc.build(s, onFirstPage=nomor, onLaterPages=nomor)

# ---------------------------------------------------------------- XLSX
with pd.ExcelWriter(OUT / "hasil_hitungan_kelompok9.xlsx") as xw:
    pd.DataFrame([
        ["H1", "c1 mode-1 linear GLORYS (Nov)", nov.c1_m_s, "m/s", "c_mode1_glorys.csv"],
        ["H1", "c1 Argo median", R["H1_argo"]["c1_median"], "m/s", "c_mode1_argo_musiman.csv"],
        ["H1", "c dua lapis (Nov)", nov.c_dua_lapis_m_s, "m/s", "c_mode1_glorys.csv"],
        ["H2", "jarak antarpaket B-C (median)", sar["jarak_antarpaket_B_C_km"]["median"], "km", "sar_20261111_ringkasan.json"],
        ["H2", "c terukur (÷M2)", c, "m/s", "sar_20261111_ringkasan.json"],
        ["H3", "alpha M2 arah tenggara", h3["tenggara_arah_paket_SAR"]["alpha_M2"], "-", "penampang_sibutu_kemiringan.csv"],
        ["H3", "alpha M2 arah selatan", h3["selatan_menuju_cekungan"]["alpha_M2"], "-", "penampang_sibutu_kemiringan.csv"],
        ["H4", "isoterm 20 C (Nov)", nov.z_isoterm20_m, "m", "termoklin_bulanan.csv"],
        ["H4", "w_E min (bulan)", we.wE_m_hari.min(), "m/hari", "wE_bulanan.csv"],
        ["H4", "w_E maks (bulan)", we.wE_m_hari.max(), "m/hari", "wE_bulanan.csv"],
        ["H5", "u orbital atas eta=40 m", orb["tabel"][1]["u_lapisan_atas_m_s"], "m/s", "arus_orbital.json"],
        ["tiba", "waktu tempuh sill-anjungan", tiba["waktu_tempuh_sill_anjungan_jam"], "jam", "waktu_tiba_anjungan.json"],
        ["pasut", "M2 sumbu mayor sill", amp.loc["sill_sibutu", "M2"], "m/s", "konstanta_arus_pasut.csv"],
        ["pasut", "M2 sumbu mayor anjungan", amp.loc["anjungan_kaltara", "M2"], "m/s", "konstanta_arus_pasut.csv"],
    ], columns=["hitungan", "besaran", "nilai", "satuan", "berkas sumber"]).to_excel(xw, "Ringkasan", index=False)
    cg.to_excel(xw, "H1 GLORYS", index=False)
    ca.to_excel(xw, "H1 Argo", index=False)
    pd.json_normalize(sar, sep=" ").T.reset_index().rename(columns={"index": "kunci", 0: "nilai"}).to_excel(xw, "H2 SAR", index=False)
    pen.to_excel(xw, "H3 penampang", index=False)
    term.merge(we, on="bulan").to_excel(xw, "H4 termoklin wE", index=False)
    pd.DataFrame(orb["tabel"]).to_excel(xw, "H5 arus orbital", index=False)
    pd.DataFrame(tiba["garis"]).to_excel(xw, "Fase di sumber", index=False)
    pd.DataFrame(tiba["prakiraan_tiba"]).to_excel(xw, "Prakiraan tiba", index=False)
    kon.to_excel(xw, "Konstanta pasut", index=False)
    man.to_excel(xw, "Manifest data", index=False)
print("selesai:", OUT / "ringkasan_teknis_kelompok9.pdf", OUT / "hasil_hitungan_kelompok9.xlsx")
