# ==============================================================
# RISKOVA AI - Platform AI untuk Analisis Risiko, Perpajakan,
# Keuangan, Perbandingan Multi-Daerah & Multi-Perusahaan,
# Visualisasi Interaktif, Manajemen Project, dan Laporan Kustom
#
# Cara menjalankan :  streamlit run app.py
# Kunci API Groq   :  isi GROQ_API_KEY di Streamlit Secrets
#                     (atau ketik di menu Pengaturan)
#
# Prinsip: semua ANGKA dihitung oleh rumus deterministik.
# AI (Groq) hanya menjelaskan angka yang sudah dihitung sistem.
# ==============================================================
import datetime as dt
import io
import json
import os
import re
import sqlite3
import uuid
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="RISKOVA AI",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------- WARNA & TEMA ---------------------
NAVY, BIRU, BIRU_MUDA = "#14274E", "#2F5FD0", "#6E98F0"
HIJAU, KUNING, MERAH, ABU = "#1F9D74", "#F2B632", "#E5534B", "#5B6B8C"
PALET_GRAFIK = [BIRU, HIJAU, KUNING, MERAH, "#7C5DFA", "#0EA5E9", "#EC4899", BIRU_MUDA]

st.markdown(f"""
<style>
.stApp {{ background:#EEF3FB; }}
header[data-testid="stHeader"] {{ background:transparent; }}
.block-container {{ padding-top:1.3rem; padding-bottom:2.2rem; max-width:1540px; }}
h1,h2,h3,h4,p,label,li {{ color:{NAVY}; }}

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"] {{ background:{NAVY}; }}
section[data-testid="stSidebar"] * {{ color:#DCE6F9; }}
section[data-testid="stSidebar"] div[role="radiogroup"] {{ gap:3px; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{
  padding:8px 13px; border-radius:10px; width:100%; cursor:pointer; margin:0;
  transition: background 0.15s ease;
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child:not(:only-child),
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child {{ display:none; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{ background:rgba(255,255,255,.09); }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{ background:#E6EEFC; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) * {{
  color:{NAVY}; font-weight:700;
}}
section[data-testid="stSidebar"] .stButton > button {{
  background:rgba(255,255,255,.10); color:#E6EEFC; border:1px solid rgba(255,255,255,.15);
  text-align:left; font-weight:500; font-size:13px; padding:6px 10px;
}}
section[data-testid="stSidebar"] .stButton > button:hover {{
  background:rgba(255,255,255,.20); color:#fff;
}}
section[data-testid="stSidebar"] input {{
  background:rgba(255,255,255,.12) !important; color:#fff !important; border-color:rgba(255,255,255,.2) !important;
}}
div[data-testid="stMultiSelect"] span[data-tag], span[data-baseweb="tag"] {{
  background:#DDE7FB !important; border-radius:999px !important;
}}
div[data-testid="stMultiSelect"] span[data-tag] *, span[data-baseweb="tag"] * {{
  color:{BIRU} !important; fill:{BIRU} !important; font-weight:700;
}}
.rk-logo {{ display:flex; gap:10px; align-items:center; margin:4px 0 18px 4px; }}
.rk-logo .nm {{ font-size:20px; font-weight:800; color:#fff; line-height:1.1; }}
.rk-logo .sb {{ font-size:11.5px; color:#AEBEDF; }}
.rk-side-sec {{ font-size:11px; text-transform:uppercase; letter-spacing:.08em; color:#93A8D3;
  font-weight:700; margin:14px 0 6px 4px; }}

/* ---------- Kartu & Accordion ---------- */
div[data-testid="stVerticalBlockBorderWrapper"],
div[data-testid="stVerticalBlock"][class*="st-key-kartu"],
div[class*="st-key-kartu"] {{
  background:#fff; border-radius:16px !important; border:1px solid #DDE5F3 !important;
}}
div[class*="st-key-kartu"] {{ padding:18px 20px; }}
div[class*="st-key-kartubiru"] {{ background:#E4ECFC; border-color:#C9D8F6 !important; }}
.rk-title {{ font-size:17px; font-weight:800; color:{NAVY}; margin-bottom:4px; }}
.rk-sub {{ font-size:12.5px; color:{ABU}; }}
.rk-big {{ font-size:24px; font-weight:800; color:{NAVY}; line-height:1.2; }}
.rk-tag {{ font-style:italic; color:{ABU}; font-size:14px; }}
.rk-user {{ font-weight:700; color:{NAVY}; text-align:right; font-size:14px; }}
.rk-bubble {{ background:#DDE7FB; border:1px solid #C9D8F6; border-radius:12px;
  padding:13px 16px; color:{NAVY}; font-size:14.5px; margin-bottom:6px; }}
.rk-pill {{ display:inline-block; padding:3px 12px; border-radius:999px; font-weight:700; font-size:12.5px; }}
.rk-row {{ display:flex; justify-content:space-between; padding:5px 0; font-size:14px; color:{NAVY}; }}
.rk-row b {{ color:{NAVY}; }}
.rk-center {{ text-align:center; }}
.rk-tree {{ background:#F7FAFF; border:1px solid #DDE5F3; border-radius:10px;
  padding:10px 14px; font-family:ui-monospace,Consolas,monospace; font-size:12.5px;
  color:{NAVY}; white-space:pre-wrap; line-height:1.5; margin-bottom:10px; }}
.rk-proj-badge {{ background:#E6EEFC; color:{BIRU}; padding:4px 10px; border-radius:8px;
  font-size:12px; font-weight:700; display:inline-block; margin-bottom:6px; }}

/* ---------- Tombol & Form ---------- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
  background:{NAVY}; color:#fff; border:0; border-radius:10px; font-weight:700;
}}
.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {{
  background:#1E3A73; color:#fff;
}}
.stButton > button p, .stDownloadButton > button p, .stFormSubmitButton > button p {{ color:#fff; }}
div[data-testid="stForm"] {{ background:#fff; border-radius:14px; border:1px solid #DDE5F3; }}

@media (max-width: 960px) {{
  .block-container {{ padding:0.9rem 0.8rem 1.5rem 0.8rem; }}
  .rk-big {{ font-size:20px; }}
}}
</style>
""", unsafe_allow_html=True)

# ------------------------ KONSTANTA TETAP ----------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "riskova_ai.db")

SEKTOR = ["Pemerintah Daerah", "Swasta"]
MENU = [
    "Dashboard",
    "Chat AI",
    "Projects",
    "Analisis Risiko",
    "Analisis Pajak",
    "Analisis Keuangan",
    "Perbandingan",
    "Data & Grafik",
    "Laporan",
    "Pengaturan",
]
KATEGORI_PROJECT = [
    "Pemerintahan",
    "Daerah",
    "Perusahaan",
    "Keuangan",
    "Perpajakan",
    "Risiko",
    "Lainnya",
]
PAJAK_PILIHAN = {
    "Pemerintah Daerah": [
        "Pajak Hotel", "Pajak Restoran", "Pajak Hiburan",
        "Pajak Parkir", "Pajak Reklame", "PBB-P2", "BPHTB",
    ],
    "Swasta": [
        "PPh Badan", "PPN", "PPh 21", "PPh 22", "PPh 23", "PPh Final", "PBB",
    ],
}
PAJAK_AWAL = {
    "Pemerintah Daerah": ["Pajak Hotel", "Pajak Restoran", "Pajak Hiburan"],
    "Swasta": ["PPh Badan", "PPN"],
}
KOLOM_KEU = {
    "Pemerintah Daerah": [
        "Tahun", "PAD_Target", "PAD_Realisasi", "Pendapatan_Transfer",
        "Total_Pendapatan", "Belanja_Anggaran", "Belanja_Realisasi",
        "Belanja_Operasi", "Belanja_Modal",
    ],
    "Swasta": [
        "Tahun", "Aset_Lancar", "Persediaan", "Piutang", "Total_Aset",
        "Utang_Lancar", "Total_Utang", "Ekuitas", "Penjualan", "HPP", "Laba_Bersih",
    ],
}
KOLOM_PAJAK = ["Tahun", "Jenis_Pajak", "Golongan", "Dasar_Pengenaan", "Target", "Realisasi"]
KOLOM_TARIF = [
    "Jenis_Pajak", "Golongan", "Tarif_Persen",
    "Batas_Maks_Persen", "Sumber_Aturan", "Berlaku_Mulai",
]
KATEGORI_RISIKO = ["Keuangan", "Kepatuhan", "Operasional", "Indikasi Fraud"]
MODEL_GROQ = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
CATATAN_AI = (
    "Hasil ini adalah alat bantu analisis berbasis data terinput, bukan pengganti "
    "audit resmi, konsultasi pajak, atau penilaian profesional."
)

INDIKATOR_DAERAH = [
    "PAD_Target", "PAD_Realisasi", "Pendapatan_Transfer", "Total_Pendapatan",
    "Belanja_Anggaran", "Belanja_Realisasi", "Belanja_Operasi", "Belanja_Modal",
    "Pajak_Daerah_Target", "Pajak_Daerah_Realisasi",
    "Kemandirian (%)", "Desentralisasi (%)", "Efektivitas PAD (%)", "Efisiensi Belanja (%)",
]
INDIKATOR_PERUSAHAAN = [
    "Pendapatan", "HPP", "Beban_Operasional", "Laba_Kotor", "Laba_Bersih",
    "Aset_Lancar", "Persediaan", "Piutang", "Total_Aset",
    "Utang_Lancar", "Liabilitas", "Ekuitas",
    "Arus_Kas_Operasi", "Arus_Kas_Investasi", "Arus_Kas_Pendanaan",
    "Current Ratio (x)", "Debt to Equity (x)", "Debt to Asset (x)",
    "ROA (%)", "ROE (%)", "Net Profit Margin (%)", "Risiko Keuangan (Skor)",
]
INDIKATOR_RASIO_ONLY = {
    "Kemandirian (%)", "Desentralisasi (%)", "Efektivitas PAD (%)", "Efisiensi Belanja (%)",
    "Current Ratio (x)", "Debt to Equity (x)", "Debt to Asset (x)",
    "ROA (%)", "ROE (%)", "Net Profit Margin (%)", "Risiko Keuangan (Skor)",
}

BAGIAN_LAPORAN = [
    "Ringkasan Eksekutif",
    "Analisis Risiko",
    "Analisis Keuangan",
    "Analisis Perpajakan",
    "Analisis Perbandingan Daerah",
    "Analisis Perbandingan Perusahaan",
    "Analisis Antar Tahun",
    "Tabel Data",
    "Grafik dan Visualisasi",
    "Rekomendasi",
    "Kesimpulan",
]

JENIS_DATA_PILIHAN = [
    "APBD / Keuangan Daerah",
    "Laporan Keuangan Perusahaan",
    "Data Pajak",
    "Neraca",
    "Laba Rugi",
    "Arus Kas",
    "Lainnya",
]

# ---------------------- FORMAT & HELPER ------------------------
def ada(x):
    return x is not None and not (isinstance(x, (float, np.floating)) and np.isnan(x))


def angka(x, d=2):
    if not ada(x):
        return "–"
    return f"{float(x):,.{d}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def pct(x, d=1):
    return "–" if not ada(x) else angka(x, d) + "%"


def rp(x):
    if not ada(x):
        return "–"
    x = float(x)
    a = abs(x)
    if a >= 1e12:
        return f"Rp{angka(x / 1e12)} Triliun"
    if a >= 1e9:
        return f"Rp{angka(x / 1e9)} Miliar"
    if a >= 1e6:
        return f"Rp{angka(x / 1e6)} Juta"
    return f"Rp{angka(x, 0)}"


def format_nilai_indikator(nama_ind, val):
    if not ada(val):
        return "–"
    if "(%)" in nama_ind:
        return pct(val, 2)
    if "(x)" in nama_ind:
        return f"{angka(val, 2)}x"
    if "(Skor)" in nama_ind:
        return angka(val, 1)
    return rp(val)


def format_tabel_titik(df):
    """Ubah kolom angka jadi teks bertitik (1.234.567) agar mudah dibaca."""
    out = df.copy()
    for c in out.columns:
        s = out[c]
        if not pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s):
            continue
        if "tahun" in str(c).lower() or str(c).lower() in ("year", "no", "id"):
            out[c] = s.apply(lambda v: str(int(v)) if ada(v) else "–")
            continue
        bulat = s.dropna().apply(lambda v: float(v).is_integer()).all()
        out[c] = s.apply(lambda v: angka(v, 0 if bulat else 2))
    # Nama kolom tahun (angka) jadi teks
    out.columns = [str(c) for c in out.columns]
    return out


_st_dataframe_asli = st.dataframe


def _dataframe_bertitik(data=None, *args, **kwargs):
    if isinstance(data, pd.DataFrame) and "column_config" not in kwargs:
        try:
            data = format_tabel_titik(data)
        except Exception:
            pass
    return _st_dataframe_asli(data, *args, **kwargs)


st.dataframe = _dataframe_bertitik


def bagi(a, b):
    try:
        if not ada(a) or not ada(b) or float(b) == 0:
            return np.nan
        return float(a) / float(b)
    except Exception:
        return np.nan


def batasi(x, lo=0.0, hi=100.0):
    return float(max(lo, min(hi, x)))


def clean_pdf_text(s):
    s = str(s)
    for k, v in [("–", "-"), ("—", "-"), ("×", "x"), ("÷", "/"), ("−", "-"),
                 ("•", "-"), ("≥", ">="), ("≤", "<="), ("→", "->"),
                 ("├", "|"), ("└", "`"), ("─", "-")]:
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def safe_sheet_name(name):
    cleaned = re.sub(r"[\[\]:*?/\\]", "_", str(name))
    return cleaned[:31] or "Sheet"


def now_iso():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_date():
    return dt.date.today()


def parse_dt(s):
    try:
        return dt.datetime.strptime(str(s)[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return dt.datetime.now()


# ==============================================================
#                 DATABASE SQLITE (PENYIMPANAN PERMANEN)
# ==============================================================
def db_connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db_connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            category TEXT DEFAULT 'Pemerintahan',
            sektor TEXT DEFAULT 'Pemerintah Daerah',
            entity_name TEXT DEFAULT 'Kabupaten Bengkalis',
            th_awal INTEGER DEFAULT 2022,
            th_akhir INTEGER DEFAULT 2024,
            daftar_pajak_json TEXT DEFAULT '[]',
            keu_json TEXT DEFAULT '[]',
            pajak_json TEXT DEFAULT '[]',
            dokumen TEXT DEFAULT '',
            data_contoh INTEGER DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chat_sessions (
            id TEXT PRIMARY KEY,
            project_id TEXT,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS entities (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            name TEXT NOT NULL,
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS entity_year_data (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            year INTEGER NOT NULL,
            data_type TEXT DEFAULT 'Laporan Keuangan',
            source_doc TEXT DEFAULT 'Input Manual',
            source_type TEXT DEFAULT 'manual',
            uploaded_at TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            raw_text TEXT DEFAULT '',
            UNIQUE(entity_id, year)
        );

        CREATE TABLE IF NOT EXISTS datasets (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            entity_name TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            data_type TEXT NOT NULL,
            year INTEGER NOT NULL,
            source_doc TEXT NOT NULL,
            source_type TEXT NOT NULL,
            uploaded_at TEXT NOT NULL,
            data_json TEXT NOT NULL,
            raw_text TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS tarif_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            sektor TEXT NOT NULL,
            jenis_pajak TEXT NOT NULL,
            golongan TEXT DEFAULT '',
            tarif_persen REAL,
            batas_maks_persen REAL,
            sumber_aturan TEXT DEFAULT '',
            berlaku_mulai INTEGER DEFAULT 2022
        );

        CREATE TABLE IF NOT EXISTS analysis_snapshots (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            analysis_type TEXT NOT NULL,
            title TEXT NOT NULL,
            scope_json TEXT NOT NULL,
            result_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_settings (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL
        );
        """)
        cnt = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        if cnt == 0:
            pid = str(uuid.uuid4())[:8]
            ts = now_iso()
            keu_def, pj_def = contoh_data("Pemerintah Daerah")
            conn.execute("""
                INSERT INTO projects (
                    id, name, description, category, sektor, entity_name,
                    th_awal, th_akhir, daftar_pajak_json, keu_json, pajak_json,
                    dokumen, data_contoh, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                pid,
                "Project Utama RISKOVA",
                "Ruang kerja utama untuk analisis risiko, perpajakan, keuangan, dan perbandingan.",
                "Pemerintahan",
                "Pemerintah Daerah",
                "Kabupaten Bengkalis",
                2022,
                2024,
                json.dumps(PAJAK_AWAL["Pemerintah Daerah"]),
                keu_def.to_json(orient="records"),
                pj_def.to_json(orient="records"),
                "",
                1,
                ts,
                ts,
            ))
            save_setting_db("active_project_id", pid, conn=conn)


def load_setting_db(key, default=None):
    with db_connect() as conn:
        row = conn.execute("SELECT value_json FROM user_settings WHERE key=?", (key,)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row["value_json"])
        except Exception:
            return default


def save_setting_db(key, value, conn=None):
    val = json.dumps(value)
    if conn is not None:
        conn.execute(
            "INSERT INTO user_settings(key, value_json) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json",
            (key, val),
        )
        return
    with db_connect() as c:
        c.execute(
            "INSERT INTO user_settings(key, value_json) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json",
            (key, val),
        )


# ---- CRUD Projects ----
def list_projects():
    with db_connect() as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]


def get_project(pid):
    with db_connect() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
        return dict(row) if row else None


def create_project(name, description, category, sektor="Pemerintah Daerah"):
    pid = str(uuid.uuid4())[:8]
    ts = now_iso()
    keu_def, pj_def = contoh_data(sektor)
    entity_def = "Kabupaten Bengkalis" if sektor == "Pemerintah Daerah" else "PT Contoh Sejahtera"
    with db_connect() as conn:
        conn.execute("""
            INSERT INTO projects (
                id, name, description, category, sektor, entity_name,
                th_awal, th_akhir, daftar_pajak_json, keu_json, pajak_json,
                dokumen, data_contoh, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            pid, name.strip(), description.strip(), category, sektor, entity_def,
            2022, 2024, json.dumps(PAJAK_AWAL[sektor]),
            keu_def.to_json(orient="records"), pj_def.to_json(orient="records"),
            "", 1, ts, ts,
        ))
    return pid


def update_project_meta(pid, name, description, category):
    with db_connect() as conn:
        conn.execute(
            "UPDATE projects SET name=?, description=?, category=?, updated_at=? WHERE id=?",
            (name.strip(), description.strip(), category, now_iso(), pid),
        )


def save_project_workspace_state(pid, sektor, entity_name, th_awal, th_akhir, daftar_pajak, keu_df, pajak_df, dokumen, data_contoh):
    with db_connect() as conn:
        conn.execute("""
            UPDATE projects
            SET sektor=?, entity_name=?, th_awal=?, th_akhir=?, daftar_pajak_json=?,
                keu_json=?, pajak_json=?, dokumen=?, data_contoh=?, updated_at=?
            WHERE id=?
        """, (
            sektor, entity_name, int(th_awal), int(th_akhir), json.dumps(list(daftar_pajak)),
            keu_df.to_json(orient="records"), pajak_df.to_json(orient="records"),
            dokumen or "", 1 if data_contoh else 0, now_iso(), pid,
        ))


def delete_project(pid):
    with db_connect() as conn:
        sess_ids = [r["id"] for r in conn.execute("SELECT id FROM chat_sessions WHERE project_id=?", (pid,)).fetchall()]
        for sid in sess_ids:
            conn.execute("DELETE FROM chat_messages WHERE session_id=?", (sid,))
        conn.execute("DELETE FROM chat_sessions WHERE project_id=?", (pid,))
        conn.execute("DELETE FROM entity_year_data WHERE project_id=?", (pid,))
        conn.execute("DELETE FROM entities WHERE project_id=?", (pid,))
        conn.execute("DELETE FROM datasets WHERE project_id=?", (pid,))
        conn.execute("DELETE FROM tarif_rules WHERE project_id=?", (pid,))
        conn.execute("DELETE FROM analysis_snapshots WHERE project_id=?", (pid,))
        conn.execute("DELETE FROM projects WHERE id=?", (pid,))


def project_stats(pid):
    with db_connect() as conn:
        n_data = conn.execute("SELECT COUNT(*) FROM datasets WHERE project_id=?", (pid,)).fetchone()[0]
        n_ent = conn.execute("SELECT COUNT(*) FROM entities WHERE project_id=?", (pid,)).fetchone()[0]
        n_chat = conn.execute("SELECT COUNT(*) FROM chat_sessions WHERE project_id=?", (pid,)).fetchone()[0]
        n_ana = conn.execute("SELECT COUNT(*) FROM analysis_snapshots WHERE project_id=?", (pid,)).fetchone()[0]
        return dict(datasets=n_data, entities=n_ent, chats=n_chat, analyses=n_ana)


# ---- CRUD Tarif per Project ----
def load_tarif_db(pid, sektor, daftar_pajak, th_awal):
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT jenis_pajak AS Jenis_Pajak, golongan AS Golongan, tarif_persen AS Tarif_Persen, "
            "batas_maks_persen AS Batas_Maks_Persen, sumber_aturan AS Sumber_Aturan, berlaku_mulai AS Berlaku_Mulai "
            "FROM tarif_rules WHERE project_id=? AND sektor=? ORDER BY id ASC",
            (pid, sektor),
        ).fetchall()
    if rows:
        df = pd.DataFrame([dict(r) for r in rows])
        df["Golongan"] = df["Golongan"].fillna("").astype(str)
        df["Sumber_Aturan"] = df["Sumber_Aturan"].fillna("").astype(str)
        df["Berlaku_Mulai"] = pd.to_numeric(df["Berlaku_Mulai"], errors="coerce").fillna(int(th_awal)).astype(int)
        return df
    return tarif_kosong(daftar_pajak, th_awal)


def save_tarif_db(pid, sektor, df):
    with db_connect() as conn:
        conn.execute("DELETE FROM tarif_rules WHERE project_id=? AND sektor=?", (pid, sektor))
        for _, r in df.iterrows():
            jp = str(r.get("Jenis_Pajak", "")).strip()
            if not jp:
                continue
            tp = pd.to_numeric(r.get("Tarif_Persen"), errors="coerce")
            bm = pd.to_numeric(r.get("Batas_Maks_Persen"), errors="coerce")
            bm_val = None if pd.isna(bm) else float(bm)
            tp_val = None if pd.isna(tp) else float(tp)
            bm_yr = int(pd.to_numeric(r.get("Berlaku_Mulai"), errors="coerce") or 2022)
            conn.execute("""
                INSERT INTO tarif_rules (
                    project_id, sektor, jenis_pajak, golongan, tarif_persen,
                    batas_maks_persen, sumber_aturan, berlaku_mulai
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                pid, sektor, jp, str(r.get("Golongan", "") or ""),
                tp_val, bm_val, str(r.get("Sumber_Aturan", "") or ""), bm_yr,
            ))


# ---- CRUD Chat History ----
def auto_chat_title(prompt_text):
    clean = re.sub(r"\s+", " ", (prompt_text or "").strip())
    if not clean:
        return "Percakapan Baru"
    if len(clean) <= 52:
        return clean
    cut = clean[:52].rsplit(" ", 1)[0]
    return (cut or clean[:52]) + "..."


def list_chat_sessions(project_id=None, search_query=""):
    with db_connect() as conn:
        sql = """
            SELECT cs.*, p.name AS project_name,
                   (SELECT COUNT(*) FROM chat_messages cm WHERE cm.session_id = cs.id) AS msg_count,
                   (SELECT content FROM chat_messages cm WHERE cm.session_id = cs.id ORDER BY cm.id DESC LIMIT 1) AS last_msg
            FROM chat_sessions cs
            LEFT JOIN projects p ON cs.project_id = p.id
            WHERE 1=1
        """
        params = []
        if project_id:
            sql += " AND cs.project_id = ?"
            params.append(project_id)
        if search_query.strip():
            q = f"%{search_query.strip()}%"
            sql += """ AND (cs.title LIKE ? OR EXISTS (
                SELECT 1 FROM chat_messages cm WHERE cm.session_id = cs.id AND cm.content LIKE ?
            ))"""
            params.extend([q, q])
        sql += " ORDER BY cs.updated_at DESC"
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def get_chat_messages(session_id):
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT role, content, created_at FROM chat_messages WHERE session_id=? ORDER BY id ASC",
            (session_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def create_chat_session(project_id, first_prompt):
    sid = str(uuid.uuid4())[:10]
    ts = now_iso()
    title = auto_chat_title(first_prompt)
    with db_connect() as conn:
        conn.execute(
            "INSERT INTO chat_sessions (id, project_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (sid, project_id, title, ts, ts),
        )
    return sid


def append_chat_message(session_id, role, content):
    ts = now_iso()
    with db_connect() as conn:
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (session_id, role, content, ts),
        )
        conn.execute("UPDATE chat_sessions SET updated_at=? WHERE id=?", (ts, session_id))


def rename_chat_session(session_id, new_title):
    with db_connect() as conn:
        conn.execute(
            "UPDATE chat_sessions SET title=?, updated_at=? WHERE id=?",
            (new_title.strip() or "Percakapan", now_iso(), session_id),
        )


def reassign_chat_project(session_id, project_id):
    with db_connect() as conn:
        conn.execute(
            "UPDATE chat_sessions SET project_id=?, updated_at=? WHERE id=?",
            (project_id, now_iso(), session_id),
        )


def delete_chat_session(session_id):
    with db_connect() as conn:
        conn.execute("DELETE FROM chat_messages WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM chat_sessions WHERE id=?", (session_id,))


def group_chats_by_date(sessions):
    today = today_date()
    groups = {"Hari Ini": [], "Minggu Ini": [], "Bulan Ini": [], "Lebih Lama": []}
    for s in sessions:
        d = parse_dt(s["updated_at"]).date()
        diff = (today - d).days
        if diff == 0:
            groups["Hari Ini"].append(s)
        elif diff <= 7:
            groups["Minggu Ini"].append(s)
        elif d.year == today.year and d.month == today.month:
            groups["Bulan Ini"].append(s)
        else:
            groups["Lebih Lama"].append(s)
    return groups


# ---- CRUD Entities & Year Data (Multi Daerah & Multi Perusahaan) ----
def list_entities(project_id, entity_type=None):
    with db_connect() as conn:
        if entity_type:
            rows = conn.execute(
                "SELECT * FROM entities WHERE project_id=? AND entity_type=? ORDER BY created_at ASC, name ASC",
                (project_id, entity_type),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM entities WHERE project_id=? ORDER BY entity_type ASC, created_at ASC, name ASC",
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]


def create_entity(project_id, entity_type, name, notes=""):
    eid = str(uuid.uuid4())[:8]
    with db_connect() as conn:
        conn.execute(
            "INSERT INTO entities (id, project_id, entity_type, name, notes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (eid, project_id, entity_type, name.strip(), notes.strip(), now_iso()),
        )
    return eid


def rename_entity(entity_id, new_name, notes=None):
    with db_connect() as conn:
        if notes is None:
            conn.execute("UPDATE entities SET name=? WHERE id=?", (new_name.strip(), entity_id))
        else:
            conn.execute("UPDATE entities SET name=?, notes=? WHERE id=?", (new_name.strip(), notes.strip(), entity_id))


def delete_entity(entity_id):
    with db_connect() as conn:
        conn.execute("DELETE FROM entity_year_data WHERE entity_id=?", (entity_id,))
        conn.execute("DELETE FROM entities WHERE id=?", (entity_id,))


def list_entity_years(entity_id):
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT * FROM entity_year_data WHERE entity_id=? ORDER BY year ASC",
            (entity_id,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["payload"] = json.loads(d["payload_json"])
            except Exception:
                d["payload"] = {}
            out.append(d)
        return out


def upsert_entity_year(project_id, entity_id, year, data_type, source_doc, source_type, payload_dict, raw_text=""):
    rec_id = str(uuid.uuid4())[:10]
    ts = now_iso()
    clean_payload = {}
    for k, v in (payload_dict or {}).items():
        if v is None or (isinstance(v, float) and np.isnan(v)):
            continue
        try:
            clean_payload[str(k)] = float(v)
        except Exception:
            pass
    with db_connect() as conn:
        conn.execute("""
            INSERT INTO entity_year_data (
                id, project_id, entity_id, year, data_type, source_doc,
                source_type, uploaded_at, payload_json, raw_text
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(entity_id, year) DO UPDATE SET
                data_type=excluded.data_type,
                source_doc=excluded.source_doc,
                source_type=excluded.source_type,
                uploaded_at=excluded.uploaded_at,
                payload_json=excluded.payload_json,
                raw_text=excluded.raw_text
        """, (
            rec_id, project_id, entity_id, int(year), data_type, source_doc,
            source_type, ts, json.dumps(clean_payload), raw_text or "",
        ))


def delete_entity_year(entity_id, year):
    with db_connect() as conn:
        conn.execute("DELETE FROM entity_year_data WHERE entity_id=? AND year=?", (entity_id, int(year)))


# ---- CRUD Datasets (Manajemen Data Terstruktur) ----
def list_datasets(project_id=None):
    with db_connect() as conn:
        if project_id:
            rows = conn.execute(
                "SELECT d.*, p.name AS project_name FROM datasets d "
                "LEFT JOIN projects p ON d.project_id = p.id "
                "WHERE d.project_id=? ORDER BY d.uploaded_at DESC",
                (project_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT d.*, p.name AS project_name FROM datasets d "
                "LEFT JOIN projects p ON d.project_id = p.id "
                "ORDER BY d.uploaded_at DESC",
            ).fetchall()
        return [dict(r) for r in rows]


def save_dataset_record(project_id, entity_name, entity_type, data_type, year, source_doc, source_type, data_dict_or_list, raw_text=""):
    did = str(uuid.uuid4())[:10]
    with db_connect() as conn:
        conn.execute("""
            INSERT INTO datasets (
                id, project_id, entity_name, entity_type, data_type, year,
                source_doc, source_type, uploaded_at, data_json, raw_text
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            did, project_id, entity_name.strip(), entity_type, data_type, int(year),
            source_doc.strip(), source_type, now_iso(),
            json.dumps(data_dict_or_list), raw_text or "",
        ))
    return did


def update_dataset_record(did, entity_name, entity_type, data_type, year, source_doc, data_dict_or_list, raw_text=""):
    with db_connect() as conn:
        conn.execute("""
            UPDATE datasets
            SET entity_name=?, entity_type=?, data_type=?, year=?, source_doc=?,
                uploaded_at=?, data_json=?, raw_text=?
            WHERE id=?
        """, (
            entity_name.strip(), entity_type, data_type, int(year),
            source_doc.strip(), now_iso(), json.dumps(data_dict_or_list), raw_text or "", did,
        ))


def delete_dataset_record(did):
    with db_connect() as conn:
        conn.execute("DELETE FROM datasets WHERE id=?", (did,))


# ---- CRUD Analysis Snapshots ----
def save_analysis_snapshot(project_id, analysis_type, title, scope_dict, result_dict):
    aid = str(uuid.uuid4())[:10]
    with db_connect() as conn:
        conn.execute("""
            INSERT INTO analysis_snapshots (
                id, project_id, analysis_type, title, scope_json, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            aid, project_id, analysis_type, title,
            json.dumps(scope_dict, default=str), json.dumps(result_dict, default=str), now_iso(),
        ))
    return aid


def list_analysis_snapshots(project_id=None):
    with db_connect() as conn:
        if project_id:
            rows = conn.execute(
                "SELECT * FROM analysis_snapshots WHERE project_id=? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM analysis_snapshots ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]


def delete_analysis_snapshot(aid):
    with db_connect() as conn:
        conn.execute("DELETE FROM analysis_snapshots WHERE id=?", (aid,))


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
        dasar = {
            "Pajak Hotel": ("Hotel", 92e9, 410, 0.84),
            "Pajak Restoran": ("Restoran", 180e9, 1250, 0.80),
            "Pajak Hiburan": ("Bioskop", 34e9, 160, 0.78),
            "Pajak Parkir": ("Parkir", 21e9, 220, 0.74),
            "Pajak Reklame": ("Reklame", 26e9, 540, 0.82),
        }
        tumbuh, kira = [1.00, 1.06, 1.15], 0.10
    else:
        keu = pd.DataFrame({
            "Tahun": [2022, 2023, 2024],
            "Aset_Lancar": [48e9, 55e9, 61e9],
            "Persediaan": [14e9, 17e9, 19e9],
            "Piutang": [11e9, 13e9, 16e9],
            "Total_Aset": [120e9, 134e9, 150e9],
            "Utang_Lancar": [26e9, 31e9, 37e9],
            "Total_Utang": [58e9, 67e9, 79e9],
            "Ekuitas": [62e9, 67e9, 71e9],
            "Penjualan": [160e9, 178e9, 191e9],
            "HPP": [112e9, 126e9, 138e9],
            "Laba_Bersih": [12.8e9, 13.4e9, 12.9e9],
        })
        dasar = {
            "PPh Badan": ("Laba fiskal", 16e9, 0, 0),
            "PPN": ("Penjualan", 160e9, 0, 0),
            "PPh 21": ("Penghasilan bruto pegawai", 22e9, 0, 0),
            "PPh 23": ("Jasa", 9e9, 0, 0),
        }
        tumbuh, kira = [1.00, 1.08, 1.14], 0.11
    baris = []
    for i, th in enumerate([2022, 2023, 2024]):
        for jenis, (gol, d0, wp, patuh) in dasar.items():
            d = d0 * tumbuh[i]
            b = {
                "Tahun": th, "Jenis_Pajak": jenis, "Golongan": gol,
                "Dasar_Pengenaan": d, "Target": d * kira,
                "Realisasi": d * kira * (0.93 + 0.02 * i),
            }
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


def load_sample_comparison(project_id, entity_type):
    """Memuat data ilustrasi terstruktur untuk pengujian perbandingan multi-objek."""
    if entity_type == "daerah":
        samples = {
            "Kabupaten Bengkalis": {
                2022: {"PAD_Target": 420e9, "PAD_Realisasi": 398e9, "Pendapatan_Transfer": 3150e9, "Total_Pendapatan": 3710e9, "Belanja_Anggaran": 3800e9, "Belanja_Realisasi": 3520e9, "Belanja_Operasi": 2710e9, "Belanja_Modal": 810e9, "Pajak_Daerah_Target": 210e9, "Pajak_Daerah_Realisasi": 198e9},
                2023: {"PAD_Target": 455e9, "PAD_Realisasi": 441e9, "Pendapatan_Transfer": 3290e9, "Total_Pendapatan": 3900e9, "Belanja_Anggaran": 3950e9, "Belanja_Realisasi": 3700e9, "Belanja_Operasi": 2830e9, "Belanja_Modal": 870e9, "Pajak_Daerah_Target": 235e9, "Pajak_Daerah_Realisasi": 226e9},
                2024: {"PAD_Target": 500e9, "PAD_Realisasi": 486e9, "Pendapatan_Transfer": 3440e9, "Total_Pendapatan": 4120e9, "Belanja_Anggaran": 4200e9, "Belanja_Realisasi": 3890e9, "Belanja_Operasi": 2950e9, "Belanja_Modal": 940e9, "Pajak_Daerah_Target": 265e9, "Pajak_Daerah_Realisasi": 259e9},
            },
            "Kabupaten Siak": {
                2022: {"PAD_Target": 310e9, "PAD_Realisasi": 295e9, "Pendapatan_Transfer": 2120e9, "Total_Pendapatan": 2510e9, "Belanja_Anggaran": 2580e9, "Belanja_Realisasi": 2410e9, "Belanja_Operasi": 1820e9, "Belanja_Modal": 590e9, "Pajak_Daerah_Target": 150e9, "Pajak_Daerah_Realisasi": 141e9},
                2023: {"PAD_Target": 325e9, "PAD_Realisasi": 280e9, "Pendapatan_Transfer": 2050e9, "Total_Pendapatan": 2420e9, "Belanja_Anggaran": 2550e9, "Belanja_Realisasi": 2360e9, "Belanja_Operasi": 1840e9, "Belanja_Modal": 520e9, "Pajak_Daerah_Target": 160e9, "Pajak_Daerah_Realisasi": 139e9},
                2024: {"PAD_Target": 340e9, "PAD_Realisasi": 332e9, "Pendapatan_Transfer": 2240e9, "Total_Pendapatan": 2680e9, "Belanja_Anggaran": 2720e9, "Belanja_Realisasi": 2540e9, "Belanja_Operasi": 1910e9, "Belanja_Modal": 630e9, "Pajak_Daerah_Target": 175e9, "Pajak_Daerah_Realisasi": 170e9},
            },
            "Kota Dumai": {
                2022: {"PAD_Target": 360e9, "PAD_Realisasi": 348e9, "Pendapatan_Transfer": 1350e9, "Total_Pendapatan": 1790e9, "Belanja_Anggaran": 1840e9, "Belanja_Realisasi": 1710e9, "Belanja_Operasi": 1290e9, "Belanja_Modal": 420e9, "Pajak_Daerah_Target": 195e9, "Pajak_Daerah_Realisasi": 188e9},
                2023: {"PAD_Target": 395e9, "PAD_Realisasi": 389e9, "Pendapatan_Transfer": 1410e9, "Total_Pendapatan": 1900e9, "Belanja_Anggaran": 1950e9, "Belanja_Realisasi": 1830e9, "Belanja_Operasi": 1360e9, "Belanja_Modal": 470e9, "Pajak_Daerah_Target": 215e9, "Pajak_Daerah_Realisasi": 212e9},
                2024: {"PAD_Target": 430e9, "PAD_Realisasi": 425e9, "Pendapatan_Transfer": 1480e9, "Total_Pendapatan": 2020e9, "Belanja_Anggaran": 2080e9, "Belanja_Realisasi": 1960e9, "Belanja_Operasi": 1430e9, "Belanja_Modal": 530e9, "Pajak_Daerah_Target": 240e9, "Pajak_Daerah_Realisasi": 236e9},
            },
        }
        dtype = "APBD / Keuangan Daerah"
    else:
        samples = {
            "PT A": {
                2022: {"Pendapatan": 160e9, "HPP": 112e9, "Beban_Operasional": 28e9, "Laba_Kotor": 48e9, "Laba_Bersih": 13.2e9, "Aset_Lancar": 48e9, "Persediaan": 14e9, "Piutang": 11e9, "Total_Aset": 120e9, "Utang_Lancar": 26e9, "Liabilitas": 58e9, "Ekuitas": 62e9, "Arus_Kas_Operasi": 18e9, "Arus_Kas_Investasi": -7e9, "Arus_Kas_Pendanaan": -4e9},
                2023: {"Pendapatan": 178e9, "HPP": 124e9, "Beban_Operasional": 31e9, "Laba_Kotor": 54e9, "Laba_Bersih": 15.1e9, "Aset_Lancar": 55e9, "Persediaan": 16e9, "Piutang": 13e9, "Total_Aset": 134e9, "Utang_Lancar": 29e9, "Liabilitas": 63e9, "Ekuitas": 71e9, "Arus_Kas_Operasi": 21e9, "Arus_Kas_Investasi": -8e9, "Arus_Kas_Pendanaan": -5e9},
                2024: {"Pendapatan": 198e9, "HPP": 136e9, "Beban_Operasional": 34e9, "Laba_Kotor": 62e9, "Laba_Bersih": 18.4e9, "Aset_Lancar": 64e9, "Persediaan": 18e9, "Piutang": 15e9, "Total_Aset": 150e9, "Utang_Lancar": 31e9, "Liabilitas": 68e9, "Ekuitas": 82e9, "Arus_Kas_Operasi": 25e9, "Arus_Kas_Investasi": -9e9, "Arus_Kas_Pendanaan": -4e9},
            },
            "PT B": {
                2022: {"Pendapatan": 145e9, "HPP": 103e9, "Beban_Operasional": 27e9, "Laba_Kotor": 42e9, "Laba_Bersih": 9.8e9, "Aset_Lancar": 39e9, "Persediaan": 13e9, "Piutang": 12e9, "Total_Aset": 115e9, "Utang_Lancar": 30e9, "Liabilitas": 66e9, "Ekuitas": 49e9, "Arus_Kas_Operasi": 12e9, "Arus_Kas_Investasi": -5e9, "Arus_Kas_Pendanaan": -2e9},
                2023: {"Pendapatan": 132e9, "HPP": 98e9, "Beban_Operasional": 26e9, "Laba_Kotor": 34e9, "Laba_Bersih": 5.2e9, "Aset_Lancar": 35e9, "Persediaan": 14e9, "Piutang": 13e9, "Total_Aset": 118e9, "Utang_Lancar": 34e9, "Liabilitas": 72e9, "Ekuitas": 46e9, "Arus_Kas_Operasi": 7e9, "Arus_Kas_Investasi": -4e9, "Arus_Kas_Pendanaan": 2e9},
                2024: {"Pendapatan": 152e9, "HPP": 109e9, "Beban_Operasional": 28e9, "Laba_Kotor": 43e9, "Laba_Bersih": 9.4e9, "Aset_Lancar": 42e9, "Persediaan": 15e9, "Piutang": 13e9, "Total_Aset": 126e9, "Utang_Lancar": 33e9, "Liabilitas": 71e9, "Ekuitas": 55e9, "Arus_Kas_Operasi": 14e9, "Arus_Kas_Investasi": -6e9, "Arus_Kas_Pendanaan": -3e9},
            },
            "PT C": {
                2022: {"Pendapatan": 95e9, "HPP": 68e9, "Beban_Operasional": 17e9, "Laba_Kotor": 27e9, "Laba_Bersih": 6.5e9, "Aset_Lancar": 32e9, "Persediaan": 8e9, "Piutang": 9e9, "Total_Aset": 85e9, "Utang_Lancar": 16e9, "Liabilitas": 35e9, "Ekuitas": 50e9, "Arus_Kas_Operasi": 10e9, "Arus_Kas_Investasi": -3e9, "Arus_Kas_Pendanaan": -2e9},
                2023: {"Pendapatan": 108e9, "HPP": 76e9, "Beban_Operasional": 19e9, "Laba_Kotor": 32e9, "Laba_Bersih": 8.4e9, "Aset_Lancar": 37e9, "Persediaan": 9e9, "Piutang": 10e9, "Total_Aset": 94e9, "Utang_Lancar": 17e9, "Liabilitas": 37e9, "Ekuitas": 57e9, "Arus_Kas_Operasi": 13e9, "Arus_Kas_Investasi": -4e9, "Arus_Kas_Pendanaan": -2e9},
                2024: {"Pendapatan": 124e9, "HPP": 86e9, "Beban_Operasional": 21e9, "Laba_Kotor": 38e9, "Laba_Bersih": 11.2e9, "Aset_Lancar": 44e9, "Persediaan": 10e9, "Piutang": 11e9, "Total_Aset": 106e9, "Utang_Lancar": 19e9, "Liabilitas": 40e9, "Ekuitas": 66e9, "Arus_Kas_Operasi": 16e9, "Arus_Kas_Investasi": -5e9, "Arus_Kas_Pendanaan": -3e9},
            },
        }
        dtype = "Laporan Keuangan Perusahaan"

    existing = {e["name"].lower(): e["id"] for e in list_entities(project_id, entity_type)}
    for ename, yr_map in samples.items():
        eid = existing.get(ename.lower())
        if not eid:
            eid = create_entity(project_id, entity_type, ename, "Data Contoh Ilustrasi")
        for yr, payload in yr_map.items():
            upsert_entity_year(
                project_id, eid, yr, dtype,
                f"Data Contoh ({ename} {yr})", "contoh", payload, "",
            )


# ----------------------- PARSING UNGGAHAN ----------------------
def rapikan(df):
    df = df.copy()
    df.columns = [str(c).strip().replace(" ", "_") for c in df.columns]
    return df.dropna(how="all")


def baca_portal_apbd(isi):
    """bytes -> {akun: (anggaran, realisasi)} atau None bila bukan file Portal APBD."""
    awal = isi[:600].lstrip(b"\xef\xbb\xbf \r\n\t")
    if not awal.startswith(b"<") or b"Workbook" not in awal:
        return None
    try:
        akar = ET.fromstring(isi)
    except Exception:
        return None
    baris = []
    for row in akar.iter("{urn:schemas-microsoft-com:office:spreadsheet}Row"):
        baris.append([
            (d.text or "").strip()
            for d in row.iter("{urn:schemas-microsoft-com:office:spreadsheet}Data")
        ])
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
        akun.setdefault(b[0].lower(), nilai)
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
    pajak = {
        "Tahun": int(tahun), "Jenis_Pajak": "Pajak Daerah", "Golongan": "",
        "Dasar_Pengenaan": np.nan, "Target": a("Pajak Daerah", 0), "Realisasi": a("Pajak Daerah", 1),
    }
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
                for _, df in pd.read_excel(f, sheet_name=None).items():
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


def _normalize_indicator_key(col_name, entity_type):
    """Peta nama kolom populer ke indikator standar tanpa kehilangan indikator kustom."""
    c = str(col_name).strip()
    low = c.lower().replace(" ", "_")
    alias_daerah = {
        "pad_target": "PAD_Target", "target_pad": "PAD_Target",
        "pad_realisasi": "PAD_Realisasi", "realisasi_pad": "PAD_Realisasi", "pad": "PAD_Realisasi",
        "pendapatan_transfer": "Pendapatan_Transfer", "transfer": "Pendapatan_Transfer",
        "total_pendapatan": "Total_Pendapatan", "pendapatan_daerah": "Total_Pendapatan",
        "belanja_anggaran": "Belanja_Anggaran", "anggaran_belanja": "Belanja_Anggaran",
        "belanja_realisasi": "Belanja_Realisasi", "realisasi_belanja": "Belanja_Realisasi",
        "belanja_operasi": "Belanja_Operasi", "belanja_modal": "Belanja_Modal",
        "pajak_daerah_target": "Pajak_Daerah_Target", "pajak_daerah_realisasi": "Pajak_Daerah_Realisasi",
    }
    alias_perusahaan = {
        "penjualan": "Pendapatan", "pendapatan": "Pendapatan", "revenue": "Pendapatan", "omzet": "Pendapatan",
        "hpp": "HPP", "cogs": "HPP", "beban_pokok": "HPP",
        "beban_operasional": "Beban_Operasional", "beban": "Beban_Operasional",
        "laba_kotor": "Laba_Kotor", "laba_bersih": "Laba_Bersih", "net_income": "Laba_Bersih",
        "aset_lancar": "Aset_Lancar", "persediaan": "Persediaan", "piutang": "Piutang",
        "total_aset": "Total_Aset", "aset": "Total_Aset",
        "utang_lancar": "Utang_Lancar", "total_utang": "Liabilitas", "liabilitas": "Liabilitas", "utang": "Liabilitas",
        "ekuitas": "Ekuitas", "modal": "Ekuitas",
        "arus_kas_operasi": "Arus_Kas_Operasi", "arus_kas_investasi": "Arus_Kas_Investasi",
        "arus_kas_pendanaan": "Arus_Kas_Pendanaan", "arus_kas": "Arus_Kas_Operasi",
    }
    amap = alias_daerah if entity_type == "daerah" else alias_perusahaan
    return amap.get(low, c.replace(" ", "_"))


def parse_file_for_entity_year(uploaded_file, entity_type, target_year):
    """Membaca Excel/CSV/Portal APBD/PDF/DOCX menjadi dict payload indikator + raw_text + tipe sumber."""
    fname = uploaded_file.name
    low = fname.lower()
    raw_bytes = uploaded_file.getvalue()
    payload = {}
    raw_text = ""
    source_type = "excel" if low.endswith((".xlsx", ".xls")) else low.rsplit(".", 1)[-1]

    if low.endswith((".xlsx", ".xls")):
        akun = baca_portal_apbd(raw_bytes)
        if akun is not None:
            k, p = apbd_ke_tabel(akun, target_year)
            for key, val in k.items():
                if key != "Tahun" and ada(val):
                    payload[key] = float(val)
            if ada(p.get("Target")):
                payload["Pajak_Daerah_Target"] = float(p["Target"])
            if ada(p.get("Realisasi")):
                payload["Pajak_Daerah_Realisasi"] = float(p["Realisasi"])
            return payload, raw_text, "portal_apbd"

        sheets = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=None)
        for _, df in sheets.items():
            df = rapikan(df)
            if df.empty:
                continue
            # Format 1: baris per tahun (ada kolom Tahun)
            if "Tahun" in df.columns:
                df_yr = df[pd.to_numeric(df["Tahun"], errors="coerce") == int(target_year)]
                row_df = df_yr if not df_yr.empty else df.iloc[[0]]
                row = row_df.iloc[0]
                for col in df.columns:
                    if col == "Tahun":
                        continue
                    v = pd.to_numeric(row[col], errors="coerce")
                    if ada(v):
                        payload[_normalize_indicator_key(col, entity_type)] = float(v)
                if entity_type == "perusahaan" and "Pendapatan" in payload and "HPP" in payload and "Laba_Kotor" not in payload:
                    payload["Laba_Kotor"] = payload["Pendapatan"] - payload["HPP"]
            # Format 2: dua kolom (Indikator, Nilai)
            elif len(df.columns) >= 2:
                c0, c1 = df.columns[0], df.columns[1]
                for _, r in df.iterrows():
                    v = pd.to_numeric(r[c1], errors="coerce")
                    k = str(r[c0]).strip()
                    if k and ada(v):
                        payload[_normalize_indicator_key(k, entity_type)] = float(v)
        return payload, raw_text, "excel"

    if low.endswith(".csv"):
        df = rapikan(pd.read_csv(io.BytesIO(raw_bytes), sep=None, engine="python"))
        if "Tahun" in df.columns:
            df_yr = df[pd.to_numeric(df["Tahun"], errors="coerce") == int(target_year)]
            row_df = df_yr if not df_yr.empty else df.iloc[[0]]
            row = row_df.iloc[0]
            for col in df.columns:
                if col == "Tahun":
                    continue
                v = pd.to_numeric(row[col], errors="coerce")
                if ada(v):
                    payload[_normalize_indicator_key(col, entity_type)] = float(v)
        elif len(df.columns) >= 2:
            c0, c1 = df.columns[0], df.columns[1]
            for _, r in df.iterrows():
                v = pd.to_numeric(r[c1], errors="coerce")
                k = str(r[c0]).strip()
                if k and ada(v):
                    payload[_normalize_indicator_key(k, entity_type)] = float(v)
        return payload, raw_text, "csv"

    if low.endswith(".pdf"):
        from pypdf import PdfReader
        raw_text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(raw_bytes)).pages)
        return payload, raw_text, "pdf"

    if low.endswith(".docx"):
        import docx
        doc = docx.Document(io.BytesIO(raw_bytes))
        raw_text = "\n".join(p.text for p in doc.paragraphs)
        # Coba baca tabel terstruktur jika ada di dokumen Word
        for tbl in doc.tables:
            for row in tbl.rows:
                cells = [c.text.strip() for c in row.cells]
                if len(cells) >= 2:
                    raw_num = cells[1].replace(".", "").replace(",", ".").replace("Rp", "").strip()
                    try:
                        val = float(raw_num)
                        payload[_normalize_indicator_key(cells[0], entity_type)] = val
                    except Exception:
                        pass
        return payload, raw_text, "docx"

    raise ValueError("Format file tidak didukung.")


def periksa_data(keu, pajak, sektor, th_awal, th_akhir, daftar_pajak):
    """Pemeriksaan data tunggal: kolom lengkap, angka valid, periode tidak ganda, total tidak janggal."""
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


# ==============================================================
#                   RUMUS & ANALISIS PERHITUNGAN
# ==============================================================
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
    for b_val, label in aturan[nama]:
        if v < b_val:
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
    df = pajak.copy()
    for c in ["Dasar_Pengenaan", "Target", "Realisasi"]:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if df.empty:
        for col in ["Tarif_Persen", "Pajak_Terhitung", "Selisih_Realisasi", "Capaian_Target_Persen"]:
            df[col] = np.nan
        return df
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


WARNA_TINGKAT = {
    "Rendah": ("#D8F3E7", HIJAU),
    "Sedang": ("#FDEDC2", "#8A6100"),
    "Tinggi": ("#FBD9D6", MERAH),
    "Kritis": ("#E5534B", "#FFFFFF"),
    "–": ("#E6EAF2", ABU),
}


def hitung_risiko_tahun(th, keu, rasio, pj, sektor, bobot):
    k = keu[keu["Tahun"] == th]
    r = rasio[rasio["Tahun"] == th]
    p = pj[pj["Tahun"] == th]
    skor, sebab = {}, {}
    if k.empty or r.empty:
        return None
    k, r = k.iloc[0], r.iloc[0]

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

    if {"WP_Terdaftar", "WP_Patuh"} <= set(p.columns) and pd.to_numeric(p["WP_Terdaftar"], errors="coerce").sum() > 0:
        patuh = bagi(
            pd.to_numeric(p["WP_Patuh"], errors="coerce").sum(),
            pd.to_numeric(p["WP_Terdaftar"], errors="coerce").sum(),
        ) * 100
        skor["Kepatuhan"] = batasi(100 - patuh)
        sebab["Kepatuhan"] = f"Wajib pajak patuh {pct(patuh)} dari yang terdaftar."
    elif not p.empty and p["Pajak_Terhitung"].notna().any():
        bayar = bagi(p.loc[p["Pajak_Terhitung"].notna(), "Realisasi"].sum(), p["Pajak_Terhitung"].sum()) * 100
        skor["Kepatuhan"] = batasi(100 - bayar)
        sebab["Kepatuhan"] = f"Pajak yang dibayar {pct(bayar)} dari pajak terhitung."
    elif not p.empty and p["Target"].sum() > 0:
        capai = bagi(p["Realisasi"].sum(), p["Target"].sum()) * 100
        skor["Kepatuhan"] = batasi(100 - capai)
        sebab["Kepatuhan"] = f"Realisasi pajak {pct(capai)} dari target (tarif belum diisi)."
    else:
        skor["Kepatuhan"], sebab["Kepatuhan"] = None, "Data pajak belum tersedia."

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

    if not p.empty and p["Pajak_Terhitung"].notna().any():
        q = p[p["Pajak_Terhitung"].notna() & (p["Pajak_Terhitung"] != 0)]
        gap = (q["Selisih_Realisasi"].abs() / q["Pajak_Terhitung"]).mean() * 100 if not q.empty else np.nan
        skor["Indikasi Fraud"] = batasi(gap * 2) if ada(gap) else None
        sebab["Indikasi Fraud"] = (
            f"Rata-rata selisih realisasi dengan pajak terhitung {pct(gap)}. "
            "Ini indikasi yang perlu ditinjau, bukan bukti fraud."
        )
    elif not p.empty and p["Target"].sum() > 0:
        gap = ((p["Realisasi"] - p["Target"]).abs() / p["Target"].replace(0, np.nan)).mean() * 100
        skor["Indikasi Fraud"] = batasi(gap * 2) if ada(gap) else None
        sebab["Indikasi Fraud"] = (
            f"Rata-rata selisih realisasi dengan target {pct(gap)} (tarif belum diisi). "
            "Ini indikasi yang perlu ditinjau, bukan bukti fraud."
        )
    else:
        skor["Indikasi Fraud"], sebab["Indikasi Fraud"] = None, "Data pajak belum tersedia."

    dipakai = {c: s for c, s in skor.items() if s is not None}
    total_bobot = sum(bobot[c] for c in dipakai)
    total = sum(dipakai[c] * bobot[c] for c in dipakai) / total_bobot if total_bobot else np.nan
    return {"Tahun": th, "Skor": total, "Kategori": skor, "Sebab": sebab}


def buat_prediksi(tahun, nilai, n=1, metode="Garis tren"):
    x, y = np.array(tahun, dtype=float), np.array(nilai, dtype=float)
    ok = ~np.isnan(y)
    x, y = x[ok], y[ok]
    if len(x) < 3:
        return None
    th_baru = [int(x[-1]) + i for i in range(1, n + 1)]
    if metode == "Garis tren":
        a, b = np.polyfit(x, y, 1)
        return th_baru, [float(a * t + b) for t in th_baru]
    ratios = [y[i] / y[i - 1] - 1 for i in range(1, len(y)) if y[i - 1] != 0]
    g = float(np.mean(ratios)) if ratios else 0.0
    return th_baru, [float(y[-1] * (1 + g) ** i) for i in range(1, n + 1)]


def buat_rekomendasi(h):
    if not h["risiko"]:
        return ["Lengkapi data terlebih dahulu agar rekomendasi bisa disusun."]
    akhir = h["risiko"][-1]
    urut = sorted([(s, c) for c, s in akhir["Kategori"].items() if s is not None], reverse=True)
    pemda = h["sektor"] == "Pemerintah Daerah"
    saran = {
        "Keuangan": (
            "Tingkatkan PAD dan kurangi ketergantungan pada dana transfer melalui perluasan basis pajak daerah."
            if pemda else "Turunkan porsi utang dan jaga likuiditas agar kewajiban jangka pendek aman."
        ),
        "Kepatuhan": (
            "Tingkatkan kepatuhan wajib pajak melalui digitalisasi layanan, pendataan ulang, dan penagihan aktif."
            if pemda else "Rekonsiliasi pajak terutang dengan pembayaran dan pelaporan agar tidak kurang bayar."
        ),
        "Operasional": (
            "Perkuat pengendalian internal serta pantau realisasi PAD dan belanja secara berkala."
            if pemda else "Perbaiki efisiensi biaya untuk menaikkan margin laba."
        ),
        "Indikasi Fraud": "Tinjau selisih antara pajak yang seharusnya dengan realisasi per golongan, dimulai dari selisih terbesar.",
    }
    out = [f"{saran[c]} (risiko {c.lower()}: {angka(s, 1)})" for s, c in urut[:3]]
    if h["tarif_kosong"]:
        out.append("Isi tarif pajak sesuai aturan yang berlaku agar perhitungan pajak dan simulasi dapat dijalankan.")
    return out


# ==============================================================
#           MESIN ANALISIS PERBANDINGAN MULTI-OBJEK
# ==============================================================
def enrich_entity_payload(payload, entity_type):
    """Hitung rasio turunan secara deterministik dari payload mentah entitas/tahun."""
    d = dict(payload or {})
    if entity_type == "daerah":
        pad_r = d.get("PAD_Realisasi")
        pad_t = d.get("PAD_Target")
        trf = d.get("Pendapatan_Transfer")
        tot_p = d.get("Total_Pendapatan")
        bel_a = d.get("Belanja_Anggaran")
        bel_r = d.get("Belanja_Realisasi")
        if ada(pad_r) and ada(trf):
            d["Kemandirian (%)"] = bagi(pad_r, trf) * 100
        if ada(pad_r) and ada(tot_p):
            d["Desentralisasi (%)"] = bagi(pad_r, tot_p) * 100
        if ada(pad_r) and ada(pad_t):
            d["Efektivitas PAD (%)"] = bagi(pad_r, pad_t) * 100
        if ada(bel_r) and ada(bel_a):
            d["Efisiensi Belanja (%)"] = bagi(bel_r, bel_a) * 100
    else:
        pend = d.get("Pendapatan")
        hpp = d.get("HPP")
        if ada(pend) and ada(hpp) and not ada(d.get("Laba_Kotor")):
            d["Laba_Kotor"] = pend - hpp
        al = d.get("Aset_Lancar")
        ul = d.get("Utang_Lancar")
        liab = d.get("Liabilitas")
        eq = d.get("Ekuitas")
        aset = d.get("Total_Aset")
        laba = d.get("Laba_Bersih")
        if ada(al) and ada(ul):
            d["Current Ratio (x)"] = bagi(al, ul)
        if ada(liab) and ada(eq):
            d["Debt to Equity (x)"] = bagi(liab, eq)
        if ada(liab) and ada(aset):
            d["Debt to Asset (x)"] = bagi(liab, aset)
        if ada(laba) and ada(aset):
            d["ROA (%)"] = bagi(laba, aset) * 100
        if ada(laba) and ada(eq):
            d["ROE (%)"] = bagi(laba, eq) * 100
        if ada(laba) and ada(pend):
            d["Net Profit Margin (%)"] = bagi(laba, pend) * 100
        der = d.get("Debt to Equity (x)")
        cr = d.get("Current Ratio (x)")
        if ada(der) and ada(cr):
            d["Risiko Keuangan (Skor)"] = batasi(der * 25 + max(0, 1.5 - cr) * 40)
    return d


def build_comparison_dataframe(project_id, entity_type, selected_entities=None, selected_years=None, source_filter=None):
    """Membangun tabel rapi multi-entitas x tahun x indikator dari DB tanpa mencampur entitas."""
    entities = list_entities(project_id, entity_type)
    rows = []
    for ent in entities:
        if selected_entities and ent["name"] not in selected_entities:
            continue
        yrs = list_entity_years(ent["id"])
        for yrec in yrs:
            yr = int(yrec["year"])
            if selected_years and yr not in selected_years:
                continue
            if source_filter and source_filter != "Semua" and yrec.get("source_type") != source_filter:
                continue
            enriched = enrich_entity_payload(yrec.get("payload", {}), entity_type)
            row = {
                "Entitas": ent["name"],
                "Tahun": yr,
                "Jenis_Data": yrec.get("data_type", ""),
                "Sumber_Dokumen": yrec.get("source_doc", ""),
                "Tipe_Sumber": yrec.get("source_type", ""),
                "Tanggal_Upload": yrec.get("uploaded_at", ""),
            }
            for k, v in enriched.items():
                row[k] = v
            rows.append(row)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).sort_values(["Entitas", "Tahun"]).reset_index(drop=True)
    return df


def analyze_comparison(df, entity_type, indicators):
    """
    Mesin analisis perbandingan deterministik 11 aspek dari data yang benar-benar ada.
    Tidak pernah mengarang angka untuk tahun/indikator yang kosong.
    """
    if df.empty or not indicators:
        return None

    label_obj = "Daerah" if entity_type == "daerah" else "Perusahaan"
    growth_rows = []
    trend_rows = []
    extremes_rows = []
    gap_rows = []
    risks = []
    anomalies = []
    conclusions = []
    recommendations = []

    entities = sorted(df["Entitas"].unique().tolist())

    for ind in indicators:
        if ind not in df.columns:
            continue
        sub = df[["Entitas", "Tahun", ind]].dropna(subset=[ind]).copy()
        if sub.empty:
            continue

        # Nilai tertinggi & terendah
        idx_max = sub[ind].idxmax()
        idx_min = sub[ind].idxmin()
        rmax, rmin = sub.loc[idx_max], sub.loc[idx_min]
        extremes_rows.append({
            "Indikator": ind,
            "Tertinggi": f"{rmax['Entitas']} ({int(rmax['Tahun'])})",
            "Nilai Tertinggi": format_nilai_indikator(ind, rmax[ind]),
            "Terendah": f"{rmin['Entitas']} ({int(rmin['Tahun'])})",
            "Nilai Terendah": format_nilai_indikator(ind, rmin[ind]),
        })

        # Perbedaan kinerja pada tahun terbaru yang tersedia untuk >= 2 entitas
        latest_common_yr = None
        for yr in sorted(sub["Tahun"].unique(), reverse=True):
            if sub[sub["Tahun"] == yr]["Entitas"].nunique() >= 2:
                latest_common_yr = int(yr)
                break
        if latest_common_yr is not None:
            s_yr = sub[sub["Tahun"] == latest_common_yr].sort_values(ind, ascending=False)
            top_e, bot_e = s_yr.iloc[0], s_yr.iloc[-1]
            diff_val = top_e[ind] - bot_e[ind]
            diff_pct = (bagi(diff_val, abs(bot_e[ind])) * 100) if bot_e[ind] != 0 else np.nan
            gap_rows.append({
                "Indikator": ind,
                "Tahun": latest_common_yr,
                "Teratas": f"{top_e['Entitas']} ({format_nilai_indikator(ind, top_e[ind])})",
                "Terbawah": f"{bot_e['Entitas']} ({format_nilai_indikator(ind, bot_e[ind])})",
                "Selisih": format_nilai_indikator(ind, diff_val),
                "Selisih (%)": pct(diff_pct, 1) if ada(diff_pct) else "–",
            })

        # Pertumbuhan YoY & Tren per entitas
        traj_parts = []
        for ent in entities:
            esub = sub[sub["Entitas"] == ent].sort_values("Tahun")
            if esub.empty:
                continue
            vals = esub[ind].tolist()
            yrs = [int(y) for y in esub["Tahun"].tolist()]

            for i in range(1, len(vals)):
                prev_v, cur_v = vals[i - 1], vals[i]
                chg = bagi(cur_v - prev_v, abs(prev_v)) * 100 if prev_v != 0 else np.nan
                growth_rows.append({
                    label_obj: ent,
                    "Indikator": ind,
                    "Periode": f"{yrs[i - 1]} -> {yrs[i]}",
                    "Nilai Awal": format_nilai_indikator(ind, prev_v),
                    "Nilai Akhir": format_nilai_indikator(ind, cur_v),
                    "Perubahan (%)": round(chg, 2) if ada(chg) else np.nan,
                })
                if ada(chg) and abs(chg) >= 50:
                    anomalies.append(
                        f"**{ent}** ({ind}, {yrs[i - 1]}->{yrs[i]}): lonjakan/penurunan ekstrem sebesar {pct(chg, 1)} "
                        f"(dari {format_nilai_indikator(ind, prev_v)} ke {format_nilai_indikator(ind, cur_v)})."
                    )

            if len(vals) >= 2:
                total_chg = bagi(vals[-1] - vals[0], abs(vals[0])) * 100 if vals[0] != 0 else np.nan
                diffs = [vals[i] - vals[i - 1] for i in range(1, len(vals))]
                if all(d > 0 for d in diffs):
                    status_tren = "Meningkat konsisten"
                elif all(d < 0 for d in diffs):
                    status_tren = "Menurun konsisten"
                elif all(d == 0 for d in diffs):
                    status_tren = "Stabil"
                else:
                    status_tren = "Fluktuatif"
                trend_rows.append({
                    label_obj: ent,
                    "Indikator": ind,
                    "Rentang Tahun": f"{yrs[0]}–{yrs[-1]}",
                    "Arah Tren": status_tren,
                    "Perubahan Total (%)": pct(total_chg, 1) if ada(total_chg) else "–",
                })

                # Narasi trajektori faktual
                if status_tren == "Meningkat konsisten":
                    traj_parts.append(
                        f"{ent} meningkat dari tahun {yrs[0]} hingga {yrs[-1]} "
                        f"({format_nilai_indikator(ind, vals[0])} menjadi {format_nilai_indikator(ind, vals[-1])})"
                    )
                elif status_tren == "Menurun konsisten":
                    traj_parts.append(
                        f"{ent} menurun dari tahun {yrs[0]} hingga {yrs[-1]} "
                        f"({format_nilai_indikator(ind, vals[0])} menjadi {format_nilai_indikator(ind, vals[-1])})"
                    )
                elif status_tren == "Fluktuatif":
                    min_idx = int(np.argmin(vals))
                    traj_parts.append(
                        f"{ent} berfluktuasi pada periode {yrs[0]}–{yrs[-1]} dengan titik terendah pada tahun {yrs[min_idx]} "
                        f"({format_nilai_indikator(ind, vals[min_idx])}) dan posisi akhir {yrs[-1]} sebesar {format_nilai_indikator(ind, vals[-1])}"
                    )
                else:
                    traj_parts.append(f"{ent} relatif stabil pada {format_nilai_indikator(ind, vals[-1])}")

        if traj_parts:
            conclusions.append(f"**{ind}**: " + "; ".join(traj_parts) + ".")

    # Pemeriksaan ketidakwajaran & risiko khusus domain per baris data
    for _, r in df.iterrows():
        ent, yr = r["Entitas"], int(r["Tahun"])
        if entity_type == "daerah":
            pad_r = r.get("PAD_Realisasi")
            tot_p = r.get("Total_Pendapatan")
            pad_t = r.get("PAD_Target")
            kem = r.get("Kemandirian (%)")
            ef_bel = r.get("Efisiensi Belanja (%)")
            if ada(pad_r) and ada(tot_p) and pad_r > tot_p:
                anomalies.append(f"**{ent} ({yr})**: PAD Realisasi ({rp(pad_r)}) lebih besar daripada Total Pendapatan ({rp(tot_p)}).")
            if ada(pad_r) and ada(pad_t) and pad_t > 0 and pad_r > 2 * pad_t:
                anomalies.append(f"**{ent} ({yr})**: PAD Realisasi melebihi 200% dari Target PAD; perlu verifikasi data target/realisasi.")
            if ada(kem) and kem < 20:
                risks.append(f"**{ent} ({yr})**: Rasio kemandirian daerah rendah ({pct(kem)}), ketergantungan pada dana transfer tinggi.")
            if ada(pad_r) and ada(pad_t) and pad_t > 0 and (pad_r / pad_t * 100) < 80:
                risks.append(f"**{ent} ({yr})**: Efektivitas PAD di bawah 80% ({pct(pad_r / pad_t * 100)}).")
            if ada(ef_bel) and ef_bel > 100:
                risks.append(f"**{ent} ({yr})**: Realisasi belanja melampaui anggaran ({pct(ef_bel)}).")
        else:
            aset = r.get("Total_Aset")
            liab = r.get("Liabilitas")
            eq = r.get("Ekuitas")
            cr = r.get("Current Ratio (x)")
            der = r.get("Debt to Equity (x)")
            laba = r.get("Laba_Bersih")
            ako = r.get("Arus_Kas_Operasi")
            if ada(aset) and ada(liab) and ada(eq) and aset > 0:
                sel = abs(aset - (liab + eq))
                if sel > 0.02 * aset:
                    anomalies.append(f"**{ent} ({yr})**: Ketidaksesuaian neraca — Total Aset ({rp(aset)}) tidak sama dengan Liabilitas + Ekuitas ({rp(liab + eq)}).")
            if ada(cr) and cr < 1.0:
                risks.append(f"**{ent} ({yr})**: Likuiditas ketat (Current Ratio {angka(cr)}x < 1,00x).")
            if ada(der) and der > 2.0:
                risks.append(f"**{ent} ({yr})**: Leverage tinggi (Debt to Equity {angka(der)}x > 2,00x).")
            if ada(laba) and laba < 0:
                risks.append(f"**{ent} ({yr})**: Perusahaan mengalami rugi bersih sebesar {rp(laba)}.")
            if ada(ako) and ako < 0:
                risks.append(f"**{ent} ({yr})**: Arus kas operasi negatif ({rp(ako)}), perlu perhatian pada arus kas operasional.")

    # Susun rekomendasi faktual berdasarkan temuan
    if risks:
        if entity_type == "daerah":
            recommendations.append("Optimalisasi sumber PAD dan evaluasi kepatuhan pajak/retribusi pada daerah dengan efektivitas PAD atau rasio kemandirian rendah.")
            recommendations.append("Perketat pengendalian realisasi belanja terhadap pagu anggaran serta tinjau komposisi belanja operasi vs belanja modal.")
        else:
            recommendations.append("Kelola struktur utang dan modal kerja pada perusahaan dengan Current Ratio < 1x atau Debt to Equity > 2x.")
            recommendations.append("Evaluasi efisiensi beban operasional dan HPP pada perusahaan yang mengalami penurunan margin laba atau arus kas operasi negatif.")
    if anomalies:
        recommendations.append("Lakukan rekonsiliasi dan verifikasi ulang terhadap data yang terdeteksi memiliki lonjakan ekstrem atau ketidakseimbangan komponen laporan.")
    if gap_rows:
        recommendations.append("Lakukan benchmarking praktik terbaik dari entitas berkinerja tertinggi ke entitas dengan capaian terendah pada indikator utama.")
    if not recommendations:
        recommendations.append("Pertahankan konsistensi pencatatan data tahunan dan lanjutkan pemantauan indikator utama secara berkala.")

    return {
        "entities": entities,
        "years": sorted(df["Tahun"].unique().tolist()),
        "growth_df": pd.DataFrame(growth_rows),
        "trend_df": pd.DataFrame(trend_rows),
        "extremes_df": pd.DataFrame(extremes_rows),
        "gap_df": pd.DataFrame(gap_rows),
        "risks": list(dict.fromkeys(risks)),
        "anomalies": list(dict.fromkeys(anomalies)),
        "conclusions": conclusions,
        "recommendations": list(dict.fromkeys(recommendations)),
    }


# ------------------------- GRAFIK ------------------------------
def tata(fig, tinggi=260):
    fig.update_layout(
        height=tinggi, margin=dict(l=10, r=10, t=30, b=10), separators=",.",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=NAVY, size=13), legend=dict(orientation="h", y=-0.22),
    )
    fig.update_xaxes(type="category", showgrid=False)
    fig.update_yaxes(gridcolor="#E6ECF7", zeroline=False)
    return fig


def gambar(fig, key):
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def grafik_gauge(skor, batas):
    fig = go.Figure(go.Indicator(
        mode="gauge", value=skor if ada(skor) else 0,
        gauge=dict(
            axis=dict(range=[0, 100], visible=False),
            bar=dict(color="rgba(0,0,0,0)"),
            borderwidth=0,
            threshold=dict(line=dict(color=NAVY, width=6), thickness=1, value=skor if ada(skor) else 0),
            steps=[
                dict(range=[0, batas["Sedang"]], color=HIJAU),
                dict(range=[batas["Sedang"], batas["Tinggi"]], color=KUNING),
                dict(range=[batas["Tinggi"], 100], color=MERAH),
            ],
        ),
    ))
    fig.update_layout(height=150, margin=dict(l=15, r=15, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def grafik_garis(x, y, nama, akhiran="", x2=None, y2=None, tinggi=230):
    fig = go.Figure(go.Scatter(
        x=[str(i) for i in x], y=y, mode="lines+markers+text", name=nama,
        text=[angka(v, 1) + akhiran if ada(v) else "" for v in y],
        textposition="top center", cliponaxis=False, line=dict(color=BIRU, width=3),
    ))
    if x2:
        fig.add_trace(go.Scatter(
            x=[str(x[-1])] + [str(i) for i in x2], y=[y[-1]] + list(y2),
            mode="lines+markers", name="Prediksi (perkiraan)",
            line=dict(color=KUNING, width=3, dash="dash"),
        ))
    return tata(fig, tinggi)


def grafik_batang(x, seri, tinggi=300, teks=None, rupiah=True):
    fig = go.Figure()
    if rupiah:
        seri = {k: np.array(v, dtype=float) / 1e9 for k, v in seri.items()}
    warna = [BIRU_MUDA, BIRU, HIJAU, KUNING, MERAH, "#7C5DFA"]
    for i, (nama, y) in enumerate(seri.items()):
        fig.add_trace(go.Bar(
            x=[str(v) for v in x], y=y, name=nama, marker_color=warna[i % len(warna)],
            text=teks if teks is not None else None, textposition="outside",
        ))
    fig.update_layout(barmode="group", showlegend=len(seri) > 1)
    fig = tata(fig, tinggi)
    if rupiah:
        fig.update_yaxes(title_text="Rp miliar", tickformat=",.0f")
    return fig


def grafik_donut(label, nilai, tengah="", warna=None, tinggi=210):
    fig = go.Figure(go.Pie(
        labels=label, values=nilai, hole=0.68, sort=False, textinfo="none",
        marker=dict(colors=warna or [BIRU, BIRU_MUDA, HIJAU, KUNING, MERAH, ABU]),
    ))
    fig.update_layout(
        height=tinggi, margin=dict(l=5, r=5, t=5, b=5), showlegend=warna is None,
        paper_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-0.1),
        annotations=[dict(text=f"<b>{tengah}</b>", showarrow=False, font=dict(size=22, color=NAVY))],
    )
    return fig


def render_comparison_chart(df, chart_type, indicator, tinggi=360):
    """Membuat grafik interaktif perbandingan multi-entitas sesuai jenis grafik pilihan pengguna."""
    if df.empty or indicator not in df.columns:
        return None
    sub = df[["Entitas", "Tahun", indicator]].dropna(subset=[indicator]).sort_values(["Tahun", "Entitas"])
    if sub.empty:
        return None

    is_ratio = "(%)" in indicator or "(x)" in indicator or "(Skor)" in indicator
    scale = 1.0 if is_ratio else 1e9
    unit_label = "" if is_ratio else " (Rp miliar)"
    entities = sub["Entitas"].unique().tolist()
    years = sorted(sub["Tahun"].unique().tolist())

    fig = go.Figure()

    if chart_type in ("Grafik Batang", "Grafik Perbandingan", "Grafik Rasio"):
        for idx, ent in enumerate(entities):
            esub = sub[sub["Entitas"] == ent].set_index("Tahun")
            y_vals = [esub.loc[y, indicator] / scale if y in esub.index else None for y in years]
            fig.add_trace(go.Bar(
                x=[str(y) for y in years], y=y_vals, name=ent,
                marker_color=PALET_GRAFIK[idx % len(PALET_GRAFIK)],
                text=[angka(v, 1) if ada(v) else "" for v in y_vals], textposition="outside",
            ))
        fig.update_layout(barmode="group", title=f"{indicator}{unit_label}")

    elif chart_type in ("Grafik Garis", "Grafik Tren"):
        for idx, ent in enumerate(entities):
            esub = sub[sub["Entitas"] == ent].sort_values("Tahun")
            y_vals = (esub[indicator] / scale).tolist()
            fig.add_trace(go.Scatter(
                x=[str(int(y)) for y in esub["Tahun"]], y=y_vals,
                mode="lines+markers+text", name=ent,
                line=dict(color=PALET_GRAFIK[idx % len(PALET_GRAFIK)], width=3),
                text=[angka(v, 1) if ada(v) else "" for v in y_vals], textposition="top center",
            ))
        fig.update_layout(title=f"Tren {indicator}{unit_label}")

    elif chart_type == "Grafik Pertumbuhan":
        for idx, ent in enumerate(entities):
            esub = sub[sub["Entitas"] == ent].sort_values("Tahun")
            if len(esub) < 2:
                continue
            vals = esub[indicator].tolist()
            yrs = esub["Tahun"].tolist()
            lbls = [f"{int(yrs[i - 1])}->{int(yrs[i])}" for i in range(1, len(yrs))]
            pcts = [bagi(vals[i] - vals[i - 1], abs(vals[i - 1])) * 100 if vals[i - 1] != 0 else np.nan
                    for i in range(1, len(vals))]
            fig.add_trace(go.Bar(
                x=lbls, y=pcts, name=ent,
                marker_color=PALET_GRAFIK[idx % len(PALET_GRAFIK)],
                text=[pct(v, 1) if ada(v) else "" for v in pcts], textposition="outside",
            ))
        fig.update_layout(barmode="group", title=f"Pertumbuhan YoY {indicator} (%)")

    elif chart_type == "Grafik Persentase":
        # Pangsa persentase antar entitas per tahun
        for idx, ent in enumerate(entities):
            esub = sub[sub["Entitas"] == ent].set_index("Tahun")
            shares = []
            for y in years:
                tot_y = sub[sub["Tahun"] == y][indicator].sum()
                if y in esub.index and tot_y != 0:
                    shares.append(esub.loc[y, indicator] / tot_y * 100)
                else:
                    shares.append(0.0)
            fig.add_trace(go.Bar(
                x=[str(y) for y in years], y=shares, name=ent,
                marker_color=PALET_GRAFIK[idx % len(PALET_GRAFIK)],
                text=[pct(v, 1) for v in shares], textposition="inside",
            ))
        fig.update_layout(barmode="stack", title=f"Proporsi {indicator} antar Objek (%)")

    elif chart_type == "Grafik Komposisi":
        latest_y = max(years)
        s_lat = sub[sub["Tahun"] == latest_y]
        fig = go.Figure(go.Pie(
            labels=s_lat["Entitas"], values=s_lat[indicator].abs(),
            hole=0.55, marker=dict(colors=PALET_GRAFIK),
        ))
        fig.update_layout(
            height=tinggi, title=f"Komposisi {indicator} Tahun {latest_y}",
            paper_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-0.12),
        )
        return fig

    if not fig.data:
        return None
    fig = tata(fig, tinggi)
    return fig


def pil(teks, tingkat=None):
    bg, fg = WARNA_TINGKAT.get(tingkat or teks, ("#D8F3E7", HIJAU))
    return f"<span class='rk-pill' style='background:{bg};color:{fg}'>{teks}</span>"


def kartu(key, judul=None, sub=None):
    c = st.container(key=f"kartu_{key}")
    if judul:
        c.markdown(
            f"<div class='rk-title'>{judul}</div>" + (f"<div class='rk-sub'>{sub}</div>" if sub else ""),
            unsafe_allow_html=True,
        )
    return c


# ---------------------------- AI -------------------------------
def konteks_ai(h):
    proj = get_project(ss.active_project_id)
    proj_lbl = f"{proj['name']} ({proj['category']})" if proj else "Default"
    b = [
        f"Project Aktif: {proj_lbl}",
        f"Sektor: {h['sektor']}",
        f"Nama Objek Utama: {h['nama'] or '(belum diisi)'}",
        f"Periode: {h['th_awal']}–{h['th_akhir']}",
        f"Sumber data: {'DATA CONTOH (ilustrasi, bukan data resmi)' if ss.data_contoh else 'data unggahan/input pengguna'}",
        "",
        "RASIO KEUANGAN PER TAHUN:",
    ]
    for _, r in h["rasio"].iterrows():
        isi = "; ".join(
            f"{c}={angka(r[c])}{ARTI_RASIO[c][1]} ({kategori_rasio(c, r[c])})"
            for c in h["rasio"].columns if c != "Tahun"
        )
        b.append(f"- {int(r['Tahun'])}: {isi}")
    b.append("\nDATA KEUANGAN (Rp):")
    b.append(h["keu"].to_csv(index=False))
    b.append("PAJAK (Rp; Pajak_Terhitung = Dasar_Pengenaan x Tarif_Persen):")
    b.append(h["pj"][[
        "Tahun", "Jenis_Pajak", "Golongan", "Dasar_Pengenaan", "Tarif_Persen",
        "Pajak_Terhitung", "Target", "Realisasi",
    ]].to_csv(index=False))
    b.append("RISIKO (skor 0-100, makin besar makin berisiko):")
    for r in h["risiko"]:
        b.append(
            f"- {r['Tahun']}: total {angka(r['Skor'], 1)} ({tingkat_risiko(r['Skor'], ss.batas)}); "
            + "; ".join(f"{c}={angka(s, 1) if s is not None else 'data belum tersedia'}" for c, s in r["Kategori"].items())
        )
    if h["risiko"]:
        b.append("Penyebab tahun terakhir: " + " | ".join(f"{c}: {s}" for c, s in h["risiko"][-1]["Sebab"].items()))
    b.append(f"Bobot risiko: {ss.bobot}")
    b.append(f"Kepatuhan wajib pajak tahun terakhir: {pct(h['kepatuhan'])}")
    if h["prediksi"]:
        b.append(f"Prediksi {h['label_utama']} {h['prediksi'][0][0]}: {rp(h['prediksi'][1][0])} (garis tren linear)")
    b.append("Rekomendasi sistem: " + " | ".join(h["rekomendasi"]))

    # Sertakan ringkasan data perbandingan multi-daerah / multi-perusahaan dalam project aktif
    for etype, elabel in [("daerah", "PERBANDINGAN MULTI DAERAH"), ("perusahaan", "PERBANDINGAN MULTI PERUSAHAAN")]:
        cdf = build_comparison_dataframe(ss.active_project_id, etype)
        if not cdf.empty:
            b.append(f"\nDATA {elabel} DALAM PROJECT:")
            b.append(cdf.to_csv(index=False)[:4000])

    if ss.dokumen:
        b.append("\nTEKS DOKUMEN LAMPIRAN (belum dikonfirmasi pengguna):\n" + ss.dokumen[:5000])
    return "\n".join(b)


ATURAN_AI = """Kamu adalah RISKOVA AI, asisten analis keuangan, pajak, perbandingan daerah/perusahaan, dan risiko di Indonesia.
Aturan wajib:
1. Semua angka sudah dihitung oleh sistem dan ada di bagian DATA. Pakai angka itu apa adanya. Jangan menghitung ulang dengan hasil berbeda dan jangan mengarang angka.
2. Jika data yang ditanyakan tidak ada, katakan dengan jelas bahwa datanya belum tersedia.
3. Jangan menyebut tarif pajak sebagai fakta bila pengguna belum mengisinya; minta pengguna mengisi dari Perda / aturan yang berlaku.
4. Jangan menyimpulkan adanya fraud. Tulis sebagai indikasi yang perlu ditinjau.
5. Sebutkan asumsi dan keterbatasan data bila relevan. Prediksi bukan jaminan.
6. Jawab dalam bahasa Indonesia yang rapi, ringkas, dan terstruktur. Boleh memakai tabel markdown.
7. Ingatkan bahwa hasil adalah alat bantu, bukan pengganti audit atau konsultasi pajak, bila pengguna akan memakainya untuk keputusan resmi."""


def tanya_ai(pertanyaan, h, extra_context=""):
    kunci = kunci_api()
    if not kunci:
        return (
            "Kunci API Groq belum diisi. Buka menu **Pengaturan** lalu isi kunci API Groq, "
            "atau simpan `GROQ_API_KEY` di Streamlit Secrets."
        )
    try:
        from groq import Groq
        sys_msg = ATURAN_AI + "\n\n===== DATA =====\n" + konteks_ai(h)
        if extra_context:
            sys_msg += "\n\n===== KONTEKS TAMBAHAN =====\n" + extra_context
        pesan = [{"role": "system", "content": sys_msg}]
        pesan += [{"role": m["role"], "content": m["content"]} for m in ss.chat[-8:]]
        pesan.append({"role": "user", "content": pertanyaan})
        jawab = Groq(api_key=kunci).chat.completions.create(
            model=ss.model, messages=pesan, temperature=0.2, max_tokens=1600,
        )
        return jawab.choices[0].message.content
    except Exception as e:
        return f"Maaf, AI belum bisa menjawab. Pesan dari Groq: {e}"


def kirim_pertanyaan(teks, h):
    teks = (teks or "").strip()
    if not teks:
        return
    with st.spinner("RISKOVA AI sedang menyusun jawaban..."):
        jawab = tanya_ai(teks, h)
    if not ss.active_chat_id:
        ss.active_chat_id = create_chat_session(ss.active_project_id, teks)
    append_chat_message(ss.active_chat_id, "user", teks)
    append_chat_message(ss.active_chat_id, "assistant", jawab)
    ss.chat.append({"role": "user", "content": teks})
    ss.chat.append({"role": "assistant", "content": jawab})
    st.rerun()


def kolom_input(key, h):
    with st.form(f"form_{key}", clear_on_submit=True, border=True):
        a, b = st.columns([7, 1], vertical_alignment="bottom")
        teks = a.text_input(
            "Pertanyaan", placeholder="Tanyakan analisis apa saja (percakapan tersimpan otomatis)...",
            label_visibility="collapsed",
        )
        kirim = b.form_submit_button("Kirim", width="stretch")
    st.caption("Percakapan tersimpan otomatis ke **Riwayat Chat** & **Project** aktif.")
    if kirim:
        kirim_pertanyaan(teks, h)


# ==============================================================
#               LAPORAN KUSTOM & EKSPOR MULTI-FORMAT
# ==============================================================
def tabel_rasio_tampil(h):
    if h["rasio"].empty:
        return pd.DataFrame()
    akhir_r = h["rasio"].iloc[-1]
    return pd.DataFrame([
        {
            "Rasio": c,
            "Nilai": angka(akhir_r[c]) + ARTI_RASIO[c][1],
            "Kategori": kategori_rasio(c, akhir_r[c]),
            "Rumus": ARTI_RASIO[c][0],
        }
        for c in h["rasio"].columns if c != "Tahun"
    ])


def tabel_risiko(h):
    return pd.DataFrame([
        {
            "Tahun": r["Tahun"], "Skor total": r["Skor"],
            "Tingkat": tingkat_risiko(r["Skor"], ss.batas), **r["Kategori"],
        }
        for r in h["risiko"]
    ])


def parameter(h):
    proj = get_project(ss.active_project_id)
    return {
        "Aplikasi": "RISKOVA AI",
        "Project": proj["name"] if proj else "-",
        "Tanggal": dt.datetime.now().strftime("%d-%m-%Y %H:%M"),
        "Sektor": h["sektor"],
        "Nama": h["nama"],
        "Periode": f"{h['th_awal']}-{h['th_akhir']}",
        "Jenis pajak": ", ".join(h["daftar_pajak"]),
        "Sumber data": "Data contoh (ilustrasi)" if ss.data_contoh else "Data input/unggulan pengguna",
        "Bobot risiko": json.dumps(ss.bobot),
        "Batas tingkat risiko": json.dumps(ss.batas),
        "Catatan": CATATAN_AI,
    }


def build_custom_report_bundle(
    project_id, h, selected_sections, sel_daerah, sel_perusahaan, sel_years,
):
    """
    Menyusun paket laporan TERFILTER secara ketat.
    Hanya memasukkan bagian, daerah, perusahaan, dan tahun yang dipilih pengguna.
    """
    proj = get_project(project_id)
    years_set = sorted(set(int(y) for y in sel_years)) if sel_years else []

    # Filter data utama proyek berdasarkan tahun yang dipilih
    keu_f = h["keu"][h["keu"]["Tahun"].isin(years_set)].copy() if (not h["keu"].empty and years_set) else h["keu"].copy()
    pj_f = h["pj"][h["pj"]["Tahun"].isin(years_set)].copy() if (not h["pj"].empty and years_set) else h["pj"].copy()
    rasio_f = h["rasio"][h["rasio"]["Tahun"].isin(years_set)].copy() if (not h["rasio"].empty and years_set) else h["rasio"].copy()
    risiko_f = [r for r in h["risiko"] if (not years_set or r["Tahun"] in years_set)]

    # Data perbandingan Daerah terfilter ketat
    df_daerah = pd.DataFrame()
    ana_daerah = None
    if sel_daerah:
        df_daerah = build_comparison_dataframe(project_id, "daerah", sel_daerah, years_set or None)
        if not df_daerah.empty:
            inds_d = [c for c in INDIKATOR_DAERAH if c in df_daerah.columns and df_daerah[c].notna().any()]
            ana_daerah = analyze_comparison(df_daerah, "daerah", inds_d)

    # Data perbandingan Perusahaan terfilter ketat
    df_perusahaan = pd.DataFrame()
    ana_perusahaan = None
    if sel_perusahaan:
        df_perusahaan = build_comparison_dataframe(project_id, "perusahaan", sel_perusahaan, years_set or None)
        if not df_perusahaan.empty:
            inds_p = [c for c in INDIKATOR_PERUSAHAAN if c in df_perusahaan.columns and df_perusahaan[c].notna().any()]
            ana_perusahaan = analyze_comparison(df_perusahaan, "perusahaan", inds_p)

    # Ringkasan Eksekutif & Kesimpulan terfilter
    exec_lines = []
    if sel_daerah and not df_daerah.empty:
        exec_lines.append(
            f"Cakupan Daerah: {', '.join(sel_daerah)} untuk tahun {', '.join(map(str, sorted(df_daerah['Tahun'].unique())))}."
        )
    if sel_perusahaan and not df_perusahaan.empty:
        exec_lines.append(
            f"Cakupan Perusahaan: {', '.join(sel_perusahaan)} untuk tahun {', '.join(map(str, sorted(df_perusahaan['Tahun'].unique())))}."
        )
    if not sel_daerah and not sel_perusahaan:
        exec_lines.append(f"Objek Utama: {h['nama'] or h['sektor']} (Periode {', '.join(map(str, years_set)) or '-'}).")
    if risiko_f and "Analisis Risiko" in selected_sections:
        r_end = risiko_f[-1]
        exec_lines.append(
            f"Skor Risiko ({r_end['Tahun']}): {pct(r_end['Skor'])} ({tingkat_risiko(r_end['Skor'], ss.batas)})."
        )

    all_conclusions = []
    all_recs = []
    if ana_daerah:
        all_conclusions.extend(ana_daerah["conclusions"])
        all_recs.extend(ana_daerah["recommendations"])
    if ana_perusahaan:
        all_conclusions.extend(ana_perusahaan["conclusions"])
        all_recs.extend(ana_perusahaan["recommendations"])
    if not all_conclusions and risiko_f:
        all_conclusions.append(h["kesimpulan"])
    if not all_recs:
        all_recs.extend(h["rekomendasi"])

    return {
        "project_name": proj["name"] if proj else "-",
        "generated_at": dt.datetime.now().strftime("%d-%m-%Y %H:%M"),
        "sections": list(selected_sections),
        "sel_daerah": list(sel_daerah),
        "sel_perusahaan": list(sel_perusahaan),
        "sel_years": years_set,
        "exec_lines": exec_lines,
        "keu": keu_f,
        "pj": pj_f,
        "rasio": rasio_f,
        "risiko": risiko_f,
        "df_daerah": df_daerah,
        "ana_daerah": ana_daerah,
        "df_perusahaan": df_perusahaan,
        "ana_perusahaan": ana_perusahaan,
        "conclusions": list(dict.fromkeys(all_conclusions)),
        "recommendations": list(dict.fromkeys(all_recs)),
        "h": h,
    }


def _make_report_chart_png(bundle):
    """Membuat gambar grafik PNG matplotlib sesuai objek & tahun yang dipilih."""
    charts = []
    if not bundle["df_daerah"].empty:
        dfd = bundle["df_daerah"]
        col = "PAD_Realisasi" if "PAD_Realisasi" in dfd.columns and dfd["PAD_Realisasi"].notna().any() else (
            "Total_Pendapatan" if "Total_Pendapatan" in dfd.columns else None
        )
        if col:
            fig, ax = plt.subplots(figsize=(7.5, 3.2))
            for idx, ent in enumerate(sorted(dfd["Entitas"].unique())):
                s = dfd[dfd["Entitas"] == ent].sort_values("Tahun")
                ax.plot(s["Tahun"].astype(str), s[col] / 1e9, marker="o", label=ent,
                        color=PALET_GRAFIK[idx % len(PALET_GRAFIK)])
            ax.set_title(f"Perbandingan Daerah: {col} (Rp Miliar)", fontsize=10)
            ax.legend(fontsize=8)
            ax.spines[["top", "right"]].set_visible(False)
            buf = io.BytesIO()
            fig.tight_layout()
            fig.savefig(buf, format="png", dpi=140)
            plt.close(fig)
            buf.seek(0)
            charts.append(("Perbandingan Daerah", buf))

    if not bundle["df_perusahaan"].empty:
        dfp = bundle["df_perusahaan"]
        col = "Pendapatan" if "Pendapatan" in dfp.columns and dfp["Pendapatan"].notna().any() else (
            "Laba_Bersih" if "Laba_Bersih" in dfp.columns else None
        )
        if col:
            fig, ax = plt.subplots(figsize=(7.5, 3.2))
            for idx, ent in enumerate(sorted(dfp["Entitas"].unique())):
                s = dfp[dfp["Entitas"] == ent].sort_values("Tahun")
                ax.plot(s["Tahun"].astype(str), s[col] / 1e9, marker="o", label=ent,
                        color=PALET_GRAFIK[idx % len(PALET_GRAFIK)])
            ax.set_title(f"Perbandingan Perusahaan: {col} (Rp Miliar)", fontsize=10)
            ax.legend(fontsize=8)
            ax.spines[["top", "right"]].set_visible(False)
            buf = io.BytesIO()
            fig.tight_layout()
            fig.savefig(buf, format="png", dpi=140)
            plt.close(fig)
            buf.seek(0)
            charts.append(("Perbandingan Perusahaan", buf))

    if not charts and not bundle["pj"].empty:
        fig, ax = plt.subplots(figsize=(7.5, 3.0))
        tot = bundle["pj"].groupby("Tahun")["Realisasi"].sum()
        ax.bar([str(int(i)) for i in tot.index], tot.values / 1e9, color="#2F5FD0")
        ax.set_title("Realisasi Pajak (Rp Miliar)", fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
        buf = io.BytesIO()
        fig.tight_layout()
        fig.savefig(buf, format="png", dpi=140)
        plt.close(fig)
        buf.seek(0)
        charts.append(("Realisasi Pajak", buf))
    return charts


def extract_financial_report_tables(bundle):
    """Mengambil tabel keuangan/rasio terfilter sesuai daerah/perusahaan yang dipilih."""
    out = []
    if not bundle["df_daerah"].empty:
        cols_d = [
            c for c in [
                "Entitas", "Tahun", "PAD_Target", "PAD_Realisasi", "Pendapatan_Transfer",
                "Total_Pendapatan", "Belanja_Realisasi", "Kemandirian (%)",
                "Desentralisasi (%)", "Efektivitas PAD (%)", "Efisiensi Belanja (%)",
            ]
            if c in bundle["df_daerah"].columns
        ]
        out.append(("Analisis Keuangan Daerah", bundle["df_daerah"][cols_d].copy()))
    if not bundle["df_perusahaan"].empty:
        cols_p = [
            c for c in [
                "Entitas", "Tahun", "Pendapatan", "Laba_Bersih", "Total_Aset",
                "Liabilitas", "Ekuitas", "Current Ratio (x)", "Debt to Equity (x)",
                "ROA (%)", "ROE (%)", "Net Profit Margin (%)",
            ]
            if c in bundle["df_perusahaan"].columns
        ]
        out.append(("Analisis Keuangan Perusahaan", bundle["df_perusahaan"][cols_p].copy()))
    if not out and not bundle["rasio"].empty:
        out.append(("Analisis Keuangan (Rasio Utama)", bundle["rasio"].copy()))
    return out


def laporan_pdf_custom(bundle):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    L = dict(new_x="LMARGIN", new_y="NEXT")
    secs = set(bundle["sections"])

    def h2(txt):
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 12.5)
        pdf.set_text_color(20, 39, 78)
        pdf.cell(0, 7.5, clean_pdf_text(txt), **L)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(40, 40, 40)

    def draw_df(df_in, max_cols=6):
        if df_in is None or df_in.empty:
            pdf.multi_cell(0, 5, "Data tidak tersedia untuk filter yang dipilih.", **L)
            return
        d = df_in.iloc[:, :max_cols].copy()
        ncol = len(d.columns)
        w = 190.0 / max(1, ncol)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_fill_color(228, 236, 252)
        for c in d.columns:
            pdf.cell(w, 6.5, clean_pdf_text(str(c))[:int(w / 1.8)], border=1, fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        for _, r in d.iterrows():
            for c in d.columns:
                val = r[c]
                if c == "Tahun" and ada(val):
                    txt = str(int(val))
                elif isinstance(val, (float, np.floating)) and abs(val) >= 1e6:
                    txt = rp(val)
                elif isinstance(val, (float, np.floating)):
                    txt = angka(val, 2)
                else:
                    txt = str(val)
                pdf.cell(w, 6, clean_pdf_text(txt)[:int(w / 1.8)], border=1)
            pdf.ln()

    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(20, 39, 78)
    pdf.cell(0, 9, "RISKOVA AI - Laporan Analisis Kustom", **L)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(50, 50, 50)
    pdf.cell(0, 5.5, clean_pdf_text(f"Project: {bundle['project_name']} | Tanggal: {bundle['generated_at']}"), **L)
    pdf.cell(0, 5.5, clean_pdf_text(f"Tahun: {', '.join(map(str, bundle['sel_years'])) or '-'}"), **L)
    if bundle["sel_daerah"]:
        pdf.cell(0, 5.5, clean_pdf_text(f"Daerah: {', '.join(bundle['sel_daerah'])}"), **L)
    if bundle["sel_perusahaan"]:
        pdf.cell(0, 5.5, clean_pdf_text(f"Perusahaan: {', '.join(bundle['sel_perusahaan'])}"), **L)

    if "Ringkasan Eksekutif" in secs:
        h2("Ringkasan Eksekutif")
        for line in bundle["exec_lines"]:
            pdf.multi_cell(0, 5.2, clean_pdf_text("- " + line), **L)

    if "Analisis Risiko" in secs:
        h2("Analisis Risiko")
        if bundle["risiko"]:
            ri = pd.DataFrame([
                {"Tahun": r["Tahun"], "Skor": angka(r["Skor"], 1),
                 "Tingkat": tingkat_risiko(r["Skor"], ss.batas), **r["Kategori"]}
                for r in bundle["risiko"]
            ])
            draw_df(ri, max_cols=7)
        else:
            pdf.multi_cell(0, 5, "Belum ada data risiko pada tahun terpilih.", **L)

    if "Analisis Keuangan" in secs:
        h2("Analisis Keuangan & Rasio")
        fin_tables = extract_financial_report_tables(bundle)
        if not fin_tables:
            pdf.multi_cell(0, 5, "Belum ada data keuangan untuk filter yang dipilih.", **L)
        for t_title, t_df in fin_tables:
            pdf.multi_cell(0, 5, clean_pdf_text(t_title + ":"), **L)
            draw_df(t_df, max_cols=6)

    if "Analisis Perpajakan" in secs:
        h2("Analisis Perpajakan")
        if not bundle["pj"].empty:
            cols = ["Tahun", "Jenis_Pajak", "Tarif_Persen", "Pajak_Terhitung", "Target", "Realisasi"]
            draw_df(bundle["pj"][[c for c in cols if c in bundle["pj"].columns]], max_cols=6)

    if "Analisis Perbandingan Daerah" in secs and bundle["ana_daerah"]:
        h2("Analisis Perbandingan Daerah")
        draw_df(bundle["ana_daerah"]["extremes_df"], max_cols=5)
        if not bundle["ana_daerah"]["gap_df"].empty:
            pdf.ln(2)
            draw_df(bundle["ana_daerah"]["gap_df"], max_cols=6)

    if "Analisis Perbandingan Perusahaan" in secs and bundle["ana_perusahaan"]:
        h2("Analisis Perbandingan Perusahaan")
        draw_df(bundle["ana_perusahaan"]["extremes_df"], max_cols=5)
        if not bundle["ana_perusahaan"]["gap_df"].empty:
            pdf.ln(2)
            draw_df(bundle["ana_perusahaan"]["gap_df"], max_cols=6)

    if "Analisis Antar Tahun" in secs:
        h2("Analisis Antar Tahun (Pertumbuhan & Tren)")
        for label, ana in [("Daerah", bundle["ana_daerah"]), ("Perusahaan", bundle["ana_perusahaan"])]:
            if ana and not ana["growth_df"].empty:
                pdf.multi_cell(0, 5, clean_pdf_text(f"Pertumbuhan YoY ({label}):"), **L)
                draw_df(ana["growth_df"].head(18), max_cols=6)

    if "Tabel Data" in secs:
        h2("Tabel Data Terfilter")
        if not bundle["df_daerah"].empty:
            draw_df(bundle["df_daerah"].drop(columns=["Tanggal_Upload", "Tipe_Sumber"], errors="ignore"), max_cols=6)
        if not bundle["df_perusahaan"].empty:
            draw_df(bundle["df_perusahaan"].drop(columns=["Tanggal_Upload", "Tipe_Sumber"], errors="ignore"), max_cols=6)
        if bundle["df_daerah"].empty and bundle["df_perusahaan"].empty and not bundle["keu"].empty:
            draw_df(bundle["keu"], max_cols=6)

    if "Grafik dan Visualisasi" in secs:
        charts = _make_report_chart_png(bundle)
        if charts:
            h2("Grafik dan Visualisasi")
            for _, cbuf in charts:
                pdf.image(cbuf, w=180)

    if "Kesimpulan" in secs:
        h2("Kesimpulan")
        for c in bundle["conclusions"]:
            pdf.multi_cell(0, 5.2, clean_pdf_text("- " + c.replace("**", "")), **L)

    if "Rekomendasi" in secs:
        h2("Rekomendasi")
        for i, r in enumerate(bundle["recommendations"], 1):
            pdf.multi_cell(0, 5.2, clean_pdf_text(f"{i}. {r}"), **L)

    h2("Catatan Penting")
    pdf.multi_cell(0, 5, clean_pdf_text(CATATAN_AI), **L)
    return bytes(pdf.output())


def laporan_excel_custom(bundle):
    buf = io.BytesIO()
    secs = set(bundle["sections"])
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        meta = pd.DataFrame([
            ("Project", bundle["project_name"]),
            ("Tanggal", bundle["generated_at"]),
            ("Bagian Dipilih", ", ".join(bundle["sections"])),
            ("Daerah Dipilih", ", ".join(bundle["sel_daerah"]) or "-"),
            ("Perusahaan Dipilih", ", ".join(bundle["sel_perusahaan"]) or "-"),
            ("Tahun Dipilih", ", ".join(map(str, bundle["sel_years"])) or "-"),
            ("Catatan", CATATAN_AI),
        ], columns=["Parameter", "Nilai"])
        meta.to_excel(w, sheet_name=safe_sheet_name("Ringkasan & Parameter"), index=False)

        if "Analisis Risiko" in secs and bundle["risiko"]:
            pd.DataFrame([
                {"Tahun": r["Tahun"], "Skor": r["Skor"],
                 "Tingkat": tingkat_risiko(r["Skor"], ss.batas), **r["Kategori"]}
                for r in bundle["risiko"]
            ]).to_excel(w, sheet_name=safe_sheet_name("Analisis Risiko"), index=False)

        if "Analisis Keuangan" in secs:
            for t_title, t_df in extract_financial_report_tables(bundle):
                t_df.to_excel(w, sheet_name=safe_sheet_name(t_title), index=False)

        if "Analisis Perpajakan" in secs and not bundle["pj"].empty:
            bundle["pj"].to_excel(w, sheet_name=safe_sheet_name("Analisis Pajak"), index=False)

        if "Analisis Perbandingan Daerah" in secs and bundle["ana_daerah"]:
            bundle["ana_daerah"]["extremes_df"].to_excel(w, sheet_name=safe_sheet_name("Banding Daerah"), index=False)

        if "Analisis Perbandingan Perusahaan" in secs and bundle["ana_perusahaan"]:
            bundle["ana_perusahaan"]["extremes_df"].to_excel(w, sheet_name=safe_sheet_name("Banding Perusahaan"), index=False)

        if "Analisis Antar Tahun" in secs:
            for lbl, ana in [("YoY Daerah", bundle["ana_daerah"]), ("YoY Perusahaan", bundle["ana_perusahaan"])]:
                if ana and not ana["growth_df"].empty:
                    ana["growth_df"].to_excel(w, sheet_name=safe_sheet_name(lbl), index=False)

        if "Tabel Data" in secs:
            if not bundle["df_daerah"].empty:
                bundle["df_daerah"].to_excel(w, sheet_name=safe_sheet_name("Data Daerah"), index=False)
            if not bundle["df_perusahaan"].empty:
                bundle["df_perusahaan"].to_excel(w, sheet_name=safe_sheet_name("Data Perusahaan"), index=False)
            if bundle["df_daerah"].empty and bundle["df_perusahaan"].empty and not bundle["keu"].empty:
                bundle["keu"].to_excel(w, sheet_name=safe_sheet_name("Data Keuangan"), index=False)

        if "Kesimpulan" in secs or "Rekomendasi" in secs:
            rows = []
            if "Kesimpulan" in secs:
                rows.extend([{"Bagian": "Kesimpulan", "Isi": c.replace("**", "")} for c in bundle["conclusions"]])
            if "Rekomendasi" in secs:
                rows.extend([{"Bagian": "Rekomendasi", "Isi": r} for r in bundle["recommendations"]])
            pd.DataFrame(rows).to_excel(w, sheet_name=safe_sheet_name("Kesimpulan & Rekomendasi"), index=False)
    return buf.getvalue()


def laporan_csv_custom(bundle):
    frames = []
    if not bundle["df_daerah"].empty:
        d = bundle["df_daerah"].copy()
        d.insert(0, "Kategori_Objek", "Daerah")
        frames.append(d)
    if not bundle["df_perusahaan"].empty:
        p = bundle["df_perusahaan"].copy()
        p.insert(0, "Kategori_Objek", "Perusahaan")
        frames.append(p)
    if not frames:
        if not bundle["keu"].empty:
            frames.append(bundle["keu"])
        elif not bundle["pj"].empty:
            frames.append(bundle["pj"])
    if not frames:
        out = pd.DataFrame([{"Info": "Tidak ada data pada filter yang dipilih."}])
    else:
        out = pd.concat(frames, ignore_index=True)
    return out.to_csv(index=False).encode("utf-8-sig")


def laporan_docx_custom(bundle):
    import docx
    from docx.shared import Inches

    doc = docx.Document()
    doc.add_heading("RISKOVA AI - Laporan Analisis Kustom", level=0)
    doc.add_paragraph(
        f"Project: {bundle['project_name']}\n"
        f"Tanggal: {bundle['generated_at']}\n"
        f"Tahun: {', '.join(map(str, bundle['sel_years'])) or '-'}\n"
        f"Daerah: {', '.join(bundle['sel_daerah']) or '-'}\n"
        f"Perusahaan: {', '.join(bundle['sel_perusahaan']) or '-'}"
    )
    secs = set(bundle["sections"])

    def add_df_table(title, df_in, max_cols=7):
        doc.add_heading(title, level=2)
        if df_in is None or df_in.empty:
            doc.add_paragraph("Data tidak tersedia untuk filter yang dipilih.")
            return
        d = df_in.iloc[:, :max_cols].copy()
        t = doc.add_table(rows=1, cols=len(d.columns))
        t.style = "Table Grid"
        for i, c in enumerate(d.columns):
            t.rows[0].cells[i].text = str(c)
        for _, r in d.iterrows():
            row_cells = t.add_row().cells
            for i, c in enumerate(d.columns):
                val = r[c]
                if c == "Tahun" and ada(val):
                    row_cells[i].text = str(int(val))
                elif isinstance(val, (float, np.floating)) and abs(val) >= 1e6:
                    row_cells[i].text = rp(val)
                elif isinstance(val, (float, np.floating)):
                    row_cells[i].text = angka(val, 2)
                else:
                    row_cells[i].text = str(val)

    if "Ringkasan Eksekutif" in secs:
        doc.add_heading("Ringkasan Eksekutif", level=1)
        for line in bundle["exec_lines"]:
            doc.add_paragraph(line, style="List Bullet")

    if "Analisis Risiko" in secs and bundle["risiko"]:
        ri = pd.DataFrame([
            {"Tahun": r["Tahun"], "Skor": angka(r["Skor"], 1),
             "Tingkat": tingkat_risiko(r["Skor"], ss.batas), **r["Kategori"]}
            for r in bundle["risiko"]
        ])
        add_df_table("Analisis Risiko", ri)

    if "Analisis Keuangan" in secs:
        for t_title, t_df in extract_financial_report_tables(bundle):
            add_df_table(t_title, t_df)

    if "Analisis Perpajakan" in secs and not bundle["pj"].empty:
        add_df_table("Analisis Perpajakan", bundle["pj"])

    if "Analisis Perbandingan Daerah" in secs and bundle["ana_daerah"]:
        add_df_table("Perbandingan Daerah (Ekstrem)", bundle["ana_daerah"]["extremes_df"])

    if "Analisis Perbandingan Perusahaan" in secs and bundle["ana_perusahaan"]:
        add_df_table("Perbandingan Perusahaan (Ekstrem)", bundle["ana_perusahaan"]["extremes_df"])

    if "Analisis Antar Tahun" in secs:
        for lbl, ana in [("Pertumbuhan Antar Tahun - Daerah", bundle["ana_daerah"]),
                         ("Pertumbuhan Antar Tahun - Perusahaan", bundle["ana_perusahaan"])]:
            if ana and not ana["growth_df"].empty:
                add_df_table(lbl, ana["growth_df"])

    if "Tabel Data" in secs:
        if not bundle["df_daerah"].empty:
            add_df_table("Tabel Data Daerah", bundle["df_daerah"])
        if not bundle["df_perusahaan"].empty:
            add_df_table("Tabel Data Perusahaan", bundle["df_perusahaan"])
        if bundle["df_daerah"].empty and bundle["df_perusahaan"].empty and not bundle["keu"].empty:
            add_df_table("Tabel Data Keuangan", bundle["keu"])

    if "Grafik dan Visualisasi" in secs:
        charts = _make_report_chart_png(bundle)
        if charts:
            doc.add_heading("Grafik dan Visualisasi", level=1)
            for title, cbuf in charts:
                doc.add_paragraph(title)
                doc.add_picture(cbuf, width=Inches(6.0))

    if "Kesimpulan" in secs:
        doc.add_heading("Kesimpulan", level=1)
        for c in bundle["conclusions"]:
            doc.add_paragraph(c.replace("**", ""), style="List Bullet")

    if "Rekomendasi" in secs:
        doc.add_heading("Rekomendasi", level=1)
        for r in bundle["recommendations"]:
            doc.add_paragraph(r, style="List Bullet")

    doc.add_paragraph("\nCatatan: " + CATATAN_AI)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def template_excel(sektor):
    keu, pajak = contoh_data(sektor)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        keu.to_excel(w, sheet_name="Keuangan", index=False)
        pajak.to_excel(w, sheet_name="Pajak", index=False)
    return buf.getvalue()


# ==============================================================
#                 INISIALISASI STATE DARI DATABASE
# ==============================================================
init_db()
ss = st.session_state


def load_project_into_session(pid):
    proj = get_project(pid)
    if not proj:
        all_p = list_projects()
        if not all_p:
            pid = create_project("Project Utama RISKOVA", "Workspace default", "Pemerintahan")
            proj = get_project(pid)
        else:
            proj = all_p[0]
            pid = proj["id"]
    ss.active_project_id = pid
    save_setting_db("active_project_id", pid)
    ss.sektor_aktif = proj["sektor"] if proj["sektor"] in SEKTOR else SEKTOR[0]
    ss.proj_sektor = ss.sektor_aktif
    ss.proj_entity_name = proj["entity_name"] or ""
    ss.th_awal_val = int(proj["th_awal"] or 2022)
    ss.th_akhir_val = int(proj["th_akhir"] or 2024)
    try:
        ss.daftar_pajak_saved = json.loads(proj["daftar_pajak_json"]) or PAJAK_AWAL[ss.sektor_aktif]
    except Exception:
        ss.daftar_pajak_saved = PAJAK_AWAL[ss.sektor_aktif]
    try:
        ss.keu = pd.DataFrame(json.loads(proj["keu_json"]))
    except Exception:
        ss.keu, _ = contoh_data(ss.sektor_aktif)
    try:
        ss.pajak = pd.DataFrame(json.loads(proj["pajak_json"]))
    except Exception:
        _, ss.pajak = contoh_data(ss.sektor_aktif)
    ss.dokumen = proj["dokumen"] or ""
    ss.data_contoh = bool(proj["data_contoh"])
    ss.tarif = load_tarif_db(pid, ss.sektor_aktif, ss.daftar_pajak_saved, ss.th_awal_val)
    ss.tarif_ver = ss.get("tarif_ver", 0) + 1
    ss.portal = False

    # Muat percakapan terbaru dari project ini jika belum ada chat aktif dari project ini
    proj_chats = list_chat_sessions(project_id=pid)
    if proj_chats:
        ss.active_chat_id = proj_chats[0]["id"]
        ss.chat = [{"role": m["role"], "content": m["content"]} for m in get_chat_messages(ss.active_chat_id)]
    else:
        ss.active_chat_id = None
        ss.chat = []


if "siap" not in ss:
    ss.siap = True
    ss.bobot = load_setting_db("bobot", {"Keuangan": 35, "Kepatuhan": 28, "Operasional": 22, "Indikasi Fraud": 15})
    ss.batas = load_setting_db("batas", {"Sedang": 40, "Tinggi": 75, "Kritis": 90})
    ss.api_key = ""
    ss.model = load_setting_db("model", MODEL_GROQ[0])
    if ss.model not in MODEL_GROQ:
        ss.model = MODEL_GROQ[0]
    ss.pajak_tambahan = load_setting_db("pajak_tambahan", {s: [] for s in SEKTOR})
    saved_pid = load_setting_db("active_project_id")
    load_project_into_session(saved_pid)


def kunci_api():
    if ss.api_key:
        return ss.api_key
    try:
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.environ.get("GROQ_API_KEY", "")


# Tangani navigasi programatik sebelum widget sidebar di-render
if "nav_target" in ss:
    _t = ss.pop("nav_target")
    if _t == "Riwayat Chat":
        ss.lihat_riwayat = True
    else:
        ss.menu = _t
        ss.lihat_riwayat = False


# ==============================================================
#                           SIDEBAR
# ==============================================================
with st.sidebar:
    st.markdown(
        "<div class='rk-logo'><div style='font-size:30px'>🛡️</div>"
        "<div><div class='nm'>RISKOVA AI</div><div class='sb'>Risiko · Pajak · Keuangan</div></div></div>",
        unsafe_allow_html=True,
    )
    active_proj = get_project(ss.active_project_id)
    if active_proj:
        st.markdown(
            f"<div style='background:rgba(255,255,255,.1);padding:8px 11px;border-radius:10px;margin-bottom:10px'>"
            f"<div style='font-size:10.5px;color:#9BB1DC;text-transform:uppercase'>Project Aktif</div>"
            f"<div style='font-size:13.5px;font-weight:700;color:#fff'>{active_proj['name']}</div>"
            f"<div style='font-size:11px;color:#C4D5F5'>{active_proj['category']}</div></div>",
            unsafe_allow_html=True,
        )

    menu = st.radio("Menu", MENU, label_visibility="collapsed", key="menu",
                    on_change=lambda: ss.update(lihat_riwayat=False))

    # ---- Project (sebelum Riwayat Chat) ----
    st.markdown("<div class='rk-side-sec'>Project</div>", unsafe_allow_html=True)
    with st.expander("➕ Tambah Project"):
        np_nama = st.text_input("Nama project", key="side_np_nama", placeholder="Contoh: Analisis Riau 2024")
        np_kat = st.selectbox("Kategori", KATEGORI_PROJECT, key="side_np_kat")
        if st.button("Simpan Project", key="side_np_btn", width="stretch"):
            if np_nama.strip():
                pid_baru = create_project(np_nama.strip(), "", np_kat, ss.sektor_aktif)
                load_project_into_session(pid_baru)
                st.toast("Project baru dibuat dan diaktifkan.")
                st.rerun()
            else:
                st.warning("Isi nama project dulu.")
    for p in list_projects()[:5]:
        aktif = p["id"] == ss.active_project_id
        lbl = f"{'✅' if aktif else '📁'} {p['name'][:24]}{'...' if len(p['name']) > 24 else ''}"
        if st.button(lbl, key=f"side_pj_{p['id']}", width="stretch", disabled=aktif):
            load_project_into_session(p["id"])
            ss.active_chat_id = None
            ss.chat = []
            st.rerun()

    # ---- Riwayat Chat (paling bawah) ----

    st.markdown("<div class='rk-side-sec'>Riwayat Chat</div>", unsafe_allow_html=True)
    if st.button("✏️ Obrolan Baru", width="stretch", key="side_new_chat", type="primary"):
        ss.active_chat_id = None
        ss.chat = []
        ss.nav_target = "Chat AI"
        st.rerun()
    side_q = st.text_input("Cari chat", placeholder="Cari riwayat...", label_visibility="collapsed", key="side_chat_q")
    recent_chats = list_chat_sessions(search_query=side_q)[:6]
    if not recent_chats:
        st.caption("Belum ada riwayat percakapan.")
    for ch in recent_chats:
        lbl = f"💬 {ch['title'][:26]}{'...' if len(ch['title']) > 26 else ''}"
        if st.button(lbl, key=f"side_ch_{ch['id']}", width="stretch"):
            ss.active_chat_id = ch["id"]
            ss.chat = [{"role": m["role"], "content": m["content"]} for m in get_chat_messages(ch["id"])]
            if ch["project_id"] and ch["project_id"] != ss.active_project_id:
                load_project_into_session(ch["project_id"])
                ss.active_chat_id = ch["id"]
                ss.chat = [{"role": m["role"], "content": m["content"]} for m in get_chat_messages(ch["id"])]
            ss.nav_target = "Chat AI"
            st.rerun()
    if st.button("📂 Lihat Semua Riwayat", width="stretch", key="side_all_hist"):
        ss.nav_target = "Riwayat Chat"
        st.rerun()

page = "Riwayat Chat" if ss.get("lihat_riwayat") else menu

# ==============================================================
#                   PENGATURAN PANEL KANAN & HITUNG
# ==============================================================
WIDE_PAGES = {
    "Projects", "Riwayat Chat", "Perbandingan", "Laporan",
}
is_wide = page in WIDE_PAGES

if not is_wide:
    kiri, kanan = st.columns([3.1, 1.15], gap="medium")
else:
    kiri = st.container()
    kanan = None

if kanan is not None:
    with kanan:
        with kartu("atur", "Pengaturan Analisis"):
            sektor = st.selectbox(
                "1. Pilih sektor", SEKTOR,
                index=SEKTOR.index(ss.sektor_aktif), key="sektor_widget",
            )
            if sektor != ss.sektor_aktif:
                ss.sektor_aktif = sektor
                if ss.data_contoh:
                    ss.keu, ss.pajak = contoh_data(sektor)
                ss.tarif = load_tarif_db(ss.active_project_id, sektor, PAJAK_AWAL[sektor], ss.th_awal_val)
                ss.tarif_ver += 1
                save_project_workspace_state(
                    ss.active_project_id, sektor, ss.proj_entity_name,
                    ss.th_awal_val, ss.th_akhir_val, PAJAK_AWAL[sektor],
                    ss.keu, ss.pajak, ss.dokumen, ss.data_contoh,
                )
            pemda = sektor == "Pemerintah Daerah"
            st.markdown(pil("Mode: " + sektor, "Rendah" if pemda else "Sedang"), unsafe_allow_html=True)
            if pemda:
                nama = st.text_input(
                    "2. Nama daerah (ketik sendiri)",
                    value=ss.proj_entity_name or "Kabupaten Bengkalis",
                    placeholder="Ketik nama daerah", key="nama_pemda_w",
                )
            else:
                nama = st.text_input(
                    "2. Nama perusahaan (ketik sendiri)",
                    value="" if ss.proj_entity_name == "Kabupaten Bengkalis" else ss.proj_entity_name,
                    placeholder="Ketik nama perusahaan", key="nama_swasta_w",
                )
            pilihan = PAJAK_PILIHAN[sektor] + [
                p for p in ss.pajak_tambahan[sektor] if p not in PAJAK_PILIHAN[sektor]
            ]
            def_pajak = [p for p in ss.daftar_pajak_saved if p in pilihan] or PAJAK_AWAL[sektor]
            daftar_pajak = st.multiselect(
                "3. Jenis pajak (pilih atau ketik)", pilihan, default=def_pajak,
                accept_new_options=True, key=f"pajak_w_{sektor}_{ss.active_project_id}",
                placeholder="Ketik nama pajak lain, lalu Enter...",
            )
            changed_pt = False
            for p in daftar_pajak:
                if p not in pilihan:
                    ss.pajak_tambahan[sektor].append(p)
                    changed_pt = True
            if changed_pt:
                save_setting_db("pajak_tambahan", ss.pajak_tambahan)

            st.markdown("<div style='font-size:14px;margin-bottom:2px'>4. Periode</div>", unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            tahun_ini = dt.date.today().year
            th_awal = c1.number_input(
                "Tahun awal", 2000, tahun_ini + 5, int(ss.th_awal_val),
                key="th_awal_w", label_visibility="collapsed",
            )
            th_akhir = c2.number_input(
                "Tahun akhir", 2000, tahun_ini + 5, int(ss.th_akhir_val),
                key="th_akhir_w", label_visibility="collapsed",
            )
            periode_ok = th_akhir >= th_awal
            if not periode_ok:
                st.error("Tahun akhir tidak boleh lebih kecil dari tahun awal.")
            berkas = st.file_uploader(
                "Unggah data", type=["xlsx", "xls", "csv", "docx", "pdf"],
                accept_multiple_files=True, key="berkas_w",
                help="Excel/CSV dibaca langsung. Word/PDF dibaca teksnya dan disimpan ke project.",
            )
            tahun_portal = {}
            _portal = [
                f for f in (berkas or [])
                if f.name.lower().endswith((".xls", ".xlsx")) and baca_portal_apbd(f.getvalue()) is not None
            ]
            if _portal:
                st.caption("File dari **Portal APBD** tidak memuat tahun. Pilih tahun untuk tiap file:")
                for i, f in enumerate(_portal):
                    tahun_portal[f.name] = st.number_input(
                        f.name, 2000, tahun_ini + 5, min(int(th_awal) + i, tahun_ini + 5),
                        key=f"th_portal_{f.name}",
                    )
                if len(set(tahun_portal.values())) < len(_portal):
                    st.error("Ada file dengan tahun yang sama. Tiap file harus beda tahun.")
            st.caption("5. Tarif & golongan diisi di menu **Analisis Pajak**.")
            if st.button("Analisis & Simpan", width="stretch", key="btn_analisis"):
                if not periode_ok:
                    st.toast("Perbaiki periode terlebih dahulu.")
                else:
                    ss.proj_entity_name = nama
                    ss.th_awal_val = int(th_awal)
                    ss.th_akhir_val = int(th_akhir)
                    ss.daftar_pajak_saved = list(daftar_pajak)
                    if berkas:
                        k_baru, p_baru, teks, pesan = baca_unggahan(berkas, tahun_portal)
                        ss.portal = bool(_portal) and k_baru is not None
                        if ss.portal:
                            pesan.append(
                                "Data Portal APBD terbaca. Portal hanya memuat **total Pajak Daerah**."
                            )
                        if k_baru is not None:
                            ss.keu, ss.data_contoh = k_baru, False
                            if p_baru is None:
                                ss.pajak = pd.DataFrame(columns=KOLOM_PAJAK)
                        if p_baru is not None:
                            ss.pajak, ss.data_contoh = p_baru, False
                        if teks:
                            ss.dokumen = teks
                        # Simpan juga ke tabel terstruktur datasets pada project aktif
                        for f in berkas:
                            save_dataset_record(
                                ss.active_project_id,
                                nama or sektor,
                                "daerah" if pemda else "perusahaan",
                                "APBD / Keuangan Daerah" if pemda else "Laporan Keuangan Perusahaan",
                                int(tahun_portal.get(f.name, th_akhir)),
                                f.name,
                                f.name.rsplit(".", 1)[-1].lower(),
                                k_baru.to_dict(orient="records") if k_baru is not None else [],
                                teks[:4000] if teks else "",
                            )
                        for m in pesan:
                            st.warning(m)
                    save_project_workspace_state(
                        ss.active_project_id, sektor, nama, th_awal, th_akhir,
                        daftar_pajak, ss.keu, ss.pajak, ss.dokumen, ss.data_contoh,
                    )
                    st.toast("Analisis diperbarui dan tersimpan ke database.")
else:
    sektor = ss.sektor_aktif
    pemda = sektor == "Pemerintah Daerah"
    nama = ss.proj_entity_name
    daftar_pajak = ss.daftar_pajak_saved or PAJAK_AWAL[sektor]
    th_awal = ss.th_awal_val
    th_akhir = ss.th_akhir_val

# ---------- PANEL KANAN: BANDINGKAN CEPAT (sederhana) ----------
if kanan is not None:
    with kanan:
        with kartu("bandingcepat", "Bandingkan Cepat", "Pilih beberapa daerah/perusahaan dan tahun"):
            bc_jenis = st.radio("Bandingkan", ["Daerah", "Perusahaan"], horizontal=True, key="bc_jenis")
            bc_type = "daerah" if bc_jenis == "Daerah" else "perusahaan"
            bc_df = build_comparison_dataframe(ss.active_project_id, bc_type)
            if bc_df.empty:
                st.caption(f"Belum ada data {bc_jenis.lower()} di project ini. "
                           f"Tambahkan di menu **Perbandingan**, atau coba data contoh.")
                if st.button("Pakai data contoh", key="bc_contoh", width="stretch"):
                    load_sample_comparison(ss.active_project_id, bc_type)
                    st.rerun()
            else:
                bc_nama_all = list(dict.fromkeys(bc_df["Entitas"]))
                bc_th_all = sorted(int(t) for t in bc_df["Tahun"].unique())
                bc_nama = st.multiselect(f"Pilih {bc_jenis.lower()}", bc_nama_all,
                                         default=bc_nama_all[:3], key=f"bc_nama_{bc_type}")
                bc_th = st.multiselect("Pilih tahun", bc_th_all, default=bc_th_all, key=f"bc_th_{bc_type}")
                daftar_ind = INDIKATOR_DAERAH if bc_type == "daerah" else INDIKATOR_PERUSAHAAN
                bc_opsi = [i for i in daftar_ind if i in bc_df.columns and bc_df[i].notna().any()]
                if not bc_nama or not bc_th or not bc_opsi:
                    st.caption("Pilih minimal satu nama dan satu tahun.")
                else:
                    bc_ind = st.selectbox("Yang dibandingkan", bc_opsi, key=f"bc_ind_{bc_type}")
                    sub = bc_df[bc_df["Entitas"].isin(bc_nama) & bc_df["Tahun"].isin(bc_th)]
                    tabel = sub.pivot_table(index="Entitas", columns="Tahun", values=bc_ind, aggfunc="last")
                    tabel = tabel.reindex(index=[n for n in bc_nama if n in tabel.index])
                    tabel = tabel[[t for t in sorted(bc_th) if t in tabel.columns]]
                    if tabel.empty:
                        st.caption("Data untuk pilihan ini belum ada.")
                    else:
                        tampil = tabel.apply(lambda col: col.map(lambda v: format_nilai_indikator(bc_ind, v)))
                        tampil.columns = [str(c) for c in tampil.columns]
                        st.dataframe(tampil.reset_index(), hide_index=True, width="stretch")
                        rupiah_ind = bc_ind not in INDIKATOR_RASIO_ONLY
                        fig = go.Figure()
                        for i, th in enumerate(tabel.columns):
                            nilai = tabel[th] / 1e9 if rupiah_ind else tabel[th]
                            fig.add_bar(x=list(tabel.index), y=list(nilai), name=str(th),
                                        marker_color=PALET_GRAFIK[i % len(PALET_GRAFIK)])
                        tata(fig, 250)
                        fig.update_layout(barmode="group")
                        if rupiah_ind:
                            fig.update_yaxes(title_text="Rp miliar", tickformat=",.0f")
                        gambar(fig, f"bc_chart_{bc_type}")
                        th_akhir_bc = tabel.columns[-1]
                        kol = tabel[th_akhir_bc].dropna()
                        if not kol.empty:
                            st.caption(f"Tahun {th_akhir_bc}: tertinggi **{kol.idxmax()}** "
                                       f"({format_nilai_indikator(bc_ind, kol.max())}), terendah "
                                       f"**{kol.idxmin()}** ({format_nilai_indikator(bc_ind, kol.min())}).")

# Samakan tabel tarif dengan jenis pajak yang dipilih
_punya = set(ss.tarif["Jenis_Pajak"].astype(str).str.strip().str.lower())
_baru = [p for p in daftar_pajak if p.strip().lower() not in _punya]
if _baru:
    ss.tarif = pd.concat([ss.tarif, tarif_kosong(_baru, th_awal)], ignore_index=True)
    ss.tarif_ver += 1


# -------------------------- HITUNG ANALISIS UTAMA --------------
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
    if ss.portal and "pajak daerah" not in pilih:
        pilih.append("pajak daerah")
    pajak = pajak[
        (pajak["Tahun"] >= th_awal)
        & (pajak["Tahun"] <= th_akhir)
        & pajak["Jenis_Pajak"].astype(str).str.strip().str.lower().isin(pilih)
    ].reset_index(drop=True)

    rasio = hitung_rasio(keu, sektor) if not keu.empty else pd.DataFrame(columns=["Tahun"])
    pj = hitung_pajak(pajak, ss.tarif)
    risiko = [r for r in (hitung_risiko_tahun(t, keu, rasio, pj, sektor, ss.bobot) for t in keu["Tahun"]) if r]

    tarif_pilih = ss.tarif[ss.tarif["Jenis_Pajak"].astype(str).str.strip().str.lower().isin(pilih)]
    tarif_kosong_ = bool(pd.to_numeric(tarif_pilih["Tarif_Persen"], errors="coerce").isna().any()) or tarif_pilih.empty
    lewat = tarif_pilih[
        pd.to_numeric(tarif_pilih["Tarif_Persen"], errors="coerce")
        > pd.to_numeric(tarif_pilih["Batas_Maks_Persen"], errors="coerce")
    ]
    for _, r in lewat.iterrows():
        catatan.append((
            "warning",
            f"Tarif {r['Jenis_Pajak']} ({angka(r['Tarif_Persen'])}%) melewati batas maksimum ({angka(r['Batas_Maks_Persen'])}%).",
        ))

    kol_utama, label_utama = ("Total_Pendapatan", "Total pendapatan") if pemda else ("Penjualan", "Penjualan")
    nilai_utama = keu[kol_utama].iloc[-1] if not keu.empty else np.nan
    prediksi = buat_prediksi(keu["Tahun"], keu[kol_utama], 1) if not keu.empty else None

    kepatuhan = np.nan
    if not pj.empty:
        pa = pj[pj["Tahun"] == pj["Tahun"].max()]
        if {"WP_Terdaftar", "WP_Patuh"} <= set(pa.columns):
            kepatuhan = bagi(
                pd.to_numeric(pa["WP_Patuh"], errors="coerce").sum(),
                pd.to_numeric(pa["WP_Terdaftar"], errors="coerce").sum(),
            ) * 100
        if not ada(kepatuhan) and pa["Pajak_Terhitung"].notna().any():
            kepatuhan = min(100, bagi(
                pa.loc[pa["Pajak_Terhitung"].notna(), "Realisasi"].sum(),
                pa["Pajak_Terhitung"].sum(),
            ) * 100)

    h = dict(
        sektor=sektor, nama=nama, th_awal=int(th_awal), th_akhir=int(th_akhir), daftar_pajak=daftar_pajak,
        keu=keu, pajak=pajak, rasio=rasio, pj=pj, risiko=risiko, catatan=catatan,
        tarif_kosong=tarif_kosong_, label_utama=label_utama, kol_utama=kol_utama,
        nilai_utama=nilai_utama, prediksi=prediksi, kepatuhan=kepatuhan,
    )
    h["rekomendasi"] = buat_rekomendasi(h)
    if risiko:
        s = risiko[-1]["Skor"]
        h["kesimpulan"] = (
            f"Tingkat risiko {nama or sektor} tahun {risiko[-1]['Tahun']} adalah {pct(s)} "
            f"({tingkat_risiko(s, ss.batas)}). Penyumbang terbesar: "
            f"{max((v, c) for c, v in risiko[-1]['Kategori'].items() if v is not None)[1].lower()}."
        )
    else:
        h["kesimpulan"] = "Data belum cukup untuk menarik kesimpulan."
    return h


H = analisis()
akhir = H["risiko"][-1] if H["risiko"] else None
skor_akhir = akhir["Skor"] if akhir else np.nan
tingkat_akhir = tingkat_risiko(skor_akhir, ss.batas)


# ----------------------- BAGIAN BERSAMA ------------------------
def kepala():
    a, b = st.columns([4, 1.8])
    proj = get_project(ss.active_project_id)
    proj_lbl = f"<span class='rk-proj-badge'>📁 {proj['name']}</span> &nbsp;" if proj else ""
    a.markdown(
        f"{proj_lbl}<span class='rk-tag'>Data yang tepat, keputusan yang lebih baik</span>",
        unsafe_allow_html=True,
    )
    n = len(H["catatan"]) + (1 if H["tarif_kosong"] else 0)
    b.markdown(f"<div class='rk-user'>🔔 {n} &nbsp;·&nbsp; 👤 Pengguna</div>", unsafe_allow_html=True)
    if ss.data_contoh and menu in ("Dashboard", "Analisis Risiko", "Analisis Pajak", "Analisis Keuangan"):
        st.info(
            "Yang tampil pada analisis tunggal saat ini adalah **data contoh** (ilustrasi). "
            "Unggah data Anda di panel kanan, lalu klik **Analisis & Simpan**."
        )


def peringatan():
    for jenis, m in H["catatan"]:
        (st.error if jenis == "error" else st.warning)(m)
    if H["tarif_kosong"]:
        st.warning("Tarif pajak belum diisi. Isi tarif di menu **Analisis Pajak** agar pajak bisa dihitung.")


def render_filter_bar(key_prefix, allow_entity_type=True):
    """Komponen filter gabungan yang dapat digunakan kembali di seluruh halaman analisis."""
    all_projs = list_projects()
    proj_names = {p["id"]: p["name"] for p in all_projs}
    with st.expander("🔍 Filter & Pencarian Terintegrasi", expanded=False):
        c1, c2, c3, c4 = st.columns(4)
        sel_proj_id = c1.selectbox(
            "Nama Project", [p["id"] for p in all_projs],
            index=[p["id"] for p in all_projs].index(ss.active_project_id)
            if ss.active_project_id in proj_names else 0,
            format_func=lambda pid: proj_names.get(pid, pid),
            key=f"{key_prefix}_f_proj",
        )
        if sel_proj_id != ss.active_project_id:
            load_project_into_session(sel_proj_id)
            st.rerun()

        d_ents = [e["name"] for e in list_entities(ss.active_project_id, "daerah")]
        p_ents = [e["name"] for e in list_entities(ss.active_project_id, "perusahaan")]
        sel_daerah = c2.multiselect("Daerah", d_ents, default=d_ents, key=f"{key_prefix}_f_daerah")
        sel_perusahaan = c3.multiselect("Perusahaan", p_ents, default=p_ents, key=f"{key_prefix}_f_perush")
        sel_source = c4.selectbox(
            "Sumber Data", ["Semua", "manual", "excel", "csv", "portal_apbd", "pdf", "docx", "contoh"],
            key=f"{key_prefix}_f_src",
        )
        c5, c6, c7 = st.columns(3)
        yr_start = c5.number_input("Tahun Awal", 2000, 2035, int(th_awal), key=f"{key_prefix}_f_y1")
        yr_end = c6.number_input("Tahun Akhir", 2000, 2035, int(th_akhir), key=f"{key_prefix}_f_y2")
        ind_search = c7.text_input("Cari Indikator / Kata Kunci", placeholder="Contoh: PAD, ROA, Laba...", key=f"{key_prefix}_f_kw")
    return dict(
        project_id=sel_proj_id, daerah=sel_daerah, perusahaan=sel_perusahaan,
        source=sel_source, yr_start=int(yr_start), yr_end=int(yr_end), keyword=ind_search.strip().lower(),
    )


def kartu_risiko(key):
    with kartu(f"risiko_{key}", "Analisis Risiko"):
        if not akhir:
            st.write("Data belum tersedia.")
            return
        a, b, c = st.columns([1.1, 1.2, 1.7])
        with a:
            gambar(grafik_gauge(skor_akhir, ss.batas), f"gauge_{key}")
            st.markdown(
                f"<div class='rk-center'><div class='rk-big'>{pct(skor_akhir)}</div>"
                f"{pil(tingkat_akhir)}</div>",
                unsafe_allow_html=True,
            )
        with b:
            st.markdown(
                "<div class='rk-sub' style='font-weight:700;margin-top:18px'>Rincian risiko (skor)</div>",
                unsafe_allow_html=True,
            )
            for kat in KATEGORI_RISIKO:
                s = akhir["Kategori"][kat]
                st.markdown(
                    f"<div class='rk-row'><span>{kat}</span><b>{angka(s, 1) if s is not None else '–'}</b></div>",
                    unsafe_allow_html=True,
                )
            st.caption("Bobot: " + " · ".join(f"{k} {v}%" for k, v in ss.bobot.items()))
        with c:
            st.markdown(
                f"<div class='rk-sub rk-center' style='font-weight:700'>Tren risiko {len(H['risiko'])} tahun</div>",
                unsafe_allow_html=True,
            )
            fig = grafik_garis(
                [r["Tahun"] for r in H["risiko"]], [r["Skor"] for r in H["risiko"]],
                "Skor risiko", "%", tinggi=200,
            )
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
        "Tarif": [
            pct(v, 2) if ada(v) else ("[% dari Perda]" if pemda else "[% dari aturan]")
            for v in pd.to_numeric(t["Tarif_Persen"], errors="coerce").values
        ],
    })


# ==============================================================
#                           HALAMAN
# ==============================================================
def hal_dashboard():
    tanya = next((m["content"] for m in reversed(ss.chat) if m["role"] == "user"), None)
    st.markdown(
        "<div class='rk-bubble'>" + (
            tanya or
            f"Tampilkan analisis risiko dan pajak untuk {'sektor pemerintahan' if pemda else 'perusahaan'} "
            "dengan data terbaru, serta rekomendasi strategisnya."
        ) + "</div>",
        unsafe_allow_html=True,
    )
    if tanya:
        with kartu("jawab", "Jawaban RISKOVA AI"):
            st.markdown(ss.chat[-1]["content"])

    # Ringkasan cepat ekosistem project (Multi-Daerah, Multi-Perusahaan, Chat)
    st_p = project_stats(ss.active_project_id)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Dataset Tersimpan", st_p["datasets"])
    m2.metric("Daerah / Perusahaan", st_p["entities"])
    m3.metric("Riwayat Chat", st_p["chats"])
    m4.metric("Analisis Tersimpan", st_p["analyses"])

    kartu_risiko("beranda")
    a, b = st.columns(2)
    with a:
        with kartu("pajak_bar", "Realisasi Penerimaan Pajak" if pemda else "Realisasi Pembayaran Pajak"):
            if H["pj"].empty:
                st.write("Data pajak belum tersedia.")
            else:
                tot = H["pj"].groupby("Tahun")["Realisasi"].sum()
                gambar(
                    grafik_batang(
                        tot.index, {"Realisasi": tot.values}, 300,
                        teks=[rp(v).replace("Rp", "") for v in tot.values],
                    ),
                    "bar_beranda",
                )
    with b:
        with kartu("tarif_lihat", "Modul Tarif & Golongan " + ("Pajak Daerah" if pemda else "Pajak")):
            st.dataframe(tabel_tarif_tampil(), hide_index=True, width="stretch")
            st.caption("Tarif bisa diedit per daerah di menu **Analisis Pajak**, lengkap dengan sumber aturan dan tanggal berlaku.")
    kartu_rekomendasi("beranda")
    kolom_input("beranda", H)


def hal_chat():
    proj = get_project(ss.active_project_id)
    c_top1, c_top2, c_top3 = st.columns([3, 1.5, 1])
    cur_sess = next((s for s in list_chat_sessions() if s["id"] == ss.active_chat_id), None)
    chat_title = cur_sess["title"] if cur_sess else "Percakapan Baru"
    c_top1.markdown(f"### 💬 {chat_title}")
    c_top2.caption(f"Project: **{proj['name'] if proj else '-'}**")
    if c_top3.button("➕ Chat Baru", key="btn_chat_baru", width="stretch"):
        ss.active_chat_id = None
        ss.chat = []
        st.rerun()

    if cur_sess:
        with st.expander("Kelola Percakapan Ini (Ubah Nama / Kaitkan Project)"):
            f1, f2, f3 = st.columns([2, 2, 1])
            new_t = f1.text_input("Judul percakapan", value=cur_sess["title"], key="ed_chat_title")
            all_p = list_projects()
            p_ids = [p["id"] for p in all_p]
            p_map = {p["id"]: p["name"] for p in all_p}
            cur_idx = p_ids.index(cur_sess["project_id"]) if cur_sess["project_id"] in p_ids else 0
            new_pid = f2.selectbox("Kaitkan ke Project", p_ids, index=cur_idx, format_func=lambda x: p_map[x], key="ed_chat_pid")
            if f3.button("Simpan", key="btn_save_chat_meta", width="stretch"):
                rename_chat_session(cur_sess["id"], new_t)
                reassign_chat_project(cur_sess["id"], new_pid)
                st.toast("Pengaturan percakapan disimpan.")
                st.rerun()

    with kartu("chat", "Chat AI", "Semua percakapan tersimpan otomatis ke database. AI hanya memakai angka hasil sistem."):
        if not ss.chat:
            st.markdown("**Contoh pertanyaan:**")
            contoh = (
                [
                    "Bandingkan realisasi PAD dan target selama tiga tahun.",
                    "Apa arti rasio kemandirian daerah ini?",
                    "Bandingkan kinerja daerah yang tersimpan dalam project ini.",
                ] if pemda else [
                    "Bagaimana kesehatan keuangan perusahaan ini?",
                    "Apa arti debt to equity perusahaan ini?",
                    "Buat rekomendasi untuk menekan risiko yang ditemukan.",
                ]
            )
            for i, c in enumerate(contoh):
                if st.button(c, key=f"contoh_{i}"):
                    kirim_pertanyaan(c, H)
        for m in ss.chat:
            with st.chat_message(m["role"], avatar="👤" if m["role"] == "user" else "🛡️"):
                st.markdown(m["content"])
    kolom_input("chat", H)
    if ss.chat and ss.active_chat_id:
        if st.button("🗑️ Hapus percakapan ini", key="hapus_chat"):
            delete_chat_session(ss.active_chat_id)
            ss.active_chat_id = None
            ss.chat = []
            st.toast("Percakapan dihapus.")
            st.rerun()


def hal_riwayat_chat():
    with kartu("rch_head", "Riwayat Chat", "Cari, kelompokkan, ubah nama, kaitkan dengan project, atau lanjutkan percakapan lama."):
        c1, c2, c3 = st.columns([2.2, 1.5, 1])
        q = c1.text_input("🔍 Cari riwayat chat (judul atau isi pesan)", placeholder="Ketik kata kunci...", key="rch_search")
        all_p = list_projects()
        p_opts = ["__ALL__"] + [p["id"] for p in all_p]
        p_map = {"__ALL__": "Semua Project", **{p["id"]: p["name"] for p in all_p}}
        f_pid = c2.selectbox("Filter Project", p_opts, format_func=lambda x: p_map[x], key="rch_proj")
        if c3.button("➕ Mulai Chat Baru", width="stretch", key="rch_new"):
            ss.active_chat_id = None
            ss.chat = []
            ss.nav_target = "Chat AI"
            st.rerun()

    sessions = list_chat_sessions(project_id=None if f_pid == "__ALL__" else f_pid, search_query=q)
    if not sessions:
        st.info("Tidak ditemukan riwayat percakapan yang sesuai.")
        return

    grouped = group_chats_by_date(sessions)
    for grp_name, items in grouped.items():
        if not items:
            continue
        st.markdown(f"#### 📅 {grp_name} ({len(items)})")
        for s in items:
            with st.container(border=True):
                top_l, top_r = st.columns([3.5, 1.5])
                proj_lbl = s.get("project_name") or "Tanpa Project"
                top_l.markdown(f"**💬 {s['title']}**")
                top_l.caption(f"📁 {proj_lbl} · {s['msg_count']} pesan · Diperbarui: {s['updated_at']}")
                if s.get("last_msg"):
                    snippet = s["last_msg"][:160].replace("\n", " ")
                    top_l.markdown(f"<span style='font-size:12.5px;color:{ABU}'>{snippet}...</span>", unsafe_allow_html=True)

                b1, b2 = top_r.columns(2)
                if b1.button("Buka", key=f"open_ch_{s['id']}", width="stretch"):
                    if s["project_id"] and s["project_id"] != ss.active_project_id:
                        load_project_into_session(s["project_id"])
                    ss.active_chat_id = s["id"]
                    ss.chat = [{"role": m["role"], "content": m["content"]} for m in get_chat_messages(s["id"])]
                    ss.nav_target = "Chat AI"
                    st.rerun()
                if b2.button("Hapus", key=f"del_ch_{s['id']}", width="stretch"):
                    delete_chat_session(s["id"])
                    if ss.active_chat_id == s["id"]:
                        ss.active_chat_id = None
                        ss.chat = []
                    st.toast("Chat berhasil dihapus.")
                    st.rerun()

                with st.expander("Ubah Nama / Pindah Project"):
                    e1, e2, e3 = st.columns([2, 2, 1])
                    nt = e1.text_input("Nama baru", value=s["title"], key=f"rn_ch_{s['id']}")
                    p_ids = [p["id"] for p in all_p]
                    p_idx = p_ids.index(s["project_id"]) if s["project_id"] in p_ids else 0
                    npid = e2.selectbox("Project", p_ids, index=p_idx, format_func=lambda x: p_map[x], key=f"mv_ch_{s['id']}")
                    if e3.button("Simpan", key=f"sv_ch_{s['id']}", width="stretch"):
                        rename_chat_session(s["id"], nt)
                        reassign_chat_project(s["id"], npid)
                        st.toast("Riwayat chat diperbarui.")
                        st.rerun()


def hal_projects():
    with kartu("proj_top", "Manajemen Project", "Setiap project memiliki ruang kerja terisolasi untuk data, dokumen, perbandingan, analisis, dan chat AI."):
        c1, c2, c3 = st.columns([2, 1.5, 1])
        q_proj = c1.text_input("🔍 Cari project", placeholder="Cari nama atau deskripsi...", key="proj_search")
        f_kat = c2.selectbox("Kategori", ["Semua"] + KATEGORI_PROJECT, key="proj_kat_f")
        show_new = c3.toggle("➕ Buat Project Baru", key="proj_new_toggle")

        if show_new:
            with st.form("form_new_project", clear_on_submit=True):
                n1, n2, n3 = st.columns([2, 1.2, 1.2])
                p_name = n1.text_input("Nama Project *", placeholder="Contoh: Analisis Fiskal Riau 2024")
                p_kat = n2.selectbox("Kategori Project", KATEGORI_PROJECT, key="np_kat")
                p_sek = n3.selectbox("Sektor Default", SEKTOR, key="np_sek")
                p_desc = st.text_area("Deskripsi Project", placeholder="Tujuan, ruang lingkup wilayah/perusahaan, dan periode analisis...", height=70)
                if st.form_submit_button("Buat Project"):
                    if not p_name.strip():
                        st.error("Nama project wajib diisi.")
                    else:
                        new_pid = create_project(p_name, p_desc, p_kat, p_sek)
                        load_project_into_session(new_pid)
                        st.toast(f"Project '{p_name}' berhasil dibuat dan diaktifkan.")
                        st.rerun()

    projects = list_projects()
    if q_proj.strip():
        ql = q_proj.strip().lower()
        projects = [p for p in projects if ql in p["name"].lower() or ql in (p["description"] or "").lower()]
    if f_kat != "Semua":
        projects = [p for p in projects if p["category"] == f_kat]

    # Tampilkan daftar project dalam bentuk CARD grid (2 kolom)
    if not projects:
        st.info("Belum ada project yang cocok dengan pencarian.")
    else:
        cols = st.columns(2, gap="medium")
        for idx, p in enumerate(projects):
            stats = project_stats(p["id"])
            is_act = p["id"] == ss.active_project_id
            with cols[idx % 2]:
                with st.container(border=True):
                    hd1, hd2 = st.columns([3, 1.2])
                    hd1.markdown(f"#### {'✅ ' if is_act else '📁 '}{p['name']}")
                    hd2.markdown(pil(p["category"], "Rendah" if is_act else "Sedang"), unsafe_allow_html=True)
                    st.caption(p["description"] or "Tidak ada deskripsi.")
                    st.markdown(
                        f"<div style='font-size:12.5px;color:{ABU};margin-bottom:8px'>"
                        f"📊 Data: <b>{stats['datasets']}</b> · 🏢 Objek: <b>{stats['entities']}</b> · "
                        f"💬 Chat: <b>{stats['chats']}</b> · 🧠 Analisis: <b>{stats['analyses']}</b><br>"
                        f"Diperbarui: {p['updated_at']}</div>",
                        unsafe_allow_html=True,
                    )
                    b1, b2, b3 = st.columns(3)
                    if b1.button("Buka Workspace" if not is_act else "Workspace Aktif", key=f"act_p_{p['id']}", width="stretch"):
                        load_project_into_session(p["id"])
                        st.toast(f"Project '{p['name']}' dibuka.")
                        st.rerun()
                    if b2.button("Edit", key=f"ed_btn_p_{p['id']}", width="stretch"):
                        ss[f"edit_proj_{p['id']}"] = not ss.get(f"edit_proj_{p['id']}", False)
                    if b3.button("Hapus", key=f"del_btn_p_{p['id']}", width="stretch"):
                        ss[f"confirm_del_p_{p['id']}"] = True

                    if ss.get(f"edit_proj_{p['id']}", False):
                        with st.form(f"f_ed_p_{p['id']}"):
                            en = st.text_input("Nama Project", value=p["name"])
                            ec = st.selectbox(
                                "Kategori", KATEGORI_PROJECT,
                                index=KATEGORI_PROJECT.index(p["category"]) if p["category"] in KATEGORI_PROJECT else 0,
                            )
                            ed = st.text_area("Deskripsi", value=p["description"] or "", height=65)
                            if st.form_submit_button("Simpan Perubahan"):
                                update_project_meta(p["id"], en, ed, ec)
                                ss[f"edit_proj_{p['id']}"] = False
                                st.toast("Project berhasil diperbarui.")
                                st.rerun()

                    if ss.get(f"confirm_del_p_{p['id']}", False):
                        if len(list_projects()) <= 1:
                            st.warning("Minimal harus ada 1 project aktif.")
                            ss[f"confirm_del_p_{p['id']}"] = False
                        else:
                            st.warning(f"Yakin menghapus project **{p['name']}** beserta seluruh data, chat, dan analisisnya?")
                            y1, y2 = st.columns(2)
                            if y1.button("Ya, Hapus Permanen", key=f"yes_del_p_{p['id']}", width="stretch"):
                                delete_project(p["id"])
                                ss[f"confirm_del_p_{p['id']}"] = False
                                if ss.active_project_id == p["id"]:
                                    load_project_into_session(None)
                                st.toast("Project dihapus.")
                                st.rerun()
                            if y2.button("Batal", key=f"no_del_p_{p['id']}", width="stretch"):
                                ss[f"confirm_del_p_{p['id']}"] = False
                                st.rerun()

    # Workspace Detail untuk Project Aktif
    act_p = get_project(ss.active_project_id)
    if act_p:
        st.markdown("---")
        with kartu("proj_ws", f"📂 Workspace Project Aktif: {act_p['name']}", f"Kategori: {act_p['category']} · Ruang kerja terisolasi"):
            t1, t2, t3, t4 = st.tabs([
                "📄 Data & Dokumen",
                "🏢 Daerah & Perusahaan",
                "💬 Riwayat Chat Project",
                "📊 Hasil Analisis Tersimpan",
            ])
            with t1:
                ds = list_datasets(act_p["id"])
                if not ds:
                    st.info("Belum ada dokumen/dataset tersimpan di project ini. Tambahkan di menu **Data & Grafik** atau unggah di bawah.")
                else:
                    df_ds = pd.DataFrame([
                        {
                            "Objek": d["entity_name"], "Kategori": d["entity_type"],
                            "Jenis Data": d["data_type"], "Tahun": d["year"],
                            "Sumber Dokumen": d["source_doc"], "Tanggal Upload": d["uploaded_at"],
                        }
                        for d in ds
                    ])
                    st.dataframe(df_ds, hide_index=True, width="stretch")

                with st.expander("➕ Tambah Dokumen / Data Cepat ke Project Ini"):
                    q_up = st.file_uploader("Unggah Excel / CSV / PDF / DOCX", type=["xlsx", "xls", "csv", "pdf", "docx"], key="proj_quick_up")
                    c_q1, c_q2, c_q3 = st.columns(3)
                    q_ent = c_q1.text_input("Nama Daerah / Perusahaan", value=act_p["entity_name"] or "", key="proj_q_ent")
                    q_type = c_q2.selectbox("Tipe Objek", ["daerah", "perusahaan"], key="proj_q_type")
                    q_yr = c_q3.number_input("Tahun Data", 2000, 2035, 2024, key="proj_q_yr")
                    q_dt = st.selectbox("Jenis Data", JENIS_DATA_PILIHAN, key="proj_q_dt")
                    if st.button("Simpan ke Project", key="proj_q_save"):
                        if q_up is None or not q_ent.strip():
                            st.error("Pilih file dan isi nama daerah/perusahaan.")
                        else:
                            try:
                                pay, rtxt, stype = parse_file_for_entity_year(q_up, q_type, int(q_yr))
                                save_dataset_record(act_p["id"], q_ent, q_type, q_dt, int(q_yr), q_up.name, stype, pay, rtxt)
                                st.toast("Dokumen berhasil disimpan ke project.")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Gagal membaca file: {e}")

            with t2:
                ents = list_entities(act_p["id"])
                if not ents:
                    st.info("Belum ada entitas perbandingan di project ini. Tambahkan lewat menu **Perbandingan**.")
                else:
                    for e in ents:
                        yrs = list_entity_years(e["id"])
                        st.markdown(f"- **{e['name']}** ({e['entity_type'].title()}) — Tahun: {', '.join(str(y['year']) for y in yrs) or 'belum ada'}")
                nav1, nav2 = st.columns(2)
                if nav1.button("Buka Perbandingan Daerah", key="ws_go_daerah", width="stretch"):
                    ss.cmp_jenis = "Daerah"; ss.nav_target = "Perbandingan"
                    st.rerun()
                if nav2.button("Buka Perbandingan Perusahaan", key="ws_go_perush", width="stretch"):
                    ss.cmp_jenis = "Perusahaan"; ss.nav_target = "Perbandingan"
                    st.rerun()

            with t3:
                p_chats = list_chat_sessions(project_id=act_p["id"])
                if not p_chats:
                    st.info("Belum ada percakapan AI pada project ini.")
                for ch in p_chats:
                    cc1, cc2 = st.columns([4, 1])
                    cc1.markdown(f"💬 **{ch['title']}** ({ch['msg_count']} pesan · {ch['updated_at']})")
                    if cc2.button("Lanjutkan", key=f"ws_ch_{ch['id']}", width="stretch"):
                        ss.active_chat_id = ch["id"]
                        ss.chat = [{"role": m["role"], "content": m["content"]} for m in get_chat_messages(ch["id"])]
                        ss.nav_target = "Chat AI"
                        st.rerun()
                if st.button("💬 Mulai Chat Baru di Project Ini", key="ws_new_chat"):
                    ss.active_chat_id = None
                    ss.chat = []
                    ss.nav_target = "Chat AI"
                    st.rerun()

            with t4:
                snaps = list_analysis_snapshots(act_p["id"])
                if not snaps:
                    st.info("Belum ada hasil analisis tersimpan. Simpan hasil dari halaman perbandingan atau risiko.")
                for sn in snaps:
                    with st.expander(f"📊 {sn['title']} ({sn['analysis_type']}) · {sn['created_at']}"):
                        try:
                            res = json.loads(sn["result_json"])
                            for line in res.get("conclusions", [])[:5]:
                                st.markdown(f"- {line}")
                            if res.get("recommendations"):
                                st.markdown("**Rekomendasi:**")
                                for rec in res["recommendations"][:4]:
                                    st.markdown(f"- {rec}")
                        except Exception:
                            st.write(sn["result_json"][:500])
                        if st.button("Hapus Snapshot", key=f"del_sn_{sn['id']}"):
                            delete_analysis_snapshot(sn["id"])
                            st.toast("Hasil analisis dihapus.")
                            st.rerun()


def hal_risiko():
    f_bar = render_filter_bar("risiko")
    kartu_risiko("hal")
    risiko_list = [r for r in H["risiko"] if f_bar["yr_start"] <= int(r["Tahun"]) <= f_bar["yr_end"]]
    if not risiko_list:
        st.info("Tidak ada data risiko pada rentang tahun yang dipilih.")
        return
    r_akhir = risiko_list[-1]
    with kartu(
        "risiko_rinci", f"Rincian penyebab ({r_akhir['Tahun']})",
        "Skor 0–100, makin besar makin berisiko. Skor dihitung dari data, bukan oleh AI.",
    ):
        rows_r = [{
            "Kategori": k,
            "Skor": angka(r_akhir["Kategori"][k], 1) if r_akhir["Kategori"][k] is not None else "–",
            "Tingkat": tingkat_risiko(r_akhir["Kategori"][k], ss.batas) if r_akhir["Kategori"][k] is not None else "–",
            "Bobot": f"{ss.bobot[k]}%",
            "Data penyebab": r_akhir["Sebab"][k],
        } for k in KATEGORI_RISIKO]
        if f_bar["keyword"]:
            rows_r = [
                row for row in rows_r
                if f_bar["keyword"] in row["Kategori"].lower() or f_bar["keyword"] in row["Data penyebab"].lower()
            ]
        st.dataframe(pd.DataFrame(rows_r), hide_index=True, width="stretch")
        st.caption("Aplikasi tidak menyimpulkan adanya fraud tanpa bukti. Temuan ditulis sebagai indikasi yang perlu ditinjau.")
    with kartu("risiko_tahun", "Perbandingan antar tahun"):
        tr = pd.DataFrame([
            {"Tahun": r["Tahun"], "Skor total": r["Skor"], "Tingkat": tingkat_risiko(r["Skor"], ss.batas), **r["Kategori"]}
            for r in risiko_list
        ])
        gambar(grafik_batang(tr["Tahun"], {k: tr[k].values for k in KATEGORI_RISIKO}, 320, rupiah=False), "bar_risiko")
    kartu_rekomendasi("risiko")


def hal_pajak():
    f_bar = render_filter_bar("pajak")
    with kartu(
        "tarif_edit",
        "Tarif & " + ("golongan" if pemda else "dasar pengenaan") + " (isi sendiri)",
        "Tarif tidak dipatok aplikasi. Isi sesuai " + ("Perda daerah" if pemda else "aturan pajak")
        + " yang berlaku. Tarif tersimpan permanen per project.",
    ):
        with st.form("form_tarif", border=False):
            edit = st.data_editor(
                ss.tarif, num_rows="dynamic", hide_index=True, width="stretch",
                key=f"tarif_ed_{ss.tarif_ver}",
                column_config={
                    "Jenis_Pajak": st.column_config.TextColumn("Jenis pajak", required=True),
                    "Golongan": st.column_config.TextColumn(
                        "Golongan" if pemda else "Dasar pengenaan",
                        help="Kosongkan bila tarif berlaku untuk semua golongan.",
                    ),
                    "Tarif_Persen": st.column_config.NumberColumn("Tarif (%)", min_value=0.0, max_value=100.0, format="%.2f"),
                    "Batas_Maks_Persen": st.column_config.NumberColumn(
                        "Batas maks (%)", min_value=0.0, max_value=100.0, format="%.2f",
                        help="Opsional. Isi batas maksimum menurut UU HKPD (UU No. 1 Tahun 2022).",
                    ),
                    "Sumber_Aturan": st.column_config.TextColumn("Sumber aturan" + (" (nomor Perda)" if pemda else "")),
                    "Berlaku_Mulai": st.column_config.NumberColumn("Berlaku mulai (tahun)", min_value=1990, max_value=2100, step=1, format="%d"),
                },
            )
            if st.form_submit_button("Simpan tarif"):
                e = edit.copy()
                e = e[e["Jenis_Pajak"].fillna("").astype(str).str.strip() != ""]
                e["Golongan"] = e["Golongan"].fillna("").astype(str)
                e["Sumber_Aturan"] = e["Sumber_Aturan"].fillna("").astype(str)
                e["Berlaku_Mulai"] = pd.to_numeric(e["Berlaku_Mulai"], errors="coerce").fillna(th_awal).astype(int)
                ss.tarif = e.reset_index(drop=True)
                save_tarif_db(ss.active_project_id, sektor, ss.tarif)
                ss.tarif_ver += 1
                st.toast("Tarif pajak berhasil disimpan.")
                st.rerun()
    peringatan()
    pj = H["pj"]
    if not pj.empty:
        pj = pj[(pj["Tahun"] >= f_bar["yr_start"]) & (pj["Tahun"] <= f_bar["yr_end"])]
        if f_bar["keyword"]:
            pj = pj[
                pj["Jenis_Pajak"].astype(str).str.lower().str.contains(f_bar["keyword"], na=False)
                | pj["Golongan"].astype(str).str.lower().str.contains(f_bar["keyword"], na=False)
            ]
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
            "Capaian target": pj["Capaian_Target_Persen"].map(pct),
        })
        st.dataframe(tampil, hide_index=True, width="stretch")
        with st.expander("Lihat langkah hitung"):
            ada_tarif = pj[pj["Tarif_Persen"].notna()]
            if ada_tarif.empty:
                st.write("Tarif belum diisi, jadi belum ada yang dihitung.")
            for r in ada_tarif.itertuples():
                st.markdown(
                    f"- **{r.Jenis_Pajak}** {('(' + r.Golongan + ')') if r.Golongan else ''} {r.Tahun}: "
                    f"{rp(r.Dasar_Pengenaan)} × {pct(r.Tarif_Persen, 2)} = **{rp(r.Pajak_Terhitung)}**"
                )
        st.caption("Hasil perhitungan pajak perlu ditinjau pengguna atau tenaga pajak sebelum dipakai untuk pelaporan atau keputusan resmi.")
    th = int(pj["Tahun"].max())
    pa = pj[pj["Tahun"] == th].groupby("Jenis_Pajak")[["Pajak_Terhitung", "Target", "Realisasi"]].sum(min_count=1)
    with kartu("pajak_banding", f"Potensi, target, dan realisasi ({th})"):
        gambar(
            grafik_batang(
                pa.index,
                {
                    "Pajak terhitung": pa["Pajak_Terhitung"].values,
                    "Target": pa["Target"].values, "Realisasi": pa["Realisasi"].values,
                },
                330,
            ),
            "bar_pajak",
        )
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


def hal_keuangan():
    f_bar = render_filter_bar("keu")
    ra = H["rasio"]
    if ra.empty:
        st.info("Data keuangan untuk periode yang dipilih belum tersedia.")
        return
    ra_filt = ra[(ra["Tahun"] >= f_bar["yr_start"]) & (ra["Tahun"] <= f_bar["yr_end"])]
    if ra_filt.empty:
        ra_filt = ra
    th = int(ra_filt["Tahun"].iloc[-1])
    with kartu("rasio", f"Rasio keuangan {'daerah (APBD/LKPD)' if pemda else 'perusahaan'} – {th}"):
        df_rt = tabel_rasio_tampil(H)
        if f_bar["keyword"]:
            df_rt = df_rt[df_rt["Rasio"].str.lower().str.contains(f_bar["keyword"], na=False)]
        st.dataframe(df_rt, hide_index=True, width="stretch")
        st.caption("Batas kategori mengikuti acuan umum analisis rasio dan dapat berbeda antar acuan.")
    kol = [c for c in ra_filt.columns if c != "Tahun"]
    with kartu("rasio_tren", "Perbandingan antar periode"):
        pilih = st.selectbox("Pilih rasio", kol, key="rasio_pilih")
        gambar(grafik_garis(ra_filt["Tahun"].tolist(), ra_filt[pilih].tolist(), pilih, ARTI_RASIO[pilih][1], tinggi=280), "garis_rasio")
        t = ra_filt.copy()
        for c in kol:
            t[c] = t[c].map(lambda v: angka(v))
        st.dataframe(t, hide_index=True, width="stretch")
    with kartu("rasio_ai", "Penjelasan AI"):
        if st.button("Jelaskan rasio ini dengan bahasa sederhana", key="btn_jelas"):
            ss.nav_target = "Chat AI"
            kirim_pertanyaan(
                f"Jelaskan arti semua rasio keuangan tahun {th} dengan bahasa sederhana, "
                "apa yang baik, apa yang perlu diwaspadai.", H,
            )
        st.caption("Jawaban muncul di menu **Chat AI** dan di **Dashboard**.")


# ==============================================================
#     HALAMAN PERBANDINGAN MULTI DAERAH & MULTI PERUSAHAAN
# ==============================================================
def render_comparison_page(entity_type):
    is_daerah = entity_type == "daerah"
    judul = "Analisis Perbandingan Multi Daerah" if is_daerah else "Analisis Perbandingan Multi Perusahaan"
    lbl_obj = "Daerah" if is_daerah else "Perusahaan"
    lbl_obj_low = lbl_obj.lower()
    indikator_baku = INDIKATOR_DAERAH if is_daerah else INDIKATOR_PERUSAHAAN
    manual_fields = [c for c in indikator_baku if c not in INDIKATOR_RASIO_ONLY]

    proj = get_project(ss.active_project_id)
    with kartu(f"cmp_hdr_{entity_type}", judul, f"Project aktif: **{proj['name']}** — Setiap {lbl_obj_low} memiliki kelompok data per tahun yang terpisah."):
        bar1, bar2, bar3 = st.columns([2, 1.3, 1.3])
        with bar1:
            with st.form(f"form_add_{entity_type}", clear_on_submit=True, border=False):
                fa, fb = st.columns([2.5, 1], vertical_alignment="bottom")
                new_ent_name = fa.text_input(
                    f"Nama {lbl_obj}",
                    placeholder="Contoh: Kabupaten Bengkalis" if is_daerah else "Contoh: PT Nusantara Sejahtera",
                    label_visibility="collapsed",
                )
                if fb.form_submit_button(f"➕ Tambah {lbl_obj}", width="stretch"):
                    if not new_ent_name.strip():
                        st.error(f"Isi nama {lbl_obj_low} terlebih dahulu.")
                    else:
                        create_entity(ss.active_project_id, entity_type, new_ent_name)
                        st.toast(f"{lbl_obj} '{new_ent_name}' ditambahkan.")
                        st.rerun()
        if bar2.button(f"📥 Muat Data Contoh {lbl_obj}", key=f"btn_sample_{entity_type}", width="stretch"):
            load_sample_comparison(ss.active_project_id, entity_type)
            st.toast(f"Data contoh multi-{lbl_obj_low} dimuat ke project.")
            st.rerun()
        all_p = list_projects()
        p_map = {p["id"]: p["name"] for p in all_p}
        sel_p = bar3.selectbox(
            "Ganti Project", [p["id"] for p in all_p],
            index=[p["id"] for p in all_p].index(ss.active_project_id),
            format_func=lambda x: p_map[x], label_visibility="collapsed",
            key=f"cmp_sw_p_{entity_type}",
        )
        if sel_p != ss.active_project_id:
            load_project_into_session(sel_p)
            st.rerun()

    entities = list_entities(ss.active_project_id, entity_type)
    if not entities:
        st.info(
            f"Belum ada {lbl_obj_low} dalam project ini. Tambahkan {lbl_obj_low} baru di atas, "
            f"atau klik **Muat Data Contoh {lbl_obj}** untuk melihat simulasi pengelompokan."
        )
        return

    # -------- BAGIAN 1: PENGELOMPOKAN DATA PER DAERAH/PERUSAHAAN & TAHUN --------
    st.markdown(f"### 🗂️ Pengelompokan Data {lbl_obj} & Tahun")
    for ent in entities:
        yrs_data = list_entity_years(ent["id"])
        yr_list = [int(y["year"]) for y in yrs_data]
        yr_str = ", ".join(str(y) for y in yr_list) if yr_list else "Belum ada tahun"
        with st.expander(f"🏢 {ent['name']}  —  [{len(yr_list)} Tahun: {yr_str}]", expanded=(len(entities) <= 3)):
            # Tampilan struktur pohon yang jelas
            tree_lines = [ent["name"]]
            if not yrs_data:
                tree_lines.append("└── (Belum ada data tahun)")
            else:
                for idx, yrec in enumerate(yrs_data):
                    branch = "└──" if idx == len(yrs_data) - 1 else "├──"
                    n_ind = len(yrec.get("payload", {}))
                    tree_lines.append(
                        f"{branch} Data Tahun {yrec['year']}  "
                        f"[{yrec['data_type']} · Sumber: {yrec['source_doc']} · {n_ind} indikator]"
                    )
            st.markdown(f"<div class='rk-tree'>{chr(10).join(tree_lines)}</div>", unsafe_allow_html=True)

            # Aksi manajemen entitas (ubah nama, hapus, tambah tahun)
            e_col1, e_col2, e_col3, e_col4 = st.columns([2, 1, 1.5, 1])
            rn_val = e_col1.text_input("Ubah nama", value=ent["name"], key=f"rn_e_{ent['id']}", label_visibility="collapsed")
            if e_col2.button("Simpan Nama", key=f"sv_rn_e_{ent['id']}", width="stretch"):
                if rn_val.strip():
                    rename_entity(ent["id"], rn_val)
                    st.toast(f"Nama diperbarui menjadi '{rn_val}'.")
                    st.rerun()
            add_yr = e_col3.number_input("Tahun baru", 2000, 2035, (max(yr_list) + 1) if yr_list else 2024, key=f"add_y_val_{ent['id']}", label_visibility="collapsed")
            if e_col4.button("➕ Tambah Tahun", key=f"btn_add_y_{ent['id']}", width="stretch"):
                if int(add_yr) in yr_list:
                    st.warning(f"Tahun {int(add_yr)} sudah ada pada {ent['name']}.")
                else:
                    upsert_entity_year(
                        ss.active_project_id, ent["id"], int(add_yr),
                        "APBD / Keuangan Daerah" if is_daerah else "Laporan Keuangan Perusahaan",
                        "Input Manual", "manual", {}, "",
                    )
                    st.toast(f"Tahun {int(add_yr)} ditambahkan ke {ent['name']}.")
                    st.rerun()

            # Hapus entitas atau kelola data per tahun
            del_c1, del_c2 = st.columns([4, 1])
            if del_c2.button(f"🗑️ Hapus {lbl_obj}", key=f"del_e_{ent['id']}", width="stretch"):
                ss[f"conf_del_e_{ent['id']}"] = True
            if ss.get(f"conf_del_e_{ent['id']}", False):
                st.warning(f"Hapus **{ent['name']}** beserta seluruh data tahunnya?")
                cc1, cc2 = st.columns(2)
                if cc1.button("Ya, Hapus", key=f"yes_de_{ent['id']}", width="stretch"):
                    delete_entity(ent["id"])
                    ss[f"conf_del_e_{ent['id']}"] = False
                    st.toast(f"{ent['name']} dihapus.")
                    st.rerun()
                if cc2.button("Batal", key=f"no_de_{ent['id']}", width="stretch"):
                    ss[f"conf_del_e_{ent['id']}"] = False
                    st.rerun()

            if yrs_data:
                tab_in, tab_up, tab_proj, tab_view = st.tabs([
                    "✍️ Input / Edit Manual",
                    "📤 Upload File per Tahun",
                    "📁 Ambil dari Data Project",
                    "📋 Lihat & Hapus Tahun",
                ])

                with tab_in:
                    sel_y_edit = st.selectbox("Pilih Tahun untuk diinput/diedit", yr_list, key=f"ed_yr_sel_{ent['id']}")
                    cur_yrec = next((y for y in yrs_data if int(y["year"]) == int(sel_y_edit)), {})
                    cur_pay = cur_yrec.get("payload", {})
                    # Siapkan tabel editor indikator agar rapi dan mendukung indikator kustom
                    all_keys = list(dict.fromkeys(manual_fields + [k for k in cur_pay.keys() if k not in INDIKATOR_RASIO_ONLY]))
                    ed_df = pd.DataFrame([
                        {"Indikator": k, "Nilai": float(cur_pay[k]) if k in cur_pay and ada(cur_pay[k]) else np.nan}
                        for k in all_keys
                    ])
                    with st.form(f"form_man_{ent['id']}_{sel_y_edit}"):
                        src_doc_in = st.text_input("Sumber Dokumen", value=cur_yrec.get("source_doc", "Input Manual"))
                        dtype_in = st.selectbox(
                            "Jenis Data", JENIS_DATA_PILIHAN,
                            index=JENIS_DATA_PILIHAN.index(cur_yrec.get("data_type"))
                            if cur_yrec.get("data_type") in JENIS_DATA_PILIHAN else 0,
                        )
                        edited_tbl = st.data_editor(
                            ed_df, num_rows="dynamic", hide_index=True, width="stretch",
                            column_config={
                                "Indikator": st.column_config.TextColumn("Indikator (bisa tambah baris baru)", required=True),
                                "Nilai": st.column_config.NumberColumn("Nilai (Rupiah penuh)", format="%.0f"),
                            },
                        )
                        if st.form_submit_button("💾 Simpan Data Tahun Ini"):
                            new_pay = {}
                            for _, rr in edited_tbl.iterrows():
                                k = str(rr.get("Indikator", "")).strip()
                                v = pd.to_numeric(rr.get("Nilai"), errors="coerce")
                                if k and ada(v):
                                    new_pay[k] = float(v)
                            upsert_entity_year(
                                ss.active_project_id, ent["id"], int(sel_y_edit),
                                dtype_in, src_doc_in or "Input Manual", "manual", new_pay,
                                cur_yrec.get("raw_text", ""),
                            )
                            save_dataset_record(
                                ss.active_project_id, ent["name"], entity_type,
                                dtype_in, int(sel_y_edit), src_doc_in or "Input Manual", "manual", new_pay,
                            )
                            st.toast(f"Data {ent['name']} tahun {sel_y_edit} disimpan.")
                            st.rerun()

                with tab_up:
                    up_y = st.selectbox("Pilih Tahun Target", yr_list, key=f"up_yr_sel_{ent['id']}")
                    up_dt = st.selectbox("Jenis Data", JENIS_DATA_PILIHAN, key=f"up_dt_{ent['id']}")
                    up_f = st.file_uploader(
                        f"Unggah Excel / CSV / PDF / DOCX untuk {ent['name']} ({up_y})",
                        type=["xlsx", "xls", "csv", "pdf", "docx"],
                        key=f"up_file_{ent['id']}",
                    )
                    if up_f and st.button("Proses & Simpan File", key=f"btn_up_{ent['id']}"):
                        try:
                            pay, rtxt, stype = parse_file_for_entity_year(up_f, entity_type, int(up_y))
                            upsert_entity_year(
                                ss.active_project_id, ent["id"], int(up_y),
                                up_dt, up_f.name, stype, pay, rtxt,
                            )
                            save_dataset_record(
                                ss.active_project_id, ent["name"], entity_type,
                                up_dt, int(up_y), up_f.name, stype, pay, rtxt,
                            )
                            if not pay and rtxt:
                                st.warning("File teks (PDF/DOCX) tersimpan, namun angka terstruktur belum terdeteksi otomatis. Lengkapi nilai di tab Input Manual.")
                            else:
                                st.toast(f"File '{up_f.name}' tersimpan untuk {ent['name']} ({up_y}).")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Gagal memproses file: {e}")

                with tab_proj:
                    proj_ds = list_datasets(ss.active_project_id)
                    if not proj_ds:
                        st.info("Belum ada dataset tersimpan di project ini.")
                    else:
                        ds_opts = {d["id"]: f"{d['entity_name']} | {d['data_type']} | {d['year']} ({d['source_doc']})" for d in proj_ds}
                        sel_ds_id = st.selectbox("Pilih Dataset dari Project", list(ds_opts.keys()), format_func=lambda x: ds_opts[x], key=f"imp_ds_{ent['id']}")
                        imp_yr = st.selectbox("Simpan ke Tahun", yr_list, key=f"imp_yr_{ent['id']}")
                        if st.button("Gunakan Data Project Ini", key=f"btn_imp_{ent['id']}"):
                            chosen = next(d for d in proj_ds if d["id"] == sel_ds_id)
                            try:
                                raw_j = json.loads(chosen["data_json"])
                            except Exception:
                                raw_j = {}
                            pay_imp = {}
                            if isinstance(raw_j, dict):
                                for k, v in raw_j.items():
                                    nv = pd.to_numeric(v, errors="coerce")
                                    if ada(nv):
                                        pay_imp[_normalize_indicator_key(k, entity_type)] = float(nv)
                            elif isinstance(raw_j, list) and raw_j:
                                df_tmp = pd.DataFrame(raw_j)
                                if "Tahun" in df_tmp.columns:
                                    sub_t = df_tmp[pd.to_numeric(df_tmp["Tahun"], errors="coerce") == int(imp_yr)]
                                    row_t = (sub_t if not sub_t.empty else df_tmp).iloc[0]
                                else:
                                    row_t = df_tmp.iloc[0]
                                for k, v in row_t.items():
                                    if k != "Tahun":
                                        nv = pd.to_numeric(v, errors="coerce")
                                        if ada(nv):
                                            pay_imp[_normalize_indicator_key(k, entity_type)] = float(nv)
                            upsert_entity_year(
                                ss.active_project_id, ent["id"], int(imp_yr),
                                chosen["data_type"], f"Project Dataset: {chosen['source_doc']}",
                                "project_import", pay_imp, chosen.get("raw_text", ""),
                            )
                            st.toast(f"Data project berhasil diterapkan ke {ent['name']} tahun {imp_yr}.")
                            st.rerun()

                with tab_view:
                    vy = st.selectbox("Pilih Tahun", yr_list, key=f"vw_yr_{ent['id']}")
                    vrec = next(y for y in yrs_data if int(y["year"]) == int(vy))
                    vpay = enrich_entity_payload(vrec.get("payload", {}), entity_type)
                    if vpay:
                        st.dataframe(
                            pd.DataFrame([
                                {"Indikator": k, "Nilai": format_nilai_indikator(k, v)}
                                for k, v in vpay.items()
                            ]),
                            hide_index=True, width="stretch",
                        )
                    else:
                        st.caption("Belum ada angka indikator untuk tahun ini.")
                    if vrec.get("raw_text"):
                        with st.expander("Lihat Teks Dokumen Lampiran"):
                            st.text(vrec["raw_text"][:3000])
                    if st.button(f"🗑️ Hapus Data Tahun {vy}", key=f"del_y_{ent['id']}_{vy}"):
                        delete_entity_year(ent["id"], vy)
                        st.toast(f"Data tahun {vy} pada {ent['name']} dihapus.")
                        st.rerun()

    # -------- BAGIAN 2: ANALISIS PERBANDINGAN OTOMATIS & VISUALISASI --------
    df_all = build_comparison_dataframe(ss.active_project_id, entity_type)
    if df_all.empty:
        st.info("Tambahkan data tahun dan isi indikator pada entitas di atas untuk menjalankan analisis perbandingan dan grafik.")
        return

    st.markdown("---")
    with kartu(f"cmp_ana_{entity_type}", f"📊 Analisis Perbandingan & Visualisasi {lbl_obj}", "Pilih objek, periode tahun, dan indikator untuk dibandingkan."):
        avail_ents = sorted(df_all["Entitas"].unique().tolist())
        avail_yrs = sorted(df_all["Tahun"].unique().tolist())
        meta_cols = {"Entitas", "Tahun", "Jenis_Data", "Sumber_Dokumen", "Tipe_Sumber", "Tanggal_Upload"}
        avail_inds = [c for c in indikator_baku if c in df_all.columns and df_all[c].notna().any()]
        extra_inds = [c for c in df_all.columns if c not in meta_cols and c not in avail_inds and df_all[c].notna().any()]
        all_inds = avail_inds + extra_inds

        f1, f2, f3, f4 = st.columns([1.4, 1.2, 1.5, 1])
        sel_ents = f1.multiselect(f"Pilih {lbl_obj}", avail_ents, default=avail_ents, key=f"cmp_ents_{entity_type}")
        sel_yrs = f2.multiselect("Pilih Tahun", avail_yrs, default=avail_yrs, key=f"cmp_yrs_{entity_type}")
        default_inds = all_inds[:4] if len(all_inds) >= 4 else all_inds
        sel_inds = f3.multiselect("Pilih Indikator", all_inds, default=default_inds, key=f"cmp_inds_{entity_type}")
        sel_src = f4.selectbox("Sumber Data", ["Semua", "manual", "excel", "csv", "portal_apbd", "pdf", "docx", "contoh"], key=f"cmp_src_{entity_type}")

    df_filt = build_comparison_dataframe(ss.active_project_id, entity_type, sel_ents, sel_yrs, sel_src)
    if df_filt.empty or not sel_inds:
        st.warning("Tidak ada data yang cocok dengan filter perbandingan saat ini.")
        return

    tab_hasil, tab_grafik, tab_tabel = st.tabs([
        "🧠 Hasil Analisis Otomatis (11 Aspek)",
        "📈 Grafik Interaktif",
        "📑 Matriks Data Perbandingan",
    ])

    ana = analyze_comparison(df_filt, entity_type, sel_inds)

    with tab_hasil:
        if not ana:
            st.info("Pilih minimal 1 indikator yang memiliki data valid.")
        else:
            # 10 & 11: Kesimpulan & Rekomendasi Utama
            c_left, c_right = st.columns(2)
            with c_left:
                with kartu(f"cmp_conc_{entity_type}", "📌 Kesimpulan Hasil Perbandingan"):
                    for c_line in ana["conclusions"]:
                        st.markdown(f"- {c_line}")
                    if not ana["conclusions"]:
                        st.write("Tambahkan minimal 2 tahun data per objek untuk melihat perbandingan tren.")
            with c_right:
                with kartu(f"cmp_rec_{entity_type}", "💡 Rekomendasi Berbasis Data"):
                    for i, r_line in enumerate(ana["recommendations"], 1):
                        st.markdown(f"{i}. {r_line}")

            # 6 & 7: Nilai Tertinggi/Terendah & Perbedaan Kinerja
            st.markdown("#### 🏆 Nilai Tertinggi, Terendah & Perbedaan Kinerja")
            ca, cb = st.columns(2)
            ca.dataframe(ana["extremes_df"], hide_index=True, width="stretch")
            if not ana["gap_df"].empty:
                cb.dataframe(ana["gap_df"], hide_index=True, width="stretch")
            else:
                cb.caption("Butuh minimal 2 objek pada tahun yang sama untuk menghitung selisih kinerja.")

            # 2, 3, 4: Perbandingan Tahun ke Tahun, Pertumbuhan, Tren
            st.markdown("#### 📉 Pertumbuhan Antar Tahun (YoY) & Analisis Tren")
            ta, tb = st.columns(2)
            if not ana["growth_df"].empty:
                ta.dataframe(ana["growth_df"], hide_index=True, width="stretch")
            else:
                ta.caption("Pertumbuhan YoY membutuhkan minimal 2 tahun data pada objek yang sama.")
            if not ana["trend_df"].empty:
                tb.dataframe(ana["trend_df"], hide_index=True, width="stretch")

            # 8 & 9: Potensi Risiko & Ketidakwajaran Data
            ra_col, an_col = st.columns(2)
            with ra_col:
                with kartu(f"cmp_risk_{entity_type}", "⚠️ Identifikasi Potensi Risiko"):
                    if ana["risks"]:
                        for rk in ana["risks"]:
                            st.markdown(f"- {rk}")
                    else:
                        st.success("Tidak ditemukan sinyal risiko kritis pada data yang dipilih.")
            with an_col:
                with kartu(f"cmp_anom_{entity_type}", "🔎 Identifikasi Ketidakwajaran Data"):
                    if ana["anomalies"]:
                        for am in ana["anomalies"]:
                            st.markdown(f"- {am}")
                    else:
                        st.success("Tidak terdeteksi anomali / ketidakwajaran angka yang mencolok.")

            # Simpan Snapshot Analisis & Penjelasan AI Opsional
            sv_col1, sv_col2 = st.columns(2)
            if sv_col1.button("💾 Simpan Hasil Analisis ke Project", key=f"save_ana_{entity_type}", width="stretch"):
                title_snap = f"Perbandingan {lbl_obj}: {', '.join(sel_ents[:3])} ({min(sel_yrs)}-{max(sel_yrs)})"
                save_analysis_snapshot(
                    ss.active_project_id,
                    f"Perbandingan {lbl_obj}",
                    title_snap,
                    {"entities": sel_ents, "years": sel_yrs, "indicators": sel_inds},
                    {
                        "conclusions": ana["conclusions"],
                        "recommendations": ana["recommendations"],
                        "risks": ana["risks"],
                        "anomalies": ana["anomalies"],
                    },
                )
                st.toast("Hasil analisis disimpan permanen ke project.")
            if sv_col2.button("🤖 Buat Narasi Mendalam dengan AI", key=f"ai_ana_{entity_type}", width="stretch"):
                prompt_cmp = (
                    f"Berikan ringkasan eksekutif dan analisis mendalam dari hasil perbandingan {lbl_obj_low} berikut. "
                    "Gunakan HANYA angka dan kesimpulan faktual yang tersedia:\n"
                    + "\n".join(ana["conclusions"])
                    + "\nRisiko:\n" + "\n".join(ana["risks"])
                )
                with st.spinner("RISKOVA AI menyusun narasi perbandingan..."):
                    narasi = tanya_ai(prompt_cmp, H, extra_context=df_filt.to_csv(index=False)[:4000])
                st.markdown(narasi)

    with tab_grafik:
        g1, g2 = st.columns([1.4, 1.4])
        ind_chart = g1.selectbox("Indikator Grafik", sel_inds, key=f"g_ind_{entity_type}")
        chart_type = g2.selectbox(
            "Jenis Grafik",
            [
                "Grafik Batang", "Grafik Garis", "Grafik Perbandingan",
                "Grafik Pertumbuhan", "Grafik Tren", "Grafik Persentase",
                "Grafik Rasio", "Grafik Komposisi",
            ],
            key=f"g_type_{entity_type}",
        )
        fig_cmp = render_comparison_chart(df_filt, chart_type, ind_chart, tinggi=410)
        if fig_cmp is not None:
            gambar(fig_cmp, f"cmp_chart_{entity_type}_{ind_chart}_{chart_type}")
        else:
            st.info("Data tidak cukup untuk menampilkan grafik jenis ini.")

        # Grafik rasio tambahan jika ada rasio di indikator terpilih
        ratio_inds = [c for c in sel_inds if c in INDIKATOR_RASIO_ONLY]
        if ratio_inds and chart_type != "Grafik Rasio":
            st.markdown("#### Perbandingan Rasio")
            fig_r = render_comparison_chart(df_filt, "Grafik Rasio", ratio_inds[0], tinggi=320)
            if fig_r is not None:
                gambar(fig_r, f"cmp_ratio_{entity_type}")

    with tab_tabel:
        disp = df_filt[["Entitas", "Tahun", "Jenis_Data", "Sumber_Dokumen"] + [c for c in sel_inds if c in df_filt.columns]].copy()
        for c in sel_inds:
            if c in disp.columns:
                disp[c] = disp[c].map(lambda v, cname=c: format_nilai_indikator(cname, v))
        st.dataframe(disp, hide_index=True, width="stretch")


def nilai_titik(nama_ind, v):
    """Angka lengkap dengan titik ribuan, mis. Rp1.250.000.000."""
    if not ada(v):
        return "–"
    if "(%)" in nama_ind:
        return pct(v, 2)
    if "(x)" in nama_ind:
        return f"{angka(v, 2)}x"
    if "(Skor)" in nama_ind:
        return angka(v, 1)
    return "Rp" + angka(v, 0)


def baca_angka(teks):
    """Ubah '1.250.000,5' atau 'Rp 1.250.000' menjadi float."""
    if teks is None:
        return np.nan
    if isinstance(teks, (int, float, np.number)):
        return float(teks)
    t = str(teks).replace("Rp", "").replace(" ", "").replace(".", "").replace(",", ".")
    try:
        return float(t) if t not in ("", "–", "-") else np.nan
    except ValueError:
        return np.nan


def nama_ind(k):
    return str(k).replace("_", " ")


def hal_perbandingan():
    jenis = st.segmented_control(
        "Mau membandingkan apa?", ["Daerah", "Perusahaan"],
        default=ss.get("cmp_jenis", "Daerah" if pemda else "Perusahaan"), key="cmp_jenis",
    ) or "Daerah"
    etype = "daerah" if jenis == "Daerah" else "perusahaan"
    lbl = jenis
    indikator_baku = INDIKATOR_DAERAH if etype == "daerah" else INDIKATOR_PERUSAHAAN

    t_banding, t_isi = st.tabs(["📊 Bandingkan", f"✏️ Isi Data {lbl}"])

    # ---------------- ISI DATA ----------------
    with t_isi:
        c1, c2 = st.columns([3, 1.3], vertical_alignment="bottom")
        nm = c1.text_input(f"Tambah {lbl.lower()} baru", key=f"pb_new_{etype}",
                           placeholder="Contoh: Kabupaten Bengkalis" if etype == "daerah" else "Contoh: PT Nusantara")
        if c2.button(f"➕ Tambah", key=f"pb_add_{etype}", width="stretch"):
            if nm.strip():
                create_entity(ss.active_project_id, etype, nm.strip())
                st.toast(f"{lbl} '{nm.strip()}' ditambahkan.")
                st.rerun()
            else:
                st.warning(f"Isi nama {lbl.lower()} dulu.")

        ents = list_entities(ss.active_project_id, etype)
        if not ents:
            st.info(f"Belum ada {lbl.lower()}. Tambahkan di atas, atau pakai data contoh.")
            if st.button("📥 Pakai data contoh", key=f"pb_sample_{etype}"):
                load_sample_comparison(ss.active_project_id, etype)
                st.rerun()
        else:
            e_map = {e["id"]: e["name"] for e in ents}
            k1, k2 = st.columns(2)
            eid = k1.selectbox(f"Pilih {lbl.lower()}", list(e_map), format_func=lambda x: e_map[x], key=f"pb_ent_{etype}")
            yrs = list_entity_years(eid)
            yr_list = sorted(int(y["year"]) for y in yrs)
            th = k2.number_input("Tahun", 2000, 2035, max(yr_list) if yr_list else int(th_akhir), key=f"pb_th_{etype}")
            cur = next((y for y in yrs if int(y["year"]) == int(th)), {})
            pay = cur.get("payload", {}) or {}
            keys = list(dict.fromkeys(
                [c for c in indikator_baku if c not in INDIKATOR_RASIO_ONLY]
                + [k for k in pay if k not in INDIKATOR_RASIO_ONLY]
            ))
            df_ed = pd.DataFrame([
                {"Indikator": k, "Nilai": angka(pay[k], 0) if k in pay and ada(pay[k]) else ""}
                for k in keys
            ])
            st.caption("Ketik angka biasa, boleh pakai titik. Contoh: 1.250.000.000")
            ed = st.data_editor(
                df_ed, hide_index=True, width="stretch", num_rows="dynamic",
                key=f"pb_ed_{etype}_{eid}_{th}",
                column_config={
                    "Indikator": st.column_config.TextColumn("Indikator"),
                    "Nilai": st.column_config.TextColumn("Nilai (Rp)"),
                },
            )
            b1, b2, b3 = st.columns(3)
            if b1.button("💾 Simpan", key=f"pb_save_{etype}", width="stretch", type="primary"):
                new_pay = {}
                for _, row in ed.iterrows():
                    k = str(row.get("Indikator") or "").strip()
                    v = baca_angka(row.get("Nilai"))
                    if k and ada(v):
                        new_pay[k] = v
                upsert_entity_year(
                    ss.active_project_id, eid, int(th),
                    "APBD / Keuangan Daerah" if etype == "daerah" else "Laporan Keuangan Perusahaan",
                    "Input Manual", "manual", new_pay, "",
                )
                st.toast(f"Data {e_map[eid]} tahun {int(th)} disimpan.")
                st.rerun()
            if cur and b2.button(f"🗑️ Hapus tahun {int(th)}", key=f"pb_dely_{etype}", width="stretch"):
                delete_entity_year(eid, int(th))
                st.rerun()
            if b3.button(f"🗑️ Hapus {lbl.lower()} ini", key=f"pb_dele_{etype}", width="stretch"):
                delete_entity(eid)
                st.rerun()
            if yr_list:
                st.caption("Tahun yang sudah ada: " + ", ".join(str(y) for y in yr_list))

    # ---------------- BANDINGKAN ----------------
    with t_banding:
        df_all = build_comparison_dataframe(ss.active_project_id, etype)
        if df_all.empty:
            st.info(f"Belum ada data {lbl.lower()}. Isi di tab **Isi Data {lbl}**, atau pakai data contoh.")
            if st.button("📥 Pakai data contoh", key=f"pb_sample2_{etype}"):
                load_sample_comparison(ss.active_project_id, etype)
                st.rerun()
            return
        meta = {"Entitas", "Tahun", "Jenis_Data", "Sumber_Dokumen", "Tipe_Sumber", "Tanggal_Upload"}
        inds = [c for c in indikator_baku if c in df_all.columns and df_all[c].notna().any()]
        inds += [c for c in df_all.columns if c not in meta and c not in inds and df_all[c].notna().any()]
        all_e = sorted(df_all["Entitas"].unique().tolist())
        all_y = sorted(int(y) for y in df_all["Tahun"].unique())

        f1, f2, f3 = st.columns([1.5, 1.2, 1.3])
        sel_e = f1.multiselect(lbl, all_e, default=all_e[:4], key=f"pb_se_{etype}")
        sel_y = f2.multiselect("Tahun", all_y, default=all_y[-3:], key=f"pb_sy_{etype}")
        ind = f3.selectbox("Yang dibandingkan", inds, format_func=nama_ind, key=f"pb_si_{etype}")
        if not sel_e or not sel_y or not ind:
            st.info(f"Pilih minimal satu {lbl.lower()} dan satu tahun.")
            return

        d = df_all[df_all["Entitas"].isin(sel_e) & df_all["Tahun"].astype(int).isin(sel_y)]
        if d.empty or ind not in d.columns:
            st.warning("Tidak ada data untuk pilihan ini.")
            return
        piv = d.pivot_table(index="Entitas", columns="Tahun", values=ind, aggfunc="last")
        piv.columns = [str(int(c)) for c in piv.columns]
        tampil = piv.apply(lambda col: col.map(lambda v: nilai_titik(ind, v)))
        tampil.index.name = lbl
        st.markdown(f"**{nama_ind(ind)}**")
        st.dataframe(tampil.reset_index(), hide_index=True, width="stretch")

        fig = render_comparison_chart(d, "Grafik Batang", ind, tinggi=360)
        if fig is not None:
            gambar(fig, f"pb_chart_{etype}_{ind}")

        th_last = max(int(c) for c in piv.columns)
        s_last = piv[str(th_last)].dropna()
        if len(s_last) >= 1:
            st.success(
                f"Tahun {th_last}: tertinggi **{s_last.idxmax()}** ({nilai_titik(ind, s_last.max())}), "
                f"terendah **{s_last.idxmin()}** ({nilai_titik(ind, s_last.min())})."
            )


def hal_perbandingan_daerah():
    render_comparison_page("daerah")


def hal_perbandingan_perusahaan():
    render_comparison_page("perusahaan")


# ==============================================================
#               HALAMAN PENGELOLAAN DATA & GRAFIK
# ==============================================================
def hal_data_grafik():
    f_bar = render_filter_bar("dg")
    t_kelola, t_tunggal, t_multi = st.tabs([
        "🗂️ Pengelolaan Data Terstruktur",
        "📊 Grafik Analisis Utama",
        "📈 Grafik Perbandingan Multi-Objek",
    ])

    with t_kelola:
        with kartu("ds_add", "Tambah / Unggah Data Baru ke Project", "Mendukung Excel, CSV, PDF, Laporan Keuangan (DOCX), dan Input Manual."):
            m1, m2 = st.tabs(["📤 Unggah File (Excel / CSV / PDF / DOCX)", "✍️ Input Manual Terstruktur"])
            with m1:
                c1, c2, c3, c4 = st.columns(4)
                ds_ent = c1.text_input("Nama Daerah / Perusahaan *", value=nama or "", key="ds_up_ent")
                ds_etype = c2.selectbox("Kategori Objek", ["daerah", "perusahaan"], index=0 if pemda else 1, key="ds_up_et")
                ds_dtype = c3.selectbox("Jenis Data", JENIS_DATA_PILIHAN, key="ds_up_dt")
                ds_yr = c4.number_input("Tahun Data", 2000, 2035, int(th_akhir), key="ds_up_yr")
                ds_file = st.file_uploader("Pilih Dokumen", type=["xlsx", "xls", "csv", "pdf", "docx"], key="ds_up_file")
                sync_cmp = st.checkbox("Sekaligus sinkronkan ke modul Perbandingan Daerah/Perusahaan", value=True, key="ds_up_sync")
                if st.button("Simpan Data Unggahan", key="btn_ds_up_save"):
                    if not ds_ent.strip() or ds_file is None:
                        st.error("Nama objek dan file wajib diisi.")
                    else:
                        try:
                            pay, rtxt, stype = parse_file_for_entity_year(ds_file, ds_etype, int(ds_yr))
                            save_dataset_record(
                                ss.active_project_id, ds_ent, ds_etype, ds_dtype,
                                int(ds_yr), ds_file.name, stype, pay, rtxt,
                            )
                            if sync_cmp:
                                existing = {e["name"].lower(): e["id"] for e in list_entities(ss.active_project_id, ds_etype)}
                                eid = existing.get(ds_ent.strip().lower()) or create_entity(ss.active_project_id, ds_etype, ds_ent)
                                upsert_entity_year(ss.active_project_id, eid, int(ds_yr), ds_dtype, ds_file.name, stype, pay, rtxt)
                            st.toast(f"Data '{ds_file.name}' berhasil disimpan.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Gagal memproses file: {e}")

            with m2:
                with st.form("form_ds_manual", clear_on_submit=True):
                    mc1, mc2, mc3, mc4 = st.columns(4)
                    m_ent = mc1.text_input("Nama Daerah / Perusahaan *")
                    m_etype = mc2.selectbox("Kategori Objek", ["daerah", "perusahaan"])
                    m_dtype = mc3.selectbox("Jenis Data", JENIS_DATA_PILIHAN)
                    m_yr = mc4.number_input("Tahun Data", 2000, 2035, 2024)
                    m_src = st.text_input("Sumber Dokumen", value="Input Manual")
                    ind_list = [c for c in (INDIKATOR_DAERAH if m_etype == "daerah" else INDIKATOR_PERUSAHAAN) if c not in INDIKATOR_RASIO_ONLY]
                    m_df = st.data_editor(
                        pd.DataFrame([{"Indikator": k, "Nilai": np.nan} for k in ind_list[:8]]),
                        num_rows="dynamic", hide_index=True, width="stretch",
                    )
                    if st.form_submit_button("Simpan Data Manual"):
                        if not m_ent.strip():
                            st.error("Nama daerah/perusahaan wajib diisi.")
                        else:
                            pay_m = {}
                            for _, r in m_df.iterrows():
                                k = str(r.get("Indikator", "")).strip()
                                v = pd.to_numeric(r.get("Nilai"), errors="coerce")
                                if k and ada(v):
                                    pay_m[k] = float(v)
                            save_dataset_record(ss.active_project_id, m_ent, m_etype, m_dtype, int(m_yr), m_src, "manual", pay_m, "")
                            existing = {e["name"].lower(): e["id"] for e in list_entities(ss.active_project_id, m_etype)}
                            eid = existing.get(m_ent.strip().lower()) or create_entity(ss.active_project_id, m_etype, m_ent)
                            upsert_entity_year(ss.active_project_id, eid, int(m_yr), m_dtype, m_src, "manual", pay_m, "")
                            st.toast(f"Data manual {m_ent} ({m_yr}) berhasil disimpan.")
                            st.rerun()

        # Daftar dataset terstruktur dengan Lihat, Edit, Ganti, Unduh, Hapus
        with kartu("ds_list", "Daftar Data Tersimpan dalam Project", "Data terpisah per objek, tahun, dan project."):
            datasets = list_datasets(ss.active_project_id)
            # Terapkan filter
            if f_bar["source"] != "Semua":
                datasets = [d for d in datasets if d["source_type"] == f_bar["source"]]
            datasets = [d for d in datasets if f_bar["yr_start"] <= int(d["year"]) <= f_bar["yr_end"]]
            if f_bar["keyword"]:
                datasets = [
                    d for d in datasets
                    if f_bar["keyword"] in d["entity_name"].lower()
                    or f_bar["keyword"] in d["data_type"].lower()
                    or f_bar["keyword"] in d["source_doc"].lower()
                ]

            if not datasets:
                st.info("Belum ada dataset yang sesuai filter di project ini.")
            else:
                summary_df = pd.DataFrame([
                    {
                        "Objek": d["entity_name"], "Tipe": d["entity_type"],
                        "Jenis Data": d["data_type"], "Tahun": d["year"],
                        "Sumber": d["source_doc"], "Tanggal Upload": d["uploaded_at"],
                        "Project": d.get("project_name", "-"),
                    }
                    for d in datasets
                ])
                st.dataframe(summary_df, hide_index=True, width="stretch")

                sel_id = st.selectbox(
                    "Pilih Data untuk Dilihat / Diedit / Diganti / Diunduh / Dihapus",
                    [d["id"] for d in datasets],
                    format_func=lambda x: next(
                        f"{d['entity_name']} ({d['year']}) — {d['data_type']} [{d['source_doc']}]"
                        for d in datasets if d["id"] == x
                    ),
                    key="ds_action_sel",
                )
                rec = next(d for d in datasets if d["id"] == sel_id)
                try:
                    parsed_json = json.loads(rec["data_json"])
                except Exception:
                    parsed_json = {}

                a1, a2, a3, a4 = st.tabs(["👁️ Lihat", "✏️ Edit / Ganti", "⬇️ Unduh", "🗑️ Hapus"])
                with a1:
                    if isinstance(parsed_json, dict) and parsed_json:
                        st.dataframe(
                            pd.DataFrame([{"Indikator": k, "Nilai": format_nilai_indikator(k, v)} for k, v in parsed_json.items()]),
                            hide_index=True, width="stretch",
                        )
                    elif isinstance(parsed_json, list) and parsed_json:
                        st.dataframe(pd.DataFrame(parsed_json), hide_index=True, width="stretch")
                    if rec.get("raw_text"):
                        st.text_area("Isi Teks Dokumen", rec["raw_text"][:4000], height=180, disabled=True)

                with a2:
                    with st.form(f"ed_ds_{rec['id']}"):
                        ec1, ec2, ec3 = st.columns(3)
                        e_ent = ec1.text_input("Nama Objek", value=rec["entity_name"])
                        e_dt = ec2.selectbox("Jenis Data", JENIS_DATA_PILIHAN, index=JENIS_DATA_PILIHAN.index(rec["data_type"]) if rec["data_type"] in JENIS_DATA_PILIHAN else 0)
                        e_yr = ec3.number_input("Tahun", 2000, 2035, int(rec["year"]))
                        e_src = st.text_input("Sumber Dokumen", value=rec["source_doc"])
                        rep_file = st.file_uploader("Ganti dengan File Baru (opsional)", type=["xlsx", "xls", "csv", "pdf", "docx"], key=f"rep_f_{rec['id']}")
                        if isinstance(parsed_json, dict):
                            ed_dict_df = st.data_editor(
                                pd.DataFrame([{"Indikator": k, "Nilai": v} for k, v in parsed_json.items()]) if parsed_json else pd.DataFrame([{"Indikator": "", "Nilai": 0.0}]),
                                num_rows="dynamic", hide_index=True, width="stretch",
                            )
                        else:
                            ed_dict_df = None
                        if st.form_submit_button("Simpan Perubahan"):
                            if rep_file is not None:
                                npay, nrtxt, nstype = parse_file_for_entity_year(rep_file, rec["entity_type"], int(e_yr))
                                update_dataset_record(rec["id"], e_ent, rec["entity_type"], e_dt, int(e_yr), rep_file.name, npay, nrtxt)
                            else:
                                new_payload = parsed_json
                                if ed_dict_df is not None:
                                    new_payload = {}
                                    for _, rr in ed_dict_df.iterrows():
                                        k = str(rr.get("Indikator", "")).strip()
                                        v = pd.to_numeric(rr.get("Nilai"), errors="coerce")
                                        if k and ada(v):
                                            new_payload[k] = float(v)
                                update_dataset_record(rec["id"], e_ent, rec["entity_type"], e_dt, int(e_yr), e_src, new_payload, rec.get("raw_text", ""))
                            st.toast("Dataset berhasil diperbarui.")
                            st.rerun()

                with a3:
                    if isinstance(parsed_json, dict):
                        df_dl = pd.DataFrame([{"Indikator": k, "Nilai": v} for k, v in parsed_json.items()])
                    elif isinstance(parsed_json, list):
                        df_dl = pd.DataFrame(parsed_json)
                    else:
                        df_dl = pd.DataFrame([{"Teks": rec.get("raw_text", "")}])
                    st.download_button(
                        "Unduh CSV", df_dl.to_csv(index=False).encode("utf-8-sig"),
                        f"{rec['entity_name']}_{rec['year']}.csv", key=f"dl_csv_{rec['id']}",
                    )
                    ebuf = io.BytesIO()
                    with pd.ExcelWriter(ebuf, engine="openpyxl") as w:
                        df_dl.to_excel(w, sheet_name="Data", index=False)
                    st.download_button(
                        "Unduh Excel", ebuf.getvalue(),
                        f"{rec['entity_name']}_{rec['year']}.xlsx", key=f"dl_xlsx_{rec['id']}",
                    )

                with a4:
                    if st.button("Hapus Dataset Ini Permanen", key=f"del_ds_btn_{rec['id']}"):
                        delete_dataset_record(rec["id"])
                        st.toast("Dataset dihapus.")
                        st.rerun()

    with t_tunggal:
        with kartu("unggah", "Data Analisis Tunggal", "Excel dan CSV dibaca langsung. Gunakan template agar format seragam."):
            st.download_button(
                "Unduh template Excel", template_excel(sektor),
                f"template_riskova_{'pemda' if pemda else 'swasta'}.xlsx", key="unduh_template",
            )
            peringatan()
            if not H["catatan"]:
                st.success("Pemeriksaan data: kolom lengkap, periode lengkap, tidak ada tahun ganda.")
            t1, t2 = st.tabs(["Keuangan", "Pajak"])
            t1.dataframe(H["keu"], hide_index=True, width="stretch")
            t2.dataframe(H["pajak"], hide_index=True, width="stretch")
            if ss.dokumen:
                with st.expander("Teks dari Word / PDF yang diunggah"):
                    st.text(ss.dokumen[:5000])
        keu = H["keu"]
        if not keu.empty:
            a, b = st.columns(2)
            with a:
                with kartu("g_target", "Target vs realisasi"):
                    if pemda:
                        gambar(grafik_batang(keu["Tahun"], {"Target PAD": keu["PAD_Target"].values, "Realisasi PAD": keu["PAD_Realisasi"].values}, 300), "g1")
                    else:
                        tot = H["pj"].groupby("Tahun")[["Target", "Realisasi"]].sum() if not H["pj"].empty else pd.DataFrame()
                        if tot.empty:
                            st.write("Data pajak belum tersedia.")
                        else:
                            gambar(grafik_batang(tot.index, {"Target pajak": tot["Target"].values, "Realisasi pajak": tot["Realisasi"].values}, 300), "g1")
            with b:
                r = keu.iloc[-1]
                with kartu("g_donut", f"Komposisi ({int(r['Tahun'])})"):
                    if pemda:
                        lain = max(0, r["Total_Pendapatan"] - r["PAD_Realisasi"] - r["Pendapatan_Transfer"])
                        gambar(grafik_donut(["PAD", "Transfer", "Lain-lain"], [r["PAD_Realisasi"], r["Pendapatan_Transfer"], lain], "Pendapatan", tinggi=300), "g2")
                    else:
                        gambar(grafik_donut(["Utang", "Ekuitas"], [r["Total_Utang"], r["Ekuitas"]], "Pendanaan", tinggi=300), "g2")
            with kartu("g_prediksi", "Tren dan prediksi"):
                kol_num = [c for c in keu.columns if c != "Tahun"]
                c1, c2, c3 = st.columns(3)
                pilih = c1.selectbox("Data", kol_num, index=kol_num.index(H["kol_utama"]), key="pred_data")
                metode = c2.selectbox("Metode", ["Garis tren", "Rata-rata pertumbuhan"], key="pred_metode")
                n = c3.slider("Tahun ke depan", 1, 3, 1, key="pred_n")
                pr = buat_prediksi(keu["Tahun"], keu[pilih], n, metode)
                fig = grafik_garis(
                    keu["Tahun"].tolist(), (keu[pilih] / 1e9).tolist(), "Data nyata (Rp miliar)", "",
                    pr[0] if pr else None, [v / 1e9 for v in pr[1]] if pr else None, tinggi=320,
                )
                gambar(fig, "g3")
                if pr:
                    st.markdown(" · ".join(f"**{t}**: {rp(v)}" for t, v in zip(*pr)))

    with t_multi:
        with kartu("multi_viz", "Visualisasi Interaktif Multi-Daerah / Multi-Perusahaan"):
            vtype = st.radio("Kategori Objek", ["daerah", "perusahaan"], format_func=lambda x: "Daerah" if x == "daerah" else "Perusahaan", horizontal=True, key="dg_vtype")
            df_v = build_comparison_dataframe(ss.active_project_id, vtype)
            if df_v.empty:
                st.info(f"Belum ada data {vtype} di project aktif. Tambahkan melalui menu Perbandingan.")
            else:
                ents_v = sorted(df_v["Entitas"].unique())
                yrs_v = sorted(df_v["Tahun"].unique())
                inds_v = [c for c in (INDIKATOR_DAERAH if vtype == "daerah" else INDIKATOR_PERUSAHAAN) if c in df_v.columns and df_v[c].notna().any()]
                vc1, vc2, vc3, vc4 = st.columns(4)
                s_e = vc1.multiselect("Pilih Objek", ents_v, default=ents_v, key="dg_ve")
                s_y = vc2.multiselect("Pilih Tahun", yrs_v, default=yrs_v, key="dg_vy")
                s_i = vc3.selectbox("Indikator", inds_v, key="dg_vi")
                s_ct = vc4.selectbox("Jenis Grafik", [
                    "Grafik Batang", "Grafik Garis", "Grafik Perbandingan",
                    "Grafik Pertumbuhan", "Grafik Tren", "Grafik Persentase",
                    "Grafik Rasio", "Grafik Komposisi",
                ], key="dg_vct")
                df_vf = build_comparison_dataframe(ss.active_project_id, vtype, s_e, s_y)
                fig_mv = render_comparison_chart(df_vf, s_ct, s_i, tinggi=400)
                if fig_mv is not None:
                    gambar(fig_mv, "dg_mv_plot")


# ==============================================================
#           HALAMAN LAPORAN KUSTOM & PREVIEW
# ==============================================================
def hal_laporan():
    all_projs = list_projects()
    p_map = {p["id"]: p["name"] for p in all_projs}

    with kartu("lap_cfg", "📄 Download Laporan yang Bisa Disesuaikan",
               "Centang bagian laporan, pilih daerah/perusahaan, pilih tahun atau rentang tahun, lihat preview, lalu unduh."):
        top1, top2 = st.columns([1.5, 2.5])
        sel_proj_id = top1.selectbox(
            "Project Sumber", [p["id"] for p in all_projs],
            index=[p["id"] for p in all_projs].index(ss.active_project_id),
            format_func=lambda x: p_map[x], key="lap_proj",
        )
        if sel_proj_id != ss.active_project_id:
            load_project_into_session(sel_proj_id)
            st.rerun()

        b_all, b_none, _ = top2.columns([1.2, 1.4, 1.4])
        if b_all.button("☑️ Pilih Seluruh Laporan", key="lap_sel_all", width="stretch"):
            for s in BAGIAN_LAPORAN:
                ss[f"lap_sec_{s}"] = True
            st.rerun()
        if b_none.button("☐ Batalkan Seluruh Pilihan", key="lap_sel_none", width="stretch"):
            for s in BAGIAN_LAPORAN:
                ss[f"lap_sec_{s}"] = False
            st.rerun()

        st.markdown("**1. Pilih Bagian Laporan:**")
        chk_cols = st.columns(3)
        selected_sections = []
        for idx, sec in enumerate(BAGIAN_LAPORAN):
            if f"lap_sec_{sec}" not in ss:
                ss[f"lap_sec_{sec}"] = sec in ("Ringkasan Eksekutif", "Analisis Keuangan", "Kesimpulan", "Rekomendasi")
            if chk_cols[idx % 3].checkbox(sec, key=f"lap_sec_{sec}"):
                selected_sections.append(sec)

        st.markdown("**2. Pilih Daerah / Perusahaan & Periode Tahun:**")
        d_ents = [e["name"] for e in list_entities(sel_proj_id, "daerah")]
        p_ents = [e["name"] for e in list_entities(sel_proj_id, "perusahaan")]
        df_d_all = build_comparison_dataframe(sel_proj_id, "daerah")
        df_p_all = build_comparison_dataframe(sel_proj_id, "perusahaan")
        yrs_avail = sorted(set(
            (df_d_all["Tahun"].tolist() if not df_d_all.empty else [])
            + (df_p_all["Tahun"].tolist() if not df_p_all.empty else [])
            + (H["keu"]["Tahun"].tolist() if not H["keu"].empty else [])
        )) or [2022, 2023, 2024]

        o1, o2, o3 = st.columns(3)
        sel_daerah = o1.multiselect("Pilih Daerah Tertentu", d_ents, default=d_ents, key="lap_daerah")
        sel_perusahaan = o2.multiselect("Pilih Perusahaan Tertentu", p_ents, default=p_ents, key="lap_perush")
        yr_mode = o3.radio("Mode Filter Tahun", ["Pilih Tahun Tertentu", "Rentang Tahun"], horizontal=True, key="lap_ymode")
        if yr_mode == "Pilih Tahun Tertentu":
            sel_years = st.multiselect("Tahun Data", yrs_avail, default=yrs_avail, key="lap_yrs")
        else:
            r1, r2 = st.columns(2)
            y_from = r1.selectbox("Dari Tahun", yrs_avail, index=0, key="lap_y1")
            y_to = r2.selectbox("Sampai Tahun", yrs_avail, index=len(yrs_avail) - 1, key="lap_y2")
            sel_years = [y for y in yrs_avail if y_from <= y <= y_to]

    if not selected_sections:
        st.warning("Pilih minimal satu bagian laporan untuk melihat preview dan mengunduh.")
        return

    bundle = build_custom_report_bundle(sel_proj_id, H, selected_sections, sel_daerah, sel_perusahaan, sel_years)

    # -------- PREVIEW LAPORAN --------
    with kartu("lap_prev", "👁️ Preview Laporan Sebelum Download", "Hanya memuat bagian, objek, dan tahun yang Anda pilih."):
        st.markdown(
            f"**Project:** {bundle['project_name']} &nbsp;|&nbsp; "
            f"**Tanggal:** {bundle['generated_at']} &nbsp;|&nbsp; "
            f"**Tahun:** {', '.join(map(str, bundle['sel_years'])) or '-'}"
        )
        if bundle["sel_daerah"]:
            st.markdown(f"**Daerah:** {', '.join(bundle['sel_daerah'])}")
        if bundle["sel_perusahaan"]:
            st.markdown(f"**Perusahaan:** {', '.join(bundle['sel_perusahaan'])}")
        st.markdown("---")

        secs = set(bundle["sections"])
        if "Ringkasan Eksekutif" in secs:
            st.markdown("#### Ringkasan Eksekutif")
            for ln in bundle["exec_lines"]:
                st.markdown(f"- {ln}")

        if "Analisis Risiko" in secs:
            st.markdown("#### Analisis Risiko")
            if bundle["risiko"]:
                st.dataframe(pd.DataFrame([
                    {"Tahun": r["Tahun"], "Skor": angka(r["Skor"], 1),
                     "Tingkat": tingkat_risiko(r["Skor"], ss.batas), **r["Kategori"]}
                    for r in bundle["risiko"]
                ]), hide_index=True, width="stretch")
            else:
                st.caption("Tidak ada data risiko pada tahun terpilih.")

        if "Analisis Keuangan" in secs:
            st.markdown("#### Analisis Keuangan")
            fin_tables = extract_financial_report_tables(bundle)
            if not fin_tables:
                st.caption("Tidak ada data keuangan pada filter yang dipilih.")
            for t_title, t_df in fin_tables:
                st.caption(t_title)
                st.dataframe(t_df, hide_index=True, width="stretch")

        if "Analisis Perpajakan" in secs:
            st.markdown("#### Analisis Perpajakan")
            if not bundle["pj"].empty:
                st.dataframe(bundle["pj"], hide_index=True, width="stretch")
            else:
                st.caption("Tidak ada data pajak pada tahun terpilih.")

        if "Analisis Perbandingan Daerah" in secs and bundle["ana_daerah"]:
            st.markdown("#### Analisis Perbandingan Daerah")
            st.dataframe(bundle["ana_daerah"]["extremes_df"], hide_index=True, width="stretch")
            if not bundle["ana_daerah"]["gap_df"].empty:
                st.dataframe(bundle["ana_daerah"]["gap_df"], hide_index=True, width="stretch")

        if "Analisis Perbandingan Perusahaan" in secs and bundle["ana_perusahaan"]:
            st.markdown("#### Analisis Perbandingan Perusahaan")
            st.dataframe(bundle["ana_perusahaan"]["extremes_df"], hide_index=True, width="stretch")
            if not bundle["ana_perusahaan"]["gap_df"].empty:
                st.dataframe(bundle["ana_perusahaan"]["gap_df"], hide_index=True, width="stretch")

        if "Analisis Antar Tahun" in secs:
            st.markdown("#### Analisis Antar Tahun (Pertumbuhan & Tren)")
            if bundle["ana_daerah"] and not bundle["ana_daerah"]["growth_df"].empty:
                st.dataframe(bundle["ana_daerah"]["growth_df"], hide_index=True, width="stretch")
            if bundle["ana_perusahaan"] and not bundle["ana_perusahaan"]["growth_df"].empty:
                st.dataframe(bundle["ana_perusahaan"]["growth_df"], hide_index=True, width="stretch")

        if "Tabel Data" in secs:
            st.markdown("#### Tabel Data Terfilter")
            if not bundle["df_daerah"].empty:
                st.dataframe(bundle["df_daerah"], hide_index=True, width="stretch")
            if not bundle["df_perusahaan"].empty:
                st.dataframe(bundle["df_perusahaan"], hide_index=True, width="stretch")
            if bundle["df_daerah"].empty and bundle["df_perusahaan"].empty and not bundle["keu"].empty:
                st.dataframe(bundle["keu"], hide_index=True, width="stretch")

        if "Grafik dan Visualisasi" in secs:
            st.markdown("#### Grafik dan Visualisasi")
            has_chart = False
            if not bundle["df_daerah"].empty:
                c_col = "PAD_Realisasi" if "PAD_Realisasi" in bundle["df_daerah"].columns else "Total_Pendapatan"
                if c_col in bundle["df_daerah"].columns:
                    fig_d = render_comparison_chart(bundle["df_daerah"], "Grafik Garis", c_col, 300)
                    if fig_d is not None:
                        gambar(fig_d, "prev_g_daerah")
                        has_chart = True
            if not bundle["df_perusahaan"].empty:
                c_col = "Pendapatan" if "Pendapatan" in bundle["df_perusahaan"].columns else "Laba_Bersih"
                if c_col in bundle["df_perusahaan"].columns:
                    fig_p = render_comparison_chart(bundle["df_perusahaan"], "Grafik Garis", c_col, 300)
                    if fig_p is not None:
                        gambar(fig_p, "prev_g_perush")
                        has_chart = True
            if not has_chart and not bundle["pj"].empty:
                tot_pj = bundle["pj"].groupby("Tahun")["Realisasi"].sum()
                gambar(grafik_batang(tot_pj.index, {"Realisasi Pajak": tot_pj.values}, 280), "prev_g_pajak")

        if "Kesimpulan" in secs:
            st.markdown("#### Kesimpulan")
            for c_ln in bundle["conclusions"]:
                st.markdown(f"- {c_ln}")

        if "Rekomendasi" in secs:
            st.markdown("#### Rekomendasi")
            for i, r_ln in enumerate(bundle["recommendations"], 1):
                st.markdown(f"{i}. {r_ln}")

        st.caption(CATATAN_AI)

    # -------- TOMBOL DOWNLOAD MULTI FORMAT --------
    with kartu("lap_dl", "⬇️ Unduh Laporan"):
        nm = (bundle["project_name"] or "RISKOVA").replace(" ", "_")
        d1, d2, d3, d4, d5 = st.columns(5)
        try:
            d1.download_button(
                "📄 Unduh PDF", laporan_pdf_custom(bundle),
                f"Laporan_RISKOVA_{nm}.pdf", "application/pdf", width="stretch", key="dl_c_pdf",
            )
        except Exception as e:
            d1.error(f"PDF gagal: {e}")

        try:
            d2.download_button(
                "📊 Unduh Excel", laporan_excel_custom(bundle),
                f"Laporan_RISKOVA_{nm}.xlsx", width="stretch", key="dl_c_xlsx",
            )
        except Exception as e:
            d2.error(f"Excel gagal: {e}")

        d3.download_button(
            "🧾 Unduh CSV", laporan_csv_custom(bundle),
            f"Laporan_RISKOVA_{nm}.csv", "text/csv", width="stretch", key="dl_c_csv",
        )

        try:
            d4.download_button(
                "📝 Unduh Word", laporan_docx_custom(bundle),
                f"Laporan_RISKOVA_{nm}.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                width="stretch", key="dl_c_docx",
            )
        except Exception as e:
            d4.error(f"Word gagal: {e}")

        simpan = {
            "sektor": sektor, "nama": nama, "pajak": daftar_pajak, "th_awal": int(th_awal),
            "th_akhir": int(th_akhir), "bobot": ss.bobot, "batas": ss.batas,
            "tarif": json.loads(ss.tarif.to_json(orient="records")),
        }
        d5.download_button(
            "⚙️ Simpan Pengaturan", json.dumps(simpan, indent=2),
            f"Pengaturan_RISKOVA_{nm}.json", width="stretch", key="unduh_json",
        )


def hal_pengaturan():
    with kartu("set_ai", "Kunci API Groq (untuk Chat AI)"):
        st.write("Status: " + ("✅ kunci tersedia" if kunci_api() else "❌ belum ada kunci"))
        k = st.text_input(
            "Kunci API Groq", value=ss.api_key, type="password", placeholder="gsk_...", key="in_api",
            help="Dipakai selama sesi berjalan. Untuk permanen, simpan GROQ_API_KEY di Streamlit Secrets.",
        )
        m = st.selectbox("Model", MODEL_GROQ, index=MODEL_GROQ.index(ss.model), key="in_model")
        if k != ss.api_key or m != ss.model:
            ss.api_key, ss.model = k, m
            save_setting_db("model", m)
            st.toast("Pengaturan AI disimpan.")
            st.rerun()

    with kartu("set_bobot", "Bobot risiko (%)", "Tersimpan permanen ke database."):
        kol = st.columns(4)
        baru = {
            kat: kol[i].number_input(kat, 0, 100, int(ss.bobot[kat]), 1, key=f"bobot_{kat}")
            for i, kat in enumerate(KATEGORI_RISIKO)
        }
        if sum(baru.values()) == 0:
            st.error("Total bobot tidak boleh 0.")
        elif baru != ss.bobot:
            ss.bobot = baru
            save_setting_db("bobot", baru)
            st.toast("Bobot risiko disimpan.")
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
            save_setting_db("batas", ss.batas)
            st.toast("Batas tingkat risiko disimpan.")
            st.rerun()

    with kartu("set_buka", "Buka kembali pengaturan & tarif"):
        f = st.file_uploader("File pengaturan (.json) dari menu Laporan", type=["json"], key="buka_json")
        if f and st.button("Terapkan", key="btn_terap"):
            try:
                d = json.load(f)
                ss.bobot, ss.batas = d["bobot"], d["batas"]
                save_setting_db("bobot", ss.bobot)
                save_setting_db("batas", ss.batas)
                t = pd.DataFrame(d["tarif"])
                ss.tarif = t[KOLOM_TARIF] if not t.empty else tarif_kosong([], th_awal)
                save_tarif_db(ss.active_project_id, sektor, ss.tarif)
                ss.tarif_ver += 1
                st.success("Bobot, batas, dan tarif sudah diterapkan dan disimpan.")
            except Exception as e:
                st.error(f"File tidak bisa dibaca: {e}")

    with kartu("set_reset", "Data"):
        if st.button("Kembali ke data contoh (untuk analisis tunggal)", key="btn_reset"):
            ss.keu, ss.pajak = contoh_data(sektor)
            ss.data_contoh, ss.dokumen = True, ""
            save_project_workspace_state(
                ss.active_project_id, sektor, nama, th_awal, th_akhir,
                daftar_pajak, ss.keu, ss.pajak, "", True,
            )
            st.toast("Dikembalikan ke data contoh.")
            st.rerun()


HALAMAN = {
    "Dashboard": hal_dashboard,
    "Chat AI": hal_chat,
    "Riwayat Chat": hal_riwayat_chat,
    "Projects": hal_projects,
    "Analisis Risiko": hal_risiko,
    "Analisis Pajak": hal_pajak,
    "Analisis Keuangan": hal_keuangan,
    "Perbandingan": hal_perbandingan,
    "Data & Grafik": hal_data_grafik,
    "Laporan": hal_laporan,
    "Pengaturan": hal_pengaturan,
}

with kiri:
    kepala()
    HALAMAN[page]()

# -------------- PANEL KANAN: KESIMPULAN & RINGKASAN ------------
if kanan is not None:
    with kanan:
        with kartu("patuh", "Kepatuhan Wajib Pajak" if pemda else "Kepatuhan Pajak"):
            if ada(H["kepatuhan"]):
                v = H["kepatuhan"]
                gambar(grafik_donut(["Patuh", "Belum"], [v, max(0, 100 - v)], pct(v), [HIJAU, "#E1E7F2"], 190), "donut_patuh")
                label = "Sangat Baik" if v >= 85 else "Baik" if v >= 70 else "Cukup" if v >= 50 else "Rendah"
                st.markdown(
                    f"<div class='rk-center'>{pil(label, 'Rendah' if v >= 70 else 'Sedang' if v >= 50 else 'Tinggi')}</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.caption(
                    "Data belum tersedia. " + (
                        "Lengkapi kolom WP_Terdaftar dan WP_Patuh."
                        if pemda else "Isi tarif agar pajak terhitung bisa dibandingkan dengan pembayaran."
                    )
                )
        with kartu("ringkas", "Ringkasan Data"):
            st.markdown(
                f"<div class='rk-sub'>{H['label_utama']}</div><div class='rk-big'>{rp(H['nilai_utama'])}</div>",
                unsafe_allow_html=True,
            )
            if H["prediksi"]:
                st.markdown(
                    f"<div class='rk-sub' style='margin-top:8px'>Prediksi {H['prediksi'][0][0]}</div>"
                    f"<div style='font-weight:700;color:{NAVY}'>{rp(H['prediksi'][1][0])}</div>"
                    f"<div class='rk-sub'>Tren linear dari {len(H['keu'])} tahun data</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown("<div class='rk-sub' style='margin-top:8px'>Prediksi butuh minimal 3 tahun data</div>", unsafe_allow_html=True)
        with kartu("simpul", "Kesimpulan Umum"):
            st.write(H["kesimpulan"])
            st.caption(("Angka berasal dari data contoh. " if ss.data_contoh else "") + CATATAN_AI)
