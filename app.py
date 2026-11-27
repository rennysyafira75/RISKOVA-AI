# -*- coding: utf-8 -*-
"""
RISKOVA AI - Dashboard AI untuk Analisis Keuangan, Pajak, Risiko, dan Prediksi
Pemerintah Daerah & Swasta.  Jalankan:  streamlit run app.py

Prinsip (sesuai dokumen konsep):
- Angka dihitung SISTEM dengan rumus jelas, bukan oleh AI.
- AI hanya menjelaskan hasil, menjawab pertanyaan, dan menyusun rekomendasi.
- Tarif TIDAK dipatok di aplikasi: pengguna mengisi dari Perda / aturan berlaku.
"""
import inspect
import io
import json
import os
import re
import datetime as dt

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="RISKOVA AI", page_icon="🛡️", layout="wide",
                   initial_sidebar_state="expanded")

# =====================================================================
# KONSTANTA
# =====================================================================
NAVY, BLUE, LBLUE = "#14284b", "#2f5fd0", "#7a9cf0"
GREEN, YELLOW, ORANGE, RED = "#22a06b", "#f2b632", "#ee8a3b", "#e5534b"
MENUS = ["Beranda", "Chat AI", "Analisis Risiko", "Analisis Pajak",
         "Analisis Keuangan", "Data & Grafik", "Laporan", "Pengaturan"]
SEKTOR = ["Pemerintah Daerah", "Swasta"]
MODEL = os.getenv("RISKOVA_MODEL", "claude-sonnet-5-5")

GOV_COLS = ["Tahun", "PAD", "Target_PAD", "Transfer", "Total_Pendapatan",
            "Anggaran_Belanja", "Realisasi_Belanja", "Belanja_Operasi", "Belanja_Modal"]
PRV_COLS = ["Tahun", "Aset_Lancar", "Persediaan", "Kewajiban_Lancar", "Total_Utang",
            "Ekuitas", "Total_Aset", "Pendapatan", "HPP", "Laba_Bersih", "Piutang"]
TAX_COLS = ["Tahun", "Jenis_Pajak", "Golongan", "Dasar_Pengenaan", "Realisasi", "Target"]
TARIF_COLS = ["Jenis Pajak", "Golongan", "Tarif (%)", "Batas Maks (%)", "Sumber Aturan", "Berlaku Mulai"]

PAJAK_DEFAULT = {
    "gov": ["Hotel", "Restoran", "Hiburan", "Parkir", "Reklame", "PBB-P2", "BPHTB"],
    "prv": ["PPh Badan", "PPN", "PPh 21", "PPh 22", "PPh 23", "PPh Final", "PBB"],
}
PAJAK_SELECTED_DEFAULT = {"gov": ["Hotel", "Restoran", "Hiburan", "Parkir"], "prv": ["PPh Badan", "PPN"]}

THRESH_DEFAULT = {
    "Kemandirian": [(25, "Sangat rendah"), (50, "Rendah"), (75, "Sedang"), (1e9, "Tinggi")],
    "Desentralisasi": [(10, "Sangat kurang"), (20, "Kurang"), (30, "Sedang"), (40, "Cukup"), (50, "Baik"), (1e9, "Sangat baik")],
    "Efektivitas PAD": [(60, "Tidak efektif"), (80, "Kurang efektif"), (90, "Cukup efektif"), (100, "Efektif"), (1e9, "Sangat efektif")],
    "Efisiensi Belanja": [(60, "Sangat efisien"), (80, "Efisien"), (90, "Cukup efisien"), (100, "Kurang efisien"), (1e9, "Tidak efisien")],
    "Pertumbuhan PAD": [(0, "Menurun"), (5, "Rendah"), (10, "Sedang"), (1e9, "Tinggi")],
    "Current ratio": [(1, "Rendah"), (2, "Sehat"), (1e9, "Sangat likuid")],
    "Quick ratio": [(0.5, "Rendah"), (1, "Cukup"), (1e9, "Sehat")],
    "Debt to equity": [(1, "Sehat"), (2, "Waspada"), (1e9, "Tinggi")],
    "Debt to asset": [(0.4, "Sehat"), (0.6, "Waspada"), (1e9, "Tinggi")],
    "ROA": [(0, "Rugi"), (5, "Rendah"), (10, "Cukup"), (1e9, "Baik")],
    "ROE": [(0, "Rugi"), (10, "Rendah"), (15, "Cukup"), (1e9, "Baik")],
    "Net profit margin": [(0, "Rugi"), (5, "Rendah"), (10, "Cukup"), (1e9, "Baik")],
    "Perputaran persediaan": [(4, "Lambat"), (8, "Cukup"), (1e9, "Cepat")],
    "Perputaran piutang": [(4, "Lambat"), (8, "Cukup"), (1e9, "Cepat")],
}

# (kolom, label, satuan, kunci batas kategori, arti sederhana)
GOV_SPEC = [
    ("Kemandirian", "Kemandirian keuangan daerah", "%", "Kemandirian", "Seberapa besar PAD dibanding transfer dari pusat dan provinsi."),
    ("Desentralisasi", "Derajat desentralisasi fiskal", "%", "Desentralisasi", "Porsi PAD dalam total pendapatan daerah."),
    ("Efektivitas", "Efektivitas PAD", "%", "Efektivitas PAD", "Seberapa tercapai target PAD."),
    ("Efisiensi", "Efisiensi belanja", "%", "Efisiensi Belanja", "Seberapa hemat realisasi belanja dibanding anggarannya."),
    ("Prop_Operasi", "Proporsi belanja operasi", "%", None, "Porsi belanja operasi dari belanja operasi + modal."),
    ("Prop_Modal", "Proporsi belanja modal", "%", None, "Porsi belanja modal dari belanja operasi + modal."),
    ("Pertumbuhan", "Pertumbuhan PAD", "%", "Pertumbuhan PAD", "Kenaikan/penurunan PAD dari tahun sebelumnya."),
]
PRV_SPEC = [
    ("Current", "Current ratio", "x", "Current ratio", "Kemampuan membayar kewajiban jangka pendek dengan aset lancar."),
    ("Quick", "Quick ratio", "x", "Quick ratio", "Seperti current ratio, tetapi tanpa persediaan."),
    ("DER", "Debt to equity", "x", "Debt to equity", "Besar utang dibanding modal sendiri."),
    ("DAR", "Debt to asset", "x", "Debt to asset", "Porsi aset yang dibiayai utang."),
    ("ROA", "ROA", "%", "ROA", "Laba bersih dibanding total aset."),
    ("ROE", "ROE", "%", "ROE", "Laba bersih dibanding ekuitas."),
    ("NPM", "Net profit margin", "%", "Net profit margin", "Laba bersih dibanding pendapatan."),
    ("Inv_Turn", "Perputaran persediaan", "x", "Perputaran persediaan", "Seberapa cepat persediaan berputar (HPP / persediaan)."),
    ("Piu_Turn", "Perputaran piutang", "x", "Perputaran piutang", "Seberapa cepat piutang tertagih (pendapatan / piutang)."),
]

SYSTEM_PROMPT = (
    "Kamu adalah RISKOVA AI, asisten analis keuangan dan pajak (pemerintah daerah & swasta). "
    "Jawab dalam bahasa Indonesia yang sederhana. ATURAN: (1) Gunakan HANYA angka dari DATA TERHITUNG; "
    "jangan menghitung ulang atau mengarang angka. (2) Jika data tidak ada, katakan 'data belum tersedia'. "
    "(3) Sebutkan asumsi dan keterbatasan data. (4) Jangan menyimpulkan adanya fraud tanpa bukti; "
    "tulis sebagai 'indikasi yang perlu ditinjau'. (5) Ingatkan bahwa hasil adalah alat bantu, bukan pengganti "
    "audit, konsultasi pajak, atau penilaian profesional, bila relevan. Jawaban ringkas dan terstruktur."
)

# =====================================================================
# UTILITAS
# =====================================================================
def stretch(fn):
    p = inspect.signature(fn).parameters
    if "width" in p:
        return {"width": "stretch"}
    if "use_container_width" in p:
        return {"use_container_width": True}
    return {}


_UID = {"n": 0}


def uid(prefix="k"):
    _UID["n"] += 1
    return f"{prefix}_{_UID['n']}"


def num_id(x, d=1):
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def rp(x):
    if x is None or pd.isna(x):
        return "-"
    a, sign = abs(x), ("-" if x < 0 else "")
    if a >= 1e12:
        return f"{sign}Rp{num_id(a / 1e12, 2)} T"
    if a >= 1e9:
        return f"{sign}Rp{num_id(a / 1e9, 2)} M"
    if a >= 1e6:
        return f"{sign}Rp{num_id(a / 1e6, 2)} Jt"
    return f"{sign}Rp{num_id(a, 0)}"


def pct(x, d=1):
    return "-" if x is None or pd.isna(x) else f"{num_id(x, d)}%"


def fmt_val(v, unit):
    if v is None or pd.isna(v):
        return "-"
    return pct(v) if unit == "%" else f"{num_id(v, 2)}x"


def div(a, b):
    try:
        if b is None or pd.isna(b) or b == 0 or pd.isna(a):
            return np.nan
        return a / b
    except Exception:
        return np.nan


def clip(x, lo=0.0, hi=100.0):
    return float(min(max(x, lo), hi))


def unit_for(maxv):
    if maxv >= 1e12:
        return 1e12, "T"
    if maxv >= 1e9:
        return 1e9, "M"
    if maxv >= 1e6:
        return 1e6, "Jt"
    return 1, ""


def mode():
    return "gov" if st.session_state.get("sektor", SEKTOR[0]) == SEKTOR[0] else "prv"


def level_of(score):
    if score < 40:
        return "Rendah", GREEN
    if score < 70:
        return "Sedang", YELLOW
    if score < 85:
        return "Tinggi", ORANGE
    return "Kritis", RED


def kepatuhan_label(k):
    if k is None or pd.isna(k):
        return "-", "#94a3b8"
    if k >= 90:
        return "Sangat Baik", GREEN
    if k >= 75:
        return "Baik", "#5bb98b"
    if k >= 60:
        return "Cukup", YELLOW
    return "Kurang", RED


# =====================================================================
# CSS
# =====================================================================
CSS = f"""
<style>
.stApp {{ background:#eef2f9; }}
#MainMenu, footer {{ visibility:hidden; }}
header[data-testid="stHeader"] {{ background:transparent; }}
.block-container {{ padding-top:1.2rem; padding-bottom:5rem; max-width:1500px; }}
section[data-testid="stSidebar"] {{ background:{NAVY}; }}
section[data-testid="stSidebar"] * {{ color:#dbe5f7; }}
section[data-testid="stSidebar"] div[role="radiogroup"] {{ gap:4px; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{ padding:10px 14px; border-radius:10px; width:100%; cursor:pointer; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {{ display:none; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{ background:#e8eefc; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) * {{ color:{NAVY} !important; font-weight:700; }}
[class*="st-key-card_"] {{ background:#fff; border:1px solid #dfe6f1; border-radius:14px; padding:16px 18px; margin-bottom:10px; }}
.brand {{ display:flex; gap:10px; align-items:center; padding:6px 4px 18px 4px; }}
.brand .logo {{ width:38px; height:38px; border-radius:10px; background:#e8eefc; color:{NAVY}; display:flex; align-items:center; justify-content:center; font-size:20px; }}
.brand b {{ font-size:18px; color:#fff; }} .brand small {{ display:block; font-size:11px; color:#9fb2d6; }}
.topbar {{ display:flex; justify-content:space-between; align-items:center; color:#5b6b88; font-style:italic; margin-bottom:8px; }}
.topbar .u {{ font-style:normal; font-weight:700; color:{NAVY}; }}
.banner {{ background:#dfe8fb; border:1px solid #c9d8f6; color:{NAVY}; border-radius:12px; padding:12px 16px; margin-bottom:12px; }}
.ctitle {{ font-weight:800; color:{NAVY}; font-size:16px; margin-bottom:6px; }}
.csub {{ color:#6b7a96; font-size:12px; }}
.kpi .l {{ color:#6b7a96; font-size:12px; }} .kpi .v {{ color:{NAVY}; font-size:24px; font-weight:800; }} .kpi .s {{ color:#6b7a96; font-size:12px; }}
.badge {{ display:inline-block; padding:2px 10px; border-radius:999px; font-size:12px; font-weight:700; }}
.b-ok {{ background:#d9f3e6; color:#12684a; }} .b-warn {{ background:#fdf0c9; color:#8a6410; }}
.b-bad {{ background:#fde0dd; color:#a3302a; }} .b-info {{ background:#e1e9fb; color:#2a4aa0; }} .b-org {{ background:#fde6d1; color:#9b4d10; }}
.rec {{ background:#e4ecfc; border:1px solid #cddcf7; border-radius:12px; padding:12px 16px; color:{NAVY}; }}
.small {{ font-size:12px; color:#6b7a96; }}
.rt td, .rt th {{ padding:5px 8px; font-size:13px; border-bottom:1px solid #edf1f8; text-align:left; }}
.rt th {{ color:{NAVY}; }}
.stButton > button[kind="primary"] {{ background:{NAVY}; border-color:{NAVY}; color:#fff; font-weight:700; }}
</style>
"""

# =====================================================================
# DATA CONTOH & TEMPLATE
# =====================================================================
def empty_tarif():
    return pd.DataFrame({
        "Jenis Pajak": pd.Series(dtype="object"), "Golongan": pd.Series(dtype="object"),
        "Tarif (%)": pd.Series(dtype="float"), "Batas Maks (%)": pd.Series(dtype="float"),
        "Sumber Aturan": pd.Series(dtype="object"),
        "Berlaku Mulai": pd.Series(dtype="datetime64[ns]"),
    })


def sample_gov():
    fin = pd.DataFrame({
        "Tahun": [2022, 2023, 2024],
        "PAD": [620e9, 690e9, 780e9], "Target_PAD": [700e9, 720e9, 800e9],
        "Transfer": [2900e9, 2950e9, 3000e9], "Total_Pendapatan": [3670e9, 3800e9, 3950e9],
        "Anggaran_Belanja": [3800e9, 3900e9, 4100e9], "Realisasi_Belanja": [3350e9, 3600e9, 3750e9],
        "Belanja_Operasi": [2300e9, 2500e9, 2650e9], "Belanja_Modal": [900e9, 850e9, 800e9],
    })
    base = {("Hotel", ""): (420e9, [.88, .90, .93]), ("Restoran", ""): (520e9, [.80, .83, .85]),
            ("Hiburan", "Bioskop"): (90e9, [.70, .74, .78]), ("Parkir", ""): (60e9, [.65, .70, .72])}
    rows = []
    for (j, g), (d0, ratios) in base.items():
        for i, y in enumerate([2022, 2023, 2024]):
            dasar = d0 * (1.07 ** i)
            rows.append([y, j, g, round(dasar, -6), round(dasar * .10 * ratios[i], -6), round(dasar * .10 * .9, -6)])
    tax = pd.DataFrame(rows, columns=TAX_COLS)
    tarif = pd.DataFrame({
        "Jenis Pajak": ["Hotel", "Restoran", "Hiburan", "Parkir"],
        "Golongan": ["", "", "Bioskop", ""], "Tarif (%)": [10.0] * 4, "Batas Maks (%)": [10.0] * 4,
        "Sumber Aturan": ["CONTOH ILUSTRASI - ganti dengan Perda resmi"] * 4,
        "Berlaku Mulai": pd.to_datetime(["2022-01-01"] * 4)})
    return fin, tax, tarif


def sample_prv():
    fin = pd.DataFrame({
        "Tahun": [2022, 2023, 2024],
        "Aset_Lancar": [120e9, 130e9, 135e9], "Persediaan": [30e9, 34e9, 40e9],
        "Kewajiban_Lancar": [80e9, 95e9, 110e9], "Total_Utang": [150e9, 165e9, 190e9],
        "Ekuitas": [200e9, 215e9, 225e9], "Total_Aset": [350e9, 380e9, 415e9],
        "Pendapatan": [400e9, 440e9, 470e9], "HPP": [260e9, 290e9, 315e9],
        "Laba_Bersih": [36e9, 40e9, 38e9], "Piutang": [50e9, 58e9, 70e9]})
    rows = []
    for i, y in enumerate([2022, 2023, 2024]):
        d1, d2 = [45e9, 50e9, 47e9][i], [400e9, 440e9, 470e9][i]
        rows.append([y, "PPh Badan", "", d1, round(d1 * .22 * [.98, .96, .90][i], -6), round(d1 * .22, -6)])
        rows.append([y, "PPN", "", d2, round(d2 * .11 * [.97, .95, .93][i], -6), round(d2 * .11, -6)])
    tarif = pd.DataFrame({
        "Jenis Pajak": ["PPh Badan", "PPN"], "Golongan": ["", ""], "Tarif (%)": [22.0, 11.0],
        "Batas Maks (%)": [np.nan, np.nan],
        "Sumber Aturan": ["CONTOH ILUSTRASI - verifikasi ke peraturan resmi"] * 2,
        "Berlaku Mulai": pd.to_datetime(["2022-01-01"] * 2)})
    return fin, pd.DataFrame(rows, columns=TAX_COLS), tarif


def template_bytes(m):
    cols = GOV_COLS if m == "gov" else PRV_COLS
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame(columns=cols).to_excel(xw, sheet_name="Keuangan", index=False)
        pd.DataFrame(columns=TAX_COLS).to_excel(xw, sheet_name="Pajak", index=False)
        pd.DataFrame({"Petunjuk": [
            "Isi satu baris per tahun di sheet Keuangan (nilai dalam Rupiah penuh).",
            "Sheet Pajak: satu baris per tahun x jenis pajak x golongan.",
            "Dasar_Pengenaan = nilai yang dikalikan tarif (mis. omzet hotel, laba fiskal).",
            "Tarif TIDAK diisi di sini; isi di aplikasi beserta sumber aturan & tanggal berlaku.",
            "Jangan ubah nama kolom."]}).to_excel(xw, sheet_name="Petunjuk", index=False)
    return buf.getvalue()


# =====================================================================
# STATE
# =====================================================================
def init_state():
    ss = st.session_state
    if "init" in ss:
        return
    ss.init = True
    ss.menu = "Beranda"
    ss.sektor = SEKTOR[0]
    ss.analyzed = False
    ss.val = []
    ss.chat = []
    ss.bases = {}
    ss.sig = set()
    ss.pending = None
    ss.ai_cache = {}
    ss.y0, ss.y1 = 2022, 2024
    ss.custom_pajak = {"gov": [], "prv": []}
    ss.w_keu, ss.w_kep, ss.w_ops, ss.w_fra = 35, 28, 22, 15
    ss.thresholds = {k: pd.DataFrame(v, columns=["Batas atas (<=)", "Kategori"]) for k, v in THRESH_DEFAULT.items()}
    for m in ("gov", "prv"):
        ss[f"nama_{m}"] = ""
        ss[f"pajak_{m}"] = list(PAJAK_SELECTED_DEFAULT[m])
        ss[f"tarif_{m}"] = empty_tarif()
        ss[f"fin_{m}"] = None
        ss[f"tax_{m}"] = None


def apply_pending():
    """Terapkan perubahan state yang harus terjadi sebelum widget dibuat."""
    ss = st.session_state
    if ss.get("_goto"):
        ss.menu = ss.pop("_goto")
    payload = ss.pop("_restore", None)
    if payload:
        m = payload["mode"]
        ss.sektor = SEKTOR[0] if m == "gov" else SEKTOR[1]
        ss[f"nama_{m}"] = payload.get("nama", "")
        ss.y0, ss.y1 = payload["y0"], payload["y1"]
        ss[f"pajak_{m}"] = payload["pajak"]
        ss.w_keu, ss.w_kep, ss.w_ops, ss.w_fra = payload["w"]
        ss[f"fin_{m}"] = pd.read_json(io.StringIO(payload["fin"]), orient="split")
        ss[f"tax_{m}"] = pd.read_json(io.StringIO(payload["tax"]), orient="split") if payload.get("tax") else None
        t = pd.read_json(io.StringIO(payload["tarif"]), orient="split")
        t["Berlaku Mulai"] = pd.to_datetime(t["Berlaku Mulai"], errors="coerce")
        ss[f"tarif_{m}"] = t
        ss.bases = {}
        ss.analyzed = True


def reset_base(name=None):
    if name is None:
        st.session_state.bases = {}
    else:
        st.session_state.bases.pop(name, None)


def editor(name, df, **kw):
    """data_editor aman: base dibekukan supaya edit tidak terulang/hilang."""
    bases = st.session_state.bases
    if name not in bases:
        bases[name] = df.copy()
    out = st.data_editor(bases[name], key=f"ed_{name}", **kw)
    return out


def on_sector_change():
    st.session_state.analyzed = False
    st.session_state.val = []
    reset_base()


def load_sample():
    ss = st.session_state
    m = mode()
    fin, tax, tarif = sample_gov() if m == "gov" else sample_prv()
    ss[f"fin_{m}"], ss[f"tax_{m}"], ss[f"tarif_{m}"] = fin, tax, tarif
    ss[f"nama_{m}"] = "Kabupaten Bengkalis (contoh)" if m == "gov" else "PT Contoh Sejahtera (contoh)"
    ss[f"pajak_{m}"] = list(tax["Jenis_Pajak"].unique())
    ss.y0, ss.y1 = 2022, 2024
    reset_base()
    on_analyze()


def on_analyze():
    ss = st.session_state
    msgs = validate(mode())
    ss.val = msgs
    ss.analyzed = not any(l == "error" for l, _ in msgs)


def goto(name):
    st.session_state["_goto"] = name


# =====================================================================
# MEMBACA FILE
# =====================================================================
CANON = {c.lower(): c for c in GOV_COLS + PRV_COLS + TAX_COLS}


def parse_num(v):
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    if v is None:
        return np.nan
    s = re.sub(r"(?i)rp|\s", "", str(v))
    if s in ("", "-", "nan", "None"):
        return np.nan
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", s):
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return np.nan


def classify(df):
    df = df.copy()
    df.columns = [CANON.get(re.sub(r"[\s\-]+", "_", str(c).strip()).lower(), str(c).strip()) for c in df.columns]
    cols = set(df.columns)
    if {"Tahun", "Jenis_Pajak"} <= cols:
        for c in TAX_COLS:
            if c not in df.columns:
                df[c] = "" if c == "Golongan" else np.nan
        df = df[TAX_COLS].copy()
        df["Golongan"] = df["Golongan"].fillna("").astype(str).str.strip()
        df["Jenis_Pajak"] = df["Jenis_Pajak"].astype(str).str.strip()
        for c in ["Tahun", "Dasar_Pengenaan", "Realisasi", "Target"]:
            df[c] = df[c].map(parse_num)
        df = df.dropna(subset=["Tahun"])
        df["Tahun"] = df["Tahun"].astype(int)
        return "tax", df
    if "Tahun" in cols:
        for kind, spec in (("fin_gov", GOV_COLS), ("fin_prv", PRV_COLS)):
            if len(cols & set(spec)) >= 5:
                for c in spec:
                    if c not in df.columns:
                        df[c] = np.nan
                df = df[spec].copy()
                for c in spec:
                    df[c] = df[c].map(parse_num)
                df = df.dropna(subset=["Tahun"])
                df["Tahun"] = df["Tahun"].astype(int)
                return kind, df
    return None, df


FIELD_KW = {
    "gov": {"PAD": ["pendapatan asli daerah"], "Target_PAD": ["target pad", "anggaran pad"],
            "Transfer": ["pendapatan transfer", "transfer"], "Total_Pendapatan": ["total pendapatan", "jumlah pendapatan"],
            "Anggaran_Belanja": ["anggaran belanja"], "Realisasi_Belanja": ["realisasi belanja", "total belanja", "jumlah belanja"],
            "Belanja_Operasi": ["belanja operasi"], "Belanja_Modal": ["belanja modal"]},
    "prv": {"Aset_Lancar": ["aset lancar"], "Persediaan": ["persediaan"],
            "Kewajiban_Lancar": ["liabilitas jangka pendek", "kewajiban lancar", "utang lancar"],
            "Total_Utang": ["total liabilitas", "jumlah liabilitas", "total utang"],
            "Ekuitas": ["total ekuitas", "jumlah ekuitas", "ekuitas"], "Total_Aset": ["total aset", "jumlah aset"],
            "Pendapatan": ["pendapatan usaha", "penjualan", "pendapatan"], "HPP": ["beban pokok", "harga pokok"],
            "Laba_Bersih": ["laba bersih", "laba tahun berjalan"], "Piutang": ["piutang usaha", "piutang"]},
}
NUM_RE = re.compile(r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?")


def extract_text(name, data):
    low = name.lower()
    if low.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        lines = [p.text for p in d.paragraphs]
        for t in d.tables:
            for r in t.rows:
                lines.append(" | ".join(c.text for c in r.cells))
        return "\n".join(lines)
    import pdfplumber
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n".join((p.extract_text() or "") for p in pdf.pages)


def extract_candidates(text, m):
    rows = []
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for col, kws in FIELD_KW[m].items():
        done = False
        for l in lines:
            ll = l.lower()
            if any(k in ll for k in kws):
                nums = [parse_num(x) for x in NUM_RE.findall(l)]
                nums = [n for n in nums if not pd.isna(n) and n >= 100]
                if nums:
                    rows.append({"Kolom": col, "Nilai": nums[0], "Kutipan": l[:140]})
                    done = True
                    break
        if not done:
            rows.append({"Kolom": col, "Nilai": np.nan, "Kutipan": "(tidak ditemukan)"})
    return pd.DataFrame(rows)


def process_files(files):
    ss = st.session_state
    for f in files or []:
        sig = (f.name, getattr(f, "size", 0))
        if sig in ss.sig:
            continue
        ss.sig.add(sig)
        low = f.name.lower()
        data = f.getvalue()
        try:
            if low.endswith((".docx", ".pdf")):
                text = extract_text(f.name, data)
                ss.pending = {"name": f.name, "text": text, "cands": extract_candidates(text, mode())}
                st.toast(f"{f.name}: teks dibaca. Konfirmasi angka di Data & Grafik.", icon="📄")
                continue
            sheets = {"data": pd.read_csv(io.BytesIO(data), sep=None, engine="python")} if low.endswith(".csv") \
                else pd.read_excel(io.BytesIO(data), sheet_name=None)
            found = False
            for _, raw in sheets.items():
                kind, df = classify(raw)
                if kind is None:
                    continue
                found = True
                if kind == "tax":
                    m = mode()
                    canon = {p.lower(): p for p in PAJAK_DEFAULT[m] + ss.custom_pajak[m]}
                    names = []
                    for j in df["Jenis_Pajak"].unique():
                        cj = canon.get(j.lower(), j)
                        if cj.lower() not in canon:
                            ss.custom_pajak[m].append(cj)
                        names.append(cj)
                    df["Jenis_Pajak"] = df["Jenis_Pajak"].map(lambda x: canon.get(x.lower(), x))
                    ss[f"tax_{m}"] = df
                    ss[f"pajak_{m}"] = sorted(set(df["Jenis_Pajak"]))
                else:
                    m = kind.split("_")[1]
                    ss[f"fin_{m}"] = df.sort_values("Tahun").reset_index(drop=True)
                    if m != mode():
                        st.toast("File terdeteksi sebagai data sektor lain. Ganti sektor untuk melihatnya.", icon="ℹ️")
            st.toast(f"{f.name}: dibaca." if found else f"{f.name}: format kolom tidak dikenali. Pakai template.",
                     icon="✅" if found else "⚠️")
        except Exception as e:
            st.toast(f"{f.name}: gagal dibaca ({e})", icon="⚠️")
    reset_base()


# =====================================================================
# MESIN PERHITUNGAN (rumus jelas, bukan AI)
# =====================================================================
def categorize(key, val):
    if val is None or pd.isna(val) or key is None:
        return "-"
    df = st.session_state.thresholds[key].copy()
    df["b"] = pd.to_numeric(df["Batas atas (<=)"], errors="coerce")
    for _, r in df.sort_values("b").iterrows():
        if val <= r["b"]:
            return str(r["Kategori"])
    return str(df.sort_values("b").iloc[-1]["Kategori"])


def gov_ratios(f):
    o = pd.DataFrame({"Tahun": f["Tahun"]})
    o["Kemandirian"] = [div(a, b) * 100 for a, b in zip(f["PAD"], f["Transfer"])]
    o["Desentralisasi"] = [div(a, b) * 100 for a, b in zip(f["PAD"], f["Total_Pendapatan"])]
    o["Efektivitas"] = [div(a, b) * 100 for a, b in zip(f["PAD"], f["Target_PAD"])]
    o["Efisiensi"] = [div(a, b) * 100 for a, b in zip(f["Realisasi_Belanja"], f["Anggaran_Belanja"])]
    tot = f["Belanja_Operasi"] + f["Belanja_Modal"]
    o["Prop_Operasi"] = [div(a, b) * 100 for a, b in zip(f["Belanja_Operasi"], tot)]
    o["Prop_Modal"] = [div(a, b) * 100 for a, b in zip(f["Belanja_Modal"], tot)]
    o["Pertumbuhan"] = f["PAD"].pct_change() * 100
    return o.reset_index(drop=True)


def prv_ratios(f):
    o = pd.DataFrame({"Tahun": f["Tahun"]})
    o["Current"] = [div(a, b) for a, b in zip(f["Aset_Lancar"], f["Kewajiban_Lancar"])]
    o["Quick"] = [div(a - b, c) for a, b, c in zip(f["Aset_Lancar"], f["Persediaan"], f["Kewajiban_Lancar"])]
    o["DER"] = [div(a, b) for a, b in zip(f["Total_Utang"], f["Ekuitas"])]
    o["DAR"] = [div(a, b) for a, b in zip(f["Total_Utang"], f["Total_Aset"])]
    o["ROA"] = [div(a, b) * 100 for a, b in zip(f["Laba_Bersih"], f["Total_Aset"])]
    o["ROE"] = [div(a, b) * 100 for a, b in zip(f["Laba_Bersih"], f["Ekuitas"])]
    o["NPM"] = [div(a, b) * 100 for a, b in zip(f["Laba_Bersih"], f["Pendapatan"])]
    o["Inv_Turn"] = [div(a, b) for a, b in zip(f["HPP"], f["Persediaan"])]
    o["Piu_Turn"] = [div(a, b) for a, b in zip(f["Pendapatan"], f["Piutang"])]
    return o.reset_index(drop=True)


def tarif_for(tdf, jenis, gol, year):
    """Cari tarif untuk jenis+golongan pada tahun tertentu (versi terbaru yang sudah berlaku)."""
    if tdf is None or len(tdf) == 0:
        return None
    d = tdf.copy()
    d = d[d["Jenis Pajak"].astype(str).str.strip().str.lower() == str(jenis).strip().lower()]
    d = d[pd.to_numeric(d["Tarif (%)"], errors="coerce").notna()]
    if d.empty:
        return None
    g = str(gol or "").strip().lower()
    gcol = d["Golongan"].fillna("").astype(str).str.strip().str.lower()
    if g:
        ex = d[gcol == g]
        if ex.empty:
            ex = d[gcol == ""]
    else:
        ex = d[gcol == ""]
        if ex.empty:
            ex = d
    if ex.empty:
        return None
    yrs = pd.to_datetime(ex["Berlaku Mulai"], errors="coerce").dt.year.fillna(0)
    ok = ex[yrs <= year]
    if ok.empty:
        return None
    yrs = yrs[ok.index]
    r = ok.loc[yrs.idxmax()]
    bm = pd.to_numeric(r["Batas Maks (%)"], errors="coerce")
    return float(r["Tarif (%)"]), (None if pd.isna(bm) else float(bm)), str(r["Sumber Aturan"])


def compute_tax(t, tarif):
    t = t.copy().reset_index(drop=True)
    tr, bt, sr = [], [], []
    for _, r in t.iterrows():
        x = tarif_for(tarif, r["Jenis_Pajak"], r["Golongan"], int(r["Tahun"]))
        tr.append(x[0] if x else np.nan)
        bt.append(x[1] if x and x[1] is not None else np.nan)
        sr.append(x[2] if x else "")
    t["Tarif"], t["Batas"], t["Sumber"] = tr, bt, sr
    t["Potensi"] = t["Dasar_Pengenaan"] * t["Tarif"] / 100
    t["Selisih"] = t["Potensi"] - t["Realisasi"]
    t["Capaian_Target"] = [div(a, b) * 100 for a, b in zip(t["Realisasi"], t["Target"])]
    t["Kepatuhan"] = [div(a, b) * 100 for a, b in zip(t["Realisasi"], t["Potensi"])]
    t["Label"] = [f"{j} - {g}" if g else j for j, g in zip(t["Jenis_Pajak"], t["Golongan"])]
    missing = sorted(set(t.loc[t["Tarif"].isna(), "Label"]))
    warn = []
    for _, r in t.drop_duplicates(["Label", "Tarif"]).iterrows():
        if not pd.isna(r["Tarif"]) and not pd.isna(r["Batas"]) and r["Tarif"] > r["Batas"]:
            warn.append(f"Tarif {r['Label']} ({pct(r['Tarif'])}) melebihi batas maksimum {pct(r['Batas'])} (cek UU HKPD No. 1/2022).")
    return t, missing, warn


def kepatuhan_pct(tx):
    if tx is None or tx.empty:
        return None
    ok = tx[tx["Potensi"].notna() & (tx["Potensi"] > 0)]
    if not ok.empty:
        return ok["Realisasi"].sum() / ok["Potensi"].sum() * 100
    if tx["Target"].sum() > 0:
        return tx["Realisasi"].sum() / tx["Target"].sum() * 100
    return None


def risk_year(m, r, f, fp, tx, txp):
    det, flags, cats = [], [], {}

    def add(cat, s, txt):
        det.append((cat, txt, round(s, 1)))
        return s

    nn = lambda x: x is not None and not pd.isna(x)
    if m == "gov":
        ks = []
        if nn(r.Kemandirian):
            ks.append(add("Keuangan", clip(100 - 2 * r.Kemandirian), f"Kemandirian keuangan {pct(r.Kemandirian)} ({categorize('Kemandirian', r.Kemandirian)})"))
        if nn(r.Efektivitas):
            ks.append(add("Keuangan", clip((100 - r.Efektivitas) * 2.5), f"Efektivitas PAD {pct(r.Efektivitas)} ({categorize('Efektivitas PAD', r.Efektivitas)})"))
        if nn(r.Pertumbuhan) and r.Pertumbuhan < 0:
            ks.append(add("Keuangan", clip(-r.Pertumbuhan * 4), f"PAD turun {pct(abs(r.Pertumbuhan))} dari tahun sebelumnya"))
        cats["Keuangan"] = float(np.mean(ks)) if ks else None
        os_ = []
        if nn(r.Efisiensi):
            s = 80.0 if r.Efisiensi > 100 else clip((100 - r.Efisiensi) * 2)
            os_.append(add("Operasional", s, f"Realisasi belanja {pct(r.Efisiensi)} dari anggaran" + (" (melebihi anggaran)" if r.Efisiensi > 100 else "")))
        if nn(r.Prop_Modal):
            os_.append(add("Operasional", clip((25 - r.Prop_Modal) / 25 * 100), f"Proporsi belanja modal {pct(r.Prop_Modal)}"))
        cats["Operasional"] = float(np.mean(os_)) if os_ else None
        if nn(f["Realisasi_Belanja"]) and nn(f["Anggaran_Belanja"]) and f["Realisasi_Belanja"] > f["Anggaran_Belanja"]:
            flags.append("Indikasi: realisasi belanja melebihi anggaran - perlu ditinjau.")
        if nn(f["PAD"]) and nn(f["Target_PAD"]) and f["Target_PAD"] > 0 and f["PAD"] > 1.3 * f["Target_PAD"]:
            flags.append("Indikasi: realisasi PAD jauh di atas target (>130%) - perlu ditinjau.")
        if nn(f["Total_Pendapatan"]) and nn(f["PAD"]) and nn(f["Transfer"]) and f["Total_Pendapatan"] < (f["PAD"] + f["Transfer"]) * 0.99:
            flags.append("Indikasi: total pendapatan lebih kecil dari PAD + transfer - data tidak konsisten, perlu ditinjau.")
    else:
        ks = []
        if nn(r.Current):
            ks.append(add("Keuangan", clip((1.5 - r.Current) / 1.5 * 100), f"Current ratio {num_id(r.Current, 2)}x ({categorize('Current ratio', r.Current)})"))
        if nn(r.DER):
            ks.append(add("Keuangan", clip((r.DER - 1) / 2 * 100), f"Debt to equity {num_id(r.DER, 2)}x ({categorize('Debt to equity', r.DER)})"))
        if nn(r.ROA):
            ks.append(add("Keuangan", clip((5 - r.ROA) / 5 * 100), f"ROA {pct(r.ROA)} ({categorize('ROA', r.ROA)})"))
        cats["Keuangan"] = float(np.mean(ks)) if ks else None
        os_ = []
        if nn(r.Piu_Turn):
            os_.append(add("Operasional", clip((8 - r.Piu_Turn) / 8 * 100), f"Perputaran piutang {num_id(r.Piu_Turn, 2)}x ({categorize('Perputaran piutang', r.Piu_Turn)})"))
        if nn(r.Inv_Turn):
            os_.append(add("Operasional", clip((6 - r.Inv_Turn) / 6 * 100), f"Perputaran persediaan {num_id(r.Inv_Turn, 2)}x ({categorize('Perputaran persediaan', r.Inv_Turn)})"))
        cats["Operasional"] = float(np.mean(os_)) if os_ else None
        if nn(f["Total_Aset"]) and nn(f["Total_Utang"]) and nn(f["Ekuitas"]) and f["Total_Aset"] > 0 \
                and abs(f["Total_Aset"] - f["Total_Utang"] - f["Ekuitas"]) / f["Total_Aset"] > 0.01:
            flags.append("Indikasi: total aset tidak sama dengan utang + ekuitas (selisih >1%) - perlu ditinjau.")
        if fp is not None and nn(f["Pendapatan"]) and nn(fp["Pendapatan"]) and fp["Pendapatan"] > 0 and f["Pendapatan"] / fp["Pendapatan"] - 1 > 0.5:
            flags.append("Indikasi: pendapatan melonjak >50% dari tahun lalu - perlu ditinjau.")
    kp = kepatuhan_pct(tx)
    if kp is not None:
        cats["Kepatuhan"] = add("Kepatuhan", clip((100 - kp) * 2.5), f"Realisasi pajak {pct(kp)} dari potensi/target")
    else:
        cats["Kepatuhan"] = None
    if tx is not None and not tx.empty:
        for _, x in tx.iterrows():
            if x["Potensi"] > 0 and x["Realisasi"] > 1.15 * x["Potensi"]:
                flags.append(f"Indikasi: realisasi {x['Label']} melebihi potensi hitung >15% - cek dasar pengenaan/tarif; perlu ditinjau.")
        if txp is not None and not txp.empty:
            mg = tx.merge(txp[["Label", "Realisasi"]], on="Label", suffixes=("", "_p"))
            for _, x in mg.iterrows():
                if x["Realisasi_p"] > 0 and abs(x["Realisasi"] / x["Realisasi_p"] - 1) > 0.5:
                    flags.append(f"Indikasi: realisasi {x['Label']} berubah >50% dari tahun lalu - perlu ditinjau.")
    cats["Fraud"] = clip(30 * len(flags))
    for fl in flags:
        det.append(("Fraud", fl, 30.0))
    return cats, det, flags


def weights():
    ss = st.session_state
    return {"Keuangan": ss.w_keu, "Kepatuhan": ss.w_kep, "Operasional": ss.w_ops, "Fraud": ss.w_fra}


def weighted(cats):
    w = weights()
    items = [(w[k], v) for k, v in cats.items() if v is not None and w[k] > 0]
    tw = sum(a for a, _ in items)
    return sum(a * b for a, b in items) / tw if tw else 0.0


def forecast(years, vals, horizon, method):
    years, vals = list(years), np.array(vals, dtype=float)
    ok = ~np.isnan(vals)
    years, vals = [y for y, o in zip(years, ok) if o], vals[ok]
    if len(vals) < 3:
        return None
    fy = [years[-1] + i for i in range(1, horizon + 1)]
    if method == "Garis tren (linear)":
        a, b = np.polyfit(years, vals, 1)
        fv = [a * y + b for y in fy]
    else:
        g = pd.Series(vals).pct_change().dropna().mean()
        fv = [vals[-1] * (1 + g) ** (i + 1) for i in range(horizon)]
    return pd.DataFrame({"Tahun": fy, "Perkiraan": fv})


def build_recs(m, cats, flags, taxc):
    out = []
    lead = ""
    if taxc is not None and not taxc.empty:
        last = taxc[taxc["Tahun"] == taxc["Tahun"].max()]
        last = last[last["Selisih"].notna()]
        if not last.empty:
            g = last.loc[last["Selisih"].idxmax()]
            lead = f" Selisih potensi-realisasi terbesar: {g['Label']} ({rp(g['Selisih'])})."
    if m == "gov":
        if (cats.get("Keuangan") or 0) >= 40:
            out.append(("Keuangan", "Perkuat basis PAD (intensifikasi pajak/retribusi) agar tidak terlalu bergantung pada transfer pusat."))
        if (cats.get("Kepatuhan") or 0) >= 30:
            out.append(("Kepatuhan", "Tingkatkan kepatuhan wajib pajak lewat digitalisasi layanan, pemutakhiran data objek pajak, dan penagihan terarah." + lead))
        if (cats.get("Operasional") or 0) >= 40:
            out.append(("Operasional", "Percepat serapan anggaran dan tinjau porsi belanja modal agar belanja lebih produktif."))
    else:
        if (cats.get("Keuangan") or 0) >= 40:
            out.append(("Keuangan", "Perbaiki likuiditas dan struktur permodalan (kelola utang jangka pendek, tingkatkan profitabilitas)."))
        if (cats.get("Kepatuhan") or 0) >= 30:
            out.append(("Kepatuhan", "Rekonsiliasi dasar pengenaan dan setoran pajak; tinjau dengan konsultan pajak." + lead))
        if (cats.get("Operasional") or 0) >= 40:
            out.append(("Operasional", "Percepat penagihan piutang dan perputaran persediaan."))
    if flags:
        out.append(("Fraud", "Tinjau indikasi anomali yang ditandai (belum tentu fraud); perkuat pengendalian internal: rekonsiliasi, pemisahan tugas, dan audit."))
    out.append(("Umum", "Pantau berkala realisasi anggaran/penerimaan pajak dan perbarui data tiap periode."))
    return out[:5]


def compute_all():
    ss = st.session_state
    m = mode()
    fin = ss.get(f"fin_{m}")
    if fin is None or len(fin) == 0:
        return None
    fin = fin[(fin["Tahun"] >= ss.y0) & (fin["Tahun"] <= ss.y1)].sort_values("Tahun").reset_index(drop=True)
    if fin.empty:
        return None
    ratios = gov_ratios(fin) if m == "gov" else prv_ratios(fin)
    taxc, missing, twarn = None, [], []
    tax = ss.get(f"tax_{m}")
    if tax is not None and len(tax):
        t = tax[(tax["Tahun"] >= ss.y0) & (tax["Tahun"] <= ss.y1)]
        sel = [s.lower() for s in ss.get(f"pajak_{m}", [])]
        if sel:
            t = t[t["Jenis_Pajak"].str.lower().isin(sel)]
        if not t.empty:
            taxc, missing, twarn = compute_tax(t, ss[f"tarif_{m}"])
    by_year, det_y, flags_y, cats_y = [], {}, {}, {}
    for i, yr in enumerate(fin["Tahun"]):
        tx = taxc[taxc["Tahun"] == yr] if taxc is not None else None
        txp = taxc[taxc["Tahun"] == yr - 1] if taxc is not None else None
        cats, det, flags = risk_year(m, ratios.iloc[i], fin.iloc[i], fin.iloc[i - 1] if i else None, tx, txp)
        cats_y[yr], det_y[yr], flags_y[yr] = cats, det, flags
        by_year.append({"Tahun": yr, "Skor": weighted(cats)})
    by_year = pd.DataFrame(by_year)
    ly = int(fin["Tahun"].max())
    total = float(by_year["Skor"].iloc[-1])
    lvl, col = level_of(total)
    kp = kepatuhan_pct(taxc[taxc["Tahun"] == ly]) if taxc is not None else None
    main_col = "PAD" if m == "gov" else "Pendapatan"
    fc = forecast(fin["Tahun"], fin[main_col], 1, "Garis tren (linear)")
    return {
        "mode": m, "nama": ss.get(f"nama_{m}") or "(belum diisi)", "y0": ss.y0, "y1": ss.y1, "ly": ly,
        "fin": fin, "ratios": ratios, "tax": taxc, "missing": missing, "twarn": twarn,
        "risk": {"total": total, "level": lvl, "color": col, "cats": cats_y[ly], "det": det_y[ly],
                 "flags": flags_y[ly], "by_year": by_year, "cats_y": cats_y},
        "kepatuhan": kp, "forecast": fc, "main_col": main_col,
        "recs": build_recs(m, cats_y[ly], flags_y[ly], taxc),
    }


# =====================================================================
# VALIDASI
# =====================================================================
def validate(m):
    ss = st.session_state
    msgs = []
    if ss.y1 < ss.y0:
        msgs.append(("error", "Tahun akhir tidak boleh lebih kecil dari tahun awal."))
    fin = ss.get(f"fin_{m}")
    if fin is None or len(fin) == 0:
        msgs.append(("error", "Belum ada data keuangan. Unggah Excel/CSV atau klik 'Gunakan data contoh'."))
    else:
        have, want = set(fin["Tahun"]), set(range(ss.y0, ss.y1 + 1))
        if not (have & want):
            msgs.append(("error", "Data yang diunggah tidak mencakup periode yang dipilih."))
        for y in sorted(want - have):
            msgs.append(("warn", f"Data keuangan {y} belum ada."))
        if fin["Tahun"].duplicated().any():
            msgs.append(("error", "Ada tahun ganda di data keuangan (periode tidak boleh ganda)."))
        num = fin.drop(columns=["Tahun"])
        if num.isna().all(axis=1).any():
            msgs.append(("warn", "Ada tahun dengan semua kolom kosong."))
        if (num < 0).any().any():
            msgs.append(("warn", "Ada nilai negatif di data keuangan; periksa kembali."))
        if m == "gov" and (fin["Total_Pendapatan"] < (fin["PAD"] + fin["Transfer"]) * 0.99).any():
            msgs.append(("warn", "Total pendapatan lebih kecil dari PAD + transfer pada sebagian tahun."))
    tax = ss.get(f"tax_{m}")
    sel = ss.get(f"pajak_{m}", [])
    if tax is not None and len(tax):
        if tax.duplicated(["Tahun", "Jenis_Pajak", "Golongan"]).any():
            msgs.append(("warn", "Ada baris pajak ganda (tahun+jenis+golongan sama)."))
        have_j = set(tax["Jenis_Pajak"].str.lower())
        for j in sel:
            if j.lower() not in have_j:
                msgs.append(("warn", f"Data pajak '{j}' belum ada di file."))
    tf = ss[f"tarif_{m}"]
    for j in sel:
        d = tf[tf["Jenis Pajak"].astype(str).str.lower() == j.lower()]
        if d.empty or pd.to_numeric(d["Tarif (%)"], errors="coerce").isna().all():
            msgs.append(("error", f"Tarif '{j}' belum diisi. Isi dulu di 'Atur tarif & golongan'."))
    return msgs


# =====================================================================
# GRAFIK
# =====================================================================
def style(fig, h=300, legend=True):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=30, b=10), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(size=12, color=NAVY),
                      showlegend=legend, legend=dict(orientation="h", y=-0.18))
    fig.update_xaxes(showgrid=False, type="category")
    fig.update_yaxes(gridcolor="#e8edf5")
    return fig


def show(fig):
    st.plotly_chart(fig, key=uid("fig"), config={"displayModeBar": False}, **stretch(st.plotly_chart))


def gauge(score, color, h=210):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=score, number={"suffix": "%", "font": {"size": 34, "color": NAVY}, "valueformat": ".1f"},
        gauge={"axis": {"range": [0, 100], "tickwidth": 0, "showticklabels": False},
               "bar": {"color": NAVY, "thickness": 0.22}, "borderwidth": 0,
               "steps": [{"range": [0, 40], "color": GREEN}, {"range": [40, 70], "color": YELLOW}, {"range": [70, 100], "color": RED}]}))
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def donut(val, color, h=190):
    v = clip(0 if val is None or pd.isna(val) else val)
    fig = go.Figure(go.Pie(values=[v, 100 - v], hole=.72, marker=dict(colors=[color, "#e3e9f4"]),
                           textinfo="none", sort=False, direction="clockwise", hoverinfo="skip"))
    fig.add_annotation(text=f"<b>{num_id(val, 1) if val is not None and not pd.isna(val) else '-'}%</b>",
                       showarrow=False, font=dict(size=22, color=NAVY))
    fig.update_layout(height=h, margin=dict(l=5, r=5, t=5, b=5), showlegend=False, paper_bgcolor="rgba(0,0,0,0)")
    return fig


def bar_group(df, x, series, title="", h=300):
    mx = max([df[c].max() for c in series.values() if c in df] + [1])
    d, u = unit_for(mx)
    fig = go.Figure()
    for (lab, col), color in zip(series.items(), [LBLUE, BLUE, NAVY]):
        fig.add_bar(x=df[x], y=df[col] / d, name=lab, marker_color=color,
                    text=[f"{num_id(v / d, 2)}" if not pd.isna(v) else "" for v in df[col]], textposition="outside")
    fig.update_layout(barmode="group", title=dict(text=title, font=dict(size=13)))
    fig.update_yaxes(title=f"Rp ({u})" if u else "Rp")
    return style(fig, h)


def line_chart(df, x, cols, h=300, title=""):
    fig = go.Figure()
    for c, color in zip(cols, [BLUE, GREEN, ORANGE, RED, NAVY]):
        fig.add_scatter(x=df[x], y=df[c], mode="lines+markers", name=c, line=dict(color=color, width=3))
    fig.update_layout(title=dict(text=title, font=dict(size=13)))
    return style(fig, h)


def forecast_chart(years, vals, fc, label):
    d, u = unit_for(float(np.nanmax(vals)))
    fig = go.Figure()
    fig.add_scatter(x=list(years), y=np.array(vals) / d, mode="lines+markers", name="Data nyata", line=dict(color=BLUE, width=3))
    if fc is not None:
        fx = [years[-1]] + list(fc["Tahun"])
        fy = [vals[-1] / d] + list(fc["Perkiraan"] / d)
        fig.add_scatter(x=fx, y=fy, mode="lines+markers", name="Perkiraan", line=dict(color=ORANGE, width=3, dash="dash"))
    fig.update_yaxes(title=f"{label} (Rp {u})")
    return style(fig, 320)


# =====================================================================
# AI
# =====================================================================
def get_api_key():
    try:
        k = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        k = None
    return k or os.getenv("ANTHROPIC_API_KEY") or st.session_state.get("api_key_input") or None


def build_ctx(res):
    if not res:
        return {"status": "Belum ada data/analisis."}
    r = res["ratios"].round(2).to_dict("records")
    ctx = {"sektor": "Pemerintah Daerah" if res["mode"] == "gov" else "Swasta", "nama": res["nama"],
           "periode": f"{res['y0']}-{res['y1']}", "rasio_per_tahun": r,
           "skor_risiko": {"total": round(res["risk"]["total"], 1), "level": res["risk"]["level"],
                           "kategori": {k: (None if v is None else round(v, 1)) for k, v in res["risk"]["cats"].items()},
                           "penyebab": [d[1] for d in res["risk"]["det"]], "indikasi": res["risk"]["flags"]},
           "tren_skor": res["risk"]["by_year"].round(1).to_dict("records"),
           "kepatuhan_pajak_pct": None if res["kepatuhan"] is None else round(res["kepatuhan"], 1),
           "tarif_belum_diisi": res["missing"], "peringatan_tarif": res["twarn"],
           "prediksi_1_tahun": None if res["forecast"] is None else {"metrik": res["main_col"], **res["forecast"].round(0).iloc[0].to_dict(), "metode": "garis tren linear"},
           "keuangan": res["fin"].round(0).to_dict("records")}
    if res["tax"] is not None:
        t = res["tax"][["Tahun", "Label", "Tarif", "Dasar_Pengenaan", "Potensi", "Realisasi", "Target", "Selisih"]].round(2)
        ctx["pajak"] = t.to_dict("records")
    return ctx


def rule_answer(q, res):
    if not res:
        return "Data belum tersedia. Pilih sektor, unggah data (atau klik **Gunakan data contoh**), isi tarif, lalu klik **Analisis**."
    ql, r = q.lower(), res["ratios"].iloc[-1]
    spec = GOV_SPEC if res["mode"] == "gov" else PRV_SPEC
    ly = res["ly"]
    if re.search(r"rasio|kemandirian|likuid|solvab|profit|efektif|efisien|desentral", ql):
        lines = [f"**Rasio {ly}** ({res['nama']}):"]
        for col, lab, unit, key, arti in spec:
            lines.append(f"- {lab}: **{fmt_val(r[col], unit)}** ({categorize(key, r[col])}) - {arti}")
        return "\n".join(lines)
    if re.search(r"risiko|fraud|anomali|mitigasi", ql):
        k = res["risk"]
        out = [f"Skor risiko {ly}: **{pct(k['total'])} ({k['level']})**."]
        out += [f"- {d[0]}: {d[1]}" for d in k["det"][:8]]
        return "\n".join(out) + "\n\nIndikasi bukan bukti; perlu ditinjau lebih lanjut."
    if re.search(r"pajak|tarif|simulasi|potensi", ql):
        t = res["tax"]
        if t is None:
            return "Data pajak belum tersedia."
        l = t[t["Tahun"] == ly]
        out = [f"**Pajak {ly}** (potensi = dasar x tarif):"]
        for _, x in l.iterrows():
            out.append(f"- {x['Label']}: potensi {rp(x['Potensi'])}, realisasi {rp(x['Realisasi'])}, selisih {rp(x['Selisih'])}")
        return "\n".join(out) + "\n\nUntuk simulasi tarif, gunakan menu **Analisis Pajak**."
    if re.search(r"prediksi|tahun depan|proyeksi|perkiraan", ql):
        fc = res["forecast"]
        return "Prediksi memerlukan minimal 3 tahun data." if fc is None else \
            f"Perkiraan {res['main_col']} {int(fc['Tahun'][0])} (garis tren linear): **{rp(fc['Perkiraan'][0])}**. Ini bukan jaminan."
    if re.search(r"rekomendasi|saran|apa yang harus", ql):
        return "\n".join(f"{i}. ({c}) {t}" for i, (c, t) in enumerate(res["recs"], 1))
    k = res["risk"]
    return (f"Ringkasan {res['nama']} {res['y0']}-{res['y1']}: skor risiko {pct(k['total'])} ({k['level']}). "
            f"Tanyakan tentang rasio, pajak, risiko, prediksi, atau rekomendasi.")


def ai_answer(q, res, history):
    key = get_api_key()
    if not key:
        return rule_answer(q, res) + "\n\n*(Mode tanpa API key: jawaban dibuat dari aturan sistem. Isi API key di Pengaturan untuk penjelasan AI penuh.)*"
    try:
        import anthropic
        msgs = [{"role": h["role"], "content": h["content"]} for h in history[-8:]]
        while msgs and msgs[0]["role"] != "user":
            msgs.pop(0)
        msgs.append({"role": "user", "content": f"DATA TERHITUNG (JSON):\n{json.dumps(build_ctx(res), ensure_ascii=False, default=str)}\n\nPERTANYAAN: {q}"})
        r = anthropic.Anthropic(api_key=key).messages.create(model=MODEL, max_tokens=1000, system=SYSTEM_PROMPT, messages=msgs)
        return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    except Exception as e:
        return rule_answer(q, res) + f"\n\n*(AI online gagal: {e})*"


# =====================================================================
# LAPORAN
# =====================================================================
def make_excel(res):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame({"Parameter": ["Tanggal", "Sektor", "Nama", "Periode", "Skor risiko", "Level", "Catatan"],
                      "Nilai": [dt.date.today().isoformat(), "Pemerintah Daerah" if res["mode"] == "gov" else "Swasta", res["nama"],
                                f"{res['y0']}-{res['y1']}", round(res["risk"]["total"], 1), res["risk"]["level"],
                                "Angka dihitung sistem; AI hanya menjelaskan. Bukan pengganti audit/konsultasi pajak."]}).to_excel(xw, sheet_name="Ringkasan", index=False)
        res["fin"].to_excel(xw, sheet_name="Data Keuangan", index=False)
        res["ratios"].round(3).to_excel(xw, sheet_name="Rasio", index=False)
        if res["tax"] is not None:
            res["tax"].to_excel(xw, sheet_name="Pajak", index=False)
        res["risk"]["by_year"].to_excel(xw, sheet_name="Tren Risiko", index=False)
        pd.DataFrame([{"Kategori": d[0], "Penyebab": d[1], "Skor": d[2]} for d in res["risk"]["det"]]).to_excel(xw, sheet_name="Rincian Risiko", index=False)
        if res["forecast"] is not None:
            res["forecast"].to_excel(xw, sheet_name="Prediksi", index=False)
        st.session_state[f"tarif_{res['mode']}"].to_excel(xw, sheet_name="Tarif Dipakai", index=False)
    return buf.getvalue()


def make_pdf(res):
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError:
        return None
    ss = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    el = [Paragraph("RISKOVA AI - Laporan Analisis", ss["Title"]),
          Paragraph(f"Tanggal: {dt.date.today():%d-%m-%Y} | Sektor: {'Pemerintah Daerah' if res['mode'] == 'gov' else 'Swasta'} | "
                    f"Nama: {res['nama']} | Periode: {res['y0']}-{res['y1']}", ss["Normal"]), Spacer(1, 10),
          Paragraph(f"Ringkasan: skor risiko {pct(res['risk']['total'])} ({res['risk']['level']}).", ss["Heading3"])]

    def tbl(data):
        t = Table(data, repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("FONTSIZE", (0, 0), (-1, -1), 8), ("GRID", (0, 0), (-1, -1), .3, colors.grey)]))
        return t

    spec = GOV_SPEC if res["mode"] == "gov" else PRV_SPEC
    r = res["ratios"]
    el += [Paragraph("Rasio keuangan", ss["Heading3"]),
           tbl([["Rasio"] + [str(y) for y in r["Tahun"]] + ["Kategori (terakhir)"]] +
               [[lab] + [fmt_val(v, unit) for v in r[col]] + [categorize(key, r[col].iloc[-1])] for col, lab, unit, key, _ in spec])]
    if res["tax"] is not None:
        t = res["tax"]
        el += [Spacer(1, 8), Paragraph("Perhitungan pajak (potensi = dasar x tarif)", ss["Heading3"]),
               tbl([["Tahun", "Pajak", "Tarif", "Dasar", "Potensi", "Realisasi", "Selisih"]] +
                   [[int(x.Tahun), x.Label, pct(x.Tarif, 2), rp(x.Dasar_Pengenaan), rp(x.Potensi), rp(x.Realisasi), rp(x.Selisih)] for x in t.itertuples()])]
    el += [Spacer(1, 8), Paragraph("Rincian risiko", ss["Heading3"])]
    el += [Paragraph(f"- [{d[0]}] {d[1]}", ss["Normal"]) for d in res["risk"]["det"]]
    el += [Spacer(1, 8), Paragraph("Rekomendasi", ss["Heading3"])]
    el += [Paragraph(f"{i}. {t}", ss["Normal"]) for i, (_, t) in enumerate(res["recs"], 1)]
    if res["forecast"] is not None:
        el += [Spacer(1, 8), Paragraph(f"Prediksi {res['main_col']} {int(res['forecast']['Tahun'][0])}: {rp(res['forecast']['Perkiraan'][0])} (garis tren; bukan jaminan).", ss["Normal"])]
    el += [Spacer(1, 12), Paragraph("Asumsi & batas AI: angka dihitung sistem dengan rumus baku; tarif berasal dari input pengguna "
                                    "(sumber aturan tercatat di file Excel). Hasil adalah alat bantu, bukan pengganti audit, konsultasi pajak, "
                                    "atau penilaian profesional.", ss["Italic"])]
    doc.build(el)
    return buf.getvalue()


def session_json(m):
    ss = st.session_state
    tf = ss[f"tarif_{m}"].copy()
    tax = ss.get(f"tax_{m}")
    return json.dumps({"mode": m, "nama": ss.get(f"nama_{m}", ""), "y0": ss.y0, "y1": ss.y1, "pajak": ss[f"pajak_{m}"],
                       "w": [ss.w_keu, ss.w_kep, ss.w_ops, ss.w_fra], "fin": ss[f"fin_{m}"].to_json(orient="split"),
                       "tax": None if tax is None else tax.to_json(orient="split"), "tarif": tf.to_json(orient="split", date_format="iso")})


# =====================================================================
# KOMPONEN UI
# =====================================================================
_CARD = {"n": 0}


def card():
    _CARD["n"] += 1
    return st.container(key=f"card_{_CARD['n']}")


def badge(text, kind="info"):
    return f'<span class="badge b-{kind}">{text}</span>'


def cat_kind(label):
    l = label.lower()
    if any(w in l for w in ["sangat baik", "sangat efektif", "efektif", "sehat", "baik", "tinggi", "cepat", "sangat efisien", "sangat likuid"]) and "tidak" not in l and "kurang" not in l:
        return "ok"
    if any(w in l for w in ["rendah", "kurang", "tidak", "lambat", "rugi", "menurun", "waspada", "sangat kurang"]):
        return "bad" if any(w in l for w in ["tidak", "rugi", "sangat", "menurun"]) else "warn"
    return "info"


def kpi(label, value, sub=""):
    st.markdown(f'<div class="kpi"><div class="l">{label}</div><div class="v">{value}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)


def fmt_df(df, money=(), pcts=(), pct2=()):
    d = df.copy()
    for c in money:
        if c in d:
            d[c] = d[c].map(rp)
    for c in pcts:
        if c in d:
            d[c] = d[c].map(pct)
    for c in pct2:
        if c in d:
            d[c] = d[c].map(lambda v: pct(v, 2))
    return d


def tarif_display(m):
    tf = st.session_state[f"tarif_{m}"]
    sel = st.session_state[f"pajak_{m}"]
    rows = []
    for j in sel:
        d = tf[tf["Jenis Pajak"].astype(str).str.lower() == j.lower()]
        d = d[pd.to_numeric(d["Tarif (%)"], errors="coerce").notna()]
        if d.empty:
            rows.append({"Jenis pajak": j, "Golongan": "[golongan]", "Tarif": "[% dari Perda]"})
        for _, r in d.iterrows():
            rows.append({"Jenis pajak": j, "Golongan": r["Golongan"] or "-", "Tarif": pct(r["Tarif (%)"], 2)})
    return pd.DataFrame(rows)


_dialog = getattr(st, "dialog", None) or getattr(st, "experimental_dialog", None)


def sync_tarif_rows():
    ss = st.session_state
    m = mode()
    df = ss[f"tarif_{m}"]
    have = set(df["Jenis Pajak"].astype(str).str.lower())
    add = [j for j in ss[f"pajak_{m}"] if j.lower() not in have]
    if add:
        new = pd.DataFrame({"Jenis Pajak": add, "Golongan": "", "Tarif (%)": np.nan, "Batas Maks (%)": np.nan,
                            "Sumber Aturan": "", "Berlaku Mulai": pd.NaT})
        ss[f"tarif_{m}"] = pd.concat([df, new], ignore_index=True)


@_dialog("Tarif & Golongan Pajak", width="large")
def tarif_dialog():
    m = mode()
    st.caption("Isi tarif sesuai Perda/aturan berlaku. Jika tarif berubah, tambah baris baru dengan tanggal berlaku baru - "
               "data tahun lama tetap dihitung dengan tarif lamanya. Batas maksimum (opsional) menurut UU HKPD No. 1/2022 "
               "memicu peringatan bila tarif melewatinya.")
    cc = {"Tarif (%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, format="%.2f"),
          "Batas Maks (%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, format="%.2f"),
          "Berlaku Mulai": st.column_config.DateColumn(format="DD-MM-YYYY")}
    out = editor(f"tarif_{m}", st.session_state[f"tarif_{m}"], num_rows="dynamic", column_config=cc, hide_index=True)
    st.session_state[f"tarif_{m}"] = out
    if st.button("Simpan & tutup", type="primary"):
        st.rerun()


def open_tarif():
    sync_tarif_rows()
    reset_base(f"tarif_{mode()}")
    tarif_dialog()


def add_pajak_custom():
    ss = st.session_state
    m = mode()
    v = (ss.get(f"newpajak_{m}") or "").strip()
    if v:
        if v.lower() not in [p.lower() for p in PAJAK_DEFAULT[m] + ss.custom_pajak[m]]:
            ss.custom_pajak[m].append(v)
        if v not in ss[f"pajak_{m}"]:
            ss[f"pajak_{m}"] = ss[f"pajak_{m}"] + [v]
    ss[f"newpajak_{m}"] = ""


# =====================================================================
# PANEL KANAN
# =====================================================================
def right_panel(res):
    ss = st.session_state
    m = mode()
    with card():
        st.markdown('<div class="ctitle">Pengaturan Analisis</div>', unsafe_allow_html=True)
        st.selectbox("Pilih sektor", SEKTOR, key="sektor", on_change=on_sector_change)
        st.text_input("Nama daerah (ketik sendiri)" if m == "gov" else "Nama perusahaan (ketik sendiri)", key=f"nama_{m}",
                      placeholder="mis. Kabupaten Bengkalis" if m == "gov" else "mis. PT Contoh Sejahtera")
        st.multiselect("Jenis pajak", PAJAK_DEFAULT[m] + [c for c in ss.custom_pajak[m]], key=f"pajak_{m}")
        st.text_input("Tambah jenis pajak lain (Enter)", key=f"newpajak_{m}", on_change=add_pajak_custom)
        c1, c2 = st.columns(2)
        years = list(range(2015, dt.date.today().year + 1))
        c1.selectbox("Tahun awal", years, key="y0")
        c2.selectbox("Tahun akhir", years, key="y1")
        n_t = int(pd.to_numeric(ss[f"tarif_{m}"]["Tarif (%)"], errors="coerce").notna().sum())
        if st.button(f"Atur tarif & golongan ({n_t} terisi)", key="btn_tarif_side", **stretch(st.button)):
            open_tarif()
        up = st.file_uploader("Unggah data (Excel / CSV / Word / PDF)", type=["xlsx", "xls", "csv", "docx", "pdf"],
                              accept_multiple_files=True, key="uploader")
        process_files(up)
        st.button("Analisis", type="primary", on_click=on_analyze, key="btn_analisis", **stretch(st.button))
        st.button("Gunakan data contoh", on_click=load_sample, key="btn_sample", **stretch(st.button))
        for lvl, msg in ss.val:
            (st.error if lvl == "error" else st.warning)(msg)
    if res:
        with card():
            st.markdown('<div class="ctitle">Kepatuhan Wajib Pajak</div>', unsafe_allow_html=True)
            lab, col = kepatuhan_label(res["kepatuhan"])
            show(donut(res["kepatuhan"], col))
            st.markdown(f"<div style='text-align:center'>{badge(lab, 'ok' if lab in ('Sangat Baik', 'Baik') else 'warn')}</div>", unsafe_allow_html=True)
        with card():
            st.markdown('<div class="ctitle">Ringkasan Data</div>', unsafe_allow_html=True)
            f = res["fin"].iloc[-1]
            if res["mode"] == "gov":
                kpi(f"Total pendapatan {res['ly']}", rp(f["Total_Pendapatan"]))
            else:
                kpi(f"Pendapatan {res['ly']}", rp(f["Pendapatan"]))
            fc = res["forecast"]
            st.markdown(f"<div class='small'>Prediksi tahun depan</div><b>{rp(fc['Perkiraan'][0]) if fc is not None else 'butuh min. 3 tahun data'}</b>"
                        f"<div class='small'>Garis tren linear dari {len(res['fin'])} tahun data</div>", unsafe_allow_html=True)
        with card():
            st.markdown('<div class="ctitle">Kesimpulan Umum</div>', unsafe_allow_html=True)
            k = res["risk"]
            st.markdown(f"Tingkat risiko **{pct(k['total'])} ({k['level']})**. " + (res["recs"][0][1] if res["recs"] else ""))
            st.markdown("<div class='small'>Hasil adalah alat bantu, bukan pengganti audit atau konsultasi pajak.</div>", unsafe_allow_html=True)


# =====================================================================
# HALAMAN
# =====================================================================
def need_analysis():
    with card():
        st.markdown('<div class="ctitle">Mulai analisis</div>', unsafe_allow_html=True)
        st.markdown("1. Pilih sektor dan isi nama di panel kanan.\n2. Pilih/ketik jenis pajak dan periode.\n"
                    "3. Isi **tarif & golongan** (dari Perda/aturan), lalu unggah data Excel/CSV.\n4. Klik **Analisis**.\n\n"
                    "Mau coba dulu? Klik **Gunakan data contoh** di panel kanan.")
        st.download_button("Unduh template Excel", template_bytes(mode()), f"template_riskova_{mode()}.xlsx",
                           key=uid("dl"), **stretch(st.download_button))


def page_beranda(res):
    st.markdown('<div class="banner">Tampilkan analisis risiko dan pajak untuk sektor ' +
                ("pemerintahan" if mode() == "gov" else "swasta") + ' dengan data terbaru, serta rekomendasi strategisnya.</div>', unsafe_allow_html=True)
    if not res:
        return need_analysis()
    k = res["risk"]
    with card():
        st.markdown('<div class="ctitle">Analisis Risiko</div>', unsafe_allow_html=True)
        a, b, c = st.columns([1.1, 1, 1.4])
        with a:
            show(gauge(k["total"], k["color"]))
            st.markdown(f"<div style='text-align:center'>{badge(k['level'], {'Rendah': 'ok', 'Sedang': 'warn', 'Tinggi': 'org', 'Kritis': 'bad'}[k['level']])}</div>", unsafe_allow_html=True)
        with b:
            st.markdown("**Rincian risiko** (skor per kategori)")
            for cat in ["Keuangan", "Kepatuhan", "Operasional", "Fraud"]:
                v = k["cats"].get(cat)
                st.markdown(f"{cat}: **{'n/a' if v is None else pct(v, 0)}**")
        with c:
            show(line_chart(k["by_year"], "Tahun", ["Skor"], 200, "Tren skor risiko"))
    a, b = st.columns(2)
    with a:
        with card():
            st.markdown('<div class="ctitle">Realisasi Penerimaan Pajak</div>', unsafe_allow_html=True)
            if res["tax"] is not None:
                g = res["tax"].groupby("Tahun")[["Target", "Realisasi", "Potensi"]].sum().reset_index()
                show(bar_group(g, "Tahun", {"Target": "Target", "Realisasi": "Realisasi"}, h=290))
            else:
                st.info("Data pajak belum diunggah.")
    with b:
        with card():
            st.markdown('<div class="ctitle">Modul Tarif & Golongan Pajak</div>', unsafe_allow_html=True)
            td = tarif_display(res["mode"])
            st.dataframe(td, hide_index=True)
            st.markdown("<div class='small'>Tarif bisa diedit per daerah, lengkap dengan sumber aturan dan tanggal berlaku.</div>", unsafe_allow_html=True)
    recs = "".join(f"<div>{i}. {t}</div>" for i, (_, t) in enumerate(res["recs"], 1))
    st.markdown(f'<div class="rec"><b>Rekomendasi Strategis</b>{recs}</div>', unsafe_allow_html=True)


def page_chat(res):
    st.markdown('<div class="ctitle">Chat AI</div>', unsafe_allow_html=True)
    if not get_api_key():
        st.caption("Mode tanpa API key: jawaban dibuat dari aturan sistem. Isi API key di Pengaturan untuk penjelasan AI penuh.")
    if not st.session_state.chat:
        st.markdown("Contoh pertanyaan:")
        for q in ["Bandingkan realisasi dan target selama periode ini.", "Apa arti rasio keuangan terakhir?",
                  "Tampilkan ringkasan risiko dan penyebabnya.", "Buat rekomendasi untuk menekan risiko yang ditemukan."]:
            if st.button(q, key=uid("q")):
                ask(q, res)
                st.rerun()
    for h in st.session_state.chat:
        with st.chat_message(h["role"]):
            st.markdown(h["content"])


def ask(q, res):
    ss = st.session_state
    with st.spinner("Menyusun jawaban..."):
        a = ai_answer(q, res, ss.chat)
    ss.chat += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]


def ratio_cards(res):
    spec = GOV_SPEC if res["mode"] == "gov" else PRV_SPEC
    r, prev = res["ratios"].iloc[-1], (res["ratios"].iloc[-2] if len(res["ratios"]) > 1 else None)
    for i in range(0, len(spec), 3):
        cols = st.columns(3)
        for cc, (col, lab, unit, key, arti) in zip(cols, spec[i:i + 3]):
            with cc, card():
                cat = categorize(key, r[col])
                delta = ""
                if prev is not None and not pd.isna(r[col]) and not pd.isna(prev[col]):
                    d = r[col] - prev[col]
                    delta = f"{'naik' if d > 0 else 'turun'} {num_id(abs(d), 2)}{'' if unit == '%' else 'x'} dari tahun lalu"
                st.markdown(f"<div class='kpi'><div class='l'>{lab} ({res['ly']})</div><div class='v'>{fmt_val(r[col], unit)}</div>"
                            f"<div class='s'>{delta}</div></div>" + (badge(cat, cat_kind(cat)) if key else ""), unsafe_allow_html=True)
                st.markdown(f"<div class='small'>{arti}</div>", unsafe_allow_html=True)


def page_keuangan(res):
    st.markdown('<div class="ctitle">Analisis Keuangan</div>', unsafe_allow_html=True)
    if not res:
        return need_analysis()
    ratio_cards(res)
    spec = GOV_SPEC if res["mode"] == "gov" else PRV_SPEC
    with card():
        st.markdown('<div class="ctitle">Rasio per tahun</div>', unsafe_allow_html=True)
        r = res["ratios"]
        tb = pd.DataFrame({"Rasio": [s[1] for s in spec]})
        for i, y in enumerate(r["Tahun"]):
            tb[str(y)] = [fmt_val(r[s[0]].iloc[i], s[2]) for s in spec]
        tb["Kategori"] = [categorize(s[3], r[s[0]].iloc[-1]) for s in spec]
        st.dataframe(tb, hide_index=True)
        pick = st.multiselect("Grafik tren rasio", [s[1] for s in spec], default=[spec[0][1]])
        if pick:
            m = {s[1]: s[0] for s in spec}
            d = r[["Tahun"] + [m[p] for p in pick]].rename(columns={v: k for k, v in m.items()})
            show(line_chart(d, "Tahun", pick, 300))
    with card():
        st.markdown('<div class="ctitle">Penjelasan AI</div>', unsafe_allow_html=True)
        if st.button("Jelaskan hasil analisis keuangan ini", key="btn_expl_keu"):
            st.session_state.ai_cache["keu"] = ai_answer("Jelaskan arti rasio keuangan terakhir dan perubahan terbesar secara sederhana.", res, [])
        st.markdown(st.session_state.ai_cache.get("keu", "_Klik tombol untuk penjelasan._"))


def page_pajak(res):
    ss = st.session_state
    m = mode()
    st.markdown('<div class="ctitle">Analisis Pajak</div>', unsafe_allow_html=True)
    with card():
        st.markdown('<div class="ctitle">Tarif & golongan yang dipakai</div>', unsafe_allow_html=True)
        tf = ss[f"tarif_{m}"]
        st.dataframe(fmt_df(tf, pct2=["Tarif (%)", "Batas Maks (%)"]) if len(tf) else tf, hide_index=True)
        if st.button("Atur tarif & golongan", key="btn_tarif_page"):
            open_tarif()
        st.caption("Riwayat tarif: tiap versi punya tanggal berlaku; tahun lama dihitung dengan tarif yang berlaku saat itu.")
    if not res or res["tax"] is None:
        st.info("Data pajak belum tersedia. Unggah sheet 'Pajak' (lihat template) lalu klik Analisis.")
        return
    t = res["tax"]
    for w in res["twarn"]:
        st.warning(w)
    if res["missing"]:
        st.error("Tarif belum diisi untuk: " + ", ".join(res["missing"]))
    yrs = sorted(t["Tahun"].unique())
    with card():
        st.markdown('<div class="ctitle">Perhitungan: Pajak = dasar pengenaan x tarif</div>', unsafe_allow_html=True)
        y = st.selectbox("Tahun", yrs, index=len(yrs) - 1, key="pj_year")
        d = t[t["Tahun"] == y].copy()
        d["Langkah hitung"] = [f"{rp(a)} x {pct(b, 2)} = {rp(c)}" if not pd.isna(b) else "tarif belum diisi"
                               for a, b, c in zip(d["Dasar_Pengenaan"], d["Tarif"], d["Potensi"])]
        view = d[["Label", "Langkah hitung", "Potensi", "Realisasi", "Target", "Selisih", "Capaian_Target", "Kepatuhan"]]
        st.dataframe(fmt_df(view, money=["Potensi", "Realisasi", "Target", "Selisih"], pcts=["Capaian_Target", "Kepatuhan"]).rename(
            columns={"Capaian_Target": "Capaian target", "Kepatuhan": "Realisasi/potensi"}), hide_index=True)
        show(bar_group(d, "Label", {"Target": "Target", "Potensi": "Potensi", "Realisasi": "Realisasi"}, f"Target vs potensi vs realisasi {y}"))
    with card():
        st.markdown('<div class="ctitle">Simulasi perubahan tarif</div>', unsafe_allow_html=True)
        labs = list(t["Label"].unique())
        sel = st.selectbox("Pajak/golongan", labs, key="sim_lab")
        base = t[(t["Label"] == sel) & (t["Tahun"] == t["Tahun"].max())].iloc[0]
        if pd.isna(base["Tarif"]):
            st.warning("Isi tarif terlebih dahulu.")
        else:
            c1, c2 = st.columns(2)
            new_t = c1.number_input("Tarif baru (%)", 0.0, 100.0, float(base["Tarif"]), 0.5, key="sim_tarif")
            elas = c2.slider("Asumsi: penurunan dasar pengenaan tiap kenaikan tarif 1% (elastisitas)", 0.0, 2.0, 0.0, 0.1, key="sim_el")
            chg = (new_t - base["Tarif"]) / base["Tarif"] * 100 if base["Tarif"] else 0
            dasar_baru = base["Dasar_Pengenaan"] * (1 - elas * chg / 100)
            est = dasar_baru * new_t / 100
            c1, c2, c3 = st.columns(3)
            c1.metric("Potensi tarif lama", rp(base["Potensi"]))
            c2.metric("Perkiraan tarif baru", rp(est), rp(est - base["Potensi"]))
            c3.metric("Perubahan tarif", pct(chg))
            lim = base["Batas"]
            if not pd.isna(lim) and new_t > lim:
                st.warning(f"Tarif baru melebihi batas maksimum {pct(lim)}.")
            st.caption(f"Asumsi: dasar pengenaan tahun {int(base['Tahun'])} ({rp(base['Dasar_Pengenaan'])}) dianggap tetap, dikurangi "
                       f"{num_id(elas, 1)}x persentase kenaikan tarif. Perkiraan, bukan jaminan.")
    st.caption("Hasil perhitungan pajak perlu ditinjau pengguna atau tenaga pajak sebelum dipakai untuk pelaporan atau keputusan resmi.")


def page_risiko(res):
    st.markdown('<div class="ctitle">Analisis Risiko</div>', unsafe_allow_html=True)
    if not res:
        return need_analysis()
    k = res["risk"]
    a, b = st.columns([1, 1.4])
    with a, card():
        show(gauge(k["total"], k["color"]))
        st.markdown(f"<div style='text-align:center'>{badge(k['level'], {'Rendah': 'ok', 'Sedang': 'warn', 'Tinggi': 'org', 'Kritis': 'bad'}[k['level']])}</div>", unsafe_allow_html=True)
    with b, card():
        cats = {c: v for c, v in k["cats"].items() if v is not None}
        fig = go.Figure(go.Bar(x=list(cats.values()), y=list(cats.keys()), orientation="h", marker_color=BLUE,
                               text=[pct(v, 0) for v in cats.values()], textposition="outside"))
        fig.update_xaxes(range=[0, 110], type="linear")
        fig.update_yaxes(type="category", autorange="reversed")
        show(style(fig, 210, False))
    with card():
        st.markdown('<div class="ctitle">Penyebab skor (data yang mendasari)</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(k["det"], columns=["Kategori", "Penyebab", "Skor"]), hide_index=True)
        if k["flags"]:
            st.warning("Temuan ini adalah indikasi yang perlu ditinjau, bukan kesimpulan adanya fraud.")
        show(line_chart(k["by_year"], "Tahun", ["Skor"], 240, "Tren skor risiko antar tahun"))
    with card():
        st.markdown('<div class="ctitle">Rekomendasi pengendalian (urut prioritas)</div>', unsafe_allow_html=True)
        order = sorted(res["recs"], key=lambda x: -(k["cats"].get(x[0]) or 0))
        for i, (c, t) in enumerate(order, 1):
            st.markdown(f"{i}. **{c}** - {t}")
    with card():
        st.markdown('<div class="ctitle">Daftar risiko & peta panas (tahap lanjut)</div>', unsafe_allow_html=True)
        w = weights()
        rows = []
        for c, v in k["cats"].items():
            if v is None:
                continue
            lik = int(np.clip(np.ceil(v / 20), 1, 5))
            imp = int(np.clip(np.ceil(w[c] / max(w.values()) * 5), 1, 5))
            rows.append({"Risiko": c, "Kemungkinan (1-5)": lik, "Dampak (1-5)": imp, "Skor": round(v, 1)})
        rr = pd.DataFrame(rows)
        st.dataframe(rr, hide_index=True)
        z = [[i * j for i in range(1, 6)] for j in range(1, 6)]
        fig = go.Figure(go.Heatmap(z=z, x=list(range(1, 6)), y=list(range(1, 6)), colorscale=[[0, "#c8ecd9"], [.5, "#fbe9a8"], [1, "#f4a9a3"]], showscale=False))
        fig.add_scatter(x=rr["Dampak (1-5)"], y=rr["Kemungkinan (1-5)"], mode="markers+text", text=rr["Risiko"], textposition="top center",
                        marker=dict(size=14, color=NAVY))
        fig.update_xaxes(title="Dampak", type="linear", dtick=1)
        fig.update_yaxes(title="Kemungkinan", type="linear", dtick=1)
        show(style(fig, 320, False))
        st.caption("Kemungkinan diturunkan dari skor kategori; dampak dari bobot kategori di Pengaturan. Penilaian ini sederhana dan perlu ditelaah ahli.")


def page_data(res):
    ss = st.session_state
    m = mode()
    st.markdown('<div class="ctitle">Data & Grafik</div>', unsafe_allow_html=True)
    tabs = st.tabs(["Data", "Grafik", "Prediksi", "Word/PDF"])
    with tabs[0]:
        st.download_button("Unduh template Excel", template_bytes(m), f"template_riskova_{m}.xlsx", key=uid("dl"), **stretch(st.download_button))
        fin, tax = ss.get(f"fin_{m}"), ss.get(f"tax_{m}")
        if fin is None:
            st.info("Belum ada data. Unggah file di panel kanan atau gunakan data contoh.")
        else:
            st.markdown("**Data keuangan**")
            st.dataframe(fin, hide_index=True)
            if tax is not None:
                st.markdown("**Data pajak**")
                st.dataframe(tax, hide_index=True)
    with tabs[1]:
        if not res:
            return st.info("Jalankan analisis dulu.")
        fin = res["fin"]
        kind = st.radio("Jenis grafik", ["Batang (target vs realisasi)", "Garis (tren)", "Donut (komposisi)", "Gauge (skor risiko)"], horizontal=True)
        if kind.startswith("Batang"):
            if res["mode"] == "gov":
                src = st.radio("Data", ["PAD vs target PAD", "Anggaran vs realisasi belanja", "Pajak: target vs realisasi"], horizontal=True)
            else:
                src = st.radio("Data", ["Pajak: target vs realisasi"], horizontal=True)
            if src.startswith("PAD"):
                show(bar_group(fin, "Tahun", {"Target PAD": "Target_PAD", "Realisasi PAD": "PAD"}))
            elif src.startswith("Anggaran"):
                show(bar_group(fin, "Tahun", {"Anggaran": "Anggaran_Belanja", "Realisasi": "Realisasi_Belanja"}))
            elif res["tax"] is not None:
                g = res["tax"].groupby("Tahun")[["Target", "Realisasi"]].sum().reset_index()
                show(bar_group(g, "Tahun", {"Target": "Target", "Realisasi": "Realisasi"}))
        elif kind.startswith("Garis"):
            cols = [c for c in fin.columns if c != "Tahun"]
            pick = st.multiselect("Kolom", cols, default=cols[:1])
            if pick:
                d = fin[["Tahun"] + pick].copy()
                for p in pick:
                    d[p] = d[p] / unit_for(d[p].max())[0]
                show(line_chart(d, "Tahun", pick, 320))
                st.caption("Nilai ditampilkan dalam satuan terbesar masing-masing kolom (T/M/Jt).")
        elif kind.startswith("Donut"):
            y = st.selectbox("Tahun", list(fin["Tahun"]), index=len(fin) - 1, key="donut_y")
            row = fin[fin["Tahun"] == y].iloc[0]
            if res["mode"] == "gov":
                labels, vals = ["Belanja operasi", "Belanja modal"], [row["Belanja_Operasi"], row["Belanja_Modal"]]
                if st.checkbox("Komposisi pendapatan (PAD vs transfer)"):
                    labels, vals = ["PAD", "Transfer"], [row["PAD"], row["Transfer"]]
            else:
                labels, vals = ["Total utang", "Ekuitas"], [row["Total_Utang"], row["Ekuitas"]]
            fig = go.Figure(go.Pie(labels=labels, values=vals, hole=.6, marker=dict(colors=[BLUE, LBLUE, GREEN, YELLOW])))
            fig.update_layout(height=320, paper_bgcolor="rgba(0,0,0,0)", margin=dict(t=10, b=10))
            show(fig)
        else:
            show(gauge(res["risk"]["total"], res["risk"]["color"], 280))
    with tabs[2]:
        if not res:
            return st.info("Jalankan analisis dulu.")
        fin = res["fin"]
        opts = [res["main_col"]] + (["Total_Pendapatan"] if res["mode"] == "gov" else [])
        if res["tax"] is not None:
            opts.append("Realisasi pajak (total)")
        c1, c2, c3 = st.columns(3)
        target = c1.selectbox("Yang diprediksi", opts)
        hor = c2.slider("Tahun ke depan", 1, 3, 2)
        meth = c3.selectbox("Metode", ["Garis tren (linear)", "Rata-rata pertumbuhan"])
        if target.startswith("Realisasi"):
            g = res["tax"].groupby("Tahun")["Realisasi"].sum()
            yrs, vals = list(g.index), list(g.values)
        else:
            yrs, vals = list(fin["Tahun"]), list(fin[target])
        fc = forecast(yrs, vals, hor, meth)
        if fc is None:
            st.warning("Prediksi memerlukan minimal 3 tahun data.")
        else:
            show(forecast_chart(yrs, vals, fc, target))
            st.dataframe(fmt_df(fc, money=["Perkiraan"]), hide_index=True)
            st.caption("Garis putus-putus = perkiraan metode sederhana. Prediksi bukan jaminan.")
    with tabs[3]:
        p = ss.pending
        if not p:
            return st.info("Unggah file Word/PDF di panel kanan. Angka yang terbaca wajib dikonfirmasi di sini sebelum dihitung.")
        st.markdown(f"**{p['name']}** - periksa & koreksi angka yang terbaca (rawan salah baca).")
        c1, c2 = st.columns(2)
        tahun = c1.number_input("Tahun data", 2000, 2100, int(ss.y1), 1)
        satuan = c2.selectbox("Satuan angka di dokumen", ["Rupiah", "Ribu", "Juta", "Miliar", "Triliun"])
        mult = {"Rupiah": 1, "Ribu": 1e3, "Juta": 1e6, "Miliar": 1e9, "Triliun": 1e12}[satuan]
        ed = editor("cands", p["cands"], hide_index=True, num_rows="fixed")
        with st.expander("Teks yang terbaca"):
            st.text(p["text"][:3000])
        if st.button("Konfirmasi & tambahkan ke data", type="primary", key="btn_confirm_extract"):
            cols = GOV_COLS if m == "gov" else PRV_COLS
            row = {c: np.nan for c in cols}
            row["Tahun"] = int(tahun)
            for _, r in ed.iterrows():
                if not pd.isna(r["Nilai"]):
                    row[r["Kolom"]] = float(r["Nilai"]) * mult
            cur = ss.get(f"fin_{m}")
            new = pd.DataFrame([row])
            if cur is not None:
                cur = cur[cur["Tahun"] != int(tahun)]
                new = pd.concat([cur, new], ignore_index=True)
            ss[f"fin_{m}"] = new.sort_values("Tahun").reset_index(drop=True)
            ss.pending = None
            reset_base()
            st.success("Data dikonfirmasi dan ditambahkan. Klik Analisis di panel kanan.")
            st.rerun()


def page_laporan(res):
    ss = st.session_state
    m = mode()
    st.markdown('<div class="ctitle">Laporan</div>', unsafe_allow_html=True)
    if not res:
        return need_analysis()
    with card():
        k = res["risk"]
        st.markdown(f"**{res['nama']}** | {res['y0']}-{res['y1']} | {dt.date.today():%d-%m-%Y}")
        st.markdown(f"Skor risiko **{pct(k['total'])} ({k['level']})**")
        for i, (_, t) in enumerate(res["recs"], 1):
            st.markdown(f"{i}. {t}")
        st.caption("Laporan memuat tanggal, sumber data, asumsi, dan catatan batas AI.")
        c1, c2 = st.columns(2)
        c1.download_button("Unduh Excel (tabel angka)", make_excel(res), "laporan_riskova.xlsx", key=uid("dl"), **stretch(st.download_button))
        pdf = make_pdf(res)
        if pdf:
            c2.download_button("Unduh PDF (ringkasan)", pdf, "laporan_riskova.pdf", mime="application/pdf", key=uid("dl"), **stretch(st.download_button))
        else:
            c2.info("Pasang `reportlab` untuk ekspor PDF.")
    with card():
        st.markdown('<div class="ctitle">Simpan & buka kembali analisis</div>', unsafe_allow_html=True)
        st.download_button("Simpan analisis (JSON)", session_json(m), "analisis_riskova.json", key=uid("dl"), **stretch(st.download_button))
        up = st.file_uploader("Buka analisis tersimpan", type=["json"], key="restore_up")
        if up is not None and ("restored", up.name, up.size) not in ss.sig:
            ss.sig.add(("restored", up.name, up.size))
            ss["_restore"] = json.loads(up.getvalue().decode("utf-8"))
            st.rerun()


def page_pengaturan(res):
    ss = st.session_state
    st.markdown('<div class="ctitle">Pengaturan</div>', unsafe_allow_html=True)
    with card():
        st.markdown('<div class="ctitle">Bobot risiko</div>', unsafe_allow_html=True)
        c = st.columns(4)
        c[0].slider("Keuangan", 0, 100, key="w_keu")
        c[1].slider("Kepatuhan", 0, 100, key="w_kep")
        c[2].slider("Operasional", 0, 100, key="w_ops")
        c[3].slider("Fraud", 0, 100, key="w_fra")
        st.caption("Bobot dinormalisasi otomatis. Level: <40 Rendah, 40-70 Sedang, 70-85 Tinggi, >=85 Kritis.")
    with card():
        st.markdown('<div class="ctitle">Batas kategori rasio</div>', unsafe_allow_html=True)
        st.caption("Batas mengikuti acuan yang dipakai; sesuaikan bila instansi Anda memakai acuan lain. Kategori dipilih dari batas terkecil yang >= nilai rasio.")
        keys = [s[3] for s in (GOV_SPEC if mode() == "gov" else PRV_SPEC) if s[3]]
        k = st.selectbox("Rasio", keys)
        ss.thresholds[k] = editor(f"thr_{k}", ss.thresholds[k], num_rows="dynamic", hide_index=True)
        if st.button("Kembalikan semua batas ke bawaan"):
            ss.thresholds = {a: pd.DataFrame(v, columns=["Batas atas (<=)", "Kategori"]) for a, v in THRESH_DEFAULT.items()}
            reset_base()
            st.rerun()
    with card():
        st.markdown('<div class="ctitle">Daftar pajak tersimpan</div>', unsafe_allow_html=True)
        m = mode()
        st.write(", ".join(PAJAK_DEFAULT[m] + ss.custom_pajak[m]))
        rm = st.multiselect("Hapus pajak buatan sendiri", ss.custom_pajak[m])
        if rm and st.button("Hapus"):
            ss.custom_pajak[m] = [p for p in ss.custom_pajak[m] if p not in rm]
            ss[f"pajak_{m}"] = [p for p in ss[f"pajak_{m}"] if p not in rm]
            st.rerun()
    with card():
        st.markdown('<div class="ctitle">AI (Anthropic)</div>', unsafe_allow_html=True)
        st.text_input("API key (hanya untuk sesi ini)", type="password", key="api_key_input",
                      help="Atau set ANTHROPIC_API_KEY di Secrets Streamlit Cloud / variabel lingkungan.")
        st.caption(f"Model: {MODEL}. Tanpa API key, chat memakai jawaban berbasis aturan.")


# =====================================================================
# MAIN
# =====================================================================
def main():
    _UID["n"], _CARD["n"] = 0, 0
    init_state()
    apply_pending()
    ss = st.session_state
    st.markdown(CSS, unsafe_allow_html=True)

    with st.sidebar:
        st.markdown('<div class="brand"><div class="logo">🛡️</div><div><b>RISKOVA AI</b><small>Risiko · Pajak · Keuangan</small></div></div>', unsafe_allow_html=True)
        st.radio("Menu", MENUS, key="menu", label_visibility="collapsed", on_change=reset_base)

    res = compute_all() if ss.analyzed else None
    n_warn = sum(1 for l, _ in ss.val if l == "warn")
    st.markdown(f'<div class="topbar"><span>Data yang tepat, keputusan yang lebih baik</span>'
                f'<span class="u">🔔 {n_warn} &nbsp;&nbsp; Pengguna</span></div>', unsafe_allow_html=True)

    main_col, side_col = st.columns([3.1, 1.15], gap="medium")
    pages = {"Beranda": page_beranda, "Chat AI": page_chat, "Analisis Risiko": page_risiko, "Analisis Pajak": page_pajak,
             "Analisis Keuangan": page_keuangan, "Data & Grafik": page_data, "Laporan": page_laporan, "Pengaturan": page_pengaturan}
    with main_col:
        pages[ss.menu](res)
    with side_col:
        right_panel(res)

    # kolom input global: ketik pertanyaan, lampirkan file, kirim
    try:
        sub = st.chat_input("Tanyakan analisis apa saja...", accept_file=True,
                            file_type=["xlsx", "xls", "csv", "docx", "pdf"])
    except TypeError:
        sub = st.chat_input("Tanyakan analisis apa saja...")
    if sub:
        text = getattr(sub, "text", sub if isinstance(sub, str) else "")
        files = getattr(sub, "files", None)
        if files:
            process_files(files)
        if text:
            ask(text, res)
            goto("Chat AI")
        st.rerun()


main()
