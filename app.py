# ==============================================================
# RISKOVA AI - Dashboard AI untuk Analisis Keuangan, Pajak,
# Risiko, dan Prediksi (Pemerintah Daerah & Swasta)
#
# Cara menjalankan di komputer :  streamlit run app.py
# Kunci API Groq               :  isi GROQ_API_KEY di Streamlit Secrets
#                                 (atau ketik di menu Pengaturan)
#
# Fitur tambahan: format Rp & titik ribuan, riwayat chat, perbandingan
# antar daerah/perusahaan (panel kanan), deteksi keanehan data.
#
# Prinsip: semua ANGKA dihitung oleh rumus di file ini.
# AI (Groq) hanya menjelaskan angka yang sudah dihitung.
# ==============================================================
import datetime as dt
import io
import json
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="RISKOVA AI", page_icon="🛡️", layout="wide",
                   initial_sidebar_state="expanded")

# ---------------------------- WARNA ----------------------------
NAVY, BIRU, BIRU_MUDA = "#14274E", "#2F5FD0", "#6E98F0"
HIJAU, KUNING, MERAH, ABU = "#1F9D74", "#F2B632", "#E5534B", "#5B6B8C"

st.markdown(f"""
<style>
.stApp {{ background:#EEF3FB; }}
header[data-testid="stHeader"] {{ background:transparent; }}
.block-container {{ padding-top:1.4rem; padding-bottom:2rem; max-width:1500px; }}
h1,h2,h3,h4, p, label, li {{ color:{NAVY}; }}

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"] {{ background:{NAVY}; }}
section[data-testid="stSidebar"] * {{ color:#DCE6F9; }}
section[data-testid="stSidebar"] div[role="radiogroup"] {{ gap:4px; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{
  padding:10px 14px; border-radius:10px; width:100%; cursor:pointer; margin:0; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child:not(:only-child),
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child {{ display:none; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{ background:rgba(255,255,255,.08); }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{ background:#E6EEFC; }}
div[data-testid="stMultiSelect"] span[data-tag], span[data-baseweb="tag"] {{
  background:#DDE7FB !important; border-radius:999px !important; }}
div[data-testid="stMultiSelect"] span[data-tag] *, span[data-baseweb="tag"] * {{
  color:{BIRU} !important; fill:{BIRU} !important; font-weight:700; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) * {{
  color:{NAVY}; font-weight:700; }}
.rk-logo {{ display:flex; gap:10px; align-items:center; margin:4px 0 22px 4px; }}
.rk-logo .nm {{ font-size:20px; font-weight:800; color:#fff; line-height:1.1; }}
.rk-logo .sb {{ font-size:12px; color:#AEBEDF; }}

/* ---------- Kartu ---------- */
div[data-testid="stVerticalBlockBorderWrapper"],
div[data-testid="stVerticalBlock"][class*="st-key-kartu"],
div[class*="st-key-kartu"] {{
  background:#fff; border-radius:16px !important; border:1px solid #DDE5F3 !important; }}
div[class*="st-key-kartu"] {{ padding:18px 20px; }}
div[class*="st-key-kartubiru"] {{ background:#E4ECFC; border-color:#C9D8F6 !important; }}
.rk-title {{ font-size:17px; font-weight:800; color:{NAVY}; margin-bottom:4px; }}
.rk-sub {{ font-size:12.5px; color:{ABU}; }}
.rk-big {{ font-size:24px; font-weight:800; color:{NAVY}; line-height:1.2; }}
.rk-tag {{ font-style:italic; color:{ABU}; font-size:14px; }}
.rk-user {{ font-weight:700; color:{NAVY}; text-align:right; font-size:14px; }}
.rk-bubble {{ background:#DDE7FB; border:1px solid #C9D8F6; border-radius:12px;
  padding:13px 16px; color:{NAVY}; font-size:14.5px; margin-bottom:6px; }}
.rk-pill {{ display:inline-block; padding:3px 14px; border-radius:999px; font-weight:700; font-size:13px; }}
.rk-row {{ display:flex; justify-content:space-between; padding:5px 0; font-size:14px; color:{NAVY}; }}
.rk-row b {{ color:{NAVY}; }}
.rk-center {{ text-align:center; }}

/* ---------- Tombol ---------- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
  background:{NAVY}; color:#fff; border:0; border-radius:10px; font-weight:700; }}
.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {{
  background:#1E3A73; color:#fff; }}
.stButton > button p, .stDownloadButton > button p, .stFormSubmitButton > button p {{ color:#fff; }}
div[data-testid="stForm"] {{ background:#fff; border-radius:14px; border:1px solid #DDE5F3; }}
</style>
""", unsafe_allow_html=True)

# ------------------------ DAFTAR TETAP -------------------------
SEKTOR = ["Pemerintah Daerah", "Swasta"]
MENU = ["Beranda", "Chat AI", "Analisis Risiko", "Analisis Pajak",
        "Analisis Keuangan", "Data & Grafik", "Perbandingan", "Deteksi Anomali",
        "Laporan", "Pengaturan"]
PAJAK_PILIHAN = {
    "Pemerintah Daerah": ["Pajak Hotel", "Pajak Restoran", "Pajak Hiburan", "Pajak Parkir",
                          "Pajak Reklame", "PBB-P2", "BPHTB"],
    "Swasta": ["PPh Badan", "PPN", "PPh 21", "PPh 22", "PPh 23", "PPh Final", "PBB"],
}
PAJAK_AWAL = {
    "Pemerintah Daerah": ["Pajak Hotel", "Pajak Restoran", "Pajak Hiburan"],
    "Swasta": ["PPh Badan", "PPN"],
}
KOLOM_KEU = {
    "Pemerintah Daerah": ["Tahun", "PAD_Target", "PAD_Realisasi", "Pendapatan_Transfer",
                          "Total_Pendapatan", "Belanja_Anggaran", "Belanja_Realisasi",
                          "Belanja_Operasi", "Belanja_Modal"],
    "Swasta": ["Tahun", "Aset_Lancar", "Persediaan", "Piutang", "Total_Aset", "Utang_Lancar",
               "Total_Utang", "Ekuitas", "Penjualan", "HPP", "Laba_Bersih"],
}
KOLOM_PAJAK = ["Tahun", "Jenis_Pajak", "Golongan", "Dasar_Pengenaan", "Target", "Realisasi"]
KOLOM_PAJAK_OPSIONAL = ["WP_Terdaftar", "WP_Patuh"]
KOLOM_TARIF = ["Jenis_Pajak", "Golongan", "Tarif_Persen", "Batas_Maks_Persen",
               "Sumber_Aturan", "Berlaku_Mulai"]
KATEGORI_RISIKO = ["Keuangan", "Kepatuhan", "Operasional", "Indikasi Fraud"]
MODEL_GROQ = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
CATATAN_AI = ("Hasil ini adalah alat bantu, bukan pengganti audit, konsultasi pajak, "
              "atau penilaian profesional.")


# ---------------------- FORMAT ANGKA ---------------------------
def ada(x):
    return x is not None and not (isinstance(x, float) and np.isnan(x))


def angka(x, d=2):
    if not ada(x):
        return "–"
    return f"{x:,.{d}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def pct(x, d=1):
    return "–" if not ada(x) else angka(x, d) + "%"


def rp(x):
    if not ada(x):
        return "–"
    a = abs(x)
    if a >= 1e12:
        return f"Rp{angka(x / 1e12)} Triliun"
    if a >= 1e9:
        return f"Rp{angka(x / 1e9)} Miliar"
    if a >= 1e6:
        return f"Rp{angka(x / 1e6)} Juta"
    return f"Rp{angka(x, 0)}"


def rp_penuh(x):
    """Rupiah penuh dengan titik ribuan, mis. Rp1.250.000.000"""
    return "–" if not ada(x) else f"Rp{angka(x, 0)}"


KOLOM_JUMLAH = {"WP_Terdaftar", "WP_Patuh"}


def tabel_rupiah(df):
    """Ubah semua kolom angka menjadi teks mudah dibaca: Rp + titik ribuan."""
    t = df.copy()
    for c in t.columns:
        if not pd.api.types.is_numeric_dtype(t[c]):
            continue
        if c in ("Tahun", "Berlaku_Mulai"):
            t[c] = t[c].map(lambda v: str(int(v)) if ada(v) else "–")
        elif c in KOLOM_JUMLAH:
            t[c] = t[c].map(lambda v: angka(v, 0))
        elif "Persen" in c:
            t[c] = t[c].map(lambda v: pct(v, 2))
        else:
            t[c] = t[c].map(rp_penuh)
    return t


def bagi(a, b):
    try:
        if not ada(a) or not ada(b) or float(b) == 0:
            return np.nan
        return float(a) / float(b)
    except Exception:
        return np.nan


def batasi(x, lo=0.0, hi=100.0):
    return float(max(lo, min(hi, x)))


# ------------------------ DATA CONTOH --------------------------
def contoh_data(sektor):
    """Data ilustrasi (BUKAN data resmi) agar dashboard langsung bisa dilihat."""
    if sektor == "Pemerintah Daerah":
        keu = pd.DataFrame({
            "Tahun": [2022, 2023, 2024],
            "PAD_Target": [420e9, 455e9, 500e9],
            "PAD_Realisasi": [398e9, 441e9, 486e9],
            "Pendapatan_Transfer": [3150e9, 3290e9, 3440e9],
            "Total_Pendapatan": [3710e9, 3900e9, 4120e9],
            "Belanja_Anggaran": [3800e9, 3950e9, 4200e9],
            "Belanja_Realisasi": [3520e9, 3700e9, 3890e9],
            "Belanja_Operasi": [2710e9, 2830e9, 2950e9],
            "Belanja_Modal": [810e9, 870e9, 940e9],
        })
        dasar = {"Pajak Hotel": ("Hotel", 92e9, 410, 0.84), "Pajak Restoran": ("Restoran", 180e9, 1250, 0.80),
                 "Pajak Hiburan": ("Bioskop", 34e9, 160, 0.78), "Pajak Parkir": ("Parkir", 21e9, 220, 0.74),
                 "Pajak Reklame": ("Reklame", 26e9, 540, 0.82)}
        tumbuh, kira = [1.00, 1.06, 1.15], 0.10
    else:
        keu = pd.DataFrame({
            "Tahun": [2022, 2023, 2024],
            "Aset_Lancar": [48e9, 55e9, 61e9], "Persediaan": [14e9, 17e9, 19e9],
            "Piutang": [11e9, 13e9, 16e9], "Total_Aset": [120e9, 134e9, 150e9],
            "Utang_Lancar": [26e9, 31e9, 37e9], "Total_Utang": [58e9, 67e9, 79e9],
            "Ekuitas": [62e9, 67e9, 71e9], "Penjualan": [160e9, 178e9, 191e9],
            "HPP": [112e9, 126e9, 138e9], "Laba_Bersih": [12.8e9, 13.4e9, 12.9e9],
        })
        dasar = {"PPh Badan": ("Laba fiskal", 16e9, 0, 0), "PPN": ("Penjualan", 160e9, 0, 0),
                 "PPh 21": ("Penghasilan bruto pegawai", 22e9, 0, 0), "PPh 23": ("Jasa", 9e9, 0, 0)}
        tumbuh, kira = [1.00, 1.08, 1.14], 0.11
    baris = []
    for i, th in enumerate([2022, 2023, 2024]):
        for jenis, (gol, d0, wp, patuh) in dasar.items():
            d = d0 * tumbuh[i]
            b = {"Tahun": th, "Jenis_Pajak": jenis, "Golongan": gol, "Dasar_Pengenaan": d,
                 "Target": d * kira, "Realisasi": d * kira * (0.93 + 0.02 * i)}
            if sektor == "Pemerintah Daerah":
                b["WP_Terdaftar"] = int(wp * (1 + 0.04 * i))
                b["WP_Patuh"] = int(wp * (1 + 0.04 * i) * (patuh + 0.03 * i))
            baris.append(b)
    return keu, pd.DataFrame(baris)


def tarif_kosong(daftar_pajak, tahun_awal):
    return pd.DataFrame({
        "Jenis_Pajak": pd.Series(list(daftar_pajak), dtype="object"),
        "Golongan": pd.Series([""] * len(daftar_pajak), dtype="object"),
        "Tarif_Persen": pd.Series([np.nan] * len(daftar_pajak), dtype="float"),
        "Batas_Maks_Persen": pd.Series([np.nan] * len(daftar_pajak), dtype="float"),
        "Sumber_Aturan": pd.Series([""] * len(daftar_pajak), dtype="object"),
        "Berlaku_Mulai": pd.Series([int(tahun_awal)] * len(daftar_pajak), dtype="int"),
    })


# ---------------------- SESSION STATE --------------------------
ss = st.session_state
if "siap" not in ss:
    ss.siap = True
    ss.sektor_aktif = SEKTOR[0]
    ss.keu, ss.pajak = contoh_data(SEKTOR[0])
    ss.data_contoh = True
    ss.tarif = tarif_kosong(PAJAK_AWAL[SEKTOR[0]], 2022)
    ss.tarif_ver = 0
    ss.chat = []
    ss.bobot = {"Keuangan": 35, "Kepatuhan": 28, "Operasional": 22, "Indikasi Fraud": 15}
    ss.batas = {"Sedang": 40, "Tinggi": 75, "Kritis": 90}
    ss.api_key = ""
    ss.model = MODEL_GROQ[0]
    ss.portal = False
    ss.dokumen = ""
    ss.pajak_tambahan = {s: [] for s in SEKTOR}


# ---------------------- RIWAYAT CHAT ---------------------------
# Disimpan ke file JSON di folder aplikasi agar tidak hilang saat halaman dimuat ulang.
BERKAS_RIWAYAT = "riwayat_chat_riskova.json"


def muat_riwayat():
    try:
        with open(BERKAS_RIWAYAT, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def simpan_riwayat():
    try:
        with open(BERKAS_RIWAYAT, "w", encoding="utf-8") as f:
            json.dump(ss.riwayat, f, ensure_ascii=False, indent=1)
    except Exception:
        pass                                  # misal folder hanya-baca: riwayat tetap ada selama sesi


def chat_baru():
    cid = dt.datetime.now().strftime("%Y%m%d%H%M%S%f")
    ss.riwayat[cid] = {"judul": "Percakapan baru", "waktu": dt.datetime.now().strftime("%d-%m-%Y %H:%M"),
                       "pesan": []}
    buka_chat(cid)


def buka_chat(cid):
    ss.chat_id = cid
    ss.chat = ss.riwayat[cid]["pesan"]       # list yang sama -> tambah pesan langsung tersimpan di riwayat


def hapus_chat(cid):
    ss.riwayat.pop(cid, None)
    simpan_riwayat()
    if ss.riwayat:
        buka_chat(sorted(ss.riwayat)[-1])
    else:
        chat_baru()


if "riwayat" not in ss:
    ss.riwayat = muat_riwayat()
    kosong = [k for k, v in ss.riwayat.items() if not v.get("pesan")]
    if kosong:
        buka_chat(sorted(kosong)[-1])
    else:
        chat_baru()
if "banding" not in ss:
    ss.banding = []                           # daftar daerah/perusahaan pembanding
    ss.banding_ver = 0
if "ambang" not in ss:
    ss.ambang = 25


def kunci_api():
    if ss.api_key:
        return ss.api_key
    try:
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.environ.get("GROQ_API_KEY", "")


# ----------------------- BACA UNGGAHAN -------------------------
def rapikan(df):
    df = df.copy()
    df.columns = [str(c).strip().replace(" ", "_") for c in df.columns]
    return df.dropna(how="all")


# File "data_apbd.xls" dari Portal APBD DJPK (djpk.kemenkeu.go.id/portal/data/apbd)
# sebenarnya berformat XML (bukan Excel biasa), berisi kolom Akun / Anggaran / Realisasi
# untuk SATU tahun, dan tidak memuat tahunnya. Tahun dipilih pengguna di panel kanan.
def baca_portal_apbd(isi):
    """bytes -> {akun: (anggaran, realisasi)} atau None bila bukan file Portal APBD."""
    import xml.etree.ElementTree as ET
    awal = isi[:600].lstrip(b"\xef\xbb\xbf \r\n\t")
    if not awal.startswith(b"<") or b"Workbook" not in awal:
        return None
    try:
        akar = ET.fromstring(isi)
    except Exception:
        return None
    baris = []
    for row in akar.iter("{urn:schemas-microsoft-com:office:spreadsheet}Row"):
        baris.append([(d.text or "").strip()
                      for d in row.iter("{urn:schemas-microsoft-com:office:spreadsheet}Data")])
    if not baris or [c.lower() for c in baris[0][:3]] != ["akun", "anggaran", "realisasi"]:
        return None
    akun = {}
    for b in baris[1:]:
        if len(b) < 3:
            continue
        try:
            nilai = (float(b[1]), float(b[2]))
        except ValueError:
            continue
        akun.setdefault(b[0].lower(), nilai)      # akun yang tertulis dua kali: pakai yang pertama
    return akun or None


def apbd_ke_tabel(akun, tahun):
    """Akun Portal APBD -> satu baris data keuangan + satu baris pajak (total Pajak Daerah)."""
    def a(nm, i):
        v = akun.get(nm.lower())
        return v[i] if v else np.nan

    def jumlah(daftar, i):
        v = [a(n, i) for n in daftar]
        v = [x for x in v if ada(x)]
        return sum(v) if v else np.nan

    keu = {
        "Tahun": int(tahun),
        "PAD_Target": a("PAD", 0), "PAD_Realisasi": a("PAD", 1),
        "Pendapatan_Transfer": jumlah(["Pendapatan Transfer Pemerintah Pusat",
                                       "Pendapatan Transfer Antar Daerah"], 1),
        "Total_Pendapatan": a("Pendapatan Daerah", 1),
        "Belanja_Anggaran": a("Belanja Daerah", 0), "Belanja_Realisasi": a("Belanja Daerah", 1),
        "Belanja_Operasi": jumlah(["Belanja Pegawai", "Belanja Barang dan Jasa", "Belanja Bunga",
                                   "Belanja Subsidi", "Belanja Hibah", "Belanja Bantuan Sosial"], 1),
        "Belanja_Modal": a("Belanja Modal", 1),
    }
    pajak = {"Tahun": int(tahun), "Jenis_Pajak": "Pajak Daerah", "Golongan": "",
             "Dasar_Pengenaan": np.nan, "Target": a("Pajak Daerah", 0), "Realisasi": a("Pajak Daerah", 1)}
    return keu, pajak


def baca_unggahan(berkas_list, tahun_portal=None):
    """Excel/CSV -> tabel. File Portal APBD -> satu tahun per file. Word/PDF -> teks saja."""
    keu = pajak = None
    teks, pesan = [], []
    tahun_portal = tahun_portal or {}
    brs_keu, brs_pajak = [], []
    for f in berkas_list:
        nama = f.name.lower()
        try:
            if nama.endswith((".xlsx", ".xls")):
                akun = baca_portal_apbd(f.getvalue())
                if akun is not None:
                    th = tahun_portal.get(f.name)
                    if th is None:
                        pesan.append(f"{f.name}: pilih tahunnya dulu di bawah kotak unggah.")
                        continue
                    if any(b["Tahun"] == int(th) for b in brs_keu):
                        pesan.append(f"{f.name}: tahun {th} sudah dipakai file lain, file ini dilewati.")
                        continue
                    k, p = apbd_ke_tabel(akun, th)
                    brs_keu.append(k)
                    brs_pajak.append(p)
                    continue
                for nm, df in pd.read_excel(f, sheet_name=None).items():
                    df = rapikan(df)
                    if "Jenis_Pajak" in df.columns:
                        pajak = df
                    elif "Tahun" in df.columns:
                        keu = df
            elif nama.endswith(".csv"):
                df = rapikan(pd.read_csv(f, sep=None, engine="python"))
                if "Jenis_Pajak" in df.columns:
                    pajak = df
                elif "Tahun" in df.columns:
                    keu = df
                else:
                    pesan.append(f"{f.name}: kolom 'Tahun' tidak ditemukan.")
            elif nama.endswith(".pdf"):
                from pypdf import PdfReader
                teks.append("\n".join((p.extract_text() or "") for p in PdfReader(f).pages))
            elif nama.endswith(".docx"):
                import docx
                teks.append("\n".join(p.text for p in docx.Document(f).paragraphs))
            else:
                pesan.append(f"{f.name}: format belum didukung.")
        except Exception as e:
            pesan.append(f"{f.name}: gagal dibaca ({e}).")
    if brs_keu:
        keu = pd.DataFrame(brs_keu).sort_values("Tahun").reset_index(drop=True)
        pajak = pd.DataFrame(brs_pajak).sort_values("Tahun").reset_index(drop=True)
    return keu, pajak, "\n\n".join(teks), pesan


def periksa_data(keu, pajak, sektor, th_awal, th_akhir, daftar_pajak):
    """Pemeriksaan data: kolom lengkap, angka valid, periode tidak ganda, total tidak janggal."""
    p = []
    kurang = [c for c in KOLOM_KEU[sektor] if c not in keu.columns]
    if kurang:
        p.append(("error", "Kolom data keuangan belum lengkap: " + ", ".join(kurang)))
    kurang = [c for c in KOLOM_PAJAK if c not in pajak.columns]
    if kurang:
        p.append(("error", "Kolom data pajak belum lengkap: " + ", ".join(kurang)))
    if "Tahun" in keu.columns:
        if keu["Tahun"].duplicated().any():
            p.append(("error", "Ada tahun yang ganda di data keuangan."))
        punya = set(pd.to_numeric(keu["Tahun"], errors="coerce").dropna().astype(int))
        for th in range(int(th_awal), int(th_akhir) + 1):
            if th not in punya:
                p.append(("warning", f"Data {th} belum ada."))
    for c in keu.columns:
        if c != "Tahun" and pd.to_numeric(keu[c], errors="coerce").isna().any():
            p.append(("warning", f"Kolom {c} berisi nilai kosong / bukan angka."))
    if sektor == "Pemerintah Daerah" and {"PAD_Realisasi", "Total_Pendapatan"} <= set(keu.columns):
        if (pd.to_numeric(keu["PAD_Realisasi"], errors="coerce")
                > pd.to_numeric(keu["Total_Pendapatan"], errors="coerce")).any():
            p.append(("warning", "PAD lebih besar dari total pendapatan. Mohon diperiksa."))
    if sektor == "Swasta" and {"Total_Aset", "Total_Utang", "Ekuitas"} <= set(keu.columns):
        selisih = (pd.to_numeric(keu["Total_Aset"], errors="coerce")
                   - pd.to_numeric(keu["Total_Utang"], errors="coerce")
                   - pd.to_numeric(keu["Ekuitas"], errors="coerce")).abs()
        if (selisih > 0.01 * pd.to_numeric(keu["Total_Aset"], errors="coerce")).any():
            p.append(("warning", "Total aset tidak sama dengan utang + ekuitas. Mohon diperiksa."))
    if "Jenis_Pajak" in pajak.columns:
        punya = set(pajak["Jenis_Pajak"].astype(str).str.strip().str.lower())
        for j in daftar_pajak:
            if j.strip().lower() not in punya:
                p.append(("warning", f"Data untuk {j} belum ada."))
    return p


# --------------------------- RUMUS -----------------------------
def kategori_rasio(nama, v):
    if not ada(v):
        return "–"
    aturan = {
        "Kemandirian keuangan daerah": [(25, "Rendah sekali"), (50, "Rendah"), (75, "Sedang"), (1e9, "Tinggi")],
        "Derajat desentralisasi fiskal": [(10, "Sangat kurang"), (20, "Kurang"), (30, "Cukup"),
                                         (40, "Sedang"), (50, "Baik"), (1e9, "Sangat baik")],
        "Efektivitas PAD": [(60, "Tidak efektif"), (80, "Kurang efektif"), (90, "Cukup efektif"),
                            (100, "Efektif"), (1e9, "Sangat efektif")],
        "Efisiensi belanja": [(90, "Sangat hemat"), (100.0001, "Efisien"), (1e9, "Melebihi anggaran")],
        "Pertumbuhan PAD": [(0, "Menurun"), (5, "Tumbuh rendah"), (1e9, "Tumbuh baik")],
        "Current ratio": [(1, "Kurang"), (2, "Cukup"), (1e9, "Baik")],
        "Quick ratio": [(0.8, "Kurang"), (1, "Cukup"), (1e9, "Baik")],
        "Debt to equity": [(1, "Baik"), (2, "Cukup"), (1e9, "Tinggi")],
        "Debt to asset": [(0.5, "Baik"), (0.7, "Cukup"), (1e9, "Tinggi")],
        "ROA": [(2, "Rendah"), (5, "Cukup"), (1e9, "Baik")],
        "ROE": [(5, "Rendah"), (15, "Cukup"), (1e9, "Baik")],
        "Net profit margin": [(3, "Rendah"), (10, "Cukup"), (1e9, "Baik")],
    }
    if nama not in aturan:
        return "–"
    for batas, label in aturan[nama]:
        if v < batas:
            return label
    return aturan[nama][-1][1]


ARTI_RASIO = {
    "Kemandirian keuangan daerah": ("PAD ÷ pendapatan transfer × 100", "%"),
    "Derajat desentralisasi fiskal": ("PAD ÷ total pendapatan × 100", "%"),
    "Efektivitas PAD": ("Realisasi PAD ÷ target PAD × 100", "%"),
    "Efisiensi belanja": ("Realisasi belanja ÷ anggaran belanja × 100", "%"),
    "Porsi belanja operasi": ("Belanja operasi ÷ realisasi belanja × 100", "%"),
    "Porsi belanja modal": ("Belanja modal ÷ realisasi belanja × 100", "%"),
    "Pertumbuhan PAD": ("(PAD tahun ini − PAD tahun lalu) ÷ PAD tahun lalu × 100", "%"),
    "Current ratio": ("Aset lancar ÷ utang lancar", "x"),
    "Quick ratio": ("(Aset lancar − persediaan) ÷ utang lancar", "x"),
    "Debt to equity": ("Total utang ÷ ekuitas", "x"),
    "Debt to asset": ("Total utang ÷ total aset", "x"),
    "ROA": ("Laba bersih ÷ total aset × 100", "%"),
    "ROE": ("Laba bersih ÷ ekuitas × 100", "%"),
    "Net profit margin": ("Laba bersih ÷ penjualan × 100", "%"),
    "Perputaran persediaan": ("HPP ÷ persediaan", "x"),
    "Perputaran piutang": ("Penjualan ÷ piutang", "x"),
}


def hitung_rasio(keu, sektor):
    hasil, pad_lalu = [], None
    for _, r in keu.sort_values("Tahun").iterrows():
        g = lambda c: pd.to_numeric(r.get(c), errors="coerce")
        if sektor == "Pemerintah Daerah":
            d = {
                "Tahun": int(r["Tahun"]),
                "Kemandirian keuangan daerah": bagi(g("PAD_Realisasi"), g("Pendapatan_Transfer")) * 100,
                "Derajat desentralisasi fiskal": bagi(g("PAD_Realisasi"), g("Total_Pendapatan")) * 100,
                "Efektivitas PAD": bagi(g("PAD_Realisasi"), g("PAD_Target")) * 100,
                "Efisiensi belanja": bagi(g("Belanja_Realisasi"), g("Belanja_Anggaran")) * 100,
                "Porsi belanja operasi": bagi(g("Belanja_Operasi"), g("Belanja_Realisasi")) * 100,
                "Porsi belanja modal": bagi(g("Belanja_Modal"), g("Belanja_Realisasi")) * 100,
                "Pertumbuhan PAD": (bagi(g("PAD_Realisasi"), pad_lalu) - 1) * 100 if pad_lalu else np.nan,
            }
            pad_lalu = g("PAD_Realisasi")
        else:
            d = {
                "Tahun": int(r["Tahun"]),
                "Current ratio": bagi(g("Aset_Lancar"), g("Utang_Lancar")),
                "Quick ratio": bagi(g("Aset_Lancar") - g("Persediaan"), g("Utang_Lancar")),
                "Debt to equity": bagi(g("Total_Utang"), g("Ekuitas")),
                "Debt to asset": bagi(g("Total_Utang"), g("Total_Aset")),
                "ROA": bagi(g("Laba_Bersih"), g("Total_Aset")) * 100,
                "ROE": bagi(g("Laba_Bersih"), g("Ekuitas")) * 100,
                "Net profit margin": bagi(g("Laba_Bersih"), g("Penjualan")) * 100,
                "Perputaran persediaan": bagi(g("HPP"), g("Persediaan")),
                "Perputaran piutang": bagi(g("Penjualan"), g("Piutang")),
            }
        hasil.append(d)
    return pd.DataFrame(hasil)


def cari_tarif(tarif, jenis, golongan, tahun):
    """Riwayat tarif: dipakai versi terbaru yang 'Berlaku_Mulai'-nya <= tahun data."""
    t = tarif.copy()
    t["_j"] = t["Jenis_Pajak"].astype(str).str.strip().str.lower()
    t["_g"] = t["Golongan"].fillna("").astype(str).str.strip().str.lower()
    t["_m"] = pd.to_numeric(t["Berlaku_Mulai"], errors="coerce").fillna(0)
    t["_t"] = pd.to_numeric(t["Tarif_Persen"], errors="coerce")
    g = str(golongan or "").strip().lower()
    t = t[(t["_j"] == str(jenis).strip().lower()) & (t["_m"] <= tahun) & t["_t"].notna()]
    t = t[(t["_g"] == g) | (t["_g"] == "")]
    if t.empty:
        return np.nan
    t = t.assign(_cocok=(t["_g"] == g).astype(int)).sort_values(["_cocok", "_m"])
    return float(t.iloc[-1]["_t"])


def hitung_pajak(pajak, tarif):
    """Pajak = dasar pengenaan x tarif."""
    df = pajak.copy()
    for c in ["Dasar_Pengenaan", "Target", "Realisasi"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["Tarif_Persen"] = [cari_tarif(tarif, r.Jenis_Pajak, r.Golongan, int(r.Tahun)) for r in df.itertuples()]
    df["Pajak_Terhitung"] = df["Dasar_Pengenaan"] * df["Tarif_Persen"] / 100
    df["Selisih_Realisasi"] = df["Realisasi"] - df["Pajak_Terhitung"]
    df["Capaian_Target_Persen"] = df["Realisasi"] / df["Target"].replace(0, np.nan) * 100
    return df


def tingkat_risiko(skor, batas):
    if not ada(skor):
        return "–"
    if skor >= batas["Kritis"]:
        return "Kritis"
    if skor >= batas["Tinggi"]:
        return "Tinggi"
    if skor >= batas["Sedang"]:
        return "Sedang"
    return "Rendah"


WARNA_TINGKAT = {"Rendah": ("#D8F3E7", HIJAU), "Sedang": ("#FDEDC2", "#8A6100"),
                 "Tinggi": ("#FBD9D6", MERAH), "Kritis": ("#E5534B", "#FFFFFF"), "–": ("#E6EAF2", ABU)}


def hitung_risiko_tahun(th, keu, rasio, pj, sektor, bobot):
    """Skor 0-100 per kategori (makin besar makin berisiko) + penjelasan sumber datanya."""
    k = keu[keu["Tahun"] == th]
    r = rasio[rasio["Tahun"] == th]
    p = pj[pj["Tahun"] == th]
    skor, sebab = {}, {}
    if k.empty or r.empty:
        return None
    k, r = k.iloc[0], r.iloc[0]

    # 1) Keuangan
    if sektor == "Pemerintah Daerah":
        gantung = bagi(k["Pendapatan_Transfer"], k["Total_Pendapatan"]) * 100
        skor["Keuangan"] = batasi(gantung) if ada(gantung) else None
        sebab["Keuangan"] = f"Ketergantungan pada dana transfer {pct(gantung)} dari total pendapatan."
    else:
        der, cr = r["Debt to equity"], r["Current ratio"]
        if ada(der) and ada(cr):
            skor["Keuangan"] = batasi(der * 25 + max(0, 1.5 - cr) * 40)
        else:
            skor["Keuangan"] = None
        sebab["Keuangan"] = f"Debt to equity {angka(der)}x dan current ratio {angka(cr)}x."

    # 2) Kepatuhan
    if {"WP_Terdaftar", "WP_Patuh"} <= set(p.columns) and pd.to_numeric(p["WP_Terdaftar"], errors="coerce").sum() > 0:
        patuh = bagi(pd.to_numeric(p["WP_Patuh"], errors="coerce").sum(),
                     pd.to_numeric(p["WP_Terdaftar"], errors="coerce").sum()) * 100
        skor["Kepatuhan"] = batasi(100 - patuh)
        sebab["Kepatuhan"] = f"Wajib pajak patuh {pct(patuh)} dari yang terdaftar."
    elif p["Pajak_Terhitung"].notna().any():
        bayar = bagi(p.loc[p["Pajak_Terhitung"].notna(), "Realisasi"].sum(), p["Pajak_Terhitung"].sum()) * 100
        skor["Kepatuhan"] = batasi(100 - bayar)
        sebab["Kepatuhan"] = f"Pajak yang dibayar {pct(bayar)} dari pajak terhitung."
    elif not p.empty and p["Target"].sum() > 0:
        capai = bagi(p["Realisasi"].sum(), p["Target"].sum()) * 100
        skor["Kepatuhan"] = batasi(100 - capai)
        sebab["Kepatuhan"] = f"Realisasi pajak {pct(capai)} dari target (tarif belum diisi)."
    else:
        skor["Kepatuhan"], sebab["Kepatuhan"] = None, "Data pajak belum tersedia."

    # 3) Operasional
    if sektor == "Pemerintah Daerah":
        ef, serap = r["Efektivitas PAD"], r["Efisiensi belanja"]
        if ada(ef) and ada(serap):
            skor["Operasional"] = batasi(max(0, 100 - ef) * 3 + abs(100 - serap) * 2)
        else:
            skor["Operasional"] = None
        sebab["Operasional"] = f"Target PAD tercapai {pct(ef)} dan serapan belanja {pct(serap)}."
    else:
        npm = r["Net profit margin"]
        skor["Operasional"] = batasi(50 - npm * 2.5) if ada(npm) else None
        sebab["Operasional"] = f"Net profit margin {pct(npm)}."

    # 4) Indikasi fraud (hanya indikasi, bukan kesimpulan)
    if p["Pajak_Terhitung"].notna().any():
        q = p[p["Pajak_Terhitung"].notna() & (p["Pajak_Terhitung"] != 0)]
        gap = (q["Selisih_Realisasi"].abs() / q["Pajak_Terhitung"]).mean() * 100
        skor["Indikasi Fraud"] = batasi(gap * 2)
        sebab["Indikasi Fraud"] = (f"Rata-rata selisih realisasi dengan pajak terhitung {pct(gap)}. "
                                   "Ini indikasi yang perlu ditinjau, bukan bukti fraud.")
    elif not p.empty and p["Target"].sum() > 0:
        gap = ((p["Realisasi"] - p["Target"]).abs() / p["Target"].replace(0, np.nan)).mean() * 100
        skor["Indikasi Fraud"] = batasi(gap * 2)
        sebab["Indikasi Fraud"] = (f"Rata-rata selisih realisasi dengan target {pct(gap)} (tarif belum diisi). "
                                   "Ini indikasi yang perlu ditinjau, bukan bukti fraud.")
    else:
        skor["Indikasi Fraud"], sebab["Indikasi Fraud"] = None, "Data pajak belum tersedia."

    dipakai = {c: s for c, s in skor.items() if s is not None}
    total_bobot = sum(bobot[c] for c in dipakai)
    total = sum(dipakai[c] * bobot[c] for c in dipakai) / total_bobot if total_bobot else np.nan
    return {"Tahun": th, "Skor": total, "Kategori": skor, "Sebab": sebab}


def buat_prediksi(tahun, nilai, n=1, metode="Garis tren"):
    """Prediksi sederhana. Butuh minimal 3 tahun data."""
    x, y = np.array(tahun, dtype=float), np.array(nilai, dtype=float)
    ok = ~np.isnan(y)
    x, y = x[ok], y[ok]
    if len(x) < 3:
        return None
    th_baru = [int(x[-1]) + i for i in range(1, n + 1)]
    if metode == "Garis tren":
        a, b = np.polyfit(x, y, 1)
        return th_baru, [float(a * t + b) for t in th_baru]
    g = float(np.mean(y[1:] / y[:-1] - 1))
    return th_baru, [float(y[-1] * (1 + g) ** i) for i in range(1, n + 1)]


def buat_rekomendasi(h):
    if not h["risiko"]:
        return ["Lengkapi data terlebih dahulu agar rekomendasi bisa disusun."]
    akhir = h["risiko"][-1]
    urut = sorted([(s, c) for c, s in akhir["Kategori"].items() if s is not None], reverse=True)
    pemda = h["sektor"] == "Pemerintah Daerah"
    saran = {
        "Keuangan": ("Tingkatkan PAD dan kurangi ketergantungan pada dana transfer melalui perluasan basis pajak daerah."
                     if pemda else "Turunkan porsi utang dan jaga likuiditas agar kewajiban jangka pendek aman."),
        "Kepatuhan": ("Tingkatkan kepatuhan wajib pajak melalui digitalisasi layanan, pendataan ulang, dan penagihan aktif."
                      if pemda else "Rekonsiliasi pajak terutang dengan pembayaran dan pelaporan agar tidak kurang bayar."),
        "Operasional": ("Perkuat pengendalian internal serta pantau realisasi PAD dan belanja secara berkala."
                        if pemda else "Perbaiki efisiensi biaya untuk menaikkan margin laba."),
        "Indikasi Fraud": "Tinjau selisih antara pajak yang seharusnya dengan realisasi per golongan, dimulai dari selisih terbesar.",
    }
    out = [f"{saran[c]} (risiko {c.lower()}: {angka(s, 1)})" for s, c in urut[:3]]
    if h["tarif_kosong"]:
        out.append("Isi tarif pajak sesuai aturan yang berlaku agar perhitungan pajak dan simulasi dapat dijalankan.")
    return out


# ------------------------- GRAFIK ------------------------------
def tata(fig, tinggi=260):
    fig.update_layout(height=tinggi, margin=dict(l=10, r=10, t=30, b=10), separators=",.",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=NAVY, size=13), legend=dict(orientation="h", y=-0.2))
    fig.update_xaxes(type="category", showgrid=False)
    fig.update_yaxes(gridcolor="#E6ECF7", zeroline=False)
    return fig


def gambar(fig, key):
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def grafik_gauge(skor, batas):
    fig = go.Figure(go.Indicator(
        mode="gauge", value=skor if ada(skor) else 0,
        gauge=dict(axis=dict(range=[0, 100], visible=False), bar=dict(color="rgba(0,0,0,0)"),
                   borderwidth=0,
                   threshold=dict(line=dict(color=NAVY, width=6), thickness=1, value=skor if ada(skor) else 0),
                   steps=[dict(range=[0, batas["Sedang"]], color=HIJAU),
                          dict(range=[batas["Sedang"], batas["Tinggi"]], color=KUNING),
                          dict(range=[batas["Tinggi"], 100], color=MERAH)])))
    fig.update_layout(height=150, margin=dict(l=15, r=15, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def grafik_garis(x, y, nama, akhiran="", x2=None, y2=None, tinggi=230):
    fig = go.Figure(go.Scatter(x=[str(i) for i in x], y=y, mode="lines+markers+text", name=nama,
                               text=[angka(v, 1) + akhiran if ada(v) else "" for v in y],
                               textposition="top center", cliponaxis=False, line=dict(color=BIRU, width=3)))
    if x2:
        fig.add_trace(go.Scatter(x=[str(x[-1])] + [str(i) for i in x2], y=[y[-1]] + list(y2),
                                 mode="lines+markers", name="Prediksi (perkiraan)",
                                 line=dict(color=KUNING, width=3, dash="dash")))
    return tata(fig, tinggi)


def grafik_batang(x, seri, tinggi=300, teks=None, rupiah=True):
    fig = go.Figure()
    if rupiah:                                   # tampilkan dalam Rp miliar
        seri = {k: np.array(v, dtype=float) / 1e9 for k, v in seri.items()}
    warna = [BIRU_MUDA, BIRU, HIJAU, KUNING]
    for i, (nama, y) in enumerate(seri.items()):
        fig.add_trace(go.Bar(x=[str(v) for v in x], y=y, name=nama, marker_color=warna[i % 4],
                             text=teks if teks is not None else None, textposition="outside"))
    fig.update_layout(barmode="group", showlegend=len(seri) > 1)
    fig = tata(fig, tinggi)
    if rupiah:
        fig.update_yaxes(title_text="Rp miliar", tickformat=",.0f")
    return fig


def grafik_donut(label, nilai, tengah="", warna=None, tinggi=210):
    fig = go.Figure(go.Pie(labels=label, values=nilai, hole=0.68, sort=False, textinfo="none",
                           marker=dict(colors=warna or [BIRU, BIRU_MUDA, HIJAU, KUNING, MERAH, ABU])))
    fig.update_layout(height=tinggi, margin=dict(l=5, r=5, t=5, b=5), showlegend=warna is None,
                      paper_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-0.1),
                      annotations=[dict(text=f"<b>{tengah}</b>", showarrow=False,
                                        font=dict(size=22, color=NAVY))])
    return fig


def pil(teks, tingkat=None):
    bg, fg = WARNA_TINGKAT.get(tingkat or teks, ("#D8F3E7", HIJAU))
    return f"<span class='rk-pill' style='background:{bg};color:{fg}'>{teks}</span>"


def kartu(key, judul=None, sub=None):
    c = st.container(key=f"kartu_{key}")
    if judul:
        c.markdown(f"<div class='rk-title'>{judul}</div>" + (f"<div class='rk-sub'>{sub}</div>" if sub else ""),
                   unsafe_allow_html=True)
    return c


# ---------------------------- AI -------------------------------
def konteks_ai(h):
    b = [f"Sektor: {h['sektor']}", f"Nama: {h['nama'] or '(belum diisi)'}",
         f"Periode: {h['th_awal']}–{h['th_akhir']}",
         f"Sumber data: {'DATA CONTOH (ilustrasi, bukan data resmi)' if ss.data_contoh else 'data unggahan pengguna'}",
         "", "RASIO KEUANGAN PER TAHUN:"]
    for _, r in h["rasio"].iterrows():
        isi = "; ".join(f"{c}={angka(r[c])}{ARTI_RASIO[c][1]} ({kategori_rasio(c, r[c])})"
                        for c in h["rasio"].columns if c != "Tahun")
        b.append(f"- {int(r['Tahun'])}: {isi}")
    b.append("\nDATA KEUANGAN (Rp):")
    b.append(tabel_rupiah(h["keu"]).to_csv(index=False))
    b.append("PAJAK (Rp; Pajak_Terhitung = Dasar_Pengenaan x Tarif_Persen; kosong = tarif belum diisi):")
    b.append(tabel_rupiah(h["pj"][["Tahun", "Jenis_Pajak", "Golongan", "Dasar_Pengenaan", "Tarif_Persen",
                                   "Pajak_Terhitung", "Target", "Realisasi"]]).to_csv(index=False))
    b.append("RISIKO (skor 0-100, makin besar makin berisiko):")
    for r in h["risiko"]:
        b.append(f"- {r['Tahun']}: total {angka(r['Skor'], 1)} ({tingkat_risiko(r['Skor'], ss.batas)}); "
                 + "; ".join(f"{c}={angka(s, 1) if s is not None else 'data belum tersedia'}"
                             for c, s in r["Kategori"].items()))
    if h["risiko"]:
        b.append("Penyebab tahun terakhir: " + " | ".join(f"{c}: {s}" for c, s in h["risiko"][-1]["Sebab"].items()))
    b.append(f"Bobot risiko: {ss.bobot}")
    b.append(f"Kepatuhan wajib pajak tahun terakhir: {pct(h['kepatuhan'])}")
    if h["prediksi"]:
        b.append(f"Prediksi {h['label_utama']} {h['prediksi'][0][0]}: {rp(h['prediksi'][1][0])} "
                 "(garis tren linear, bukan jaminan)")
    b.append("Rekomendasi sistem: " + " | ".join(h["rekomendasi"]))
    if h.get("anomali"):
        b.append("\nKEANEHAN DATA (deteksi otomatis, batas wajar ±" + str(ss.ambang) + "%):")
        for a in h["anomali"]:
            b.append(f"- {a['Tahun']} | {a['Objek']} | {a['Arah']} {pct(a['Perubahan'])} | {a['Alasan']}")
    tb = teks_banding()
    if tb:
        b.append("\nPERBANDINGAN DENGAN ENTITAS LAIN (Rp):\n" + tb)
    if ss.dokumen:
        b.append("\nTEKS DOKUMEN LAMPIRAN (belum dikonfirmasi pengguna, jangan dianggap angka resmi):\n"
                 + ss.dokumen[:6000])
    return "\n".join(b)


ATURAN_AI = """Kamu adalah RISKOVA AI, asisten analis keuangan, pajak, dan risiko untuk pemerintah daerah dan swasta di Indonesia.
Aturan wajib:
1. Semua angka sudah dihitung oleh sistem dan ada di bagian DATA. Pakai angka itu apa adanya. Jangan menghitung ulang dengan hasil berbeda dan jangan mengarang angka.
2. Jika data yang ditanyakan tidak ada, katakan dengan jelas bahwa datanya belum tersedia.
3. Jangan menyebut tarif pajak sebagai fakta bila pengguna belum mengisinya; minta pengguna mengisi dari Perda / aturan yang berlaku.
4. Jangan menyimpulkan adanya fraud. Tulis sebagai indikasi yang perlu ditinjau.
5. Sebutkan asumsi dan keterbatasan data bila relevan. Prediksi bukan jaminan.
6. Jawab dalam bahasa Indonesia yang sederhana, ringkas, dan terstruktur. Boleh memakai tabel markdown.
7. Ingatkan bahwa hasil adalah alat bantu, bukan pengganti audit atau konsultasi pajak, bila pengguna akan memakainya untuk keputusan resmi.
8. Tulis SEMUA angka rupiah dengan format Indonesia: awalan "Rp" dan titik sebagai pemisah ribuan (contoh Rp1.250.000.000 atau Rp1,25 miliar). Angka lain juga memakai titik ribuan dan koma desimal (contoh 12.500 WP, 85,4%).
9. Jika ada bagian PERBANDINGAN, bandingkan entitas pada tahun yang sama, sebutkan siapa unggul di indikator apa, dan ingatkan bila ukuran entitas berbeda jauh.
10. Jika ada bagian KEANEHAN DATA, jelaskan kemungkinan penyebabnya sebagai dugaan yang perlu dicek, bukan kesimpulan."""


def tanya_ai(pertanyaan, h):
    kunci = kunci_api()
    if not kunci:
        return ("Kunci API Groq belum diisi. Buka menu **Pengaturan** lalu isi kunci API Groq, "
                "atau simpan `GROQ_API_KEY` di Streamlit Secrets.")
    try:
        from groq import Groq
        pesan = [{"role": "system", "content": ATURAN_AI + "\n\n===== DATA =====\n" + konteks_ai(h)}]
        pesan += [{"role": m["role"], "content": m["content"]} for m in ss.chat[-8:]]
        pesan.append({"role": "user", "content": pertanyaan})
        jawab = Groq(api_key=kunci).chat.completions.create(
            model=ss.model, messages=pesan, temperature=0.2, max_tokens=1500)
        return jawab.choices[0].message.content
    except Exception as e:
        return f"Maaf, AI belum bisa menjawab. Pesan dari Groq: {e}"


def kirim_pertanyaan(teks, h):
    teks = (teks or "").strip()
    if not teks:
        return
    with st.spinner("RISKOVA AI sedang menyusun jawaban..."):
        jawab = tanya_ai(teks, h)
    ss.chat.append({"role": "user", "content": teks})
    ss.chat.append({"role": "assistant", "content": jawab})
    r = ss.riwayat[ss.chat_id]
    if r["judul"] == "Percakapan baru":
        r["judul"] = teks[:60] + ("…" if len(teks) > 60 else "")
    r["waktu"] = dt.datetime.now().strftime("%d-%m-%Y %H:%M")
    simpan_riwayat()
    st.rerun()


def kolom_input(key, h):
    with st.form(f"form_{key}", clear_on_submit=True, border=True):
        a, b = st.columns([7, 1], vertical_alignment="bottom")
        teks = a.text_input("Pertanyaan", placeholder="Tanyakan analisis apa saja...",
                            label_visibility="collapsed")
        kirim = b.form_submit_button("Kirim", width="stretch")
    st.caption("Lampirkan file lewat **Unggah data** di panel kanan (Excel / CSV / Word / PDF).")
    if kirim:
        kirim_pertanyaan(teks, h)


# ------------------------- LAPORAN -----------------------------
def tabel_rasio_tampil(h):
    if h["rasio"].empty:
        return pd.DataFrame()
    akhir = h["rasio"].iloc[-1]
    return pd.DataFrame([{"Rasio": c, "Nilai": angka(akhir[c]) + ARTI_RASIO[c][1],
                          "Kategori": kategori_rasio(c, akhir[c]), "Rumus": ARTI_RASIO[c][0]}
                         for c in h["rasio"].columns if c != "Tahun"])


def tabel_risiko(h):
    return pd.DataFrame([{"Tahun": r["Tahun"], "Skor total": r["Skor"],
                          "Tingkat": tingkat_risiko(r["Skor"], ss.batas), **r["Kategori"]} for r in h["risiko"]])


def parameter(h):
    return {"Aplikasi": "RISKOVA AI", "Tanggal": dt.datetime.now().strftime("%d-%m-%Y %H:%M"),
            "Sektor": h["sektor"], "Nama": h["nama"], "Periode": f"{h['th_awal']}-{h['th_akhir']}",
            "Jenis pajak": ", ".join(h["daftar_pajak"]),
            "Sumber data": "Data contoh (ilustrasi)" if ss.data_contoh else "Data unggahan pengguna",
            "Bobot risiko": json.dumps(ss.bobot), "Batas tingkat risiko": json.dumps(ss.batas),
            "Metode prediksi": "Garis tren linear", "Catatan": CATATAN_AI}


def laporan_excel(h):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame(list(parameter(h).items()), columns=["Parameter", "Nilai"]).to_excel(w, sheet_name="Parameter", index=False)
        h["rasio"].to_excel(w, sheet_name="Rasio Keuangan", index=False)
        h["pj"].to_excel(w, sheet_name="Pajak", index=False)
        ss.tarif.to_excel(w, sheet_name="Tarif", index=False)
        tabel_risiko(h).to_excel(w, sheet_name="Risiko", index=False)
        if h["prediksi"]:
            pd.DataFrame({"Tahun": h["prediksi"][0], f"Prediksi {h['label_utama']}": h["prediksi"][1]}
                         ).to_excel(w, sheet_name="Prediksi", index=False)
        pd.DataFrame({"Rekomendasi": h["rekomendasi"]}).to_excel(w, sheet_name="Rekomendasi", index=False)
    return buf.getvalue()


def laporan_pdf(h):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from fpdf import FPDF

    def t(s):
        s = str(s).replace("–", "-").replace("×", "x").replace("÷", "/").replace("−", "-").replace("•", "-")
        return s.encode("latin-1", "replace").decode("latin-1")

    pdf = FPDF()
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    L = dict(new_x="LMARGIN", new_y="NEXT")

    def judul(s):
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(20, 39, 78)
        pdf.cell(0, 8, t(s), **L)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(40, 40, 40)

    def tabel(df, lebar):
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_fill_color(228, 236, 252)
        for c, w in zip(df.columns, lebar):
            pdf.cell(w, 7, t(c), border=1, fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 9)
        for _, r in df.iterrows():
            for c, w in zip(df.columns, lebar):
                pdf.cell(w, 6.5, t(r[c])[: int(w / 1.75)], border=1)
            pdf.ln()

    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(20, 39, 78)
    pdf.cell(0, 10, "RISKOVA AI - Laporan Analisis", **L)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(40, 40, 40)
    for k, v in list(parameter(h).items())[1:7]:
        pdf.cell(0, 5.5, t(f"{k}: {v}"), **L)

    judul("Ringkasan")
    pdf.multi_cell(0, 5.5, t(h["kesimpulan"]), **L)
    pdf.multi_cell(0, 5.5, t(f"{h['label_utama']} tahun terakhir: {rp(h['nilai_utama'])}. "
                             f"Kepatuhan wajib pajak: {pct(h['kepatuhan'])}."), **L)

    judul("Rasio keuangan (tahun terakhir)")
    tr = tabel_rasio_tampil(h)
    if not tr.empty:
        tabel(tr[["Rasio", "Nilai", "Kategori", "Rumus"]], [52, 24, 30, 84])

    judul("Risiko per tahun")
    ri = tabel_risiko(h)
    if not ri.empty:
        ri = ri.copy()
        for c in ri.columns:
            if c not in ("Tahun", "Tingkat"):
                ri[c] = ri[c].map(lambda v: angka(v, 1) if ada(v) else "-")
        tabel(ri, [18, 26, 22, 28, 28, 28, 34])
        pdf.ln(2)
        for c, s in h["risiko"][-1]["Sebab"].items():
            pdf.multi_cell(0, 5, t(f"- {c}: {s}"), **L)

    # Grafik
    fig, ax = plt.subplots(1, 2, figsize=(9, 3))
    tot = h["pj"].groupby("Tahun")["Realisasi"].sum()
    ax[0].bar([str(i) for i in tot.index], tot.values / 1e9, color="#2F5FD0")
    ax[0].set_title("Realisasi pajak (Rp miliar)", fontsize=10)
    if h["risiko"]:
        ax[1].plot([str(r["Tahun"]) for r in h["risiko"]], [r["Skor"] for r in h["risiko"]],
                   marker="o", color="#14274E")
    ax[1].set_title("Tren skor risiko", fontsize=10)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    gbr = io.BytesIO()
    fig.tight_layout()
    fig.savefig(gbr, format="png", dpi=150)
    plt.close(fig)
    gbr.seek(0)
    judul("Grafik")
    pdf.image(gbr, w=185)

    judul("Pajak (tahun terakhir)")
    pa = h["pj"][h["pj"]["Tahun"] == h["pj"]["Tahun"].max()] if not h["pj"].empty else h["pj"]
    if not pa.empty:
        pa = pd.DataFrame({"Jenis pajak": pa["Jenis_Pajak"], "Golongan": pa["Golongan"],
                           "Tarif": pa["Tarif_Persen"].map(lambda v: pct(v, 2) if ada(v) else "belum diisi"),
                           "Terhitung": pa["Pajak_Terhitung"].map(rp), "Realisasi": pa["Realisasi"].map(rp)})
        tabel(pa, [38, 40, 24, 44, 44])

    judul("Rekomendasi")
    for i, r in enumerate(h["rekomendasi"], 1):
        pdf.multi_cell(0, 5.5, t(f"{i}. {r}"), **L)

    judul("Asumsi dan catatan")
    for s in ["Angka dihitung oleh sistem dengan rumus yang tertulis; AI hanya menjelaskan.",
              "Tarif pajak diisi pengguna dari aturan yang berlaku. Pajak = dasar pengenaan x tarif.",
              "Prediksi memakai garis tren linear dan bukan jaminan.",
              "Temuan risiko fraud adalah indikasi yang perlu ditinjau, bukan kesimpulan.",
              "Hasil perhitungan pajak perlu ditinjau pengguna atau tenaga pajak sebelum dipakai resmi.",
              CATATAN_AI]:
        pdf.multi_cell(0, 5, t("- " + s), **L)
    return bytes(pdf.output())


def template_excel(sektor):
    keu, pajak = contoh_data(sektor)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        keu.to_excel(w, sheet_name="Keuangan", index=False)
        pajak.to_excel(w, sheet_name="Pajak", index=False)
    return buf.getvalue()


# ==============================================================
#                         TAMPILAN
# ==============================================================
with st.sidebar:
    st.markdown("<div class='rk-logo'><div style='font-size:30px'>🛡️</div>"
                "<div><div class='nm'>RISKOVA AI</div><div class='sb'>Risiko · Pajak · Keuangan</div></div></div>",
                unsafe_allow_html=True)
    menu = st.radio("Menu", MENU, label_visibility="collapsed", key="menu")

kiri, kanan = st.columns([3.1, 1.15], gap="medium")

# ================= PERBANDINGAN DAERAH / PERUSAHAAN =================
HURUF = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def keu_kosong(sektor_, th1, th2):
    df = pd.DataFrame({c: [np.nan] * (int(th2) - int(th1) + 1) for c in KOLOM_KEU[sektor_]})
    df["Tahun"] = list(range(int(th1), int(th2) + 1))
    return df


def bersih_keu(df, sektor_):
    """Rapikan tabel keuangan pembanding: kolom lengkap, angka valid, satu baris per tahun."""
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=KOLOM_KEU[sektor_])
    k = df.copy()
    for c in KOLOM_KEU[sektor_]:
        if c not in k.columns:
            k[c] = np.nan
    k["Tahun"] = pd.to_numeric(k["Tahun"], errors="coerce")
    k = k.dropna(subset=["Tahun"]).drop_duplicates("Tahun", keep="last")
    k["Tahun"] = k["Tahun"].astype(int)
    for c in KOLOM_KEU[sektor_]:
        if c != "Tahun":
            k[c] = pd.to_numeric(k[c], errors="coerce")
    k = k[KOLOM_KEU[sektor_]]
    k = k[k.drop(columns="Tahun").notna().any(axis=1)]
    return k.sort_values("Tahun").reset_index(drop=True)


def daftar_entitas():
    """[(label, keu)] : A = data utama, B, C, ... = pembanding."""
    hasil = [(f"A · {nama or 'Data utama'}", H["keu"])]
    for i, e in enumerate(ss.banding, 1):
        k = bersih_keu(e.get("edit", e["keu"]), sektor)
        k = k[(k["Tahun"] >= th_awal) & (k["Tahun"] <= th_akhir)]
        hasil.append((f"{HURUF[i % 26]} · {e['nama'] or 'Tanpa nama'}", k))
    return hasil


def teks_banding():
    if not ss.get("banding"):
        return ""
    try:
        ent = daftar_entitas()
    except Exception:
        return ""
    b = []
    for lbl, k in ent:
        if k.empty:
            b.append(f"{lbl}: data belum diisi")
            continue
        b.append(f"{lbl}:\n" + tabel_rupiah(k).to_csv(index=False))
        ra = hitung_rasio(k, sektor)
        if not ra.empty:
            r = ra.iloc[-1]
            b.append("  Rasio " + str(int(r["Tahun"])) + ": " + "; ".join(
                f"{c}={angka(r[c])}{ARTI_RASIO[c][1]}" for c in ra.columns if c != "Tahun" and ada(r[c])))
    return "\n".join(b)


def contoh_pembanding(i):
    """Data ilustrasi pembanding (BUKAN data resmi), dari data contoh yang diubah acak."""
    keu, _ = contoh_data(sektor)
    rng = np.random.default_rng(i * 7 + 3)
    skala = rng.uniform(0.6, 1.4)
    for c in keu.columns:
        if c != "Tahun":
            keu[c] = keu[c] * skala * rng.uniform(0.9, 1.1, len(keu))
    return keu


def kartu_input_banding():
    jenis = "daerah" if pemda else "perusahaan"
    with kartu("banding_in", f"Bandingkan {jenis} lain",
               f"A = {nama or 'data utama'}. Tambah {jenis} B, C, dan seterusnya. "
               "Hasil ada di menu **Perbandingan**."):
        for i, e in enumerate(list(ss.banding), 1):
            hf = HURUF[i % 26]
            with st.expander(f"{hf} · {e['nama'] or 'Tanpa nama'}", expanded=not e["nama"]):
                nm = st.text_input(f"Nama {jenis} {hf}", e["nama"], key=f"bd_nm_{e['id']}",
                                   placeholder="Mis. Kota Pekanbaru" if pemda else "Mis. PT Maju Jaya")
                if nm != e["nama"]:
                    e["nama"] = nm
                fs = st.file_uploader("Unggah data (beberapa tahun)", type=["xlsx", "xls", "csv"],
                                      accept_multiple_files=True, key=f"bd_f_{e['id']}",
                                      help="Template Excel/CSV RISKOVA (banyak tahun dalam satu file), "
                                           "atau beberapa file Portal APBD (satu file per tahun).")
                tp = {}
                portal = [f for f in (fs or []) if f.name.lower().endswith((".xls", ".xlsx"))
                          and baca_portal_apbd(f.getvalue()) is not None]
                for j, f in enumerate(portal):
                    tp[f.name] = st.number_input(f"Tahun {f.name}", 2000, dt.date.today().year + 5,
                                                 min(int(th_awal) + j, dt.date.today().year + 5),
                                                 key=f"bd_th_{e['id']}_{f.name}")
                a, b = st.columns(2)
                if a.button("Baca file", key=f"bd_baca_{e['id']}", width="stretch", disabled=not fs):
                    k, _, _, pesan = baca_unggahan(fs, tp)
                    for m in pesan:
                        st.warning(m)
                    if k is not None:
                        e["keu"] = bersih_keu(k, sektor)
                        e.pop("edit", None)
                        e["ver"] += 1
                        st.rerun()
                if b.button("Isi contoh", key=f"bd_contoh_{e['id']}", width="stretch",
                            help="Isi dengan data ilustrasi untuk mencoba fitur."):
                    e["keu"] = contoh_pembanding(i)
                    e.pop("edit", None)
                    e["ver"] += 1
                    st.rerun()
                st.caption("Atau ketik/ubah langsung (rupiah penuh). Tambah baris untuk tahun lain:")
                e["edit"] = st.data_editor(
                    e["keu"], num_rows="dynamic", hide_index=True, width="stretch",
                    key=f"bd_ed_{e['id']}_{e['ver']}",
                    column_config={"Tahun": st.column_config.NumberColumn("Tahun", step=1, format="%d")}
                    | {c: st.column_config.NumberColumn(c.replace("_", " "), format="localized")
                       for c in KOLOM_KEU[sektor] if c != "Tahun"})
                if st.button(f"Hapus {jenis} {hf}", key=f"bd_hapus_{e['id']}"):
                    ss.banding.remove(e)
                    st.rerun()
        if st.button(f"+ Tambah {jenis} pembanding", width="stretch", key="bd_tambah"):
            ss.banding_ver += 1
            ss.banding.append({"id": ss.banding_ver, "nama": "", "ver": 0, "sektor": sektor,
                               "keu": keu_kosong(sektor, th_awal, th_akhir)})
            st.rerun()


# ======================== DETEKSI ANOMALI ========================
PENYEBAB = {
    ("pajak", "Naik"): [
        "Ada objek/wajib pajak baru besar (hotel, restoran, mal, proyek) atau perluasan basis pajak.",
        "Kenaikan tarif atau perubahan Perda / aturan pajak pada tahun itu.",
        "Penagihan tunggakan tahun lalu (pembayaran sekaligus) atau pemeriksaan/intensifikasi.",
        "Event khusus (musim liburan, acara nasional) yang menaikkan omzet sementara.",
        "Kemungkinan salah input: salah satuan (ribu vs rupiah), data dobel, atau salah tahun.",
    ],
    ("pajak", "Turun"): [
        "Penurunan aktivitas ekonomi (pandemi, bencana, penutupan usaha besar).",
        "Penurunan tarif, insentif/keringanan pajak, atau perubahan kewenangan pemungutan.",
        "Kepatuhan wajib pajak menurun atau ada tunggakan yang belum tertagih.",
        "Pergeseran pencatatan ke jenis pajak/tahun lain (reklasifikasi akun).",
        "Indikasi kebocoran penerimaan atau data belum lengkap — perlu dicek ke dokumen sumber.",
    ],
    ("keu", "Naik"): [
        "Tambahan transfer/dana dari pusat, penjualan besar, atau pendapatan satu kali (non-rutin).",
        "Proyek atau belanja besar baru (pembangunan, pembelian aset).",
        "Perubahan kebijakan akuntansi atau penggabungan unit/anak usaha.",
        "Kemungkinan salah input atau angka belum diaudit.",
    ],
    ("keu", "Turun"): [
        "Pemotongan transfer/anggaran, penurunan penjualan, atau kehilangan pelanggan besar.",
        "Proyek tertunda, refocusing anggaran, atau penghematan.",
        "Penghapusan aset/piutang atau kerugian satu kali.",
        "Kemungkinan data tahun itu belum lengkap (realisasi sementara).",
    ],
    ("capaian", "Rendah"): [
        "Target terlalu tinggi (tidak realistis) dibanding potensi.",
        "Pemungutan/penagihan belum optimal atau banyak wajib pajak menunggak.",
        "Penurunan aktivitas ekonomi pada sektor tersebut.",
    ],
    ("capaian", "Tinggi"): [
        "Target terlalu rendah (konservatif) sehingga mudah terlampaui.",
        "Ada penerimaan luar biasa (tunggakan tertagih, objek baru besar).",
    ],
    ("potensi", "Rendah"): [
        "Realisasi jauh di bawah pajak terhitung (dasar × tarif): indikasi potensi belum tergali.",
        "Dasar pengenaan mungkin dilaporkan lebih rendah, atau tarif yang diisi belum tepat.",
        "Perlu pendataan ulang objek pajak dan pemeriksaan kepatuhan.",
    ],
}


def deteksi_anomali(keu, pj, ambang=25):
    """Tandai tahun/jenis pajak yang naik-turun tidak wajar. Semua dihitung rumus, bukan AI.
    Aturan: perubahan tahunan >= ambang %, atau menyimpang >= 2 simpangan baku dari pola tahun lain,
    capaian target < 75% / > 125%, realisasi < 70% dari pajak terhitung."""
    temuan = []

    def cek(seri, objek, kelompok):
        s = pd.to_numeric(seri, errors="coerce").dropna().sort_index()
        if len(s) < 2:
            return
        th = list(s.index)
        g = {th[i]: bagi(s.iloc[i] - s.iloc[i - 1], abs(s.iloc[i - 1])) * 100 for i in range(1, len(s))}
        gv = pd.Series(g).dropna()
        if gv.empty:
            return
        med, sd = gv.median(), (gv.std() if len(gv) >= 3 else np.nan)
        for i in range(1, len(s)):
            t, v = th[i], g[th[i]]
            if not ada(v):
                continue
            alasan = []
            if abs(v) >= ambang:
                alasan.append(f"berubah {pct(v)} dari {th[i - 1]} (batas wajar ±{ambang}%)")
            if ada(sd) and sd > 0 and abs(v - med) >= 2 * sd and abs(v - med) >= ambang / 2:
                alasan.append(f"menyimpang jauh dari pola pertumbuhan biasa (median {pct(med)})")
            if alasan:
                arah = "Naik" if v > 0 else "Turun"
                temuan.append({"Tahun": int(t), "Objek": objek, "Kelompok": kelompok, "Arah": arah,
                               "Perubahan": v, "Sebelum": s.iloc[i - 1], "Sesudah": s.iloc[i],
                               "Keparahan": "Tinggi" if abs(v) >= 2 * ambang else "Sedang",
                               "Alasan": "; ".join(alasan), "Penyebab": PENYEBAB[(kelompok, arah)]})

    if pj is not None and not pj.empty:
        for jenis, d in pj.groupby("Jenis_Pajak"):
            cek(d.groupby("Tahun")["Realisasi"].sum(min_count=1), f"Realisasi {jenis}", "pajak")
            per = d.groupby("Tahun")[["Target", "Realisasi", "Pajak_Terhitung"]].sum(min_count=1)
            for t, r in per.iterrows():
                c = bagi(r["Realisasi"], r["Target"]) * 100
                if ada(c) and (c < 75 or c > 125):
                    arah = "Rendah" if c < 75 else "Tinggi"
                    temuan.append({"Tahun": int(t), "Objek": f"Capaian target {jenis}", "Kelompok": "capaian",
                                   "Arah": arah, "Perubahan": c - 100, "Sebelum": r["Target"], "Sesudah": r["Realisasi"],
                                   "Keparahan": "Tinggi" if (c < 60 or c > 150) else "Sedang",
                                   "Alasan": f"realisasi {pct(c)} dari target (wajar 75%–125%)",
                                   "Penyebab": PENYEBAB[("capaian", arah)]})
                p = bagi(r["Realisasi"], r["Pajak_Terhitung"]) * 100
                if ada(p) and p < 70:
                    temuan.append({"Tahun": int(t), "Objek": f"Potensi {jenis}", "Kelompok": "potensi",
                                   "Arah": "Rendah", "Perubahan": p - 100, "Sebelum": r["Pajak_Terhitung"],
                                   "Sesudah": r["Realisasi"], "Keparahan": "Tinggi" if p < 50 else "Sedang",
                                   "Alasan": f"realisasi hanya {pct(p)} dari pajak terhitung",
                                   "Penyebab": PENYEBAB[("potensi", "Rendah")]})
    if keu is not None and not keu.empty:
        k = keu.set_index("Tahun")
        for c in k.columns:
            cek(k[c], c.replace("_", " "), "keu")
    temuan.sort(key=lambda a: (a["Keparahan"] != "Tinggi", a["Tahun"], a["Objek"]))
    return temuan


# ------------------ PANEL KANAN: PENGATURAN --------------------
with kanan:
    with kartu("atur", "Pengaturan Analisis"):
        sektor = st.selectbox("1. Pilih sektor", SEKTOR, key="sektor")
        if sektor != ss.sektor_aktif:           # sektor diganti -> isian ikut berubah
            ss.sektor_aktif = sektor
            if ss.data_contoh:
                ss.keu, ss.pajak = contoh_data(sektor)
            ss.tarif = tarif_kosong(PAJAK_AWAL[sektor], 2022)
            ss.tarif_ver += 1
        pemda = sektor == "Pemerintah Daerah"
        st.markdown(pil("Mode: " + sektor, "Rendah" if pemda else "Sedang"), unsafe_allow_html=True)
        if pemda:
            nama = st.text_input("2. Nama daerah (ketik sendiri)", "Kabupaten Bengkalis",
                                 placeholder="Ketik nama daerah", key="nama_pemda")
        else:
            nama = st.text_input("2. Nama perusahaan (ketik sendiri)", "",
                                 placeholder="Ketik nama perusahaan", key="nama_swasta")
        pilihan = PAJAK_PILIHAN[sektor] + [p for p in ss.pajak_tambahan[sektor] if p not in PAJAK_PILIHAN[sektor]]
        daftar_pajak = st.multiselect("3. Jenis pajak (pilih atau ketik)", pilihan, default=PAJAK_AWAL[sektor],
                                      accept_new_options=True, key=f"pajak_{sektor}",
                                      placeholder="Ketik nama pajak lain, lalu Enter...")
        for p in daftar_pajak:                  # pajak yang diketik sendiri disimpan ke daftar
            if p not in pilihan:
                ss.pajak_tambahan[sektor].append(p)
        st.markdown("<div style='font-size:14px;margin-bottom:2px'>4. Periode</div>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        tahun_ini = dt.date.today().year
        th_awal = c1.number_input("Tahun awal", 2000, tahun_ini + 5, 2022, key="th_awal", label_visibility="collapsed")
        th_akhir = c2.number_input("Tahun akhir", 2000, tahun_ini + 5, 2024, key="th_akhir", label_visibility="collapsed")
        periode_ok = th_akhir >= th_awal
        if not periode_ok:
            st.error("Tahun akhir tidak boleh lebih kecil dari tahun awal.")
        berkas = st.file_uploader("Unggah data", type=["xlsx", "xls", "csv", "docx", "pdf"],
                                  accept_multiple_files=True, key="berkas",
                                  help="Excel/CSV dibaca langsung. Word/PDF hanya dibaca teksnya.")
        tahun_portal = {}
        _portal = [f for f in (berkas or []) if f.name.lower().endswith((".xls", ".xlsx"))
                   and baca_portal_apbd(f.getvalue()) is not None]
        if _portal:
            st.caption("File dari **Portal APBD** tidak memuat tahun. Pilih tahun untuk tiap file:")
            for i, f in enumerate(_portal):
                tahun_portal[f.name] = st.number_input(
                    f.name, 2000, tahun_ini + 5, min(int(th_awal) + i, tahun_ini + 5),
                    key=f"th_portal_{f.name}")
            if len(set(tahun_portal.values())) < len(_portal):
                st.error("Ada file dengan tahun yang sama. Tiap file harus beda tahun.")
        st.caption("5. Tarif & golongan diisi di menu **Analisis Pajak**.")
        if st.button("Analisis", width="stretch", key="btn_analisis"):
            if not periode_ok:
                st.toast("Perbaiki periode terlebih dahulu.")
            else:
                if berkas:
                    k_baru, p_baru, teks, pesan = baca_unggahan(berkas, tahun_portal)
                    ss.portal = bool(_portal) and k_baru is not None
                    if ss.portal:
                        pesan.append("Data Portal APBD terbaca. Portal hanya memuat **total Pajak Daerah** "
                                     "(tanpa rincian per jenis pajak dan tanpa dasar pengenaan).")
                    if k_baru is not None:
                        ss.keu, ss.data_contoh = k_baru, False
                        if p_baru is None:
                            ss.pajak = pd.DataFrame(columns=KOLOM_PAJAK)
                    if p_baru is not None:
                        ss.pajak, ss.data_contoh = p_baru, False
                    if teks:
                        ss.dokumen = teks
                    for m in pesan:
                        st.warning(m)
                st.toast("Analisis diperbarui.")
    kartu_input_banding()

# Samakan tabel tarif dengan jenis pajak yang dipilih
_punya = set(ss.tarif["Jenis_Pajak"].astype(str).str.strip().str.lower())
_baru = [p for p in daftar_pajak if p.strip().lower() not in _punya]
if _baru:
    ss.tarif = pd.concat([ss.tarif, tarif_kosong(_baru, th_awal)], ignore_index=True)
    ss.tarif_ver += 1


# -------------------------- HITUNG -----------------------------
def analisis():
    keu = ss.keu.copy()
    pajak = ss.pajak.copy()
    for c in KOLOM_KEU[sektor]:
        if c not in keu.columns:
            keu[c] = np.nan
    for c in KOLOM_PAJAK:
        if c not in pajak.columns:
            pajak[c] = np.nan
    catatan = periksa_data(ss.keu, ss.pajak, sektor, th_awal, max(th_awal, th_akhir), daftar_pajak)
    keu["Tahun"] = pd.to_numeric(keu["Tahun"], errors="coerce")
    keu = keu.dropna(subset=["Tahun"]).drop_duplicates("Tahun")
    keu["Tahun"] = keu["Tahun"].astype(int)
    for c in keu.columns:
        if c != "Tahun":
            keu[c] = pd.to_numeric(keu[c], errors="coerce")
    keu = keu[(keu["Tahun"] >= th_awal) & (keu["Tahun"] <= th_akhir)].sort_values("Tahun").reset_index(drop=True)
    pajak["Tahun"] = pd.to_numeric(pajak["Tahun"], errors="coerce")
    pajak = pajak.dropna(subset=["Tahun"])
    pajak["Tahun"] = pajak["Tahun"].astype(int)
    pajak["Golongan"] = pajak["Golongan"].fillna("").astype(str)
    pilih = [p.strip().lower() for p in daftar_pajak]
    if ss.portal and "pajak daerah" not in pilih:   # data Portal APBD hanya punya total Pajak Daerah
        pilih.append("pajak daerah")
    pajak = pajak[(pajak["Tahun"] >= th_awal) & (pajak["Tahun"] <= th_akhir)
                  & pajak["Jenis_Pajak"].astype(str).str.strip().str.lower().isin(pilih)].reset_index(drop=True)

    rasio = hitung_rasio(keu, sektor) if not keu.empty else pd.DataFrame(columns=["Tahun"])
    pj = hitung_pajak(pajak, ss.tarif)
    risiko = [r for r in (hitung_risiko_tahun(t, keu, rasio, pj, sektor, ss.bobot) for t in keu["Tahun"]) if r]

    tarif_pilih = ss.tarif[ss.tarif["Jenis_Pajak"].astype(str).str.strip().str.lower().isin(pilih)]
    tarif_kosong_ = bool(pd.to_numeric(tarif_pilih["Tarif_Persen"], errors="coerce").isna().any()) or tarif_pilih.empty
    lewat = tarif_pilih[pd.to_numeric(tarif_pilih["Tarif_Persen"], errors="coerce")
                        > pd.to_numeric(tarif_pilih["Batas_Maks_Persen"], errors="coerce")]
    for _, r in lewat.iterrows():
        catatan.append(("warning", f"Tarif {r['Jenis_Pajak']} ({angka(r['Tarif_Persen'])}%) melewati batas "
                                   f"maksimum yang Anda isi ({angka(r['Batas_Maks_Persen'])}%)."))

    kol_utama, label_utama = ("Total_Pendapatan", "Total pendapatan") if pemda else ("Penjualan", "Penjualan")
    nilai_utama = keu[kol_utama].iloc[-1] if not keu.empty else np.nan
    prediksi = buat_prediksi(keu["Tahun"], keu[kol_utama], 1) if not keu.empty else None

    kepatuhan = np.nan
    if not pj.empty:
        pa = pj[pj["Tahun"] == pj["Tahun"].max()]
        if {"WP_Terdaftar", "WP_Patuh"} <= set(pa.columns):
            kepatuhan = bagi(pd.to_numeric(pa["WP_Patuh"], errors="coerce").sum(),
                             pd.to_numeric(pa["WP_Terdaftar"], errors="coerce").sum()) * 100
        if not ada(kepatuhan) and pa["Pajak_Terhitung"].notna().any():
            kepatuhan = min(100, bagi(pa.loc[pa["Pajak_Terhitung"].notna(), "Realisasi"].sum(),
                                      pa["Pajak_Terhitung"].sum()) * 100)

    h = dict(sektor=sektor, nama=nama, th_awal=int(th_awal), th_akhir=int(th_akhir), daftar_pajak=daftar_pajak,
             keu=keu, pajak=pajak, rasio=rasio, pj=pj, risiko=risiko, catatan=catatan,
             tarif_kosong=tarif_kosong_, label_utama=label_utama, kol_utama=kol_utama,
             nilai_utama=nilai_utama, prediksi=prediksi, kepatuhan=kepatuhan)
    h["rekomendasi"] = buat_rekomendasi(h)
    if risiko:
        s = risiko[-1]["Skor"]
        h["kesimpulan"] = (f"Tingkat risiko {nama or sektor} tahun {risiko[-1]['Tahun']} adalah {pct(s)} "
                           f"({tingkat_risiko(s, ss.batas)}). Penyumbang terbesar: "
                           f"{max((v, c) for c, v in risiko[-1]['Kategori'].items() if v is not None)[1].lower()}.")
    else:
        h["kesimpulan"] = "Data belum cukup untuk menarik kesimpulan."
    return h


H = analisis()
H["anomali"] = deteksi_anomali(H["keu"], H["pj"], ss.ambang)
akhir = H["risiko"][-1] if H["risiko"] else None
skor_akhir = akhir["Skor"] if akhir else np.nan
tingkat_akhir = tingkat_risiko(skor_akhir, ss.batas)


# ----------------------- BAGIAN BERSAMA ------------------------
def kepala():
    a, b = st.columns([4, 1.4])
    a.markdown("<div class='rk-tag'>Data yang tepat, keputusan yang lebih baik</div>", unsafe_allow_html=True)
    n = len(H["catatan"]) + (1 if H["tarif_kosong"] else 0) + len(H["anomali"])
    b.markdown(f"<div class='rk-user'>🔔 {n} &nbsp;·&nbsp; 👤 Pengguna</div>", unsafe_allow_html=True)
    if ss.data_contoh:
        st.info("Yang tampil sekarang adalah **data contoh** (ilustrasi). Unggah data Anda di panel kanan, lalu klik **Analisis**.")


def peringatan():
    for jenis, m in H["catatan"]:
        (st.error if jenis == "error" else st.warning)(m)
    if H["tarif_kosong"]:
        st.warning("Tarif pajak belum diisi. Isi tarif di menu **Analisis Pajak** agar pajak bisa dihitung.")


def kartu_risiko(key):
    with kartu(f"risiko_{key}", "Analisis Risiko"):
        if not akhir:
            st.write("Data belum tersedia.")
            return
        a, b, c = st.columns([1.1, 1.2, 1.7])
        with a:
            gambar(grafik_gauge(skor_akhir, ss.batas), f"gauge_{key}")
            st.markdown(f"<div class='rk-center'><div class='rk-big'>{pct(skor_akhir)}</div>"
                        f"{pil(tingkat_akhir)}</div>", unsafe_allow_html=True)
        with b:
            st.markdown("<div class='rk-sub' style='font-weight:700;margin-top:18px'>Rincian risiko (skor)</div>",
                        unsafe_allow_html=True)
            for kat in KATEGORI_RISIKO:
                s = akhir["Kategori"][kat]
                st.markdown(f"<div class='rk-row'><span>{kat}</span><b>{angka(s, 1) if s is not None else '–'}</b></div>",
                            unsafe_allow_html=True)
            st.caption("Bobot: " + " · ".join(f"{k} {v}%" for k, v in ss.bobot.items()))
        with c:
            st.markdown(f"<div class='rk-sub rk-center' style='font-weight:700'>Tren risiko {len(H['risiko'])} tahun</div>",
                        unsafe_allow_html=True)
            fig = grafik_garis([r["Tahun"] for r in H["risiko"]], [r["Skor"] for r in H["risiko"]],
                               "Skor risiko", "%", tinggi=200)
            fig.update_yaxes(range=[0, 110], showticklabels=False)
            gambar(fig, f"tren_{key}")


def kartu_rekomendasi(key):
    with kartu(f"biru_rek_{key}".replace("biru_", "biru"), "Rekomendasi Strategis"):
        st.markdown("\n".join(f"{i}. {r}" for i, r in enumerate(H["rekomendasi"], 1)))


def tabel_tarif_tampil():
    t = ss.tarif[ss.tarif["Jenis_Pajak"].isin(daftar_pajak)]
    kol = "Golongan" if pemda else "Dasar pengenaan"
    return pd.DataFrame({
        "Jenis pajak": t["Jenis_Pajak"].values,
        kol: [g if str(g).strip() else ("[golongan]" if pemda else "[dasar]") for g in t["Golongan"].values],
        "Tarif": [pct(v, 2) if ada(v) else ("[% dari Perda]" if pemda else "[% dari aturan]")
                  for v in pd.to_numeric(t["Tarif_Persen"], errors="coerce").values],
    })


# --------------------------- HALAMAN ---------------------------
def hal_beranda():
    tanya = next((m["content"] for m in reversed(ss.chat) if m["role"] == "user"), None)
    st.markdown("<div class='rk-bubble'>" + (tanya or
                f"Tampilkan analisis risiko dan pajak untuk {'sektor pemerintahan' if pemda else 'perusahaan'} "
                "dengan data terbaru, serta rekomendasi strategisnya.") + "</div>", unsafe_allow_html=True)
    if tanya:
        with kartu("jawab", "Jawaban RISKOVA AI"):
            st.markdown(ss.chat[-1]["content"])
    kartu_risiko("beranda")
    a, b = st.columns(2)
    with a:
        with kartu("pajak_bar", "Realisasi Penerimaan Pajak" if pemda else "Realisasi Pembayaran Pajak"):
            if H["pj"].empty:
                st.write("Data pajak belum tersedia.")
            else:
                tot = H["pj"].groupby("Tahun")["Realisasi"].sum()
                gambar(grafik_batang(tot.index, {"Realisasi": tot.values}, 300,
                                     teks=[rp(v).replace("Rp", "") for v in tot.values]), "bar_beranda")
    with b:
        with kartu("tarif_lihat", "Modul Tarif & Golongan " + ("Pajak Daerah" if pemda else "Pajak")):
            st.dataframe(tabel_tarif_tampil(), hide_index=True, width="stretch")
            st.caption("Tarif bisa diedit per daerah di menu **Analisis Pajak**, lengkap dengan sumber aturan dan tanggal berlaku.")
    kartu_rekomendasi("beranda")
    kolom_input("beranda", H)


def hal_chat():
    kiri_c, kanan_c = st.columns([1.15, 3], gap="small")
    with kiri_c:
        with kartu("riwayat", "Riwayat chat", f"{len(ss.riwayat)} percakapan"):
            if st.button("+ Percakapan baru", width="stretch", key="chat_baru"):
                if ss.chat:                     # jangan membuat percakapan kosong berulang
                    chat_baru()
                st.rerun()
            cari = st.text_input("Cari riwayat", placeholder="Cari...", key="cari_riwayat",
                                 label_visibility="collapsed")
            for cid in sorted(ss.riwayat, reverse=True):
                r = ss.riwayat[cid]
                if not r["pesan"] and cid != ss.chat_id:
                    continue
                if cari and cari.lower() not in (r["judul"] + " ".join(m["content"] for m in r["pesan"])).lower():
                    continue
                aktif = cid == ss.chat_id
                label = ("▶ " if aktif else "") + r["judul"]
                if st.button(label, key=f"buka_{cid}", width="stretch", type="primary" if aktif else "secondary",
                             help=f"{r['waktu']} · {len(r['pesan']) // 2} pertanyaan"):
                    buka_chat(cid)
                    st.rerun()
    with kanan_c:
        judul = ss.riwayat[ss.chat_id]["judul"]
        with kartu("chat", "Chat AI · " + judul,
                   "AI menjelaskan angka yang sudah dihitung sistem. Jika data tidak ada, AI akan mengatakannya."):
            if not ss.chat:
                st.markdown("**Contoh pertanyaan:**")
                contoh = (["Bandingkan realisasi PAD dan target selama tiga tahun.",
                           "Apa arti rasio kemandirian daerah ini?",
                           "Buat rekomendasi untuk menekan risiko yang ditemukan."] if pemda else
                          ["Bagaimana kesehatan keuangan perusahaan ini?",
                           "Apa arti debt to equity perusahaan ini?",
                           "Buat rekomendasi untuk menekan risiko yang ditemukan."])
                if ss.banding:
                    contoh.append("Bandingkan data utama dengan pembanding, siapa yang lebih baik?")
                if H["anomali"]:
                    contoh.append("Jelaskan keanehan data yang ditemukan dan kemungkinan penyebabnya.")
                for i, c in enumerate(contoh):
                    if st.button(c, key=f"contoh_{i}"):
                        kirim_pertanyaan(c, H)
            for m in ss.chat:
                with st.chat_message(m["role"], avatar="👤" if m["role"] == "user" else "🛡️"):
                    st.markdown(m["content"])
        kolom_input("chat", H)
        if ss.chat:
            a, b = st.columns(2)
            teks = "\n\n".join(("PENGGUNA: " if m["role"] == "user" else "RISKOVA AI: ") + m["content"]
                               for m in ss.chat)
            a.download_button("Unduh percakapan (.txt)", teks, f"Chat_RISKOVA_{ss.chat_id}.txt",
                              width="stretch", key="unduh_chat")
            if b.button("Hapus percakapan ini", width="stretch", key="hapus_chat"):
                hapus_chat(ss.chat_id)
                st.rerun()


def hal_risiko():
    kartu_risiko("hal")
    if not akhir:
        return
    with kartu("risiko_rinci", f"Rincian penyebab ({akhir['Tahun']})",
               "Skor 0–100, makin besar makin berisiko. Skor dihitung dari data, bukan oleh AI."):
        st.dataframe(pd.DataFrame([{
            "Kategori": k, "Skor": angka(akhir["Kategori"][k], 1) if akhir["Kategori"][k] is not None else "–",
            "Tingkat": tingkat_risiko(akhir["Kategori"][k], ss.batas) if akhir["Kategori"][k] is not None else "–",
            "Bobot": f"{ss.bobot[k]}%", "Data penyebab": akhir["Sebab"][k]} for k in KATEGORI_RISIKO]),
            hide_index=True, width="stretch")
        st.caption("Aplikasi tidak menyimpulkan adanya fraud tanpa bukti. Temuan ditulis sebagai indikasi yang perlu ditinjau.")
    with kartu("risiko_tahun", "Perbandingan antar tahun"):
        tr = tabel_risiko(H)
        gambar(grafik_batang(tr["Tahun"], {k: tr[k].values for k in KATEGORI_RISIKO}, 320, rupiah=False), "bar_risiko")
    kartu_rekomendasi("risiko")


def hal_pajak():
    with kartu("tarif_edit", "Tarif & " + ("golongan" if pemda else "dasar pengenaan") + " (isi sendiri)",
               "Tarif tidak dipatok aplikasi. Isi sesuai " + ("Perda daerah" if pemda else "aturan pajak")
               + " yang berlaku. Jika tarif berubah, tambah baris baru dengan tahun berlaku yang baru; "
                 "data tahun lama tetap dihitung dengan tarif lamanya."):
        with st.form("form_tarif", border=False):
            edit = st.data_editor(
                ss.tarif, num_rows="dynamic", hide_index=True, width="stretch", key=f"tarif_ed_{ss.tarif_ver}",
                column_config={
                    "Jenis_Pajak": st.column_config.TextColumn("Jenis pajak", required=True),
                    "Golongan": st.column_config.TextColumn("Golongan" if pemda else "Dasar pengenaan",
                                                           help="Kosongkan bila tarif berlaku untuk semua golongan."),
                    "Tarif_Persen": st.column_config.NumberColumn("Tarif (%)", min_value=0.0, max_value=100.0, format="%.2f"),
                    "Batas_Maks_Persen": st.column_config.NumberColumn(
                        "Batas maks (%)", min_value=0.0, max_value=100.0, format="%.2f",
                        help="Opsional. Isi batas maksimum menurut UU HKPD (UU No. 1 Tahun 2022)."),
                    "Sumber_Aturan": st.column_config.TextColumn("Sumber aturan" + (" (nomor Perda)" if pemda else "")),
                    "Berlaku_Mulai": st.column_config.NumberColumn("Berlaku mulai (tahun)", min_value=1990,
                                                                  max_value=2100, step=1, format="%d"),
                })
            if st.form_submit_button("Simpan tarif"):
                e = edit.copy()
                e = e[e["Jenis_Pajak"].fillna("").astype(str).str.strip() != ""]
                e["Golongan"] = e["Golongan"].fillna("").astype(str)
                e["Sumber_Aturan"] = e["Sumber_Aturan"].fillna("").astype(str)
                e["Berlaku_Mulai"] = pd.to_numeric(e["Berlaku_Mulai"], errors="coerce").fillna(th_awal).astype(int)
                ss.tarif = e.reset_index(drop=True)
                ss.tarif_ver += 1
                st.rerun()
    peringatan()
    pj = H["pj"]
    if pj.empty:
        st.info("Data pajak untuk jenis pajak dan periode yang dipilih belum tersedia.")
        return
    with kartu("pajak_hasil", "Perhitungan pajak", "Pajak terhitung = dasar pengenaan × tarif"):
        tampil = pd.DataFrame({
            "Tahun": pj["Tahun"], "Jenis pajak": pj["Jenis_Pajak"], "Golongan": pj["Golongan"],
            "Dasar pengenaan": pj["Dasar_Pengenaan"].map(rp),
            "Tarif": pj["Tarif_Persen"].map(lambda v: pct(v, 2) if ada(v) else "belum diisi"),
            "Pajak terhitung": pj["Pajak_Terhitung"].map(rp), "Target": pj["Target"].map(rp),
            "Realisasi": pj["Realisasi"].map(rp), "Selisih (realisasi − terhitung)": pj["Selisih_Realisasi"].map(rp),
            "Capaian target": pj["Capaian_Target_Persen"].map(pct)})
        st.dataframe(tampil, hide_index=True, width="stretch")
        with st.expander("Lihat langkah hitung"):
            ada_tarif = pj[pj["Tarif_Persen"].notna()]
            if ada_tarif.empty:
                st.write("Tarif belum diisi, jadi belum ada yang dihitung.")
            for r in ada_tarif.itertuples():
                st.markdown(f"- **{r.Jenis_Pajak}** {('(' + r.Golongan + ')') if r.Golongan else ''} {r.Tahun}: "
                            f"{rp(r.Dasar_Pengenaan)} × {pct(r.Tarif_Persen, 2)} = **{rp(r.Pajak_Terhitung)}**")
        st.caption("Hasil perhitungan pajak perlu ditinjau pengguna atau tenaga pajak sebelum dipakai untuk pelaporan atau keputusan resmi.")
    th = int(pj["Tahun"].max())
    pa = pj[pj["Tahun"] == th].groupby("Jenis_Pajak")[["Pajak_Terhitung", "Target", "Realisasi"]].sum(min_count=1)
    with kartu("pajak_banding", f"Potensi, target, dan realisasi ({th})"):
        gambar(grafik_batang(pa.index, {"Pajak terhitung": pa["Pajak_Terhitung"].values,
                                        "Target": pa["Target"].values, "Realisasi": pa["Realisasi"].values}, 330),
               "bar_pajak")
    with kartu("simulasi", "Simulasi perubahan tarif"):
        bisa = pj[(pj["Tahun"] == th) & pj["Tarif_Persen"].notna()]
        if bisa.empty:
            st.write("Isi tarif terlebih dahulu untuk menjalankan simulasi.")
        else:
            opsi = [f"{r.Jenis_Pajak} | {r.Golongan}" for r in bisa.itertuples()]
            a, b = st.columns(2)
            pilih = a.selectbox("Jenis pajak", opsi, key="sim_pajak")
            r = bisa.iloc[opsi.index(pilih)]
            baru = b.number_input("Tarif baru (%)", 0.0, 100.0, float(r["Tarif_Persen"]), 0.5, key=f"sim_{pilih}")
            kini, sim = r["Pajak_Terhitung"], r["Dasar_Pengenaan"] * baru / 100
            c1, c2, c3 = st.columns(3)
            c1.metric("Dengan tarif sekarang", rp(kini))
            c2.metric("Dengan tarif baru", rp(sim))
            c3.metric("Perubahan", rp(sim - kini), pct(bagi(sim - kini, kini) * 100))
            st.caption(f"Asumsi: dasar pengenaan sama dengan tahun {th} ({rp(r['Dasar_Pengenaan'])}) dan perilaku "
                       "wajib pajak tidak berubah. Ini perkiraan, bukan jaminan.")


def hal_keuangan():
    ra = H["rasio"]
    if ra.empty:
        st.info("Data keuangan untuk periode yang dipilih belum tersedia.")
        return
    th = int(ra["Tahun"].iloc[-1])
    with kartu("rasio", f"Rasio keuangan {'daerah (APBD/LKPD)' if pemda else 'perusahaan'} – {th}"):
        st.dataframe(tabel_rasio_tampil(H), hide_index=True, width="stretch")
        st.caption("Batas kategori mengikuti acuan umum analisis rasio dan dapat berbeda antar acuan.")
    kol = [c for c in ra.columns if c != "Tahun"]
    with kartu("rasio_tren", "Perbandingan antar periode"):
        pilih = st.selectbox("Pilih rasio", kol, key="rasio_pilih")
        gambar(grafik_garis(ra["Tahun"].tolist(), ra[pilih].tolist(), pilih, ARTI_RASIO[pilih][1], tinggi=280), "garis_rasio")
        t = ra.copy()
        for c in kol:
            t[c] = t[c].map(lambda v: angka(v))
        st.dataframe(t, hide_index=True, width="stretch")
    with kartu("rasio_ai", "Penjelasan AI"):
        if st.button("Jelaskan rasio ini dengan bahasa sederhana", key="btn_jelas"):
            ss.menu_tujuan = "Chat AI"
            kirim_pertanyaan(f"Jelaskan arti semua rasio keuangan tahun {th} dengan bahasa sederhana, "
                             "apa yang baik, apa yang perlu diwaspadai.", H)
        st.caption("Jawaban muncul di menu **Chat AI** dan di **Beranda**.")


def hal_data():
    with kartu("unggah", "Data", "Excel dan CSV dibaca langsung. Gunakan template agar format seragam."):
        st.download_button("Unduh template Excel", template_excel(sektor), f"template_riskova_{'pemda' if pemda else 'swasta'}.xlsx",
                           key="unduh_template")
        st.caption("Template berisi 2 lembar: **Keuangan** (satu baris per tahun) dan **Pajak** "
                   "(satu baris per tahun, jenis pajak, dan golongan). Semua nilai dalam rupiah penuh.")
        peringatan()
        if not H["catatan"]:
            st.success("Pemeriksaan data: kolom lengkap, periode lengkap, tidak ada tahun ganda.")
        t1, t2 = st.tabs(["Keuangan", "Pajak"])
        t1.dataframe(tabel_rupiah(H["keu"]), hide_index=True, width="stretch")
        t2.dataframe(tabel_rupiah(H["pajak"]), hide_index=True, width="stretch")
        if ss.dokumen:
            with st.expander("Teks dari Word / PDF yang diunggah"):
                st.warning("Angka dari Word/PDF rawan salah baca, jadi **tidak dihitung otomatis**. Periksa teks di bawah, "
                           "lalu masukkan angka yang benar ke template Excel. AI hanya memakainya sebagai bahan bacaan.")
                st.text(ss.dokumen[:5000])
    keu = H["keu"]
    if keu.empty:
        return
    a, b = st.columns(2)
    with a:
        with kartu("g_target", "Target vs realisasi"):
            if pemda:
                gambar(grafik_batang(keu["Tahun"], {"Target PAD": keu["PAD_Target"].values,
                                                    "Realisasi PAD": keu["PAD_Realisasi"].values}, 300), "g1")
            else:
                tot = H["pj"].groupby("Tahun")[["Target", "Realisasi"]].sum() if not H["pj"].empty else pd.DataFrame()
                if tot.empty:
                    st.write("Data pajak belum tersedia.")
                else:
                    gambar(grafik_batang(tot.index, {"Target pajak": tot["Target"].values,
                                                     "Realisasi pajak": tot["Realisasi"].values}, 300), "g1")
    with b:
        r = keu.iloc[-1]
        with kartu("g_donut", f"Komposisi ({int(r['Tahun'])})"):
            if pemda:
                lain = max(0, r["Total_Pendapatan"] - r["PAD_Realisasi"] - r["Pendapatan_Transfer"])
                gambar(grafik_donut(["PAD", "Transfer", "Lain-lain"],
                                    [r["PAD_Realisasi"], r["Pendapatan_Transfer"], lain], "Pendapatan", tinggi=300), "g2")
            else:
                gambar(grafik_donut(["Utang", "Ekuitas"], [r["Total_Utang"], r["Ekuitas"]], "Pendanaan", tinggi=300), "g2")
    with kartu("g_prediksi", "Tren dan prediksi"):
        kol_num = [c for c in keu.columns if c != "Tahun"]
        c1, c2, c3 = st.columns(3)
        pilih = c1.selectbox("Data", kol_num, index=kol_num.index(H["kol_utama"]), key="pred_data")
        metode = c2.selectbox("Metode", ["Garis tren", "Rata-rata pertumbuhan"], key="pred_metode")
        n = c3.slider("Tahun ke depan", 1, 3, 1, key="pred_n")
        pr = buat_prediksi(keu["Tahun"], keu[pilih], n, metode)
        fig = grafik_garis(keu["Tahun"].tolist(), (keu[pilih] / 1e9).tolist(), "Data nyata (Rp miliar)", "",
                           pr[0] if pr else None, [v / 1e9 for v in pr[1]] if pr else None, tinggi=320)
        gambar(fig, "g3")
        if pr:
            st.markdown(" · ".join(f"**{t}**: {rp(v)}" for t, v in zip(*pr)))
            st.caption("Garis putus-putus adalah perkiraan. Prediksi bukan jaminan.")
        else:
            st.warning("Prediksi membutuhkan minimal 3 tahun data.")


def hal_laporan():
    with kartu("laporan", "Laporan", "Laporan memuat tanggal, sumber data, asumsi, dan catatan batas AI."):
        st.dataframe(pd.DataFrame(list(parameter(H).items()), columns=["Parameter", "Nilai"]),
                     hide_index=True, width="stretch")
        nm = (nama or sektor).replace(" ", "_")
        a, b, c = st.columns(3)
        try:
            a.download_button("Unduh PDF", laporan_pdf(H), f"Laporan_RISKOVA_{nm}.pdf", "application/pdf",
                              width="stretch", key="unduh_pdf")
        except Exception as e:
            a.error(f"PDF gagal dibuat: {e}")
        b.download_button("Unduh Excel", laporan_excel(H), f"Laporan_RISKOVA_{nm}.xlsx", width="stretch", key="unduh_xlsx")
        simpan = {"sektor": sektor, "nama": nama, "pajak": daftar_pajak, "th_awal": int(th_awal),
                  "th_akhir": int(th_akhir), "bobot": ss.bobot, "batas": ss.batas,
                  "tarif": json.loads(ss.tarif.to_json(orient="records"))}
        c.download_button("Simpan pengaturan & tarif", json.dumps(simpan, indent=2), f"Pengaturan_RISKOVA_{nm}.json",
                          width="stretch", key="unduh_json")
        st.caption("File pengaturan bisa dibuka kembali lewat menu **Pengaturan**.")
    with kartu("laporan_ringkas", "Ringkasan"):
        st.write(H["kesimpulan"])
        st.markdown("\n".join(f"{i}. {r}" for i, r in enumerate(H["rekomendasi"], 1)))
        st.caption(CATATAN_AI)


def hal_pengaturan():
    with kartu("set_ai", "Kunci API Groq (untuk Chat AI)"):
        st.write("Status: " + ("✅ kunci tersedia" if kunci_api() else "❌ belum ada kunci"))
        k = st.text_input("Kunci API Groq", value=ss.api_key, type="password", placeholder="gsk_...", key="in_api",
                          help="Hanya dipakai selama aplikasi dibuka. Untuk permanen, simpan GROQ_API_KEY di Streamlit Secrets.")
        m = st.selectbox("Model", MODEL_GROQ, index=MODEL_GROQ.index(ss.model), key="in_model")
        if k != ss.api_key or m != ss.model:
            ss.api_key, ss.model = k, m
            st.rerun()
    with kartu("set_bobot", "Bobot risiko (%)", "Menentukan seberapa besar pengaruh tiap kategori pada skor total."):
        kol = st.columns(4)
        baru = {kat: kol[i].number_input(kat, 0, 100, int(ss.bobot[kat]), 1, key=f"bobot_{kat}")
                for i, kat in enumerate(KATEGORI_RISIKO)}
        if sum(baru.values()) == 0:
            st.error("Total bobot tidak boleh 0.")
        elif baru != ss.bobot:
            ss.bobot = baru
            st.rerun()
        st.caption(f"Total bobot: {sum(baru.values())}% (bila bukan 100%, bobot dihitung secara proporsional).")
    with kartu("set_batas", "Batas tingkat risiko", "Rendah < Sedang < Tinggi < Kritis"):
        kol = st.columns(3)
        b1 = kol[0].number_input("Mulai Sedang", 1, 98, int(ss.batas["Sedang"]), key="batas_s")
        b2 = kol[1].number_input("Mulai Tinggi", 2, 99, int(ss.batas["Tinggi"]), key="batas_t")
        b3 = kol[2].number_input("Mulai Kritis", 3, 100, int(ss.batas["Kritis"]), key="batas_k")
        if not (b1 < b2 < b3):
            st.error("Urutan batas harus: Sedang < Tinggi < Kritis.")
        elif {"Sedang": b1, "Tinggi": b2, "Kritis": b3} != ss.batas:
            ss.batas = {"Sedang": b1, "Tinggi": b2, "Kritis": b3}
            st.rerun()
    with kartu("set_buka", "Buka kembali pengaturan & tarif"):
        f = st.file_uploader("File pengaturan (.json) dari menu Laporan", type=["json"], key="buka_json")
        if f and st.button("Terapkan", key="btn_terap"):
            try:
                d = json.load(f)
                ss.bobot, ss.batas = d["bobot"], d["batas"]
                t = pd.DataFrame(d["tarif"])
                ss.tarif = t[KOLOM_TARIF] if not t.empty else tarif_kosong([], th_awal)
                ss.tarif_ver += 1
                st.success("Bobot, batas, dan tarif sudah diterapkan.")
            except Exception as e:
                st.error(f"File tidak bisa dibaca: {e}")
    with kartu("set_reset", "Data"):
        if st.button("Kembali ke data contoh", key="btn_reset"):
            ss.keu, ss.pajak = contoh_data(sektor)
            ss.data_contoh, ss.dokumen = True, ""
            st.rerun()


def hal_banding():
    jenis = "daerah" if pemda else "perusahaan"
    ent = daftar_entitas()
    if len(ent) < 2:
        with kartu("bd_kosong", f"Perbandingan {jenis}"):
            st.info(f"Belum ada {jenis} pembanding. Klik **+ Tambah {jenis} pembanding** di panel kanan, "
                    "isi nama, lalu unggah data atau ketik datanya (bisa beberapa tahun).")
        return
    kosong = [l for l, k in ent if k.empty]
    if kosong:
        st.warning("Data belum diisi untuk: " + ", ".join(kosong) + f" (periode {th_awal}–{th_akhir}).")
    ent = [(l, k) for l, k in ent if not k.empty]
    kol = [c for c in KOLOM_KEU[sektor] if c != "Tahun"]
    with kartu("bd_nilai", f"Perbandingan nilai antar {jenis}", f"Periode {th_awal}–{th_akhir}"):
        pilih = st.selectbox("Indikator", kol, index=kol.index(H["kol_utama"]), key="bd_kol",
                             format_func=lambda c: c.replace("_", " "))
        fig = go.Figure()
        warna = [BIRU, HIJAU, KUNING, MERAH, BIRU_MUDA, ABU, NAVY]
        for i, (l, k) in enumerate(ent):
            fig.add_trace(go.Scatter(x=[str(t) for t in k["Tahun"]], y=k[pilih] / 1e9, name=l,
                                     mode="lines+markers", line=dict(color=warna[i % len(warna)], width=3),
                                     hovertemplate="%{x}: Rp%{y:,.2f} miliar"))
        fig = tata(fig, 320)
        fig.update_yaxes(title_text="Rp miliar", tickformat=",.0f")
        gambar(fig, "bd_garis")
        tahun = sorted({t for _, k in ent for t in k["Tahun"]})
        tabel = pd.DataFrame({"Tahun": [str(t) for t in tahun]})
        for l, k in ent:
            m = dict(zip(k["Tahun"], k[pilih]))
            tabel[l] = [rp_penuh(m.get(t, np.nan)) for t in tahun]
        st.dataframe(tabel, hide_index=True, width="stretch")
        ring = []
        for l, k in ent:
            s = k[["Tahun", pilih]].dropna()
            tumbuh = np.nan
            if len(s) >= 2 and s[pilih].iloc[0] > 0 and s[pilih].iloc[-1] > 0:
                n = s["Tahun"].iloc[-1] - s["Tahun"].iloc[0]
                tumbuh = ((s[pilih].iloc[-1] / s[pilih].iloc[0]) ** (1 / n) - 1) * 100 if n else np.nan
            ring.append({"Entitas": l, "Tahun terakhir": str(int(s["Tahun"].iloc[-1])) if len(s) else "–",
                         "Nilai terakhir": s[pilih].iloc[-1] if len(s) else np.nan,
                         "Pertumbuhan rata-rata/tahun": tumbuh})
        ring = pd.DataFrame(ring).sort_values("Nilai terakhir", ascending=False, na_position="last")
        ring.insert(0, "Peringkat", range(1, len(ring) + 1))
        ring["Nilai terakhir"] = ring["Nilai terakhir"].map(rp_penuh)
        ring["Pertumbuhan rata-rata/tahun"] = ring["Pertumbuhan rata-rata/tahun"].map(pct)
        st.markdown("**Peringkat**")
        st.dataframe(ring, hide_index=True, width="stretch")
    with kartu("bd_rasio", "Perbandingan rasio keuangan"):
        rasio = {l: hitung_rasio(k, sektor) for l, k in ent}
        kol_r = [c for c in next(iter(rasio.values())).columns if c != "Tahun"]
        th_sama = sorted(set.intersection(*[set(r["Tahun"]) for r in rasio.values()]))
        if not th_sama:
            st.write("Tidak ada tahun yang sama untuk semua entitas.")
        else:
            th = st.selectbox("Tahun", th_sama[::-1], key="bd_th")
            t = pd.DataFrame({"Rasio": kol_r})
            for l, r in rasio.items():
                b = r[r["Tahun"] == th].iloc[0]
                t[l] = [f"{angka(b[c])}{ARTI_RASIO[c][1]} ({kategori_rasio(c, b[c])})" if ada(b[c]) else "–"
                        for c in kol_r]
            st.dataframe(t, hide_index=True, width="stretch")
            pr = st.selectbox("Grafik rasio", kol_r, key="bd_rasio_pilih")
            gambar(grafik_batang([l for l in rasio], {pr: [r.loc[r["Tahun"] == th, pr].iloc[0] for r in rasio.values()]},
                                 280, teks=[angka(r.loc[r["Tahun"] == th, pr].iloc[0]) + ARTI_RASIO[pr][1]
                                            for r in rasio.values()], rupiah=False), "bd_bar_rasio")
            st.caption("Rasio dihitung dengan rumus yang sama untuk semua entitas. Data pembanding berasal dari input pengguna.")
    with kartu("bd_ai", "Penjelasan AI"):
        if st.button(f"Bandingkan dan jelaskan dengan AI", key="btn_bd_ai"):
            ss.menu_tujuan = "Chat AI"
            kirim_pertanyaan(f"Bandingkan semua {jenis} pada bagian PERBANDINGAN (A dengan yang lain) untuk "
                             f"periode {th_awal}–{th_akhir}: siapa unggul, siapa tertinggal, tren tiap entitas, "
                             "dan pelajaran yang bisa diambil.", H)
        st.caption("Jawaban muncul di menu **Chat AI** (tersimpan di riwayat).")


def hal_anomali():
    with kartu("an_atur", "Deteksi keanehan data",
               "Menandai tahun atau jenis pajak yang naik-turun tidak wajar. Dihitung rumus, bukan AI."):
        baru = st.slider("Batas perubahan wajar per tahun (±%)", 5, 100, int(ss.ambang), 5, key="in_ambang")
        if baru != ss.ambang:
            ss.ambang = baru
            st.rerun()
        st.caption("Juga ditandai: capaian target di luar 75%–125%, realisasi < 70% dari pajak terhitung, "
                   "dan perubahan yang menyimpang ≥ 2 simpangan baku dari pola tahun lain.")
    an = H["anomali"]
    if not an:
        st.success(f"Tidak ditemukan keanehan pada data {th_awal}–{th_akhir} dengan batas ±{ss.ambang}%.")
        return
    tinggi = sum(a["Keparahan"] == "Tinggi" for a in an)
    c1, c2, c3 = st.columns(3)
    c1.metric("Total temuan", angka(len(an), 0))
    c2.metric("Keparahan tinggi", angka(tinggi, 0))
    c3.metric("Tahun terdampak", ", ".join(str(t) for t in sorted({a["Tahun"] for a in an})))
    with kartu("an_tabel", "Daftar temuan"):
        t = pd.DataFrame([{"Tahun": str(a["Tahun"]), "Objek": a["Objek"], "Arah": a["Arah"],
                           "Perubahan": pct(a["Perubahan"]), "Sebelum / Acuan": rp_penuh(a["Sebelum"]),
                           "Sesudah / Realisasi": rp_penuh(a["Sesudah"]), "Keparahan": a["Keparahan"],
                           "Alasan ditandai": a["Alasan"]} for a in an])

        def warnai(row):
            w = "#FBE3E1" if row["Keparahan"] == "Tinggi" else "#FDF3D6"
            return [f"background-color:{w}"] * len(row)
        st.dataframe(t.style.apply(warnai, axis=1), hide_index=True, width="stretch")
    with kartu("an_grafik", "Grafik dengan tanda keanehan"):
        objek = sorted({a["Objek"] for a in an if a["Kelompok"] in ("pajak", "keu")})
        if objek:
            o = st.selectbox("Pilih objek", objek, key="an_obj")
            if o.startswith("Realisasi ") and not H["pj"].empty:
                s = H["pj"][H["pj"]["Jenis_Pajak"] == o[len("Realisasi "):]].groupby("Tahun")["Realisasi"].sum()
            else:
                s = H["keu"].set_index("Tahun")[o.replace(" ", "_")]
            tanda = {a["Tahun"] for a in an if a["Objek"] == o}
            fig = go.Figure(go.Scatter(x=[str(x) for x in s.index], y=s.values / 1e9, mode="lines+markers",
                                       name=o, line=dict(color=BIRU, width=3),
                                       hovertemplate="%{x}: Rp%{y:,.2f} miliar"))
            fig.add_trace(go.Scatter(x=[str(x) for x in s.index if x in tanda],
                                     y=[v / 1e9 for x, v in s.items() if x in tanda], mode="markers",
                                     name="Tidak wajar", marker=dict(color=MERAH, size=16, symbol="circle-open",
                                                                     line=dict(width=3))))
            fig = tata(fig, 300)
            fig.update_yaxes(title_text="Rp miliar", tickformat=",.0f")
            gambar(fig, "an_fig")
        else:
            st.write("Temuan berupa capaian/potensi; lihat tabel di atas.")
    with kartu("an_sebab", "Kemungkinan penyebab"):
        for i, a in enumerate(an):
            ikon = "🔴" if a["Keparahan"] == "Tinggi" else "🟡"
            with st.expander(f"{ikon} {a['Tahun']} · {a['Objek']} · {a['Arah']} {pct(a['Perubahan'])}"):
                st.markdown(f"**Kenapa ditandai:** {a['Alasan']}.")
                st.markdown("**Kemungkinan penyebab (perlu dicek):**\n" +
                            "\n".join(f"- {p}" for p in a["Penyebab"]))
        st.caption("Ini dugaan berdasarkan pola angka, bukan kesimpulan. Cocokkan dengan dokumen sumber, Perda, "
                   "dan kejadian pada tahun tersebut.")
        if st.button("Minta AI menjelaskan keanehan ini", key="btn_an_ai"):
            ss.menu_tujuan = "Chat AI"
            kirim_pertanyaan("Jelaskan setiap temuan pada bagian KEANEHAN DATA: apa yang terjadi, kemungkinan "
                             "penyebab yang paling masuk akal berdasarkan data lain, dan apa yang perlu dicek.", H)


HALAMAN = {"Beranda": hal_beranda, "Chat AI": hal_chat, "Analisis Risiko": hal_risiko,
           "Analisis Pajak": hal_pajak, "Analisis Keuangan": hal_keuangan, "Data & Grafik": hal_data,
           "Perbandingan": hal_banding, "Deteksi Anomali": hal_anomali,
           "Laporan": hal_laporan, "Pengaturan": hal_pengaturan}

with kiri:
    kepala()
    HALAMAN[menu]()

# -------------- PANEL KANAN: KESIMPULAN & RINGKASAN ------------
with kanan:
    with kartu("patuh", "Kepatuhan Wajib Pajak" if pemda else "Kepatuhan Pajak"):
        if ada(H["kepatuhan"]):
            v = H["kepatuhan"]
            gambar(grafik_donut(["Patuh", "Belum"], [v, max(0, 100 - v)], pct(v), [HIJAU, "#E1E7F2"], 190), "donut_patuh")
            label = "Sangat Baik" if v >= 85 else "Baik" if v >= 70 else "Cukup" if v >= 50 else "Rendah"
            st.markdown(f"<div class='rk-center'>{pil(label, 'Rendah' if v >= 70 else 'Sedang' if v >= 50 else 'Tinggi')}</div>",
                        unsafe_allow_html=True)
        else:
            st.caption("Data belum tersedia. " + ("Lengkapi kolom WP_Terdaftar dan WP_Patuh." if pemda
                                                  else "Isi tarif agar pajak terhitung bisa dibandingkan dengan pembayaran."))
    with kartu("ringkas", "Ringkasan Data"):
        st.markdown(f"<div class='rk-sub'>{H['label_utama']}</div><div class='rk-big'>{rp(H['nilai_utama'])}</div>",
                    unsafe_allow_html=True)
        if H["prediksi"]:
            st.markdown(f"<div class='rk-sub' style='margin-top:8px'>Prediksi {H['prediksi'][0][0]}</div>"
                        f"<div style='font-weight:700;color:{NAVY}'>{rp(H['prediksi'][1][0])}</div>"
                        f"<div class='rk-sub'>Tren linear dari {len(H['keu'])} tahun data</div>", unsafe_allow_html=True)
        else:
            st.markdown("<div class='rk-sub' style='margin-top:8px'>Prediksi butuh minimal 3 tahun data</div>",
                        unsafe_allow_html=True)
    with kartu("simpul", "Kesimpulan Umum"):
        st.write(H["kesimpulan"])
        st.caption(("Angka berasal dari data contoh. " if ss.data_contoh else "") + CATATAN_AI)
    with kartu("anomali_ringkas", "Keanehan Data"):
        if H["anomali"]:
            for a in H["anomali"][:4]:
                ikon = "🔴" if a["Keparahan"] == "Tinggi" else "🟡"
                st.markdown(f"<div class='rk-row'><span>{ikon} {a['Tahun']} · {a['Objek']}</span>"
                            f"<b>{pct(a['Perubahan'])}</b></div>", unsafe_allow_html=True)
            st.caption(f"{angka(len(H['anomali']), 0)} temuan. Rincian di menu **Deteksi Anomali**.")
        else:
            st.caption(f"Tidak ada naik-turun tidak wajar (batas ±{ss.ambang}%).")
    if ss.banding:
        with kartu("banding_ringkas", "Ringkasan Perbandingan"):
            for l, k in daftar_entitas():
                v = k[H["kol_utama"]].dropna() if not k.empty else pd.Series(dtype=float)
                st.markdown(f"<div class='rk-row'><span>{l}</span><b>{rp(v.iloc[-1]) if len(v) else '–'}</b></div>",
                            unsafe_allow_html=True)
            st.caption(f"{H['label_utama']} tahun terakhir. Rincian di menu **Perbandingan**.")
