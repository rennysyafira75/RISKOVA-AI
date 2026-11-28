# ==============================================================
# RISKOVA AI - Platform AI Analisis Risiko, Perpajakan, Keuangan,
# Perbandingan Multi-Daerah/Perusahaan, Visualisasi & Laporan Kustom
#
# Cara menjalankan di komputer :  streamlit run app.py
# Kunci API Groq               :  isi GROQ_API_KEY di Streamlit Secrets
#                                 (atau ketik di menu Pengaturan)
#
# Prinsip: semua ANGKA dihitung oleh rumus di file ini.
# AI (Groq) hanya menjelaskan angka yang sudah dihitung.
# ==============================================================
from __future__ import annotations

import datetime as dt
import io
import json
import os
import re
import sqlite3
import uuid
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from typing import Any, Callable, Dict, List, Optional, Tuple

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


# ==============================================================
#                KONSTANTA, WARNA & MESIN RUMUS
# ==============================================================
# ------------------------ WARNA & KONSTANTA -------------------------
NAVY, BIRU, BIRU_MUDA = "#14274E", "#2F5FD0", "#6E98F0"
HIJAU, KUNING, MERAH, ABU = "#1F9D74", "#F2B632", "#E5534B", "#5B6B8C"

SEKTOR = ["Pemerintah Daerah", "Swasta"]
MENU = [
    "Dashboard",
    "Chat AI",
    "Riwayat Chat",
    "Projects",
    "Analisis Risiko",
    "Analisis Pajak",
    "Analisis Keuangan",
    "Perbandingan Daerah",
    "Perbandingan Perusahaan",
    "Data & Grafik",
    "Laporan",
    "Pengaturan",
]
PROJECT_CATEGORIES = [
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
        "Pajak Hotel", "Pajak Restoran", "Pajak Hiburan", "Pajak Parkir",
        "Pajak Reklame", "PBB-P2", "BPHTB",
    ],
    "Swasta": ["PPh Badan", "PPN", "PPh 21", "PPh 22", "PPh 23", "PPh Final", "PBB"],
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
KOLOM_PERUSAHAAN_EKSTRA = [
    "Pendapatan",
    "Beban",
    "Laba_Kotor",
    "Arus_Kas_Operasi",
    "Arus_Kas_Investasi",
    "Arus_Kas_Pendanaan",
    "Arus_Kas_Bersih",
]
KOLOM_PAJAK = ["Tahun", "Jenis_Pajak", "Golongan", "Dasar_Pengenaan", "Target", "Realisasi"]
KOLOM_PAJAK_OPSIONAL = ["WP_Terdaftar", "WP_Patuh"]
KOLOM_TARIF = [
    "Jenis_Pajak", "Golongan", "Tarif_Persen", "Batas_Maks_Persen",
    "Sumber_Aturan", "Berlaku_Mulai",
]
KATEGORI_RISIKO = ["Keuangan", "Kepatuhan", "Operasional", "Indikasi Fraud"]
MODEL_GROQ = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
CATATAN_AI = (
    "Hasil ini adalah alat bantu, bukan pengganti audit, konsultasi pajak, "
    "atau penilaian profesional."
)

WARNA_TINGKAT = {
    "Rendah": ("#D8F3E7", HIJAU),
    "Sedang": ("#FDEDC2", "#8A6100"),
    "Tinggi": ("#FBD9D6", MERAH),
    "Kritis": ("#E5534B", "#FFFFFF"),
    "–": ("#E6EAF2", ABU),
}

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

ATURAN_AI = """Kamu adalah RISKOVA AI, asisten analis keuangan, pajak, dan risiko untuk pemerintah daerah dan swasta di Indonesia.
Aturan wajib:
1. Semua angka sudah dihitung oleh sistem dan ada di bagian DATA. Pakai angka itu apa adanya. Jangan menghitung ulang dengan hasil berbeda dan jangan mengarang angka.
2. Jika data yang ditanyakan tidak ada, katakan dengan jelas bahwa datanya belum tersedia.
3. Jangan menyebut tarif pajak sebagai fakta bila pengguna belum mengisinya; minta pengguna mengisi dari Perda / aturan yang berlaku.
4. Jangan menyimpulkan adanya fraud. Tulis sebagai indikasi yang perlu ditinjau.
5. Sebutkan asumsi dan keterbatasan data bila relevan. Prediksi bukan jaminan.
6. Jawab dalam bahasa Indonesia yang sederhana, ringkas, dan terstruktur. Boleh memakai tabel markdown.
7. Ingatkan bahwa hasil adalah alat bantu, bukan pengganti audit atau konsultasi pajak, bila pengguna akan memakainya untuk keputusan resmi."""


# ---------------------- FORMAT ANGKA ---------------------------
def ada(x: Any) -> bool:
    if x is None:
        return False
    try:
        if isinstance(x, float) and np.isnan(x):
            return False
        if pd.isna(x):
            return False
    except Exception:
        pass
    return True


def angka(x: Any, d: int = 2) -> str:
    if not ada(x):
        return "–"
    try:
        v = float(x)
    except Exception:
        return "–"
    return f"{v:,.{d}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def pct(x: Any, d: int = 1) -> str:
    return "–" if not ada(x) else angka(x, d) + "%"


def rp(x: Any) -> str:
    if not ada(x):
        return "–"
    try:
        v = float(x)
    except Exception:
        return "–"
    a = abs(v)
    if a >= 1e12:
        return f"Rp{angka(v / 1e12)} Triliun"
    if a >= 1e9:
        return f"Rp{angka(v / 1e9)} Miliar"
    if a >= 1e6:
        return f"Rp{angka(v / 1e6)} Juta"
    return f"Rp{angka(v, 0)}"


def bagi(a: Any, b: Any) -> float:
    try:
        if not ada(a) or not ada(b) or float(b) == 0:
            return np.nan
        return float(a) / float(b)
    except Exception:
        return np.nan


def batasi(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return float(max(lo, min(hi, x)))


def format_nilai_indikator(nama_indikator: str, val: Any, unit: str = "") -> str:
    if not ada(val):
        return "–"
    u = unit
    if not u:
        if nama_indikator in ARTI_RASIO:
            u = ARTI_RASIO[nama_indikator][1]
        elif any(k in nama_indikator.lower() for k in ["persen", "pertumbuhan", "margin", "efisiensi", "rasio_", "porsi", "efektivitas", "kemandirian", "desentralisasi", "roa", "roe", "skor"]):
            u = "%" if "rasio_" not in nama_indikator.lower() else "%"
        elif any(k in nama_indikator.lower() for k in ["ratio", "perputaran", "debt to"]):
            u = "x"
        else:
            u = "Rp"
    if u == "Rp":
        return rp(val)
    if u == "%":
        return pct(val, 1)
    if u == "x":
        return f"{angka(val, 2)}x"
    return angka(val, 2)


# ------------------------ DATA CONTOH --------------------------
def contoh_data(sektor: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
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
                "Tahun": th,
                "Jenis_Pajak": jenis,
                "Golongan": gol,
                "Dasar_Pengenaan": d,
                "Target": d * kira,
                "Realisasi": d * kira * (0.93 + 0.02 * i),
            }
            if sektor == "Pemerintah Daerah":
                b["WP_Terdaftar"] = int(wp * (1 + 0.04 * i))
                b["WP_Patuh"] = int(wp * (1 + 0.04 * i) * (patuh + 0.03 * i))
            baris.append(b)
    return keu, pd.DataFrame(baris)


def tarif_kosong(daftar_pajak: List[str], tahun_awal: int) -> pd.DataFrame:
    return pd.DataFrame({
        "Jenis_Pajak": pd.Series(list(daftar_pajak), dtype="object"),
        "Golongan": pd.Series([""] * len(daftar_pajak), dtype="object"),
        "Tarif_Persen": pd.Series([np.nan] * len(daftar_pajak), dtype="float"),
        "Batas_Maks_Persen": pd.Series([np.nan] * len(daftar_pajak), dtype="float"),
        "Sumber_Aturan": pd.Series([""] * len(daftar_pajak), dtype="object"),
        "Berlaku_Mulai": pd.Series([int(tahun_awal)] * len(daftar_pajak), dtype="int"),
    })


# ----------------------- BACA UNGGAHAN -------------------------
def rapikan(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip().replace(" ", "_") for c in df.columns]
    return df.dropna(how="all")


def baca_portal_apbd(isi: bytes) -> Optional[Dict[str, Tuple[float, float]]]:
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
    akun: Dict[str, Tuple[float, float]] = {}
    for b in baris[1:]:
        if len(b) < 3:
            continue
        try:
            nilai = (float(b[1]), float(b[2]))
        except ValueError:
            continue
        akun.setdefault(b[0].lower(), nilai)
    return akun or None


def apbd_ke_tabel(akun: Dict[str, Tuple[float, float]], tahun: int) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Akun Portal APBD -> satu baris data keuangan + satu baris pajak (total Pajak Daerah)."""
    def a(nm: str, i: int) -> float:
        v = akun.get(nm.lower())
        return v[i] if v else np.nan

    def jumlah(daftar: List[str], i: int) -> float:
        v = [a(n, i) for n in daftar]
        v = [x for x in v if ada(x)]
        return sum(v) if v else np.nan

    keu = {
        "Tahun": int(tahun),
        "PAD_Target": a("PAD", 0),
        "PAD_Realisasi": a("PAD", 1),
        "Pendapatan_Transfer": jumlah(
            ["Pendapatan Transfer Pemerintah Pusat", "Pendapatan Transfer Antar Daerah"], 1
        ),
        "Total_Pendapatan": a("Pendapatan Daerah", 1),
        "Belanja_Anggaran": a("Belanja Daerah", 0),
        "Belanja_Realisasi": a("Belanja Daerah", 1),
        "Belanja_Operasi": jumlah(
            [
                "Belanja Pegawai", "Belanja Barang dan Jasa", "Belanja Bunga",
                "Belanja Subsidi", "Belanja Hibah", "Belanja Bantuan Sosial",
            ],
            1,
        ),
        "Belanja_Modal": a("Belanja Modal", 1),
    }
    pajak = {
        "Tahun": int(tahun),
        "Jenis_Pajak": "Pajak Daerah",
        "Golongan": "",
        "Dasar_Pengenaan": np.nan,
        "Target": a("Pajak Daerah", 0),
        "Realisasi": a("Pajak Daerah", 1),
    }
    return keu, pajak


def baca_unggahan(berkas_list: List[Any], tahun_portal: Optional[Dict[str, int]] = None):
    """Excel/CSV -> tabel. File Portal APBD -> satu tahun per file. Word/PDF -> teks saja."""
    keu = pajak = None
    teks, pesan = [], []
    tahun_portal = tahun_portal or {}
    brs_keu, brs_pajak = [], []
    for f in berkas_list:
        nama = f.name.lower()
        try:
            if nama.endswith((".xlsx", ".xls")):
                raw = f.getvalue()
                akun = baca_portal_apbd(raw)
                if akun is not None:
                    th = tahun_portal.get(f.name)
                    if th is None:
                        pesan.append(f"{f.name}: pilih tahunnya dulu di bawah kotak unggah.")
                        continue
                    if any(b["Tahun"] == int(th) for b in brs_keu):
                        pesan.append(f"{f.name}: tahun {th} sudah dipakai file lain, file ini dilewati.")
                        continue
                    k, p = apbd_ke_tabel(akun, int(th))
                    brs_keu.append(k)
                    brs_pajak.append(p)
                    continue
                for _, df in pd.read_excel(io.BytesIO(raw), sheet_name=None).items():
                    df = rapikan(df)
                    if "Jenis_Pajak" in df.columns:
                        pajak = df
                    elif "Tahun" in df.columns:
                        keu = df
            elif nama.endswith(".csv"):
                df = rapikan(pd.read_csv(io.BytesIO(f.getvalue()), sep=None, engine="python"))
                if "Jenis_Pajak" in df.columns:
                    pajak = df
                elif "Tahun" in df.columns:
                    keu = df
                else:
                    pesan.append(f"{f.name}: kolom 'Tahun' tidak ditemukan.")
            elif nama.endswith(".pdf"):
                from pypdf import PdfReader
                teks.append("\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(f.getvalue())).pages))
            elif nama.endswith(".docx"):
                import docx
                doc = docx.Document(io.BytesIO(f.getvalue()))
                parts = [p.text for p in doc.paragraphs if p.text.strip()]
                for tb in doc.tables:
                    for row in tb.rows:
                        parts.append(" | ".join(c.text.strip() for c in row.cells))
                teks.append("\n".join(parts))
            else:
                pesan.append(f"{f.name}: format belum didukung.")
        except Exception as e:
            pesan.append(f"{f.name}: gagal dibaca ({e}).")
    if brs_keu:
        keu = pd.DataFrame(brs_keu).sort_values("Tahun").reset_index(drop=True)
        pajak = pd.DataFrame(brs_pajak).sort_values("Tahun").reset_index(drop=True)
    return keu, pajak, "\n\n".join(teks), pesan


def _parse_number_id(raw_str: str) -> float:
    s = re.sub(r"[^\d,.\-]", "", str(raw_str or "").strip())
    if not s or s in ("-", ".", ","):
        return np.nan
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts[-1]) == 3 and len(parts[0]) <= 3:
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return np.nan


def parse_entity_year_file(
    uploaded_file: Any,
    entity_type: str,
    target_year: int,
) -> Dict[str, Any]:
    """
    Baca 1 file (Excel, CSV, Portal APBD XML, PDF, Word) untuk entitas & tahun tertentu.
    Mengembalikan:
      keu_dict: dict kolom numerik keuangan (hanya untuk target_year jika ada beberapa tahun, atau baris pertama)
      pajak_list: list dict pajak untuk target_year
      custom_dict: dict indikator tambahan non-standar dari file
      doc_text: teks dokumen jika PDF/Word
      source_type: label sumber dokumen
      messages: list warning/info
    """
    sektor = "Pemerintah Daerah" if entity_type == "daerah" else "Swasta"
    std_cols = set(KOLOM_KEU[sektor] + KOLOM_PERUSAHAAN_EKSTRA)
    nama = uploaded_file.name
    low = nama.lower()
    raw = uploaded_file.getvalue()
    keu_dict: Dict[str, Any] = {}
    pajak_list: List[Dict[str, Any]] = []
    custom_dict: Dict[str, Any] = {}
    doc_text = ""
    messages: List[str] = []
    source_type = "Upload"

    def extract_from_keu_df(df: pd.DataFrame):
        nonlocal keu_dict, custom_dict
        df = rapikan(df)
        if df.empty:
            return
        if "Tahun" in df.columns:
            df["_th"] = pd.to_numeric(df["Tahun"], errors="coerce")
            sub = df[df["_th"] == int(target_year)]
            if sub.empty:
                messages.append(
                    f"File {nama} tidak memuat baris Tahun={target_year}; baris pertama tidak otomatis dipaksakan jika beda tahun."
                )
                if len(df) == 1 and df["_th"].isna().all():
                    row = df.iloc[0]
                else:
                    return
            else:
                row = sub.iloc[0]
        else:
            # Cek format key-value (Indikator | Nilai)
            cols_low = [c.lower() for c in df.columns]
            if len(df.columns) >= 2 and any(k in cols_low[0] for k in ["indikator", "akun", "komponen", "keterangan", "pos"]):
                for _, r in df.iterrows():
                    k = str(r.iloc[0]).strip().replace(" ", "_")
                    v = _parse_number_id(r.iloc[1]) if isinstance(r.iloc[1], str) else pd.to_numeric(r.iloc[1], errors="coerce")
                    if k and ada(v):
                        if k in std_cols:
                            keu_dict[k] = float(v)
                        else:
                            custom_dict[k] = float(v)
                return
            row = df.iloc[0]

        for col in df.columns:
            if col in ("Tahun", "_th"):
                continue
            val = row[col]
            num = _parse_number_id(val) if isinstance(val, str) else pd.to_numeric(val, errors="coerce")
            if ada(num):
                if col in std_cols:
                    keu_dict[col] = float(num)
                else:
                    custom_dict[col] = float(num)

    def extract_from_pajak_df(df: pd.DataFrame):
        nonlocal pajak_list
        df = rapikan(df)
        if "Jenis_Pajak" not in df.columns:
            return
        if "Tahun" in df.columns:
            df["_th"] = pd.to_numeric(df["Tahun"], errors="coerce")
            sub = df[df["_th"] == int(target_year)]
            if sub.empty:
                return
            df = sub
        for _, r in df.iterrows():
            pajak_list.append({
                "Tahun": int(target_year),
                "Jenis_Pajak": str(r.get("Jenis_Pajak", "")).strip(),
                "Golongan": str(r.get("Golongan", "") or "").strip(),
                "Dasar_Pengenaan": float(pd.to_numeric(r.get("Dasar_Pengenaan"), errors="coerce")) if ada(pd.to_numeric(r.get("Dasar_Pengenaan"), errors="coerce")) else None,
                "Target": float(pd.to_numeric(r.get("Target"), errors="coerce")) if ada(pd.to_numeric(r.get("Target"), errors="coerce")) else None,
                "Realisasi": float(pd.to_numeric(r.get("Realisasi"), errors="coerce")) if ada(pd.to_numeric(r.get("Realisasi"), errors="coerce")) else None,
            })

    try:
        if low.endswith((".xlsx", ".xls")):
            akun = baca_portal_apbd(raw)
            if akun is not None:
                source_type = f"Portal APBD ({nama})"
                k, p = apbd_ke_tabel(akun, int(target_year))
                keu_dict = {kk: float(vv) for kk, vv in k.items() if kk != "Tahun" and ada(vv)}
                pajak_list = [p]
            else:
                source_type = f"Excel ({nama})"
                sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None)
                for _, df in sheets.items():
                    df_c = rapikan(df)
                    if "Jenis_Pajak" in df_c.columns:
                        extract_from_pajak_df(df_c)
                    else:
                        extract_from_keu_df(df_c)
        elif low.endswith(".csv"):
            source_type = f"CSV ({nama})"
            df = rapikan(pd.read_csv(io.BytesIO(raw), sep=None, engine="python"))
            if "Jenis_Pajak" in df.columns:
                extract_from_pajak_df(df)
            else:
                extract_from_keu_df(df)
        elif low.endswith(".pdf"):
            source_type = f"PDF ({nama})"
            from pypdf import PdfReader
            doc_text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(raw)).pages)
            messages.append(
                f"Teks PDF {nama} berhasil diekstrak ({len(doc_text)} karakter). "
                "Untuk akurasi perhitungan, pastikan angka numerik diverifikasi di form Input Manual."
            )
        elif low.endswith(".docx"):
            source_type = f"Dokumen Word ({nama})"
            import docx
            doc = docx.Document(io.BytesIO(raw))
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for tb in doc.tables:
                rows_txt = []
                for row in tb.rows:
                    cells = [c.text.strip() for c in row.cells]
                    rows_txt.append(cells)
                    parts.append(" | ".join(cells))
                if len(rows_txt) >= 2 and len(rows_txt[0]) >= 2:
                    for r in rows_txt:
                        k = str(r[0]).strip().replace(" ", "_")
                        v = _parse_number_id(r[1])
                        if k and ada(v):
                            if k in std_cols:
                                keu_dict[k] = float(v)
                            else:
                                custom_dict[k] = float(v)
            doc_text = "\n".join(parts)
            if not keu_dict and not custom_dict:
                messages.append(f"Teks dokumen Word {nama} diekstrak. Lengkapi angka di form Input Manual jika diperlukan.")
        else:
            messages.append(f"Format file {nama} tidak didukung.")
    except Exception as e:
        messages.append(f"Gagal membaca {nama}: {e}")

    return {
        "keu": keu_dict,
        "pajak": pajak_list,
        "custom": custom_dict,
        "doc_text": doc_text,
        "source_type": source_type,
        "messages": messages,
    }


def periksa_data(keu: pd.DataFrame, pajak: pd.DataFrame, sektor: str, th_awal: int, th_akhir: int, daftar_pajak: List[str]):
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
def kategori_rasio(nama: str, v: Any) -> str:
    if not ada(v):
        return "–"
    aturan = {
        "Kemandirian keuangan daerah": [(25, "Rendah sekali"), (50, "Rendah"), (75, "Sedang"), (1e9, "Tinggi")],
        "Derajat desentralisasi fiskal": [
            (10, "Sangat kurang"), (20, "Kurang"), (30, "Cukup"),
            (40, "Sedang"), (50, "Baik"), (1e9, "Sangat baik"),
        ],
        "Efektivitas PAD": [
            (60, "Tidak efektif"), (80, "Kurang efektif"), (90, "Cukup efektif"),
            (100, "Efektif"), (1e9, "Sangat efektif"),
        ],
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


def hitung_rasio(keu: pd.DataFrame, sektor: str) -> pd.DataFrame:
    hasil, pad_lalu = [], None
    if keu.empty or "Tahun" not in keu.columns:
        return pd.DataFrame(columns=["Tahun"])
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
                "Pertumbuhan PAD": (bagi(g("PAD_Realisasi"), pad_lalu) - 1) * 100 if ada(pad_lalu) and pad_lalu != 0 else np.nan,
            }
            pad_lalu = g("PAD_Realisasi")
        else:
            penjualan = g("Penjualan") if ada(g("Penjualan")) else g("Pendapatan")
            d = {
                "Tahun": int(r["Tahun"]),
                "Current ratio": bagi(g("Aset_Lancar"), g("Utang_Lancar")),
                "Quick ratio": bagi(g("Aset_Lancar") - (g("Persediaan") if ada(g("Persediaan")) else 0.0), g("Utang_Lancar")),
                "Debt to equity": bagi(g("Total_Utang"), g("Ekuitas")),
                "Debt to asset": bagi(g("Total_Utang"), g("Total_Aset")),
                "ROA": bagi(g("Laba_Bersih"), g("Total_Aset")) * 100,
                "ROE": bagi(g("Laba_Bersih"), g("Ekuitas")) * 100,
                "Net profit margin": bagi(g("Laba_Bersih"), penjualan) * 100,
                "Perputaran persediaan": bagi(g("HPP"), g("Persediaan")),
                "Perputaran piutang": bagi(penjualan, g("Piutang")),
            }
        hasil.append(d)
    return pd.DataFrame(hasil)


def cari_tarif(tarif: pd.DataFrame, jenis: Any, golongan: Any, tahun: int) -> float:
    """Riwayat tarif: dipakai versi terbaru yang 'Berlaku_Mulai'-nya <= tahun data."""
    if tarif is None or tarif.empty:
        return np.nan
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


def hitung_pajak(pajak: pd.DataFrame, tarif: pd.DataFrame) -> pd.DataFrame:
    """Pajak = dasar pengenaan x tarif."""
    df = pajak.copy()
    for c in ["Dasar_Pengenaan", "Target", "Realisasi"]:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if df.empty:
        for c in ["Tarif_Persen", "Pajak_Terhitung", "Selisih_Realisasi", "Capaian_Target_Persen"]:
            df[c] = pd.Series(dtype="float")
        return df
    df["Tarif_Persen"] = [cari_tarif(tarif, r.Jenis_Pajak, r.Golongan, int(r.Tahun)) for r in df.itertuples()]
    df["Pajak_Terhitung"] = df["Dasar_Pengenaan"] * df["Tarif_Persen"] / 100
    df["Selisih_Realisasi"] = df["Realisasi"] - df["Pajak_Terhitung"]
    df["Capaian_Target_Persen"] = df["Realisasi"] / df["Target"].replace(0, np.nan) * 100
    return df


def tingkat_risiko(skor: Any, batas: Dict[str, int]) -> str:
    if not ada(skor):
        return "–"
    if skor >= batas["Kritis"]:
        return "Kritis"
    if skor >= batas["Tinggi"]:
        return "Tinggi"
    if skor >= batas["Sedang"]:
        return "Sedang"
    return "Rendah"


def hitung_risiko_tahun(th: int, keu: pd.DataFrame, rasio: pd.DataFrame, pj: pd.DataFrame, sektor: str, bobot: Dict[str, int]):
    """Skor 0-100 per kategori (makin besar makin berisiko) + penjelasan sumber datanya."""
    k = keu[keu["Tahun"] == th]
    r = rasio[rasio["Tahun"] == th]
    p = pj[pj["Tahun"] == th] if not pj.empty and "Tahun" in pj.columns else pd.DataFrame(columns=KOLOM_PAJAK + ["Pajak_Terhitung", "Selisih_Realisasi"])
    skor, sebab = {}, {}
    if k.empty or r.empty:
        return None
    k, r = k.iloc[0], r.iloc[0]

    # 1) Keuangan
    if sektor == "Pemerintah Daerah":
        gantung = bagi(k.get("Pendapatan_Transfer"), k.get("Total_Pendapatan")) * 100
        skor["Keuangan"] = batasi(gantung) if ada(gantung) else None
        sebab["Keuangan"] = f"Ketergantungan pada dana transfer {pct(gantung)} dari total pendapatan."
    else:
        der, cr = r.get("Debt to equity"), r.get("Current ratio")
        if ada(der) and ada(cr):
            skor["Keuangan"] = batasi(der * 25 + max(0, 1.5 - cr) * 40)
        else:
            skor["Keuangan"] = None
        sebab["Keuangan"] = f"Debt to equity {angka(der)}x dan current ratio {angka(cr)}x."

    # 2) Kepatuhan
    if not p.empty and {"WP_Terdaftar", "WP_Patuh"} <= set(p.columns) and pd.to_numeric(p["WP_Terdaftar"], errors="coerce").sum() > 0:
        patuh = bagi(
            pd.to_numeric(p["WP_Patuh"], errors="coerce").sum(),
            pd.to_numeric(p["WP_Terdaftar"], errors="coerce").sum(),
        ) * 100
        skor["Kepatuhan"] = batasi(100 - patuh)
        sebab["Kepatuhan"] = f"Wajib pajak patuh {pct(patuh)} dari yang terdaftar."
    elif not p.empty and "Pajak_Terhitung" in p.columns and p["Pajak_Terhitung"].notna().any():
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
        ef, serap = r.get("Efektivitas PAD"), r.get("Efisiensi belanja")
        if ada(ef) and ada(serap):
            skor["Operasional"] = batasi(max(0, 100 - ef) * 3 + abs(100 - serap) * 2)
        else:
            skor["Operasional"] = None
        sebab["Operasional"] = f"Target PAD tercapai {pct(ef)} dan serapan belanja {pct(serap)}."
    else:
        npm = r.get("Net profit margin")
        skor["Operasional"] = batasi(50 - npm * 2.5) if ada(npm) else None
        sebab["Operasional"] = f"Net profit margin {pct(npm)}."

    # 4) Indikasi fraud (hanya indikasi, bukan kesimpulan)
    if not p.empty and "Pajak_Terhitung" in p.columns and p["Pajak_Terhitung"].notna().any():
        q = p[p["Pajak_Terhitung"].notna() & (p["Pajak_Terhitung"] != 0)]
        gap = (q["Selisih_Realisasi"].abs() / q["Pajak_Terhitung"]).mean() * 100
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


def buat_prediksi(tahun: List[int], nilai: List[float], n: int = 1, metode: str = "Garis tren"):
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
    if (y[:-1] == 0).any():
        a, b = np.polyfit(x, y, 1)
        return th_baru, [float(a * t + b) for t in th_baru]
    g = float(np.mean(y[1:] / y[:-1] - 1))
    return th_baru, [float(y[-1] * (1 + g) ** i) for i in range(1, n + 1)]


def buat_rekomendasi(h: Dict[str, Any]) -> List[str]:
    if not h["risiko"]:
        return ["Lengkapi data terlebih dahulu agar rekomendasi bisa disusun."]
    akhir = h["risiko"][-1]
    urut = sorted([(s, c) for c, s in akhir["Kategori"].items() if s is not None], reverse=True)
    pemda = h["sektor"] == "Pemerintah Daerah"
    saran = {
        "Keuangan": (
            "Tingkatkan PAD dan kurangi ketergantungan pada dana transfer melalui perluasan basis pajak daerah."
            if pemda
            else "Turunkan porsi utang dan jaga likuiditas agar kewajiban jangka pendek aman."
        ),
        "Kepatuhan": (
            "Tingkatkan kepatuhan wajib pajak melalui digitalisasi layanan, pendataan ulang, dan penagihan aktif."
            if pemda
            else "Rekonsiliasi pajak terutang dengan pembayaran dan pelaporan agar tidak kurang bayar."
        ),
        "Operasional": (
            "Perkuat pengendalian internal serta pantau realisasi PAD dan belanja secara berkala."
            if pemda
            else "Perbaiki efisiensi biaya untuk menaikkan margin laba."
        ),
        "Indikasi Fraud": "Tinjau selisih antara pajak yang seharusnya dengan realisasi per golongan, dimulai dari selisih terbesar.",
    }
    out = [f"{saran[c]} (risiko {c.lower()}: {angka(s, 1)})" for s, c in urut[:3]]
    if h["tarif_kosong"]:
        out.append("Isi tarif pajak sesuai aturan yang berlaku agar perhitungan pajak dan simulasi dapat dijalankan.")
    return out


# ---------------- MESIN PERBANDINGAN MULTI ENTITAS ----------------
def build_entity_dataframe(
    datasets: List[Dict[str, Any]],
    entity_type: str,
    bobot: Dict[str, int],
    tarif_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Konversi daftar entity_datasets (sudah terisolasi per entity_id + year)
    menjadi DataFrame terstruktur dengan kolom Entitas, Tahun, seluruh indikator mentah,
    rasio keuangan, efisiensi, pertumbuhan, dan skor risiko.
    """
    if not datasets:
        return pd.DataFrame()

    sektor = "Pemerintah Daerah" if entity_type == "daerah" else "Swasta"
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for d in datasets:
        grouped.setdefault(d["entity_name"], []).append(d)

    all_rows: List[Dict[str, Any]] = []
    for entity_name, items in grouped.items():
        items_sorted = sorted(items, key=lambda x: int(x["year"]))
        keu_rows = []
        pajak_rows = []
        for it in items_sorted:
            yr = int(it["year"])
            row_k = {"Tahun": yr}
            for k, v in (it.get("keu") or {}).items():
                if ada(v):
                    row_k[k] = float(v)
            for k, v in (it.get("custom") or {}).items():
                if ada(v):
                    row_k[k] = float(v)
            # Normalisasi alias perusahaan
            if entity_type == "perusahaan":
                if "Pendapatan" in row_k and "Penjualan" not in row_k:
                    row_k["Penjualan"] = row_k["Pendapatan"]
                if "Penjualan" in row_k and "Pendapatan" not in row_k:
                    row_k["Pendapatan"] = row_k["Penjualan"]
                if "Beban" not in row_k and ada(row_k.get("HPP")):
                    row_k["Beban"] = row_k["HPP"]
                if "Laba_Kotor" not in row_k and ada(row_k.get("Penjualan")) and ada(row_k.get("HPP")):
                    row_k["Laba_Kotor"] = row_k["Penjualan"] - row_k["HPP"]
                if "Arus_Kas_Bersih" not in row_k:
                    ak_parts = [row_k.get(c) for c in ("Arus_Kas_Operasi", "Arus_Kas_Investasi", "Arus_Kas_Pendanaan") if ada(row_k.get(c))]
                    if ak_parts:
                        row_k["Arus_Kas_Bersih"] = float(sum(ak_parts))
            keu_rows.append(row_k)

            for p in (it.get("pajak") or []):
                p_copy = dict(p)
                p_copy["Tahun"] = yr
                pajak_rows.append(p_copy)

        keu_df = pd.DataFrame(keu_rows)
        for c in KOLOM_KEU[sektor]:
            if c not in keu_df.columns:
                keu_df[c] = np.nan
        rasio_df = hitung_rasio(keu_df, sektor)

        pajak_df = pd.DataFrame(pajak_rows) if pajak_rows else pd.DataFrame(columns=KOLOM_PAJAK)
        pj_df = hitung_pajak(pajak_df, tarif_df if tarif_df is not None else pd.DataFrame(columns=KOLOM_TARIF))

        prev_rev = np.nan
        prev_profit = np.nan
        for it, (_, kr) in zip(items_sorted, keu_df.sort_values("Tahun").iterrows()):
            yr = int(kr["Tahun"])
            r_sub = rasio_df[rasio_df["Tahun"] == yr]
            rr = r_sub.iloc[0].to_dict() if not r_sub.empty else {}
            risk = hitung_risiko_tahun(yr, keu_df, rasio_df, pj_df, sektor, bobot)

            rec: Dict[str, Any] = {
                "Entitas": entity_name,
                "Entity_ID": it["entity_id"],
                "Project": it.get("project_name", ""),
                "Project_ID": it["project_id"],
                "Tahun": yr,
                "Jenis_Data": it.get("data_kind", ""),
                "Sumber_Dokumen": it.get("source_doc", ""),
                "Tanggal_Upload": it.get("upload_date", ""),
            }
            for k, v in kr.items():
                if k != "Tahun" and ada(v):
                    rec[k] = float(v)
            for k, v in rr.items():
                if k != "Tahun" and ada(v):
                    rec[k] = float(v)
            if not pj_df.empty and "Tahun" in pj_df.columns:
                p_yr = pj_df[pj_df["Tahun"] == yr]
                if not p_yr.empty:
                    if p_yr["Realisasi"].notna().any():
                        rec["Total_Realisasi_Pajak"] = float(p_yr["Realisasi"].sum())
                    if p_yr["Target"].notna().any():
                        rec["Total_Target_Pajak"] = float(p_yr["Target"].sum())
            if risk:
                if ada(risk["Skor"]):
                    rec["Skor_Risiko"] = float(risk["Skor"])
                if ada(risk["Kategori"].get("Keuangan")):
                    rec["Risiko_Keuangan"] = float(risk["Kategori"]["Keuangan"])
                if ada(risk["Kategori"].get("Kepatuhan")):
                    rec["Risiko_Kepatuhan"] = float(risk["Kategori"]["Kepatuhan"])
                if ada(risk["Kategori"].get("Operasional")):
                    rec["Risiko_Operasional"] = float(risk["Kategori"]["Operasional"])

            # Indikator tambahan perusahaan (Efisiensi & Pertumbuhan)
            if entity_type == "perusahaan":
                rev = rec.get("Penjualan", rec.get("Pendapatan", np.nan))
                beban = rec.get("Beban", rec.get("HPP", np.nan))
                laba = rec.get("Laba_Bersih", np.nan)
                if ada(rev) and ada(beban) and rev != 0:
                    rec["Efisiensi_Biaya_Persen"] = (beban / rev) * 100.0
                if ada(rev) and ada(prev_rev) and prev_rev != 0:
                    rec["Pertumbuhan_Pendapatan_Persen"] = ((rev - prev_rev) / abs(prev_rev)) * 100.0
                if ada(laba) and ada(prev_profit) and prev_profit != 0:
                    rec["Pertumbuhan_Laba_Persen"] = ((laba - prev_profit) / abs(prev_profit)) * 100.0
                if ada(rev):
                    prev_rev = rev
                if ada(laba):
                    prev_profit = laba
            else:
                rev = rec.get("Total_Pendapatan", np.nan)
                if ada(rev) and ada(prev_rev) and prev_rev != 0:
                    rec["Pertumbuhan_Total_Pendapatan_Persen"] = ((rev - prev_rev) / abs(prev_rev)) * 100.0
                if ada(rev):
                    prev_rev = rev

            all_rows.append(rec)

    return pd.DataFrame(all_rows).sort_values(["Entitas", "Tahun"]).reset_index(drop=True)


def available_indicators(df: pd.DataFrame) -> List[str]:
    meta = {
        "Entitas", "Entity_ID", "Project", "Project_ID", "Tahun",
        "Jenis_Data", "Sumber_Dokumen", "Tanggal_Upload",
    }
    cols = []
    for c in df.columns:
        if c in meta:
            continue
        if pd.to_numeric(df[c], errors="coerce").notna().any():
            cols.append(c)
    return cols


def analyze_multi_entity(
    df: pd.DataFrame,
    entity_type: str,
    selected_indicators: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Analisis perbandingan komprehensif (11 poin) berbasis murni data yang diinput.
    """
    if df.empty:
        return {
            "empty": True,
            "summary_sentences": ["Belum ada data entitas dan tahun yang cukup untuk dibandingkan."],
            "yoy_table": pd.DataFrame(),
            "ranking_table": pd.DataFrame(),
            "risks": [],
            "anomalies": [],
            "conclusions": ["Tambahkan minimal 1 entitas dengan data numerik untuk melihat hasil analisis."],
            "recommendations": ["Unggah file atau masukkan data manual terlebih dahulu per entitas dan tahun."],
        }

    inds = [c for c in (selected_indicators or available_indicators(df)) if c in df.columns]
    if not inds:
        inds = available_indicators(df)

    yoy_rows = []
    ranking_rows = []
    anomalies = []
    risks = []
    narrative_lines = []

    entities = sorted(df["Entitas"].unique().tolist())

    # 1-5: YoY, Pertumbuhan, Tren per entitas & indikator
    for ent in entities:
        sub = df[df["Entitas"] == ent].sort_values("Tahun")
        years = sub["Tahun"].tolist()
        for ind in inds:
            s = pd.to_numeric(sub[ind], errors="coerce")
            valid_mask = s.notna()
            valid_years = [int(y) for y, ok in zip(years, valid_mask) if ok]
            valid_vals = [float(v) for v, ok in zip(s, valid_mask) if ok]
            if not valid_vals:
                continue

            # Hitung YoY setiap pasangan berurutan
            prev_v = None
            prev_y = None
            drops = []
            gains = []
            for y, v in zip(valid_years, valid_vals):
                yoy_pct = ((v - prev_v) / abs(prev_v) * 100.0) if (prev_v is not None and prev_v != 0) else np.nan
                yoy_rows.append({
                    "Entitas": ent,
                    "Tahun": y,
                    "Indikator": ind,
                    "Nilai": v,
                    "Nilai_Tampil": format_nilai_indikator(ind, v),
                    "Perubahan_YoY_Persen": yoy_pct,
                    "Perubahan_Tampil": pct(yoy_pct, 1) if ada(yoy_pct) else "–",
                })
                if ada(yoy_pct):
                    if yoy_pct < 0:
                        drops.append((y, yoy_pct))
                    elif yoy_pct > 0:
                        gains.append((y, yoy_pct))
                    if abs(yoy_pct) >= 50:
                        anomalies.append(
                            f"Lonjakan/penurunan tajam pada **{ent}** indikator **{ind}** tahun {y} "
                            f"sebesar {pct(yoy_pct, 1)} dibanding tahun {prev_y}."
                        )
                prev_v, prev_y = v, y

            # Tren keseluruhan indikator untuk entitas ini
            if len(valid_vals) >= 2:
                total_chg = ((valid_vals[-1] - valid_vals[0]) / abs(valid_vals[0]) * 100.0) if valid_vals[0] != 0 else np.nan
                diffs = [valid_vals[i] - valid_vals[i - 1] for i in range(1, len(valid_vals))]
                if all(d > 0 for d in diffs):
                    tren = "Meningkat konsisten"
                elif all(d < 0 for d in diffs):
                    tren = "Menurun konsisten"
                elif any(d < 0 for d in diffs) and any(d > 0 for d in diffs):
                    tren = "Fluktuatif"
                else:
                    tren = "Stabil"
            else:
                total_chg = np.nan
                tren = "Data 1 tahun"

            ranking_rows.append({
                "Entitas": ent,
                "Indikator": ind,
                "Tahun_Awal": valid_years[0],
                "Nilai_Awal": valid_vals[0],
                "Tahun_Akhir": valid_years[-1],
                "Nilai_Akhir": valid_vals[-1],
                "Perubahan_Periode_Persen": total_chg,
                "Rata_Rata": float(np.mean(valid_vals)),
                "Tren": tren,
            })

            # Bangun narasi spesifik untuk indikator utama pertama yang dipilih
            if ind == inds[0] and len(valid_vals) >= 2:
                if tren == "Meningkat konsisten":
                    narrative_lines.append(
                        f"**{ind}** **{ent}** meningkat dari tahun {valid_years[0]} ({format_nilai_indikator(ind, valid_vals[0])}) "
                        f"hingga {valid_years[-1]} ({format_nilai_indikator(ind, valid_vals[-1])}, {pct(total_chg, 1)})."
                    )
                elif tren == "Menurun konsisten":
                    narrative_lines.append(
                        f"**{ind}** **{ent}** menurun dari tahun {valid_years[0]} ({format_nilai_indikator(ind, valid_vals[0])}) "
                        f"menjadi {format_nilai_indikator(ind, valid_vals[-1])} pada {valid_years[-1]} ({pct(total_chg, 1)})."
                    )
                elif drops and gains:
                    d_str = ", ".join(f"turun {pct(abs(p), 1)} pada {y}" for y, p in drops)
                    g_str = ", ".join(f"naik {pct(p, 1)} pada {y}" for y, p in gains)
                    narrative_lines.append(
                        f"**{ind}** **{ent}** bergerak fluktuatif ({d_str}; {g_str})."
                    )

        # Cek ketidakwajaran & risiko per entitas pada baris-barisnya
        for _, r in sub.iterrows():
            yr = int(r["Tahun"])
            if entity_type == "daerah":
                pad = r.get("PAD_Realisasi")
                tot = r.get("Total_Pendapatan")
                trf = r.get("Pendapatan_Transfer")
                bel_r = r.get("Belanja_Realisasi")
                bel_a = r.get("Belanja_Anggaran")
                if ada(pad) and ada(tot) and pad > tot:
                    anomalies.append(f"**{ent}** ({yr}): PAD Realisasi ({rp(pad)}) lebih besar dari Total Pendapatan ({rp(tot)}).")
                if ada(tot) and ada(trf) and tot > 0 and (trf / tot * 100) >= 75:
                    risks.append(f"**{ent}** ({yr}): Ketergantungan dana transfer tinggi ({pct(trf / tot * 100, 1)} dari total pendapatan).")
                if ada(bel_r) and ada(bel_a) and bel_a > 0 and bel_r > bel_a:
                    risks.append(f"**{ent}** ({yr}): Realisasi belanja ({rp(bel_r)}) melebihi anggaran ({rp(bel_a)}).")
            else:
                aset = r.get("Total_Aset")
                utang = r.get("Total_Utang")
                ekuitas = r.get("Ekuitas")
                if ada(aset) and ada(utang) and ada(ekuitas) and aset > 0:
                    sel = abs(aset - (utang + ekuitas))
                    if sel > 0.01 * aset:
                        anomalies.append(
                            f"**{ent}** ({yr}): Neraca tidak seimbang — Total Aset ({rp(aset)}) berbeda dengan "
                            f"Total Utang + Ekuitas ({rp(utang + ekuitas)})."
                        )
                if ada(ekuitas) and ekuitas <= 0:
                    risks.append(f"**{ent}** ({yr}): Ekuitas bernilai nol/negatif ({rp(ekuitas)}), indikasi tekanan solvabilitas.")
                der = r.get("Debt to equity")
                cr = r.get("Current ratio")
                laba = r.get("Laba_Bersih")
                if ada(der) and der > 2.0:
                    risks.append(f"**{ent}** ({yr}): Rasio utang terhadap ekuitas (DER) tinggi ({angka(der, 2)}x).")
                if ada(cr) and cr < 1.0:
                    risks.append(f"**{ent}** ({yr}): Likuiditas ketat (Current ratio {angka(cr, 2)}x < 1,00x).")
                if ada(laba) and laba < 0:
                    risks.append(f"**{ent}** ({yr}): Mengalami rugi bersih sebesar {rp(laba)}.")

            # Cek tahun hilang
        if len(years) >= 2:
            full_span = set(range(min(years), max(years) + 1))
            missing = sorted(full_span - set(years))
            if missing:
                anomalies.append(f"**{ent}**: Data tahun {', '.join(map(str, missing))} belum tersedia dalam rentang {min(years)}–{max(years)}.")

    yoy_df = pd.DataFrame(yoy_rows)
    rank_df = pd.DataFrame(ranking_rows)

    # 6-7: Identifikasi nilai tertinggi, terendah, dan selisih kinerja antar entitas
    extremes: List[str] = []
    if not rank_df.empty and len(entities) >= 2:
        for ind in inds[:5]:
            sub_i = rank_df[rank_df["Indikator"] == ind]
            if len(sub_i) >= 2:
                hi_row = sub_i.loc[sub_i["Nilai_Akhir"].idxmax()]
                lo_row = sub_i.loc[sub_i["Nilai_Akhir"].idxmin()]
                gap = hi_row["Nilai_Akhir"] - lo_row["Nilai_Akhir"]
                extremes.append(
                    f"Pada indikator **{ind}** (tahun terakhir masing-masing), nilai tertinggi dicatat oleh "
                    f"**{hi_row['Entitas']}** ({format_nilai_indikator(ind, hi_row['Nilai_Akhir'])}, {int(hi_row['Tahun_Akhir'])}) "
                    f"dan terendah oleh **{lo_row['Entitas']}** ({format_nilai_indikator(ind, lo_row['Nilai_Akhir'])}, {int(lo_row['Tahun_Akhir'])}) "
                    f"dengan selisih **{format_nilai_indikator(ind, gap)}**."
                )

    # 10-11: Kesimpulan & Rekomendasi berbasis fakta
    conclusions: List[str] = []
    if narrative_lines:
        conclusions.append(" ".join(narrative_lines))
    if extremes:
        conclusions.extend(extremes[:3])
    if not conclusions:
        conclusions.append(
            f"Terdapat {len(entities)} entitas ({', '.join(entities)}) dengan data pada indikator {', '.join(inds[:3])}. "
            "Tambahkan minimal 2 tahun data per entitas untuk analisis tren antar tahun."
        )

    recommendations: List[str] = []
    if len(entities) >= 2 and extremes:
        recommendations.append(
            "Tinjau perbedaan faktor operasional, sumber pendapatan/penjualan, dan struktur biaya antara entitas "
            "berkinerja tertinggi dan terendah pada indikator yang dibandingkan."
        )
    if risks:
        recommendations.append(
            "Prioritaskan mitigasi pada entitas dengan indikator risiko keuangan/kepatuhan yang teridentifikasi di atas."
        )
    if anomalies:
        recommendations.append(
            "Verifikasi ulang dokumen sumber pada entitas yang memiliki selisih neraca/PAD, lonjakan >50%, atau tahun data yang belum lengkap."
        )
    if not recommendations:
        recommendations.append(
            "Lanjutkan pemantauan berkala dan lengkapi data pajak serta indikator lanjutan agar perbandingan rasio dan risiko semakin komprehensif."
        )

    return {
        "empty": False,
        "entities": entities,
        "indicators": inds,
        "yoy_table": yoy_df,
        "ranking_table": rank_df,
        "extremes": extremes,
        "risks": list(dict.fromkeys(risks)),
        "anomalies": list(dict.fromkeys(anomalies)),
        "conclusions": conclusions,
        "recommendations": recommendations,
    }


# ---------------------------- AI -------------------------------
def kunci_api(session_api_key: str = "") -> str:
    if session_api_key:
        return session_api_key
    try:
        import streamlit as st
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.environ.get("GROQ_API_KEY", "")


def konteks_ai(
    h: Dict[str, Any],
    data_contoh: bool,
    dokumen: str,
    bobot: Dict[str, int],
    batas: Dict[str, int],
    project_info: Optional[Dict[str, Any]] = None,
    comparison_summary: str = "",
) -> str:
    b = []
    if project_info:
        b.append(f"Project aktif: {project_info.get('name', '')} (Kategori: {project_info.get('category', '')})")
    b.extend([
        f"Sektor: {h['sektor']}",
        f"Nama: {h['nama'] or '(belum diisi)'}",
        f"Periode: {h['th_awal']}–{h['th_akhir']}",
        f"Sumber data: {'DATA CONTOH (ilustrasi, bukan data resmi)' if data_contoh else 'data unggahan pengguna'}",
        "",
        "RASIO KEUANGAN PER TAHUN:",
    ])
    for _, r in h["rasio"].iterrows():
        isi = "; ".join(
            f"{c}={angka(r[c])}{ARTI_RASIO[c][1]} ({kategori_rasio(c, r[c])})"
            for c in h["rasio"].columns if c != "Tahun"
        )
        b.append(f"- {int(r['Tahun'])}: {isi}")
    b.append("\nDATA KEUANGAN (Rp):")
    b.append(h["keu"].to_csv(index=False))
    b.append("PAJAK (Rp; Pajak_Terhitung = Dasar_Pengenaan x Tarif_Persen; kosong = tarif belum diisi):")
    if not h["pj"].empty:
        cols = [c for c in ["Tahun", "Jenis_Pajak", "Golongan", "Dasar_Pengenaan", "Tarif_Persen",
                            "Pajak_Terhitung", "Target", "Realisasi"] if c in h["pj"].columns]
        b.append(h["pj"][cols].to_csv(index=False))
    b.append("RISIKO (skor 0-100, makin besar makin berisiko):")
    for r in h["risiko"]:
        b.append(
            f"- {r['Tahun']}: total {angka(r['Skor'], 1)} ({tingkat_risiko(r['Skor'], batas)}); "
            + "; ".join(
                f"{c}={angka(s, 1) if s is not None else 'data belum tersedia'}"
                for c, s in r["Kategori"].items()
            )
        )
    if h["risiko"]:
        b.append("Penyebab tahun terakhir: " + " | ".join(f"{c}: {s}" for c, s in h["risiko"][-1]["Sebab"].items()))
    b.append(f"Bobot risiko: {bobot}")
    b.append(f"Kepatuhan wajib pajak tahun terakhir: {pct(h['kepatuhan'])}")
    if h["prediksi"]:
        b.append(
            f"Prediksi {h['label_utama']} {h['prediksi'][0][0]}: {rp(h['prediksi'][1][0])} "
            "(garis tren linear, bukan jaminan)"
        )
    b.append("Rekomendasi sistem: " + " | ".join(h["rekomendasi"]))
    if comparison_summary:
        b.append("\nRINGKASAN PERBANDINGAN MULTI ENTITAS DALAM PROJECT:\n" + comparison_summary[:4000])
    if dokumen:
        b.append(
            "\nTEKS DOKUMEN LAMPIRAN (belum dikonfirmasi pengguna, jangan dianggap angka resmi):\n"
            + dokumen[:6000]
        )
    return "\n".join(b)


def tanya_ai(
    pertanyaan: str,
    h: Dict[str, Any],
    chat_history: List[Dict[str, str]],
    api_key: str,
    model_name: str,
    data_contoh: bool,
    dokumen: str,
    bobot: Dict[str, int],
    batas: Dict[str, int],
    project_info: Optional[Dict[str, Any]] = None,
    comparison_summary: str = "",
) -> str:
    kunci = kunci_api(api_key)
    if not kunci:
        return (
            "Kunci API Groq belum diisi. Buka menu **Pengaturan** lalu isi kunci API Groq, "
            "atau simpan `GROQ_API_KEY` di Streamlit Secrets."
        )
    try:
        from groq import Groq
        ctx = konteks_ai(h, data_contoh, dokumen, bobot, batas, project_info, comparison_summary)
        pesan = [{"role": "system", "content": ATURAN_AI + "\n\n===== DATA =====\n" + ctx}]
        pesan += [{"role": m["role"], "content": m["content"]} for m in chat_history[-8:]]
        pesan.append({"role": "user", "content": pertanyaan})
        jawab = Groq(api_key=kunci).chat.completions.create(
            model=model_name, messages=pesan, temperature=0.2, max_tokens=1500
        )
        return jawab.choices[0].message.content
    except Exception as e:
        return f"Maaf, AI belum bisa menjawab. Pesan dari Groq: {e}"

# ---------------------------- CSS & TEMA ----------------------------
st.markdown(
    f"""
<style>
.stApp {{ background:#EEF3FB; }}
header[data-testid="stHeader"] {{ background:transparent; }}
.block-container {{ padding-top:1.3rem; padding-bottom:2rem; max-width:1550px; }}
h1,h2,h3,h4, p, label, li {{ color:{NAVY}; }}

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"] {{ background:{NAVY}; }}
section[data-testid="stSidebar"] * {{ color:#DCE6F9; }}
section[data-testid="stSidebar"] div[role="radiogroup"] {{ gap:3px; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{
  padding:8px 12px; border-radius:10px; width:100%; cursor:pointer; margin:0; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child:not(:only-child),
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child {{ display:none; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{ background:rgba(255,255,255,.08); }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{ background:#E6EEFC; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) * {{
  color:{NAVY}; font-weight:700; }}
section[data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] > div {{
  background:rgba(255,255,255,.10); border-color:rgba(255,255,255,.22); color:#fff; }}
section[data-testid="stSidebar"] .stTextInput input {{
  background:rgba(255,255,255,.10); border-color:rgba(255,255,255,.22); color:#fff; }}
section[data-testid="stSidebar"] .stButton > button {{
  background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.18); color:#fff; text-align:left; }}
section[data-testid="stSidebar"] .stButton > button:hover {{
  background:rgba(255,255,255,.22); }}
div[data-testid="stMultiSelect"] span[data-tag], span[data-baseweb="tag"] {{
  background:#DDE7FB !important; border-radius:999px !important; }}
div[data-testid="stMultiSelect"] span[data-tag] *, span[data-baseweb="tag"] * {{
  color:{BIRU} !important; fill:{BIRU} !important; font-weight:700; }}
.rk-logo {{ display:flex; gap:10px; align-items:center; margin:4px 0 14px 4px; }}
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
""",
    unsafe_allow_html=True,
)


# -------------------- INISIALISASI DATABASE & STATE --------------------
init_db()
ss = st.session_state


# ==============================================================
#              LAPISAN DATABASE SQLITE PERMANEN
# ==============================================================
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "riskova_data.db")


def _now_iso() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today_str() -> str:
    return dt.date.today().strftime("%Y-%m-%d")


@contextmanager
def get_conn(db_path: str = DB_PATH):
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str = DB_PATH) -> None:
    """Inisialisasi seluruh tabel SQLite jika belum ada."""
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                category TEXT NOT NULL DEFAULT 'Keuangan',
                sector TEXT NOT NULL DEFAULT 'Pemerintah Daerah',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chat_sessions (
                id TEXT PRIMARY KEY,
                project_id TEXT,
                title TEXT NOT NULL DEFAULT 'Percakapan Baru',
                title_manual INTEGER NOT NULL DEFAULT 0,
                sector TEXT NOT NULL DEFAULT 'Pemerintah Daerah',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS entities (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                name TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS entity_datasets (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_name TEXT NOT NULL,
                year INTEGER NOT NULL,
                data_kind TEXT NOT NULL DEFAULT 'Keuangan & Pajak',
                source_doc TEXT NOT NULL DEFAULT 'Input Manual',
                upload_date TEXT NOT NULL,
                keu_json TEXT NOT NULL DEFAULT '{}',
                pajak_json TEXT NOT NULL DEFAULT '[]',
                custom_json TEXT NOT NULL DEFAULT '{}',
                doc_text TEXT NOT NULL DEFAULT '',
                raw_filename TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (entity_id) REFERENCES entities(id) ON DELETE CASCADE,
                UNIQUE(entity_id, year)
            );

            CREATE TABLE IF NOT EXISTS project_items (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                item_type TEXT NOT NULL,
                title TEXT NOT NULL,
                source_doc TEXT DEFAULT '',
                content_text TEXT DEFAULT '',
                metadata_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS project_single_state (
                project_id TEXT PRIMARY KEY,
                sector TEXT NOT NULL DEFAULT 'Pemerintah Daerah',
                entity_name TEXT NOT NULL DEFAULT '',
                daftar_pajak_json TEXT NOT NULL DEFAULT '[]',
                pajak_tambahan_json TEXT NOT NULL DEFAULT '{}',
                th_awal INTEGER NOT NULL DEFAULT 2022,
                th_akhir INTEGER NOT NULL DEFAULT 2024,
                data_contoh INTEGER NOT NULL DEFAULT 1,
                portal INTEGER NOT NULL DEFAULT 0,
                keu_json TEXT NOT NULL DEFAULT '[]',
                pajak_json TEXT NOT NULL DEFAULT '[]',
                tarif_json TEXT NOT NULL DEFAULT '[]',
                dokumen TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )


# -------------------- SETTINGS --------------------
def get_setting(key: str, default: Any = None, db_path: str = DB_PATH) -> Any:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT value_json FROM app_settings WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value_json"])
        except Exception:
            return default


def set_setting(key: str, value: Any, db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO app_settings (key, value_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at
            """,
            (key, json.dumps(value, ensure_ascii=False), _now_iso()),
        )


# -------------------- PROJECTS --------------------
def list_projects(search: str = "", category: str = "Semua", db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM projects WHERE 1=1"
    params: List[Any] = []
    if category and category != "Semua":
        sql += " AND category = ?"
        params.append(category)
    if search.strip():
        sql += " AND (LOWER(name) LIKE ? OR LOWER(description) LIKE ?)"
        q = f"%{search.strip().lower()}%"
        params.extend([q, q])
    sql += " ORDER BY updated_at DESC, created_at DESC"
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["chat_count"] = conn.execute(
                "SELECT COUNT(*) FROM chat_sessions WHERE project_id = ?", (d["id"],)
            ).fetchone()[0]
            d["entity_count"] = conn.execute(
                "SELECT COUNT(*) FROM entities WHERE project_id = ?", (d["id"],)
            ).fetchone()[0]
            d["dataset_count"] = conn.execute(
                "SELECT COUNT(*) FROM entity_datasets WHERE project_id = ?", (d["id"],)
            ).fetchone()[0]
            d["item_count"] = conn.execute(
                "SELECT COUNT(*) FROM project_items WHERE project_id = ?", (d["id"],)
            ).fetchone()[0]
            result.append(d)
        return result


def get_project(project_id: str, db_path: str = DB_PATH) -> Optional[Dict[str, Any]]:
    if not project_id:
        return None
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return dict(row) if row else None


def create_project(
    name: str,
    description: str = "",
    category: str = "Keuangan",
    sector: str = "Pemerintah Daerah",
    project_id: Optional[str] = None,
    db_path: str = DB_PATH,
) -> str:
    pid = project_id or str(uuid.uuid4())
    now = _now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, description, category, sector, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (pid, name.strip() or "Project Baru", description.strip(), category, sector, now, now),
        )
    return pid


def update_project(
    project_id: str,
    name: str,
    description: str,
    category: Optional[str] = None,
    sector: Optional[str] = None,
    db_path: str = DB_PATH,
) -> None:
    proj = get_project(project_id, db_path)
    if not proj:
        return
    with get_conn(db_path) as conn:
        conn.execute(
            """
            UPDATE projects
            SET name = ?, description = ?, category = ?, sector = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                name.strip() or proj["name"],
                description.strip(),
                category or proj["category"],
                sector or proj["sector"],
                _now_iso(),
                project_id,
            ),
        )


def touch_project(project_id: Optional[str], db_path: str = DB_PATH) -> None:
    if not project_id:
        return
    with get_conn(db_path) as conn:
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (_now_iso(), project_id))


def delete_project(project_id: str, db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))


# -------------------- PROJECT SINGLE STATE --------------------
def load_project_state(project_id: str, db_path: str = DB_PATH) -> Optional[Dict[str, Any]]:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM project_single_state WHERE project_id = ?", (project_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        return {
            "project_id": d["project_id"],
            "sector": d["sector"],
            "entity_name": d["entity_name"],
            "daftar_pajak": json.loads(d["daftar_pajak_json"] or "[]"),
            "pajak_tambahan": json.loads(d["pajak_tambahan_json"] or "{}"),
            "th_awal": int(d["th_awal"]),
            "th_akhir": int(d["th_akhir"]),
            "data_contoh": bool(d["data_contoh"]),
            "portal": bool(d["portal"]),
            "keu_records": json.loads(d["keu_json"] or "[]"),
            "pajak_records": json.loads(d["pajak_json"] or "[]"),
            "tarif_records": json.loads(d["tarif_json"] or "[]"),
            "dokumen": d["dokumen"] or "",
            "updated_at": d["updated_at"],
        }


def save_project_state(project_id: str, state: Dict[str, Any], db_path: str = DB_PATH) -> None:
    now = _now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO project_single_state (
                project_id, sector, entity_name, daftar_pajak_json, pajak_tambahan_json,
                th_awal, th_akhir, data_contoh, portal, keu_json, pajak_json, tarif_json,
                dokumen, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id) DO UPDATE SET
                sector = excluded.sector,
                entity_name = excluded.entity_name,
                daftar_pajak_json = excluded.daftar_pajak_json,
                pajak_tambahan_json = excluded.pajak_tambahan_json,
                th_awal = excluded.th_awal,
                th_akhir = excluded.th_akhir,
                data_contoh = excluded.data_contoh,
                portal = excluded.portal,
                keu_json = excluded.keu_json,
                pajak_json = excluded.pajak_json,
                tarif_json = excluded.tarif_json,
                dokumen = excluded.dokumen,
                updated_at = excluded.updated_at
            """,
            (
                project_id,
                state.get("sector", "Pemerintah Daerah"),
                state.get("entity_name", ""),
                json.dumps(state.get("daftar_pajak", []), ensure_ascii=False),
                json.dumps(state.get("pajak_tambahan", {}), ensure_ascii=False),
                int(state.get("th_awal", 2022)),
                int(state.get("th_akhir", 2024)),
                1 if state.get("data_contoh", True) else 0,
                1 if state.get("portal", False) else 0,
                json.dumps(state.get("keu_records", []), ensure_ascii=False),
                json.dumps(state.get("pajak_records", []), ensure_ascii=False),
                json.dumps(state.get("tarif_records", []), ensure_ascii=False),
                state.get("dokumen", ""),
                now,
            ),
        )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))


# -------------------- PROJECT ITEMS (DOKUMEN & LAPORAN) --------------------
def add_project_item(
    project_id: str,
    item_type: str,
    title: str,
    source_doc: str = "",
    content_text: str = "",
    metadata: Optional[Dict[str, Any]] = None,
    db_path: str = DB_PATH,
) -> str:
    iid = str(uuid.uuid4())
    now = _now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO project_items (id, project_id, item_type, title, source_doc, content_text, metadata_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (iid, project_id, item_type, title, source_doc, content_text,
             json.dumps(metadata or {}, ensure_ascii=False), now, now),
        )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
    return iid


def list_project_items(project_id: str, item_type: Optional[str] = None, db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM project_items WHERE project_id = ?"
    params: List[Any] = [project_id]
    if item_type and item_type != "Semua":
        sql += " AND item_type = ?"
        params.append(item_type)
    sql += " ORDER BY updated_at DESC"
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["metadata"] = json.loads(d.get("metadata_json") or "{}")
            except Exception:
                d["metadata"] = {}
            out.append(d)
        return out


def delete_project_item(item_id: str, db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM project_items WHERE id = ?", (item_id,))


# -------------------- CHAT HISTORY --------------------
def _auto_title_from_text(text: str) -> str:
    clean = " ".join((text or "").strip().split())
    if not clean:
        return "Percakapan Baru"
    for prefix in ["tolong ", "jelaskan ", "analisis ", "bandingkan ", "buatkan ", "bagaimana ", "apa "]:
        if clean.lower().startswith(prefix) and len(clean) > len(prefix) + 8:
            break
    if len(clean) <= 48:
        return clean[0].upper() + clean[1:]
    cut = clean[:48].rsplit(" ", 1)[0]
    return (cut[0].upper() + cut[1:] + "...") if cut else clean[:48] + "..."


def create_chat_session(
    project_id: Optional[str] = None,
    title: str = "Percakapan Baru",
    sector: str = "Pemerintah Daerah",
    db_path: str = DB_PATH,
) -> str:
    sid = str(uuid.uuid4())
    now = _now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO chat_sessions (id, project_id, title, title_manual, sector, created_at, updated_at)
            VALUES (?, ?, ?, 0, ?, ?, ?)
            """,
            (sid, project_id, title, sector, now, now),
        )
    return sid


def get_chat_session(session_id: str, db_path: str = DB_PATH) -> Optional[Dict[str, Any]]:
    if not session_id:
        return None
    with get_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT cs.*, p.name AS project_name
            FROM chat_sessions cs
            LEFT JOIN projects p ON cs.project_id = p.id
            WHERE cs.id = ?
            """,
            (session_id,),
        ).fetchone()
        return dict(row) if row else None


def list_chat_sessions(
    project_id: Optional[str] = None,
    search: str = "",
    db_path: str = DB_PATH,
) -> List[Dict[str, Any]]:
    sql = """
        SELECT DISTINCT cs.*, p.name AS project_name,
               (SELECT COUNT(*) FROM chat_messages cm WHERE cm.session_id = cs.id) AS message_count
        FROM chat_sessions cs
        LEFT JOIN projects p ON cs.project_id = p.id
        LEFT JOIN chat_messages m ON m.session_id = cs.id
        WHERE 1=1
    """
    params: List[Any] = []
    if project_id and project_id != "ALL":
        sql += " AND cs.project_id = ?"
        params.append(project_id)
    if search.strip():
        q = f"%{search.strip().lower()}%"
        sql += " AND (LOWER(cs.title) LIKE ? OR LOWER(COALESCE(m.content, '')) LIKE ? OR LOWER(COALESCE(p.name, '')) LIKE ?)"
        params.extend([q, q, q])
    sql += " ORDER BY cs.updated_at DESC"
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def get_chat_messages(session_id: str, db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    if not session_id:
        return []
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT id, role, content, created_at FROM chat_messages WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def append_chat_message(session_id: str, role: str, content: str, db_path: str = DB_PATH) -> None:
    now = _now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (session_id, role, content, now),
        )
        sess = conn.execute("SELECT title, title_manual, project_id FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
        if sess:
            new_title = sess["title"]
            if role == "user" and not sess["title_manual"] and sess["title"] in ("Percakapan Baru", ""):
                new_title = _auto_title_from_text(content)
            conn.execute(
                "UPDATE chat_sessions SET title = ?, updated_at = ? WHERE id = ?",
                (new_title, now, session_id),
            )
            if sess["project_id"]:
                conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, sess["project_id"]))


def rename_chat_session(session_id: str, new_title: str, db_path: str = DB_PATH) -> None:
    title = (new_title or "").strip()
    if not title:
        return
    with get_conn(db_path) as conn:
        conn.execute(
            "UPDATE chat_sessions SET title = ?, title_manual = 1, updated_at = ? WHERE id = ?",
            (title, _now_iso(), session_id),
        )


def assign_chat_to_project(session_id: str, project_id: Optional[str], db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute(
            "UPDATE chat_sessions SET project_id = ?, updated_at = ? WHERE id = ?",
            (project_id, _now_iso(), session_id),
        )


def clear_chat_messages(session_id: str, db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
        conn.execute(
            "UPDATE chat_sessions SET title = 'Percakapan Baru', title_manual = 0, updated_at = ? WHERE id = ?",
            (_now_iso(), session_id),
        )


def delete_chat_session(session_id: str, db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))


def group_chats_by_period(sessions: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Kelompokkan sesi chat ke Hari Ini, Minggu Ini, Bulan Ini, dan Sebelumnya."""
    today = dt.date.today()
    groups: Dict[str, List[Dict[str, Any]]] = {
        "Hari Ini": [],
        "Minggu Ini": [],
        "Bulan Ini": [],
        "Lebih Lama": [],
    }
    for s in sessions:
        raw = str(s.get("updated_at", ""))[:10]
        try:
            d = dt.datetime.strptime(raw, "%Y-%m-%d").date()
        except Exception:
            groups["Lebih Lama"].append(s)
            continue
        diff = (today - d).days
        if diff <= 0:
            groups["Hari Ini"].append(s)
        elif diff <= 7:
            groups["Minggu Ini"].append(s)
        elif d.year == today.year and d.month == today.month:
            groups["Bulan Ini"].append(s)
        else:
            groups["Lebih Lama"].append(s)
    return {k: v for k, v in groups.items() if v}


# -------------------- ENTITIES & YEAR DATASETS --------------------
def list_entities(
    project_id: Optional[str] = None,
    entity_type: Optional[str] = None,
    search: str = "",
    db_path: str = DB_PATH,
) -> List[Dict[str, Any]]:
    sql = """
        SELECT e.*, p.name AS project_name
        FROM entities e
        JOIN projects p ON e.project_id = p.id
        WHERE 1=1
    """
    params: List[Any] = []
    if project_id and project_id != "ALL":
        sql += " AND e.project_id = ?"
        params.append(project_id)
    if entity_type and entity_type != "ALL":
        sql += " AND e.entity_type = ?"
        params.append(entity_type)
    if search.strip():
        sql += " AND LOWER(e.name) LIKE ?"
        params.append(f"%{search.strip().lower()}%")
    sql += " ORDER BY e.created_at ASC, e.name ASC"
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["years"] = [
                yr["year"]
                for yr in conn.execute(
                    "SELECT year FROM entity_datasets WHERE entity_id = ? ORDER BY year ASC",
                    (d["id"],),
                ).fetchall()
            ]
            out.append(d)
        return out


def create_entity(
    project_id: str,
    entity_type: str,
    name: str,
    notes: str = "",
    db_path: str = DB_PATH,
) -> str:
    eid = str(uuid.uuid4())
    now = _now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO entities (id, project_id, entity_type, name, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (eid, project_id, entity_type, name.strip(), notes.strip(), now, now),
        )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
    return eid


def rename_entity(entity_id: str, new_name: str, notes: Optional[str] = None, db_path: str = DB_PATH) -> None:
    nm = (new_name or "").strip()
    if not nm:
        return
    now = _now_iso()
    with get_conn(db_path) as conn:
        if notes is not None:
            conn.execute(
                "UPDATE entities SET name = ?, notes = ?, updated_at = ? WHERE id = ?",
                (nm, notes.strip(), now, entity_id),
            )
        else:
            conn.execute("UPDATE entities SET name = ?, updated_at = ? WHERE id = ?", (nm, now, entity_id))
        conn.execute("UPDATE entity_datasets SET entity_name = ?, updated_at = ? WHERE entity_id = ?", (nm, now, entity_id))


def delete_entity(entity_id: str, db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM entities WHERE id = ?", (entity_id,))


def upsert_entity_dataset(
    project_id: str,
    entity_id: str,
    entity_type: str,
    entity_name: str,
    year: int,
    data_kind: str,
    source_doc: str,
    keu_dict: Optional[Dict[str, Any]] = None,
    pajak_list: Optional[List[Dict[str, Any]]] = None,
    custom_dict: Optional[Dict[str, Any]] = None,
    doc_text: str = "",
    raw_filename: str = "",
    upload_date: Optional[str] = None,
    db_path: str = DB_PATH,
) -> str:
    now = _now_iso()
    up_date = upload_date or _today_str()
    did = str(uuid.uuid4())
    with get_conn(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM entity_datasets WHERE entity_id = ? AND year = ?",
            (entity_id, int(year)),
        ).fetchone()
        if existing:
            did = existing["id"]
            conn.execute(
                """
                UPDATE entity_datasets
                SET entity_name = ?, data_kind = ?, source_doc = ?, upload_date = ?,
                    keu_json = ?, pajak_json = ?, custom_json = ?, doc_text = ?,
                    raw_filename = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    entity_name,
                    data_kind,
                    source_doc,
                    up_date,
                    json.dumps(keu_dict or {}, ensure_ascii=False),
                    json.dumps(pajak_list or [], ensure_ascii=False),
                    json.dumps(custom_dict or {}, ensure_ascii=False),
                    doc_text or "",
                    raw_filename or "",
                    now,
                    did,
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO entity_datasets (
                    id, project_id, entity_id, entity_type, entity_name, year,
                    data_kind, source_doc, upload_date, keu_json, pajak_json,
                    custom_json, doc_text, raw_filename, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    did,
                    project_id,
                    entity_id,
                    entity_type,
                    entity_name,
                    int(year),
                    data_kind,
                    source_doc,
                    up_date,
                    json.dumps(keu_dict or {}, ensure_ascii=False),
                    json.dumps(pajak_list or [], ensure_ascii=False),
                    json.dumps(custom_dict or {}, ensure_ascii=False),
                    doc_text or "",
                    raw_filename or "",
                    now,
                    now,
                ),
            )
        conn.execute("UPDATE entities SET updated_at = ? WHERE id = ?", (now, entity_id))
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
    return did


def list_entity_datasets(
    project_id: Optional[str] = None,
    entity_id: Optional[str] = None,
    entity_type: Optional[str] = None,
    year: Optional[int] = None,
    year_min: Optional[int] = None,
    year_max: Optional[int] = None,
    source_filter: str = "",
    search: str = "",
    db_path: str = DB_PATH,
) -> List[Dict[str, Any]]:
    sql = """
        SELECT d.*, p.name AS project_name
        FROM entity_datasets d
        JOIN projects p ON d.project_id = p.id
        WHERE 1=1
    """
    params: List[Any] = []
    if project_id and project_id != "ALL":
        sql += " AND d.project_id = ?"
        params.append(project_id)
    if entity_id:
        sql += " AND d.entity_id = ?"
        params.append(entity_id)
    if entity_type and entity_type != "ALL":
        sql += " AND d.entity_type = ?"
        params.append(entity_type)
    if year is not None:
        sql += " AND d.year = ?"
        params.append(int(year))
    if year_min is not None:
        sql += " AND d.year >= ?"
        params.append(int(year_min))
    if year_max is not None:
        sql += " AND d.year <= ?"
        params.append(int(year_max))
    if source_filter and source_filter != "Semua":
        sql += " AND LOWER(d.source_doc) LIKE ?"
        params.append(f"%{source_filter.lower()}%")
    if search.strip():
        q = f"%{search.strip().lower()}%"
        sql += " AND (LOWER(d.entity_name) LIKE ? OR LOWER(d.data_kind) LIKE ? OR LOWER(d.source_doc) LIKE ?)"
        params.extend([q, q, q])
    sql += " ORDER BY d.entity_name ASC, d.year ASC"
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["keu"] = json.loads(d.pop("keu_json") or "{}")
            d["pajak"] = json.loads(d.pop("pajak_json") or "[]")
            d["custom"] = json.loads(d.pop("custom_json") or "{}")
            out.append(d)
        return out


def delete_entity_dataset(dataset_id: str, db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM entity_datasets WHERE id = ?", (dataset_id,))


def delete_entity_year(entity_id: str, year: int, db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM entity_datasets WHERE entity_id = ? AND year = ?", (entity_id, int(year)))

# ==============================================================
#                 KOMPONEN GRAFIK INTERAKTIF
# ==============================================================
PALETTE = [BIRU, HIJAU, KUNING, MERAH, "#7B61FF", "#00A8B5", "#E87A3E", BIRU_MUDA, ABU]

CHART_TYPES = [
    "Grafik Batang",
    "Grafik Garis",
    "Grafik Perbandingan",
    "Grafik Pertumbuhan",
    "Grafik Tren",
    "Grafik Persentase",
    "Grafik Rasio",
    "Grafik Komposisi",
]


def tata(fig: go.Figure, tinggi: int = 260) -> go.Figure:
    fig.update_layout(
        height=tinggi,
        margin=dict(l=10, r=10, t=34, b=10),
        separators=",.",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=NAVY, size=13),
        legend=dict(orientation="h", y=-0.22),
    )
    fig.update_xaxes(type="category", showgrid=False)
    fig.update_yaxes(gridcolor="#E6ECF7", zeroline=False)
    return fig


def gambar(fig: go.Figure, key: str) -> None:
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def grafik_gauge(skor: Any, batas: Dict[str, int]) -> go.Figure:
    fig = go.Figure(
        go.Indicator(
            mode="gauge",
            value=skor if ada(skor) else 0,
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
        )
    )
    fig.update_layout(height=150, margin=dict(l=15, r=15, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def grafik_garis(x, y, nama: str, akhiran: str = "", x2=None, y2=None, tinggi: int = 230) -> go.Figure:
    fig = go.Figure(
        go.Scatter(
            x=[str(i) for i in x],
            y=y,
            mode="lines+markers+text",
            name=nama,
            text=[angka(v, 1) + akhiran if ada(v) else "" for v in y],
            textposition="top center",
            cliponaxis=False,
            line=dict(color=BIRU, width=3),
        )
    )
    if x2:
        fig.add_trace(
            go.Scatter(
                x=[str(x[-1])] + [str(i) for i in x2],
                y=[y[-1]] + list(y2),
                mode="lines+markers",
                name="Prediksi (perkiraan)",
                line=dict(color=KUNING, width=3, dash="dash"),
            )
        )
    return tata(fig, tinggi)


def grafik_batang(x, seri: Dict[str, Any], tinggi: int = 300, teks=None, rupiah: bool = True) -> go.Figure:
    fig = go.Figure()
    if rupiah:
        seri = {k: np.array(v, dtype=float) / 1e9 for k, v in seri.items()}
    warna = [BIRU_MUDA, BIRU, HIJAU, KUNING]
    for i, (nama, y) in enumerate(seri.items()):
        fig.add_trace(
            go.Bar(
                x=[str(v) for v in x],
                y=y,
                name=nama,
                marker_color=warna[i % 4],
                text=teks if teks is not None else None,
                textposition="outside",
            )
        )
    fig.update_layout(barmode="group", showlegend=len(seri) > 1)
    fig = tata(fig, tinggi)
    if rupiah:
        fig.update_yaxes(title_text="Rp miliar", tickformat=",.0f")
    return fig


def grafik_donut(label, nilai, tengah: str = "", warna=None, tinggi: int = 210) -> go.Figure:
    fig = go.Figure(
        go.Pie(
            labels=label,
            values=nilai,
            hole=0.68,
            sort=False,
            textinfo="none",
            marker=dict(colors=warna or [BIRU, BIRU_MUDA, HIJAU, KUNING, MERAH, ABU]),
        )
    )
    fig.update_layout(
        height=tinggi,
        margin=dict(l=5, r=5, t=5, b=5),
        showlegend=warna is None,
        paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=-0.1),
        annotations=[dict(text=f"<b>{tengah}</b>", showarrow=False, font=dict(size=22, color=NAVY))],
    )
    return fig


def _is_monetary(indicator: str) -> bool:
    if indicator in ARTI_RASIO:
        return False
    low = indicator.lower()
    non_money_tokens = [
        "persen", "pertumbuhan", "ratio", "roa", "roe", "margin",
        "efisiensi", "perputaran", "skor", "risiko", "rasio",
    ]
    return not any(tok in low for tok in non_money_tokens)


def build_comparison_figure(
    df: pd.DataFrame,
    chart_type: str,
    indicator: str,
    extra_indicators: Optional[List[str]] = None,
    yoy_df: Optional[pd.DataFrame] = None,
    tinggi: int = 360,
) -> Optional[go.Figure]:
    """
    Bangun grafik perbandingan interaktif sesuai jenis grafik yang dipilih pengguna.
    """
    if df.empty or indicator not in df.columns:
        return None

    sub = df.sort_values(["Tahun", "Entitas"]).copy()
    sub[indicator] = pd.to_numeric(sub[indicator], errors="coerce")
    sub = sub.dropna(subset=[indicator])
    if sub.empty:
        return None

    monetary = _is_monetary(indicator)
    scale = 1e9 if monetary else 1.0
    unit_label = "Rp miliar" if monetary else ("%" if ("persen" in indicator.lower() or "skor" in indicator.lower() or (indicator in ARTI_RASIO and ARTI_RASIO[indicator][1] == "%")) else "Nilai")

    entities = sorted(sub["Entitas"].unique().tolist())
    years = sorted(sub["Tahun"].unique().tolist())

    fig = go.Figure()

    if chart_type in ("Grafik Batang", "Grafik Perbandingan", "Grafik Rasio"):
        for idx, ent in enumerate(entities):
            e_df = sub[sub["Entitas"] == ent]
            y_map = {int(r["Tahun"]): float(r[indicator]) / scale for _, r in e_df.iterrows()}
            y_vals = [y_map.get(int(y), np.nan) for y in years]
            fig.add_trace(
                go.Bar(
                    x=[str(y) for y in years],
                    y=y_vals,
                    name=ent,
                    marker_color=PALETTE[idx % len(PALETTE)],
                    text=[angka(v, 2) if ada(v) else "" for v in y_vals],
                    textposition="outside",
                )
            )
        fig.update_layout(barmode="group", title=f"{chart_type}: {indicator}")
        fig = tata(fig, tinggi)
        fig.update_yaxes(title_text=unit_label)
        return fig

    if chart_type in ("Grafik Garis", "Grafik Tren"):
        for idx, ent in enumerate(entities):
            e_df = sub[sub["Entitas"] == ent].sort_values("Tahun")
            x_e = e_df["Tahun"].astype(int).tolist()
            y_e = (e_df[indicator] / scale).tolist()
            color = PALETTE[idx % len(PALETTE)]
            fig.add_trace(
                go.Scatter(
                    x=[str(x) for x in x_e],
                    y=y_e,
                    mode="lines+markers+text",
                    name=ent,
                    line=dict(color=color, width=3),
                    text=[angka(v, 2) if ada(v) else "" for v in y_e],
                    textposition="top center",
                    cliponaxis=False,
                )
            )
            if chart_type == "Grafik Tren" and len(x_e) >= 3:
                pr = buat_prediksi(x_e, y_e, n=1, metode="Garis tren")
                if pr:
                    fig.add_trace(
                        go.Scatter(
                            x=[str(x_e[-1]), str(pr[0][0])],
                            y=[y_e[-1], pr[1][0]],
                            mode="lines+markers",
                            name=f"{ent} (Proyeksi)",
                            line=dict(color=color, width=2, dash="dash"),
                            showlegend=False,
                        )
                    )
        fig.update_layout(title=f"{chart_type}: {indicator}")
        fig = tata(fig, tinggi)
        fig.update_yaxes(title_text=unit_label)
        return fig

    if chart_type == "Grafik Pertumbuhan":
        if yoy_df is not None and not yoy_df.empty:
            y_sub = yoy_df[(yoy_df["Indikator"] == indicator) & yoy_df["Perubahan_YoY_Persen"].notna()].copy()
        else:
            y_sub = pd.DataFrame()
        if y_sub.empty:
            # Hitung langsung dari sub
            rows = []
            for ent in entities:
                e_df = sub[sub["Entitas"] == ent].sort_values("Tahun")
                prev = None
                for _, r in e_df.iterrows():
                    val = float(r[indicator])
                    if prev is not None and prev != 0:
                        rows.append({
                            "Entitas": ent,
                            "Tahun": int(r["Tahun"]),
                            "Perubahan_YoY_Persen": (val - prev) / abs(prev) * 100.0,
                        })
                    prev = val
            y_sub = pd.DataFrame(rows)
        if y_sub.empty:
            return None
        g_years = sorted(y_sub["Tahun"].unique().tolist())
        for idx, ent in enumerate(entities):
            e_df = y_sub[y_sub["Entitas"] == ent]
            y_map = {int(r["Tahun"]): float(r["Perubahan_YoY_Persen"]) for _, r in e_df.iterrows()}
            y_vals = [y_map.get(int(y), np.nan) for y in g_years]
            fig.add_trace(
                go.Bar(
                    x=[str(y) for y in g_years],
                    y=y_vals,
                    name=ent,
                    marker_color=PALETTE[idx % len(PALETTE)],
                    text=[f"{angka(v, 1)}%" if ada(v) else "" for v in y_vals],
                    textposition="outside",
                )
            )
        fig.update_layout(barmode="group", title=f"Pertumbuhan YoY (%): {indicator}")
        fig = tata(fig, tinggi)
        fig.update_yaxes(title_text="Pertumbuhan (%)")
        return fig

    if chart_type == "Grafik Persentase":
        # Porsi (%) masing-masing entitas per tahun terhadap total entitas pada tahun tersebut
        totals = sub.groupby("Tahun")[indicator].sum()
        for idx, ent in enumerate(entities):
            e_df = sub[sub["Entitas"] == ent]
            y_map = {}
            for _, r in e_df.iterrows():
                yr = int(r["Tahun"])
                tot = float(totals.get(yr, 0))
                y_map[yr] = (float(r[indicator]) / tot * 100.0) if tot != 0 else np.nan
            y_vals = [y_map.get(int(y), np.nan) for y in years]
            fig.add_trace(
                go.Bar(
                    x=[str(y) for y in years],
                    y=y_vals,
                    name=ent,
                    marker_color=PALETTE[idx % len(PALETTE)],
                    text=[f"{angka(v, 1)}%" if ada(v) else "" for v in y_vals],
                    textposition="inside",
                )
            )
        fig.update_layout(barmode="stack", title=f"Distribusi Persentase (%): {indicator}")
        fig = tata(fig, tinggi)
        fig.update_yaxes(title_text="Porsi (%)", range=[0, 105])
        return fig

    if chart_type == "Grafik Komposisi":
        # Komposisi beberapa indikator pada tahun terbaru per entitas (atau antar entitas)
        latest_yr = max(years)
        lat_df = df[df["Tahun"] == latest_yr].sort_values("Entitas")
        comp_inds = [c for c in (extra_indicators or []) if c in lat_df.columns]
        if not comp_inds:
            comp_inds = [indicator]
        if len(comp_inds) == 1:
            vals = pd.to_numeric(lat_df[comp_inds[0]], errors="coerce").fillna(0).clip(lower=0)
            fig = go.Figure(
                go.Pie(
                    labels=lat_df["Entitas"].tolist(),
                    values=vals.tolist(),
                    hole=0.55,
                    textinfo="label+percent",
                    marker=dict(colors=PALETTE),
                )
            )
            fig.update_layout(
                height=tinggi,
                title=f"Komposisi {comp_inds[0]} ({latest_yr})",
                paper_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=10, r=10, t=40, b=10),
                font=dict(color=NAVY, size=13),
            )
            return fig
        for idx, c_ind in enumerate(comp_inds):
            s_c = pd.to_numeric(lat_df[c_ind], errors="coerce").fillna(0)
            c_scale = 1e9 if _is_monetary(c_ind) else 1.0
            fig.add_trace(
                go.Bar(
                    x=lat_df["Entitas"].tolist(),
                    y=(s_c / c_scale).tolist(),
                    name=c_ind,
                    marker_color=PALETTE[idx % len(PALETTE)],
                )
            )
        fig.update_layout(barmode="stack", title=f"Komposisi Indikator ({latest_yr})")
        fig = tata(fig, tinggi)
        fig.update_yaxes(title_text="Rp miliar (jika nominal)" if any(_is_monetary(c) for c in comp_inds) else "Nilai")
        return fig

    return None

# ==============================================================
#            GENERATOR LAPORAN KUSTOM & EKSPOR
# ==============================================================
REPORT_SECTIONS = [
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


def _filter_h_by_years_and_entities(
    h: Dict[str, Any],
    selected_years: List[int],
    selected_regions: List[str],
    selected_companies: List[str],
    bobot: Dict[str, int],
    batas: Dict[str, int],
    tarif_df: pd.DataFrame,
    datasets_daerah: List[Dict[str, Any]],
    datasets_perusahaan: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Bangun konteks data laporan yang ketat mengikuti filter tahun dan objek analisis yang dipilih.
    Jika pengguna memilih daerah/perusahaan tertentu dari modul perbandingan, data entitas tersebut
    yang digunakan agar tidak tercampur dengan entitas lain.
    """
    yrs = sorted({int(y) for y in selected_years}) if selected_years else []

    # Filter datasets multi-daerah
    d_daerah = [
        d for d in datasets_daerah
        if (not selected_regions or d["entity_name"] in selected_regions)
        and (not yrs or int(d["year"]) in yrs)
    ]
    d_perusahaan = [
        d for d in datasets_perusahaan
        if (not selected_companies or d["entity_name"] in selected_companies)
        and (not yrs or int(d["year"]) in yrs)
    ]

    df_daerah = build_entity_dataframe(d_daerah, "daerah", bobot, tarif_df) if d_daerah else pd.DataFrame()
    df_perusahaan = build_entity_dataframe(d_perusahaan, "perusahaan", bobot, tarif_df) if d_perusahaan else pd.DataFrame()

    # Tentukan apakah objek utama tunggal berasal dari pilihan daerah/perusahaan spesifik atau H aktif
    single_source = "active"
    sektor = h["sektor"]
    entity_label = h["nama"] or h["sektor"]
    keu_df = h["keu"].copy()
    pj_df = h["pj"].copy()
    rasio_df = h["rasio"].copy()
    risiko_list = list(h["risiko"])

    # Jika pengguna memilih tepat 1 daerah atau 1 perusahaan yang ada di dataset perbandingan
    # dan aktifnya tidak sama atau ingin laporan khusus entitas tsb:
    chosen_single_ds = None
    if len(selected_regions) == 1 and not selected_companies and d_daerah:
        chosen_single_ds = d_daerah
        sektor = "Pemerintah Daerah"
        entity_label = selected_regions[0]
        single_source = "daerah_selected"
    elif len(selected_companies) == 1 and not selected_regions and d_perusahaan:
        chosen_single_ds = d_perusahaan
        sektor = "Swasta"
        entity_label = selected_companies[0]
        single_source = "perusahaan_selected"

    if chosen_single_ds is not None:
        keu_rows = []
        pajak_rows = []
        for it in sorted(chosen_single_ds, key=lambda x: int(x["year"])):
            rk = {"Tahun": int(it["year"])}
            for k, v in (it.get("keu") or {}).items():
                if ada(v):
                    rk[k] = float(v)
            for k, v in (it.get("custom") or {}).items():
                if ada(v):
                    rk[k] = float(v)
            keu_rows.append(rk)
            for p in (it.get("pajak") or []):
                pc = dict(p)
                pc["Tahun"] = int(it["year"])
                pajak_rows.append(pc)
        keu_df = pd.DataFrame(keu_rows).sort_values("Tahun").reset_index(drop=True) if keu_rows else pd.DataFrame()
        rasio_df = hitung_rasio(keu_df, sektor) if not keu_df.empty else pd.DataFrame(columns=["Tahun"])
        pajak_raw = pd.DataFrame(pajak_rows) if pajak_rows else pd.DataFrame(columns=["Tahun", "Jenis_Pajak", "Golongan", "Dasar_Pengenaan", "Target", "Realisasi"])
        pj_df = hitung_pajak(pajak_raw, tarif_df)
        risiko_list = [
            r for r in (hitung_risiko_tahun(int(t), keu_df, rasio_df, pj_df, sektor, bobot) for t in keu_df["Tahun"])
            if r
        ] if not keu_df.empty else []
    else:
        # Filter H aktif berdasarkan tahun terpilih
        if yrs:
            if not keu_df.empty and "Tahun" in keu_df.columns:
                keu_df = keu_df[keu_df["Tahun"].isin(yrs)].reset_index(drop=True)
            if not rasio_df.empty and "Tahun" in rasio_df.columns:
                rasio_df = rasio_df[rasio_df["Tahun"].isin(yrs)].reset_index(drop=True)
            if not pj_df.empty and "Tahun" in pj_df.columns:
                pj_df = pj_df[pj_df["Tahun"].isin(yrs)].reset_index(drop=True)
            risiko_list = [r for r in risiko_list if int(r["Tahun"]) in yrs]

    return {
        "sektor": sektor,
        "entity_label": entity_label,
        "single_source": single_source,
        "years": yrs,
        "keu": keu_df,
        "rasio": rasio_df,
        "pj": pj_df,
        "risiko": risiko_list,
        "df_daerah": df_daerah,
        "df_perusahaan": df_perusahaan,
        "comp_daerah": analyze_multi_entity(df_daerah, "daerah") if not df_daerah.empty else None,
        "comp_perusahaan": analyze_multi_entity(df_perusahaan, "perusahaan") if not df_perusahaan.empty else None,
        "bobot": bobot,
        "batas": batas,
        "tarif": tarif_df,
        "project_name": h.get("project_name", "Workspace Default"),
        "data_contoh": h.get("data_contoh", False) if single_source == "active" else False,
    }


def _make_chart_png(ctx: Dict[str, Any], sections: List[str]) -> Optional[bytes]:
    """Buat PNG grafik untuk PDF/Word/Preview sesuai bagian yang dipilih."""
    charts_to_draw = []

    if "Analisis Perbandingan Daerah" in sections and not ctx["df_daerah"].empty:
        df = ctx["df_daerah"]
        ind = "Total_Pendapatan" if "Total_Pendapatan" in df.columns else (available_indicators(df)[0] if available_indicators(df) else None)
        if ind:
            charts_to_draw.append(("Perbandingan Daerah: " + ind, df, ind))

    if "Analisis Perbandingan Perusahaan" in sections and not ctx["df_perusahaan"].empty:
        df = ctx["df_perusahaan"]
        ind = "Penjualan" if "Penjualan" in df.columns else ("Pendapatan" if "Pendapatan" in df.columns else (available_indicators(df)[0] if available_indicators(df) else None))
        if ind:
            charts_to_draw.append(("Perbandingan Perusahaan: " + ind, df, ind))

    fig, axes = plt.subplots(1, max(1, min(2, len(charts_to_draw) if charts_to_draw else 2)), figsize=(9.5, 3.4))
    if not isinstance(axes, np.ndarray):
        axes = np.array([axes])

    if charts_to_draw:
        for ax, (title, df, ind) in zip(axes, charts_to_draw[:2]):
            piv = df.pivot_table(index="Tahun", columns="Entitas", values=ind, aggfunc="mean")
            is_money = not any(k in ind.lower() for k in ["ratio", "persen", "roa", "roe", "margin", "skor"])
            if is_money:
                piv = piv / 1e9
            if not piv.dropna(how="all").empty:
                piv.plot(kind="bar", ax=ax)
                ax.legend(fontsize=7)
            else:
                ax.text(0.5, 0.5, "Data grafik kosong", ha="center", va="center")
            ax.set_title(title + (" (Rp Miliar)" if is_money else ""), fontsize=9.5)
            ax.set_xlabel("")
            ax.tick_params(axis="x", rotation=0, labelsize=8)
            ax.spines[["top", "right"]].set_visible(False)
    else:
        # Gunakan data tunggal yang ada
        pj = ctx["pj"]
        ris = ctx["risiko"]
        if not pj.empty and "Realisasi" in pj.columns:
            tot = pj.groupby("Tahun")["Realisasi"].sum() / 1e9
            axes[0].bar([str(i) for i in tot.index], tot.values, color="#2F5FD0")
            axes[0].set_title("Realisasi Pajak (Rp Miliar)", fontsize=9.5)
        elif not ctx["keu"].empty:
            col = "Total_Pendapatan" if "Total_Pendapatan" in ctx["keu"].columns else [c for c in ctx["keu"].columns if c != "Tahun"][0]
            axes[0].bar([str(int(y)) for y in ctx["keu"]["Tahun"]], pd.to_numeric(ctx["keu"][col], errors="coerce").fillna(0) / 1e9, color="#2F5FD0")
            axes[0].set_title(f"{col} (Rp Miliar)", fontsize=9.5)
        else:
            axes[0].text(0.5, 0.5, "Data grafik tidak tersedia", ha="center", va="center")
        axes[0].spines[["top", "right"]].set_visible(False)

        if len(axes) > 1:
            if ris:
                axes[1].plot([str(r["Tahun"]) for r in ris], [r["Skor"] for r in ris], marker="o", color="#14274E", linewidth=2)
                axes[1].set_title("Tren Skor Risiko", fontsize=9.5)
            elif not ctx["rasio"].empty and len(ctx["rasio"].columns) > 1:
                rc = [c for c in ctx["rasio"].columns if c != "Tahun"][0]
                axes[1].plot([str(int(y)) for y in ctx["rasio"]["Tahun"]], ctx["rasio"][rc], marker="o", color="#1F9D74")
                axes[1].set_title(rc, fontsize=9.5)
            else:
                axes[1].text(0.5, 0.5, "Data tren tidak tersedia", ha="center", va="center")
            axes[1].spines[["top", "right"]].set_visible(False)

    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    return buf.getvalue()


def build_report_payload(
    h: Dict[str, Any],
    selected_sections: List[str],
    selected_years: List[int],
    selected_regions: List[str],
    selected_companies: List[str],
    bobot: Dict[str, int],
    batas: Dict[str, int],
    tarif_df: pd.DataFrame,
    datasets_daerah: List[Dict[str, Any]],
    datasets_perusahaan: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Bangun seluruh konten terstruktur laporan hanya untuk bagian, objek, dan tahun yang dipilih.
    """
    ctx = _filter_h_by_years_and_entities(
        h, selected_years, selected_regions, selected_companies,
        bobot, batas, tarif_df, datasets_daerah, datasets_perusahaan,
    )
    sections = [s for s in REPORT_SECTIONS if s in selected_sections]
    meta = {
        "Aplikasi": "RISKOVA AI",
        "Tanggal Dibuat": dt.datetime.now().strftime("%d-%m-%Y %H:%M"),
        "Project": ctx["project_name"],
        "Objek Utama": ctx["entity_label"],
        "Daerah Terpilih": ", ".join(selected_regions) if selected_regions else "-",
        "Perusahaan Terpilih": ", ".join(selected_companies) if selected_companies else "-",
        "Tahun Laporan": ", ".join(map(str, ctx["years"])) if ctx["years"] else "Semua Tahun Tersedia",
        "Bagian Dipilih": ", ".join(sections) if sections else "-",
        "Catatan": CATATAN_AI,
    }

    blocks: List[Dict[str, Any]] = []

    if "Ringkasan Eksekutif" in sections:
        bullets = []
        if ctx["risiko"]:
            last_r = ctx["risiko"][-1]
            bullets.append(
                f"Skor risiko {ctx['entity_label']} tahun {last_r['Tahun']}: {pct(last_r['Skor'], 1)} "
                f"({tingkat_risiko(last_r['Skor'], batas)})."
            )
        if not ctx["keu"].empty:
            main_col = "Total_Pendapatan" if "Total_Pendapatan" in ctx["keu"].columns else ("Penjualan" if "Penjualan" in ctx["keu"].columns else None)
            if main_col and ctx["keu"][main_col].notna().any():
                yr_l = int(ctx["keu"]["Tahun"].iloc[-1])
                bullets.append(f"{main_col} tahun {yr_l}: {rp(ctx['keu'][main_col].iloc[-1])}.")
        if ctx["comp_daerah"] and not ctx["comp_daerah"]["empty"]:
            bullets.append("Ringkasan Daerah: " + " ".join(ctx["comp_daerah"]["conclusions"][:2]))
        if ctx["comp_perusahaan"] and not ctx["comp_perusahaan"]["empty"]:
            bullets.append("Ringkasan Perusahaan: " + " ".join(ctx["comp_perusahaan"]["conclusions"][:2]))
        if not bullets:
            bullets.append("Data pada filter terpilih belum mencukupi untuk ringkasan eksekutif.")
        blocks.append({"title": "Ringkasan Eksekutif", "text": bullets, "table": None})

    if "Analisis Risiko" in sections:
        if ctx["risiko"]:
            ri_df = pd.DataFrame([
                {
                    "Tahun": r["Tahun"],
                    "Skor Total": round(float(r["Skor"]), 1) if ada(r["Skor"]) else np.nan,
                    "Tingkat": tingkat_risiko(r["Skor"], batas),
                    **{k: round(float(v), 1) if ada(v) else np.nan for k, v in r["Kategori"].items()},
                }
                for r in ctx["risiko"]
            ])
            sebab_txt = [f"{k}: {v}" for k, v in ctx["risiko"][-1]["Sebab"].items()]
            blocks.append({"title": "Analisis Risiko", "text": sebab_txt, "table": ri_df})
        else:
            blocks.append({"title": "Analisis Risiko", "text": ["Data risiko tidak tersedia untuk filter ini."], "table": None})

    if "Analisis Keuangan" in sections:
        ra = ctx["rasio"]
        if not ra.empty:
            disp = ra.copy()
            for c in disp.columns:
                if c != "Tahun":
                    unit = ARTI_RASIO[c][1] if c in ARTI_RASIO else ""
                    disp[c] = disp[c].map(lambda v, u=unit: (angka(v, 2) + u) if ada(v) else "–")
            blocks.append({
                "title": f"Analisis Keuangan ({ctx['entity_label']})",
                "text": ["Rasio keuangan dihitung langsung oleh sistem berdasarkan data keuangan pada periode terpilih."],
                "table": disp,
            })
        else:
            blocks.append({"title": "Analisis Keuangan", "text": ["Data rasio keuangan belum tersedia untuk filter ini."], "table": None})

    if "Analisis Perpajakan" in sections:
        pj = ctx["pj"]
        if not pj.empty:
            pa = pd.DataFrame({
                "Tahun": pj["Tahun"],
                "Jenis Pajak": pj["Jenis_Pajak"],
                "Golongan": pj["Golongan"],
                "Dasar Pengenaan": pj["Dasar_Pengenaan"].map(rp),
                "Tarif": pj["Tarif_Persen"].map(lambda v: pct(v, 2) if ada(v) else "Belum diisi"),
                "Pajak Terhitung": pj["Pajak_Terhitung"].map(rp),
                "Target": pj["Target"].map(rp),
                "Realisasi": pj["Realisasi"].map(rp),
                "Capaian Target": pj["Capaian_Target_Persen"].map(pct),
            })
            blocks.append({
                "title": "Analisis Perpajakan",
                "text": ["Perhitungan pajak menggunakan rumus: Dasar Pengenaan x Tarif Berlaku."],
                "table": pa,
            })
        else:
            blocks.append({"title": "Analisis Perpajakan", "text": ["Data perpajakan belum tersedia untuk filter ini."], "table": None})

    if "Analisis Perbandingan Daerah" in sections:
        cd = ctx["comp_daerah"]
        if cd and not cd["empty"]:
            tbl = cd["ranking_table"].copy()
            if not tbl.empty:
                tbl["Nilai_Awal"] = [format_nilai_indikator(r["Indikator"], r["Nilai_Awal"]) for _, r in tbl.iterrows()]
                tbl["Nilai_Akhir"] = [format_nilai_indikator(r["Indikator"], r["Nilai_Akhir"]) for _, r in tbl.iterrows()]
                tbl["Rata_Rata"] = [format_nilai_indikator(r["Indikator"], r["Rata_Rata"]) for _, r in tbl.iterrows()]
                tbl["Perubahan_Periode_Persen"] = tbl["Perubahan_Periode_Persen"].map(lambda v: pct(v, 1) if ada(v) else "–")
            blocks.append({
                "title": "Analisis Perbandingan Daerah",
                "text": cd["conclusions"] + cd["extremes"][:3] + cd["anomalies"][:3],
                "table": tbl,
            })
        else:
            blocks.append({"title": "Analisis Perbandingan Daerah", "text": ["Tidak ada data perbandingan daerah untuk filter terpilih."], "table": None})

    if "Analisis Perbandingan Perusahaan" in sections:
        cp = ctx["comp_perusahaan"]
        if cp and not cp["empty"]:
            tbl = cp["ranking_table"].copy()
            if not tbl.empty:
                tbl["Nilai_Awal"] = [format_nilai_indikator(r["Indikator"], r["Nilai_Awal"]) for _, r in tbl.iterrows()]
                tbl["Nilai_Akhir"] = [format_nilai_indikator(r["Indikator"], r["Nilai_Akhir"]) for _, r in tbl.iterrows()]
                tbl["Rata_Rata"] = [format_nilai_indikator(r["Indikator"], r["Rata_Rata"]) for _, r in tbl.iterrows()]
                tbl["Perubahan_Periode_Persen"] = tbl["Perubahan_Periode_Persen"].map(lambda v: pct(v, 1) if ada(v) else "–")
            blocks.append({
                "title": "Analisis Perbandingan Perusahaan",
                "text": cp["conclusions"] + cp["extremes"][:3] + cp["anomalies"][:3],
                "table": tbl,
            })
        else:
            blocks.append({"title": "Analisis Perbandingan Perusahaan", "text": ["Tidak ada data perbandingan perusahaan untuk filter terpilih."], "table": None})

    if "Analisis Antar Tahun" in sections:
        yoy_frames = []
        if ctx["comp_daerah"] and not ctx["comp_daerah"]["yoy_table"].empty:
            d_y = ctx["comp_daerah"]["yoy_table"].copy()
            d_y["Tipe"] = "Daerah"
            yoy_frames.append(d_y[["Tipe", "Entitas", "Tahun", "Indikator", "Nilai_Tampil", "Perubahan_Tampil"]])
        if ctx["comp_perusahaan"] and not ctx["comp_perusahaan"]["yoy_table"].empty:
            p_y = ctx["comp_perusahaan"]["yoy_table"].copy()
            p_y["Tipe"] = "Perusahaan"
            yoy_frames.append(p_y[["Tipe", "Entitas", "Tahun", "Indikator", "Nilai_Tampil", "Perubahan_Tampil"]])
        if yoy_frames:
            yoy_all = pd.concat(yoy_frames, ignore_index=True)
            blocks.append({
                "title": "Analisis Antar Tahun (YoY)",
                "text": ["Perbandingan nilai dan persentase pertumbuhan/penurunan antar tahun untuk setiap entitas."],
                "table": yoy_all,
            })
        elif not ctx["keu"].empty:
            keu_s = ctx["keu"].sort_values("Tahun").copy()
            blocks.append({
                "title": f"Analisis Antar Tahun ({ctx['entity_label']})",
                "text": ["Ringkasan perkembangan indikator keuangan dari tahun ke tahun."],
                "table": keu_s,
            })
        else:
            blocks.append({"title": "Analisis Antar Tahun", "text": ["Belum ada data antar tahun untuk filter ini."], "table": None})

    if "Tabel Data" in sections:
        tables_added = False
        if not ctx["df_daerah"].empty and (selected_regions or "Analisis Perbandingan Daerah" in sections or not selected_companies):
            blocks.append({"title": "Tabel Data Daerah", "text": [], "table": ctx["df_daerah"]})
            tables_added = True
        if not ctx["df_perusahaan"].empty and (selected_companies or "Analisis Perbandingan Perusahaan" in sections or not selected_regions):
            blocks.append({"title": "Tabel Data Perusahaan", "text": [], "table": ctx["df_perusahaan"]})
            tables_added = True
        if not tables_added and not ctx["keu"].empty:
            blocks.append({"title": f"Tabel Data Keuangan ({ctx['entity_label']})", "text": [], "table": ctx["keu"]})

    chart_png = None
    if "Grafik dan Visualisasi" in sections:
        chart_png = _make_chart_png(ctx, sections)
        blocks.append({"title": "Grafik dan Visualisasi", "text": ["Visualisasi disusun otomatis berdasarkan filter laporan."], "table": None, "chart_png": chart_png})

    if "Rekomendasi" in sections:
        recs = []
        if ctx["risiko"]:
            temp_h = {
                "risiko": ctx["risiko"],
                "sektor": ctx["sektor"],
                "tarif_kosong": False,
            }
            recs.extend(buat_rekomendasi(temp_h))
        if ctx["comp_daerah"] and not ctx["comp_daerah"]["empty"]:
            recs.extend(ctx["comp_daerah"]["recommendations"])
        if ctx["comp_perusahaan"] and not ctx["comp_perusahaan"]["empty"]:
            recs.extend(ctx["comp_perusahaan"]["recommendations"])
        recs = list(dict.fromkeys(recs)) or ["Lengkapi data pada periode terpilih untuk memperoleh rekomendasi spesifik."]
        blocks.append({"title": "Rekomendasi", "text": recs, "table": None})

    if "Kesimpulan" in sections:
        concl = []
        if ctx["risiko"]:
            last_r = ctx["risiko"][-1]
            concl.append(
                f"Berdasarkan data tersedia untuk {ctx['entity_label']}, tingkat risiko tahun {last_r['Tahun']} "
                f"berada pada level {tingkat_risiko(last_r['Skor'], batas)} ({pct(last_r['Skor'], 1)})."
            )
        if ctx["comp_daerah"] and not ctx["comp_daerah"]["empty"]:
            concl.extend(ctx["comp_daerah"]["conclusions"])
        if ctx["comp_perusahaan"] and not ctx["comp_perusahaan"]["empty"]:
            concl.extend(ctx["comp_perusahaan"]["conclusions"])
        concl = list(dict.fromkeys(concl)) or ["Belum ada data cukup untuk menarik kesimpulan pada filter terpilih."]
        blocks.append({"title": "Kesimpulan", "text": concl, "table": None})

    return {
        "meta": meta,
        "blocks": blocks,
        "chart_png": chart_png,
        "ctx": ctx,
    }


def export_report_excel(payload: Dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame(list(payload["meta"].items()), columns=["Parameter", "Nilai"]).to_excel(
            w, sheet_name="Info Laporan", index=False
        )
        used_names = {"Info Laporan"}
        for b in payload["blocks"]:
            base = "".join(ch if ch.isalnum() or ch in " _-" else "_" for ch in b["title"])[:28].strip() or "Bagian"
            name = base
            i = 2
            while name in used_names:
                name = f"{base[:24]}_{i}"
                i += 1
            used_names.add(name)

            if b.get("table") is not None and not b["table"].empty:
                b["table"].to_excel(w, sheet_name=name, index=False)
            elif b.get("text"):
                pd.DataFrame({"Keterangan": b["text"]}).to_excel(w, sheet_name=name, index=False)
    return buf.getvalue()


def _csv_esc(val: Any) -> str:
    return str(val).replace('"', '""')


def export_report_csv(payload: Dict[str, Any]) -> bytes:
    lines: List[str] = []
    lines.append("Bagian,Keterangan / Parameter,Detail")
    for k, v in payload["meta"].items():
        lines.append(f'"Info","{_csv_esc(k)}","{_csv_esc(v)}"')
    for b in payload["blocks"]:
        title = _csv_esc(b["title"])
        for idx, t in enumerate(b.get("text") or [], 1):
            lines.append(f'"{title}","Poin {idx}","{_csv_esc(t)}"')
        tbl = b.get("table")
        if tbl is not None and not tbl.empty:
            lines.append("")
            lines.append(f'"=== {title} ==="')
            lines.append(tbl.to_csv(index=False).strip())
            lines.append("")
    return ("\ufeff" + "\n".join(lines)).encode("utf-8")


def export_report_pdf(payload: Dict[str, Any]) -> bytes:
    from fpdf import FPDF

    def t(s: Any) -> str:
        s = (
            str(s)
            .replace("–", "-")
            .replace("—", "-")
            .replace("×", "x")
            .replace("÷", "/")
            .replace("−", "-")
            .replace("•", "-")
            .replace("**", "")
        )
        return s.encode("latin-1", "replace").decode("latin-1")

    pdf = FPDF()
    pdf.set_auto_page_break(True, 14)
    pdf.add_page()
    L = dict(new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 17)
    pdf.set_text_color(20, 39, 78)
    pdf.cell(0, 10, "RISKOVA AI - Laporan Kustom", **L)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(50, 50, 50)
    for k, v in payload["meta"].items():
        if k != "Bagian Dipilih":
            pdf.multi_cell(0, 5, t(f"{k}: {v}"), **L)

    for b in payload["blocks"]:
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 12.5)
        pdf.set_text_color(20, 39, 78)
        pdf.cell(0, 8, t(b["title"]), **L)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(40, 40, 40)

        for line in b.get("text") or []:
            pdf.multi_cell(0, 5, t("- " + str(line)), **L)

        if b.get("chart_png"):
            pdf.ln(2)
            pdf.image(io.BytesIO(b["chart_png"]), w=185)

        tbl = b.get("table")
        if tbl is not None and not tbl.empty:
            pdf.ln(1.5)
            show_df = tbl.iloc[:, :8].copy()
            ncols = len(show_df.columns)
            col_w = 190.0 / max(1, ncols)
            pdf.set_font("Helvetica", "B", 8)
            pdf.set_fill_color(228, 236, 252)
            for c in show_df.columns:
                pdf.cell(col_w, 6.5, t(c)[: int(col_w / 1.8)], border=1, fill=True)
            pdf.ln()
            pdf.set_font("Helvetica", "", 7.8)
            for _, r in show_df.head(40).iterrows():
                for c in show_df.columns:
                    val = r[c]
                    if isinstance(val, (int, float, np.floating)) and not isinstance(val, bool) and ada(val):
                        if c == "Tahun" or "Tahun_" in str(c):
                            txt_v = str(int(val))
                        elif abs(float(val)) >= 1e5:
                            txt_v = rp(val)
                        else:
                            txt_v = angka(val, 2)
                    else:
                        txt_v = str(val) if val is not None else "-"
                    pdf.cell(col_w, 6, t(txt_v)[: int(col_w / 1.8)], border=1)
                pdf.ln()
            if len(tbl.columns) > 8:
                pdf.set_font("Helvetica", "I", 8)
                pdf.cell(0, 5, t(f"* Menampilkan 8 dari {len(tbl.columns)} kolom. Gunakan format Excel/CSV untuk semua kolom."), **L)

    return bytes(pdf.output())


def export_report_word(payload: Dict[str, Any]) -> bytes:
    import docx
    from docx.shared import Inches, Pt, RGBColor

    doc = docx.Document()
    title_p = doc.add_heading("RISKOVA AI - Laporan Analisis", level=0)
    for run in title_p.runs:
        run.font.color.rgb = RGBColor(20, 39, 78)

    meta_tbl = doc.add_table(rows=0, cols=2)
    meta_tbl.style = "Light List Accent 1"
    for k, v in payload["meta"].items():
        row_cells = meta_tbl.add_row().cells
        row_cells[0].text = str(k)
        row_cells[1].text = str(v)

    for b in payload["blocks"]:
        h = doc.add_heading(b["title"], level=1)
        for run in h.runs:
            run.font.color.rgb = RGBColor(20, 39, 78)

        for line in b.get("text") or []:
            p = doc.add_paragraph(str(line).replace("**", ""), style="List Bullet")
            p.paragraph_format.space_after = Pt(3)

        if b.get("chart_png"):
            doc.add_picture(io.BytesIO(b["chart_png"]), width=Inches(6.2))

        tbl = b.get("table")
        if tbl is not None and not tbl.empty:
            show_df = tbl.iloc[:, :10].copy()
            t = doc.add_table(rows=1, cols=len(show_df.columns))
            t.style = "Table Grid"
            hdr = t.rows[0].cells
            for i, col in enumerate(show_df.columns):
                hdr[i].text = str(col)
            for _, r in show_df.head(60).iterrows():
                row_c = t.add_row().cells
                for i, col in enumerate(show_df.columns):
                    val = r[col]
                    if isinstance(val, (int, float, np.floating)) and not isinstance(val, bool) and ada(val):
                        if col == "Tahun" or "Tahun_" in str(col):
                            row_c[i].text = str(int(val))
                        elif abs(float(val)) >= 1e5:
                            row_c[i].text = rp(val)
                        else:
                            row_c[i].text = angka(val, 2)
                    else:
                        row_c[i].text = str(val) if val is not None else "-"

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

# ==============================================================
#             KOMPONEN UI & PERBANDINGAN ENTITAS
# ==============================================================
def pil(teks: str, tingkat: Optional[str] = None) -> str:
    bg, fg = WARNA_TINGKAT.get(tingkat or teks, ("#D8F3E7", HIJAU))
    return f"<span class='rk-pill' style='background:{bg};color:{fg}'>{teks}</span>"


def kartu(key: str, judul: Optional[str] = None, sub: Optional[str] = None):
    c = st.container(key=f"kartu_{key}")
    if judul:
        c.markdown(
            f"<div class='rk-title'>{judul}</div>"
            + (f"<div class='rk-sub'>{sub}</div>" if sub else ""),
            unsafe_allow_html=True,
        )
    return c


def flash_notify() -> None:
    """Tampilkan notifikasi persisten lintas rerun jika ada di session_state."""
    msg = st.session_state.pop("_flash_ok", None)
    if msg:
        st.toast(msg, icon="✅")
        st.success(msg)
    err = st.session_state.pop("_flash_err", None)
    if err:
        st.toast(err, icon="⚠️")
        st.error(err)


def set_flash(msg: str, is_error: bool = False) -> None:
    st.session_state["_flash_err" if is_error else "_flash_ok"] = msg


def kepala(H: Dict[str, Any], active_project: Optional[Dict[str, Any]], data_contoh: bool) -> None:
    a, b = st.columns([3.5, 1.9])
    proj_lbl = active_project["name"] if active_project else "Workspace Default"
    a.markdown(
        f"<div class='rk-tag'>Data yang tepat, keputusan yang lebih baik &nbsp;·&nbsp; "
        f"📁 <b>{proj_lbl}</b></div>",
        unsafe_allow_html=True,
    )
    n = len(H["catatan"]) + (1 if H["tarif_kosong"] else 0)
    b.markdown(f"<div class='rk-user'>🔔 {n} &nbsp;·&nbsp; 👤 Pengguna</div>", unsafe_allow_html=True)
    flash_notify()
    if data_contoh:
        st.info(
            "Yang tampil pada analisis tunggal saat ini adalah **data contoh** (ilustrasi). "
            "Unggah data Anda di panel kanan atau gunakan modul **Perbandingan Daerah/Perusahaan**, lalu klik **Analisis**."
        )


def peringatan(H: Dict[str, Any]) -> None:
    for jenis, m in H["catatan"]:
        (st.error if jenis == "error" else st.warning)(m)
    if H["tarif_kosong"]:
        st.warning("Tarif pajak belum diisi. Isi tarif di menu **Analisis Pajak** agar pajak bisa dihitung.")


def kartu_risiko(key: str, H: Dict[str, Any], bobot: Dict[str, int], batas: Dict[str, int]) -> None:
    akhir = H["risiko"][-1] if H["risiko"] else None
    skor_akhir = akhir["Skor"] if akhir else np.nan
    tingkat_akhir = tingkat_risiko(skor_akhir, batas)
    with kartu(f"risiko_{key}", "Analisis Risiko"):
        if not akhir:
            st.write("Data belum tersedia.")
            return
        a, b, c = st.columns([1.1, 1.2, 1.7])
        with a:
            gambar(grafik_gauge(skor_akhir, batas), f"gauge_{key}")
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
            st.caption("Bobot: " + " · ".join(f"{k} {v}%" for k, v in bobot.items()))
        with c:
            st.markdown(
                f"<div class='rk-sub rk-center' style='font-weight:700'>Tren risiko {len(H['risiko'])} tahun</div>",
                unsafe_allow_html=True,
            )
            fig = grafik_garis([r["Tahun"] for r in H["risiko"]], [r["Skor"] for r in H["risiko"]], "Skor risiko", "%", tinggi=200)
            fig.update_yaxes(range=[0, 110], showticklabels=False)
            gambar(fig, f"tren_{key}")


def kartu_rekomendasi(key: str, H: Dict[str, Any]) -> None:
    with kartu(f"biru_rek_{key}".replace("biru_", "biru"), "Rekomendasi Strategis"):
        st.markdown("\n".join(f"{i}. {r}" for i, r in enumerate(H["rekomendasi"], 1)))


def render_global_filter_bar(
    key_prefix: str,
    projects: List[Dict[str, Any]],
    active_project_id: str,
    datasets_daerah: List[Dict[str, Any]],
    datasets_perusahaan: List[Dict[str, Any]],
    all_indicators: Optional[List[str]] = None,
    show_analysis_type: bool = True,
) -> Dict[str, Any]:
    """
    Bar filter & pencarian terpadu yang dapat dipakai bersamaan di seluruh halaman analisis.
    """
    with st.expander("🔍 Filter & Pencarian Analisis", expanded=False):
        r1 = st.columns(4)
        proj_opts = ["Semua Project"] + [p["name"] for p in projects]
        proj_map = {p["name"]: p["id"] for p in projects}
        active_name = next((p["name"] for p in projects if p["id"] == active_project_id), "Semua Project")
        def_idx = proj_opts.index(active_name) if active_name in proj_opts else 0
        sel_proj_name = r1[0].selectbox("Nama Project", proj_opts, index=def_idx, key=f"{key_prefix}_flt_proj")
        sel_proj_id = "ALL" if sel_proj_name == "Semua Project" else proj_map[sel_proj_name]

        jenis_opts = ["Semua", "Analisis Risiko", "Analisis Pajak", "Analisis Keuangan", "Perbandingan Daerah", "Perbandingan Perusahaan"]
        sel_jenis = r1[1].selectbox("Jenis Analisis", jenis_opts, key=f"{key_prefix}_flt_jenis") if show_analysis_type else "Semua"

        daerah_names = sorted({d["entity_name"] for d in datasets_daerah})
        perusahaan_names = sorted({d["entity_name"] for d in datasets_perusahaan})
        for k_ms, opts_ms in [
            (f"{key_prefix}_flt_daerah", daerah_names),
            (f"{key_prefix}_flt_perusahaan", perusahaan_names),
        ]:
            if k_ms in st.session_state:
                st.session_state[k_ms] = [v for v in st.session_state[k_ms] if v in opts_ms]
        sel_daerah = r1[2].multiselect("Daerah", daerah_names, key=f"{key_prefix}_flt_daerah")
        sel_perusahaan = r1[3].multiselect("Perusahaan", perusahaan_names, key=f"{key_prefix}_flt_perusahaan")

        r2 = st.columns(4)
        all_years = sorted({int(d["year"]) for d in (datasets_daerah + datasets_perusahaan)} | {2022, 2023, 2024})
        sel_years = r2[0].multiselect("Tahun Spesifik", all_years, key=f"{key_prefix}_flt_yrs")
        yr_min_v = min(all_years) if all_years else 2022
        yr_max_v = max(all_years) if all_years else 2024
        if yr_max_v <= yr_min_v:
            yr_max_v = yr_min_v + 1
        yr_range = r2[1].slider(
            "Rentang Tahun",
            min_value=yr_min_v,
            max_value=yr_max_v,
            value=(yr_min_v, yr_max_v),
            key=f"{key_prefix}_flt_range",
        )
        ind_opts = all_indicators or []
        sel_inds = r2[2].multiselect("Jenis Indikator", ind_opts, key=f"{key_prefix}_flt_ind")
        sumber_opts = ["Semua", "Excel", "CSV", "Portal APBD", "PDF", "Word", "Input Manual", "Project"]
        sel_sumber = r2[3].selectbox("Sumber Data", sumber_opts, key=f"{key_prefix}_flt_sumber")

    return {
        "project_id": sel_proj_id,
        "project_name": sel_proj_name,
        "analysis_type": sel_jenis,
        "daerah": sel_daerah,
        "perusahaan": sel_perusahaan,
        "years": sel_years,
        "year_min": int(yr_range[0]),
        "year_max": int(yr_range[1]),
        "indicators": sel_inds,
        "source": sel_sumber,
    }


def _seed_demo_multi(project_id: str, entity_type: str) -> None:
    """Isi data simulasi 3 entitas x 3 tahun (2022-2024) hanya jika pengguna menekan tombol."""
    if entity_type == "daerah":
        configs = [
            ("Kabupaten Bengkalis", 1.00),
            ("Kabupaten Siak", 0.84),
            ("Kota Dumai", 0.72),
        ]
        keu_base, pajak_base = contoh_data("Pemerintah Daerah")
        for idx, (nm, factor) in enumerate(configs):
            eid = create_entity(project_id, "daerah", nm, "Simulasi Multi Daerah")
            for yr_idx, yr in enumerate([2022, 2023, 2024]):
                row = keu_base[keu_base["Tahun"] == yr].iloc[0].to_dict()
                # Buat variasi realistis agar Kabupaten B (Siak) turun sedikit di 2023 lalu naik 2024
                mult = factor * (0.91 if (idx == 1 and yr == 2023) else (1.0 + 0.03 * idx if yr == 2024 else 1.0))
                keu_d = {k: round(float(v) * mult, 0) for k, v in row.items() if k != "Tahun"}
                p_sub = pajak_base[pajak_base["Tahun"] == yr].copy()
                p_list = []
                for _, pr in p_sub.iterrows():
                    pd_row = pr.to_dict()
                    for num_col in ("Dasar_Pengenaan", "Target", "Realisasi"):
                        pd_row[num_col] = round(float(pd_row[num_col]) * mult, 0)
                    p_list.append(pd_row)
                upsert_entity_dataset(
                    project_id=project_id,
                    entity_id=eid,
                    entity_type="daerah",
                    entity_name=nm,
                    year=yr,
                    data_kind="Keuangan & Pajak (Simulasi)",
                    source_doc="Data Simulasi Sistem",
                    keu_dict=keu_d,
                    pajak_list=p_list,
                    upload_date=dt.date.today().strftime("%Y-%m-%d"),
                )
    else:
        configs = [
            ("PT A", 1.00),
            ("PT B", 0.78),
            ("PT C", 1.18),
        ]
        keu_base, pajak_base = contoh_data("Swasta")
        for idx, (nm, factor) in enumerate(configs):
            eid = create_entity(project_id, "perusahaan", nm, "Simulasi Multi Perusahaan")
            for yr in [2022, 2023, 2024]:
                row = keu_base[keu_base["Tahun"] == yr].iloc[0].to_dict()
                mult = factor * (0.89 if (idx == 1 and yr == 2023) else 1.0)
                keu_d = {k: round(float(v) * mult, 0) for k, v in row.items() if k != "Tahun"}
                keu_d["Pendapatan"] = keu_d["Penjualan"]
                keu_d["Beban"] = round(keu_d["HPP"] * (1.12 if idx == 1 else 1.08), 0)
                keu_d["Arus_Kas_Operasi"] = round(keu_d["Laba_Bersih"] * 1.25, 0)
                keu_d["Arus_Kas_Investasi"] = round(-keu_d["Total_Aset"] * 0.05, 0)
                keu_d["Arus_Kas_Pendanaan"] = round(-keu_d["Laba_Bersih"] * 0.25, 0)
                p_sub = pajak_base[pajak_base["Tahun"] == yr].copy()
                p_list = []
                for _, pr in p_sub.iterrows():
                    pd_row = pr.to_dict()
                    for num_col in ("Dasar_Pengenaan", "Target", "Realisasi"):
                        pd_row[num_col] = round(float(pd_row[num_col]) * mult, 0)
                    p_list.append(pd_row)
                upsert_entity_dataset(
                    project_id=project_id,
                    entity_id=eid,
                    entity_type="perusahaan",
                    entity_name=nm,
                    year=yr,
                    data_kind="Laporan Keuangan & Pajak (Simulasi)",
                    source_doc="Data Simulasi Sistem",
                    keu_dict=keu_d,
                    pajak_list=p_list,
                    upload_date=dt.date.today().strftime("%Y-%m-%d"),
                )


def render_multi_entity_comparison_page(
    entity_type: str,
    active_project_id: str,
    projects: List[Dict[str, Any]],
    bobot: Dict[str, int],
    tarif_df: pd.DataFrame,
    active_single_H: Dict[str, Any],
) -> None:
    """
    Halaman terpadu untuk:
    - Perbandingan Daerah (entity_type == 'daerah')
    - Perbandingan Perusahaan (entity_type == 'perusahaan')
    Memastikan pengelompokan ketat Entitas -> Tahun tanpa mencampur data.
    """
    is_daerah = entity_type == "daerah"
    label_ent = "Daerah" if is_daerah else "Perusahaan"
    sektor = "Pemerintah Daerah" if is_daerah else "Swasta"
    key_pfx = f"cmp_{entity_type}"

    # Filter Global Bar
    all_ds_proj = list_entity_datasets(project_id="ALL", entity_type=entity_type)
    all_df_preview = build_entity_dataframe(all_ds_proj, entity_type, bobot, tarif_df) if all_ds_proj else pd.DataFrame()
    avail_inds_preview = available_indicators(all_df_preview) if not all_df_preview.empty else []

    flt = render_global_filter_bar(
        key_prefix=key_pfx,
        projects=projects,
        active_project_id=active_project_id,
        datasets_daerah=all_ds_proj if is_daerah else [],
        datasets_perusahaan=all_ds_proj if not is_daerah else [],
        all_indicators=avail_inds_preview,
        show_analysis_type=False,
    )

    target_proj_id = active_project_id if flt["project_id"] == "ALL" else flt["project_id"]
    target_proj_obj = get_project(target_proj_id)

    # Header & Tambah Entitas
    with kartu(
        f"{key_pfx}_hdr",
        f"Analisis Perbandingan Multi {label_ent}",
        f"Setiap {label_ent.lower()} memiliki kelompok data & tahun tersendiri di dalam ruang kerja project "
        f"({target_proj_obj['name'] if target_proj_obj else 'Workspace'}). Data antar {label_ent.lower()} tidak pernah dicampur.",
    ):
        c_add, c_btn, c_demo = st.columns([2.2, 1.2, 1.5], vertical_alignment="bottom")
        placeholder_nm = "Contoh: Kabupaten Bengkalis" if is_daerah else "Contoh: PT Maju Jaya"
        new_name = c_add.text_input(f"Nama {label_ent} baru", placeholder=placeholder_nm, key=f"{key_pfx}_new_ent_name")
        if c_btn.button(f"➕ Tambah {label_ent}", width="stretch", key=f"{key_pfx}_btn_add_ent"):
            if not new_name.strip():
                st.error(f"Nama {label_ent.lower()} wajib diisi.")
            else:
                create_entity(target_proj_id, entity_type, new_name.strip())
                set_flash(f"{label_ent} '{new_name.strip()}' berhasil ditambahkan.")
                st.rerun()

        if c_demo.button(f"✨ Muat Contoh 3 {label_ent}", width="stretch", key=f"{key_pfx}_btn_demo"):
            _seed_demo_multi(target_proj_id, entity_type)
            set_flash(f"Contoh 3 {label_ent.lower()} (2022–2024) berhasil dimuat ke project.")
            st.rerun()

    # Ambil daftar entitas di project terpilih
    entities = list_entities(project_id=flt["project_id"], entity_type=entity_type)
    if is_daerah and flt["daerah"]:
        entities = [e for e in entities if e["name"] in flt["daerah"]]
    if not is_daerah and flt["perusahaan"]:
        entities = [e for e in entities if e["name"] in flt["perusahaan"]]

    if not entities:
        st.info(
            f"Belum ada {label_ent.lower()} pada project ini. Klik **➕ Tambah {label_ent}** di atas "
            f"atau gunakan **✨ Muat Contoh 3 {label_ent}** untuk melihat struktur pengelompokan per tahun."
        )
        return

    # ---------------- TAMPILAN PENGELOMPOKAN ENTITAS -> TAHUN ----------------
    with kartu(
        f"{key_pfx}_tree",
        f"Struktur Data per {label_ent} & Tahun ({len(entities)} {label_ent})",
        "Buka kartu/accordion untuk mengelola tahun, mengunggah file, input manual, atau impor data project.",
    ):
        # Tampilkan dalam grid responsif untuk ringkasan tree, lalu accordion detail di bawahnya
        cols_per_row = min(3, max(1, len(entities)))
        grid_cols = st.columns(cols_per_row)
        for idx, ent in enumerate(entities):
            yrs = ent["years"]
            tree_lines = [f"**{ent['name']}**"]
            if yrs:
                for i_y, y in enumerate(yrs):
                    branch = "└──" if i_y == len(yrs) - 1 else "├──"
                    tree_lines.append(f"`{branch} Data Tahun {y}`")
            else:
                tree_lines.append("`└── (Belum ada tahun data)`")
            with grid_cols[idx % cols_per_row]:
                st.markdown(
                    "<div style='background:#F6F9FF;border:1px solid #DDE5F3;border-radius:12px;"
                    "padding:12px 14px;margin-bottom:10px'>"
                    + "<br>".join(tree_lines)
                    + "</div>",
                    unsafe_allow_html=True,
                )

        st.divider()
        for ent in entities:
            eid = ent["id"]
            ent_proj_id = ent["project_id"]
            ent_ds = list_entity_datasets(entity_id=eid)
            yrs_str = ", ".join(str(d["year"]) for d in ent_ds) if ent_ds else "Belum ada tahun"

            with st.expander(f"📂 {ent['name']}  —  [{yrs_str}]  ({ent['project_name']})", expanded=False):
                # Baris manajemen entitas (Ubah Nama, Tambah Tahun, Impor dari Project, Hapus Entitas)
                m1, m2, m3, m4 = st.columns([2.0, 1.0, 1.5, 1.0], vertical_alignment="bottom")
                edit_nm = m1.text_input(f"Ubah nama {label_ent.lower()}", value=ent["name"], key=f"{key_pfx}_ren_{eid}")
                if m2.button("Simpan Nama", key=f"{key_pfx}_btn_ren_{eid}", width="stretch"):
                    if edit_nm.strip():
                        rename_entity(eid, edit_nm.strip())
                        set_flash(f"Nama {label_ent.lower()} diperbarui menjadi '{edit_nm.strip()}'.")
                        st.rerun()

                add_yr = m3.number_input(
                    "Tambah Tahun Data",
                    min_value=1995,
                    max_value=dt.date.today().year + 5,
                    value=max(ent["years"]) + 1 if ent["years"] else 2024,
                    step=1,
                    key=f"{key_pfx}_add_yr_{eid}",
                )
                if m4.button("➕ Tambah Tahun", key=f"{key_pfx}_btn_add_yr_{eid}", width="stretch"):
                    upsert_entity_dataset(
                        project_id=ent_proj_id,
                        entity_id=eid,
                        entity_type=entity_type,
                        entity_name=ent["name"],
                        year=int(add_yr),
                        data_kind="Input Manual",
                        source_doc="Input Manual",
                        keu_dict={},
                        pajak_list=[],
                    )
                    set_flash(f"Tahun {int(add_yr)} ditambahkan ke {ent['name']}.")
                    st.rerun()

                # Impor dari data tunggal project yang tersimpan + Hapus Entitas
                imp_col, del_col = st.columns([3.5, 1.2], vertical_alignment="bottom")
                with imp_col:
                    if st.button(
                        f"📥 Gunakan Data Project Tersimpan ({active_single_H['nama'] or active_single_H['sektor']}) ke {ent['name']}",
                        key=f"{key_pfx}_imp_{eid}",
                    ):
                        keu_s = active_single_H["keu"]
                        pj_s = active_single_H["pj"]
                        if keu_s.empty:
                            st.warning("Data pada workspace project aktif masih kosong.")
                        else:
                            count_yr = 0
                            for _, kr in keu_s.iterrows():
                                yr_i = int(kr["Tahun"])
                                k_dict = {
                                    col: float(kr[col])
                                    for col in keu_s.columns
                                    if col != "Tahun" and ada(kr[col])
                                }
                                p_list = []
                                if not pj_s.empty and "Tahun" in pj_s.columns:
                                    for _, pr in pj_s[pj_s["Tahun"] == yr_i].iterrows():
                                        p_list.append({
                                            "Tahun": yr_i,
                                            "Jenis_Pajak": str(pr.get("Jenis_Pajak", "")),
                                            "Golongan": str(pr.get("Golongan", "") or ""),
                                            "Dasar_Pengenaan": float(pr["Dasar_Pengenaan"]) if ada(pr.get("Dasar_Pengenaan")) else None,
                                            "Target": float(pr["Target"]) if ada(pr.get("Target")) else None,
                                            "Realisasi": float(pr["Realisasi"]) if ada(pr.get("Realisasi")) else None,
                                        })
                                upsert_entity_dataset(
                                    project_id=ent_proj_id,
                                    entity_id=eid,
                                    entity_type=entity_type,
                                    entity_name=ent["name"],
                                    year=yr_i,
                                    data_kind="Data Tersimpan Project",
                                    source_doc=f"Project: {active_single_H.get('project_name', 'Workspace')}",
                                    keu_dict=k_dict,
                                    pajak_list=p_list,
                                )
                                count_yr += 1
                            set_flash(f"{count_yr} tahun data dari project berhasil dimuat ke {ent['name']}.")
                            st.rerun()

                with del_col:
                    if st.button(f"🗑️ Hapus {label_ent}", key=f"{key_pfx}_del_ent_{eid}", width="stretch"):
                        st.session_state[f"confirm_del_{eid}"] = True

                if st.session_state.get(f"confirm_del_{eid}"):
                    st.warning(f"Konfirmasi hapus **{ent['name']}** beserta seluruh tahun datanya?")
                    ca, cb = st.columns(2)
                    if ca.button("Ya, Hapus Permanen", key=f"{key_pfx}_yes_del_{eid}"):
                        delete_entity(eid)
                        st.session_state.pop(f"confirm_del_{eid}", None)
                        set_flash(f"{label_ent} '{ent['name']}' dihapus.")
                        st.rerun()
                    if cb.button("Batal", key=f"{key_pfx}_no_del_{eid}"):
                        st.session_state.pop(f"confirm_del_{eid}", None)
                        st.rerun()

                # Daftar tahun data di dalam entitas ini
                if not ent_ds:
                    st.caption("Belum ada tahun data. Tambahkan tahun di atas untuk mulai mengunggah file atau input manual.")
                else:
                    yr_tabs = st.tabs([f"📅 Data Tahun {d['year']}" for d in ent_ds])
                    std_fields = [c for c in KOLOM_KEU[sektor] if c != "Tahun"]
                    if not is_daerah:
                        std_fields = std_fields + [c for c in KOLOM_PERUSAHAAN_EKSTRA if c not in std_fields]

                    for tab_w, ds in zip(yr_tabs, ent_ds):
                        with tab_w:
                            yr = int(ds["year"])
                            did = ds["id"]
                            st.caption(
                                f"Jenis Data: **{ds['data_kind']}** · Sumber: **{ds['source_doc']}** · "
                                f"Tanggal Upload: **{ds['upload_date']}** · Project: **{ds['project_name']}**"
                            )
                            up_c, del_yr_c = st.columns([3.2, 1.2], vertical_alignment="bottom")
                            up_file = up_c.file_uploader(
                                f"Unggah File untuk {ent['name']} Tahun {yr} (Excel / CSV / Portal APBD / PDF / Word)",
                                type=["xlsx", "xls", "csv", "pdf", "docx"],
                                key=f"{key_pfx}_up_{eid}_{yr}",
                            )
                            if up_file is not None and up_c.button(
                                f"📤 Proses & Simpan File ({yr})", key=f"{key_pfx}_proc_{eid}_{yr}"
                            ):
                                parsed = parse_entity_year_file(up_file, entity_type, yr)
                                merged_keu = dict(ds.get("keu") or {})
                                merged_keu.update(parsed["keu"])
                                merged_custom = dict(ds.get("custom") or {})
                                merged_custom.update(parsed["custom"])
                                merged_pajak = parsed["pajak"] if parsed["pajak"] else (ds.get("pajak") or [])
                                upsert_entity_dataset(
                                    project_id=ent_proj_id,
                                    entity_id=eid,
                                    entity_type=entity_type,
                                    entity_name=ent["name"],
                                    year=yr,
                                    data_kind=f"Upload {label_ent}",
                                    source_doc=parsed["source_type"],
                                    keu_dict=merged_keu,
                                    pajak_list=merged_pajak,
                                    custom_dict=merged_custom,
                                    doc_text=parsed["doc_text"] or ds.get("doc_text", ""),
                                    raw_filename=up_file.name,
                                )
                                for msg in parsed["messages"]:
                                    st.warning(msg)
                                set_flash(f"Data {ent['name']} tahun {yr} dari {up_file.name} berhasil disimpan.")
                                st.rerun()

                            if del_yr_c.button(f"🗑️ Hapus Tahun {yr}", key=f"{key_pfx}_delyr_{eid}_{yr}", width="stretch"):
                                delete_entity_year(eid, yr)
                                set_flash(f"Data {ent['name']} tahun {yr} dihapus.")
                                st.rerun()

                            # Input Data Manual terstruktur per entitas & tahun
                            with st.form(key=f"{key_pfx}_manual_{eid}_{yr}"):
                                st.markdown(f"**Input / Edit Data Manual — {ent['name']} ({yr})**")
                                existing_keu = ds.get("keu") or {}
                                f_cols = st.columns(3)
                                new_keu: Dict[str, Any] = {}
                                for i_f, field in enumerate(std_fields):
                                    cur_v = existing_keu.get(field)
                                    val_str = "" if not ada(cur_v) else str(float(cur_v))
                                    raw_in = f_cols[i_f % 3].text_input(
                                        field.replace("_", " "),
                                        value=val_str,
                                        placeholder="Kosongkan jika belum ada",
                                        key=f"{key_pfx}_fld_{eid}_{yr}_{field}",
                                    )
                                    if raw_in.strip() != "":
                                        try:
                                            new_keu[field] = float(raw_in.replace(",", ".").strip())
                                        except ValueError:
                                            pass

                                # Indikator kustom tambahan (key: value)
                                cust_str = json.dumps(ds.get("custom") or {}, ensure_ascii=False) if ds.get("custom") else ""
                                new_cust_raw = st.text_input(
                                    "Indikator Tambahan (opsional, format JSON mis. {\"Belanja_Kesehatan\": 1200000000})",
                                    value=cust_str,
                                    key=f"{key_pfx}_cust_{eid}_{yr}",
                                )

                                # Data pajak sederhana tahun ini (editor ringkas)
                                pajak_init = pd.DataFrame(ds.get("pajak") or [], columns=KOLOM_PAJAK)
                                if pajak_init.empty:
                                    pajak_init = pd.DataFrame(columns=KOLOM_PAJAK)
                                pajak_init["Tahun"] = yr
                                edited_pajak = st.data_editor(
                                    pajak_init,
                                    num_rows="dynamic",
                                    hide_index=True,
                                    width="stretch",
                                    key=f"{key_pfx}_pjed_{eid}_{yr}",
                                    column_config={
                                        "Tahun": st.column_config.NumberColumn("Tahun", default=yr, disabled=True),
                                        "Jenis_Pajak": st.column_config.TextColumn("Jenis Pajak"),
                                        "Golongan": st.column_config.TextColumn("Golongan"),
                                        "Dasar_Pengenaan": st.column_config.NumberColumn("Dasar Pengenaan (Rp)"),
                                        "Target": st.column_config.NumberColumn("Target (Rp)"),
                                        "Realisasi": st.column_config.NumberColumn("Realisasi (Rp)"),
                                    },
                                )

                                if st.form_submit_button("💾 Simpan Data Tahun Ini"):
                                    cust_parsed = {}
                                    if new_cust_raw.strip():
                                        try:
                                            obj = json.loads(new_cust_raw)
                                            if isinstance(obj, dict):
                                                cust_parsed = {str(k): float(v) for k, v in obj.items() if ada(v)}
                                        except Exception:
                                            st.error("Format JSON indikator tambahan tidak valid.")
                                    pj_clean = []
                                    for _, pr in edited_pajak.iterrows():
                                        if str(pr.get("Jenis_Pajak", "") or "").strip():
                                            pj_clean.append({
                                                "Tahun": yr,
                                                "Jenis_Pajak": str(pr["Jenis_Pajak"]).strip(),
                                                "Golongan": str(pr.get("Golongan", "") or "").strip(),
                                                "Dasar_Pengenaan": float(pr["Dasar_Pengenaan"]) if ada(pr.get("Dasar_Pengenaan")) else None,
                                                "Target": float(pr["Target"]) if ada(pr.get("Target")) else None,
                                                "Realisasi": float(pr["Realisasi"]) if ada(pr.get("Realisasi")) else None,
                                            })
                                    src_lbl = ds["source_doc"] if ds["source_doc"] not in ("", "Input Manual") else "Input Manual"
                                    upsert_entity_dataset(
                                        project_id=ent_proj_id,
                                        entity_id=eid,
                                        entity_type=entity_type,
                                        entity_name=ent["name"],
                                        year=yr,
                                        data_kind=ds["data_kind"] if ds["data_kind"] else "Keuangan & Pajak",
                                        source_doc=src_lbl,
                                        keu_dict=new_keu,
                                        pajak_list=pj_clean,
                                        custom_dict=cust_parsed,
                                        doc_text=ds.get("doc_text", ""),
                                        raw_filename=ds.get("raw_filename", ""),
                                    )
                                    set_flash(f"Data {ent['name']} tahun {yr} berhasil disimpan.")
                                    st.rerun()

                            if ds.get("doc_text"):
                                with st.expander("📄 Teks Dokumen Lampiran (PDF/Word)"):
                                    st.text(ds["doc_text"][:4000])

    # ---------------- ANALISIS PERBANDINGAN & VISUALISASI ----------------
    datasets_filtered = list_entity_datasets(
        project_id=flt["project_id"],
        entity_type=entity_type,
        year_min=flt["year_min"],
        year_max=flt["year_max"],
        source_filter=flt["source"],
    )
    if is_daerah and flt["daerah"]:
        datasets_filtered = [d for d in datasets_filtered if d["entity_name"] in flt["daerah"]]
    if not is_daerah and flt["perusahaan"]:
        datasets_filtered = [d for d in datasets_filtered if d["entity_name"] in flt["perusahaan"]]
    if flt["years"]:
        datasets_filtered = [d for d in datasets_filtered if int(d["year"]) in flt["years"]]

    df_cmp = build_entity_dataframe(datasets_filtered, entity_type, bobot, tarif_df)
    if df_cmp.empty:
        st.info("Belum ada nilai numerik pada entitas dan filter terpilih untuk dianalisis.")
        return

    all_inds = available_indicators(df_cmp)
    if not all_inds:
        st.info("Tambahkan angka pada data keuangan atau pajak tiap tahun untuk menjalankan analisis perbandingan.")
        return

    flt_inds = [c for c in flt["indicators"] if c in all_inds]
    default_inds = flt_inds if flt_inds else (
        [c for c in ["Total_Pendapatan", "PAD_Realisasi", "Belanja_Realisasi", "Kemandirian keuangan daerah", "Efektivitas PAD", "Skor_Risiko"] if c in all_inds]
        if is_daerah
        else [c for c in ["Penjualan", "Beban", "Laba_Bersih", "Total_Aset", "Total_Utang", "Ekuitas", "Current ratio", "Debt to equity", "ROA", "ROE", "Skor_Risiko"] if c in all_inds]
    )
    if not default_inds:
        default_inds = all_inds[:5]

    with kartu(
        f"{key_pfx}_cfg_cmp",
        f"Pengaturan Perbandingan & Visualisasi {label_ent}",
        "Pilih entitas, tahun, indikator, dan jenis grafik. Grafik dan hasil analisis berubah otomatis.",
    ):
        c1, c2 = st.columns(2)
        ents_avail = sorted(df_cmp["Entitas"].unique().tolist())
        yrs_avail = sorted(df_cmp["Tahun"].unique().tolist())
        for k_ms, opts_ms in [
            (f"{key_pfx}_sel_ents", ents_avail),
            (f"{key_pfx}_sel_yrs", yrs_avail),
            (f"{key_pfx}_sel_inds", all_inds),
        ]:
            if k_ms in st.session_state:
                st.session_state[k_ms] = [v for v in st.session_state[k_ms] if v in opts_ms]
        sel_ents = c1.multiselect(f"Pilih {label_ent} yang dibandingkan", ents_avail, default=ents_avail, key=f"{key_pfx}_sel_ents")
        sel_yrs = c2.multiselect("Pilih Tahun", yrs_avail, default=yrs_avail, key=f"{key_pfx}_sel_yrs")

        c3, c4, c5 = st.columns([2, 1.3, 1.3])
        sel_inds = c3.multiselect("Pilih Indikator Perbandingan", all_inds, default=default_inds, key=f"{key_pfx}_sel_inds")
        chart_type = c4.selectbox("Jenis Grafik", CHART_TYPES, index=2, key=f"{key_pfx}_chart_type")
        primary_ind = c5.selectbox(
            "Indikator Utama Grafik",
            sel_inds if sel_inds else all_inds,
            key=f"{key_pfx}_prim_ind",
        )

    df_view = df_cmp[df_cmp["Entitas"].isin(sel_ents) & df_cmp["Tahun"].isin(sel_yrs)].copy()
    if df_view.empty:
        st.warning("Tidak ada data untuk kombinasi entitas dan tahun yang dipilih.")
        return

    comp = analyze_multi_entity(df_view, entity_type, sel_inds or all_inds)

    # Visualisasi Interaktif
    with kartu(f"{key_pfx}_viz", f"Visualisasi Perbandingan Interaktif ({chart_type})"):
        fig = build_comparison_figure(
            df_view,
            chart_type=chart_type,
            indicator=primary_ind,
            extra_indicators=sel_inds[:5],
            yoy_df=comp.get("yoy_table"),
            tinggi=380,
        )
        if fig is not None:
            gambar(fig, f"{key_pfx}_fig_main")
        else:
            st.info("Data untuk jenis grafik dan indikator ini belum mencukupi (mis. grafik pertumbuhan butuh minimal 2 tahun).")

    # Hasil Analisis Otomatis 11 Poin
    with kartu(
        f"{key_pfx}_res",
        "Hasil Analisis Perbandingan Otomatis",
        "Seluruh angka dan kesimpulan dihitung langsung dari data yang Anda input.",
    ):
        t_ringkas, t_yoy, t_rasio, t_risiko, t_tabel = st.tabs([
            "📌 Kesimpulan & Rekomendasi",
            "📈 Pertumbuhan & Tren (YoY)",
            "📊 Tabel Ringkasan & Ekstrem",
            "⚠️ Risiko & Ketidakwajaran Data",
            "📋 Tabel Data Lengkap",
        ])

        with t_ringkas:
            st.markdown("#### Kesimpulan Hasil Perbandingan")
            for c_line in comp["conclusions"]:
                st.markdown(f"- {c_line}")
            st.markdown("#### Identifikasi Nilai Tertinggi, Terendah & Perbedaan Kinerja")
            if comp["extremes"]:
                for ex in comp["extremes"]:
                    st.markdown(f"- {ex}")
            else:
                st.caption("Tambahkan minimal 2 entitas untuk melihat perbandingan nilai tertinggi dan terendah.")
            st.markdown("#### Rekomendasi")
            for i_r, rec in enumerate(comp["recommendations"], 1):
                st.markdown(f"{i_r}. {rec}")

        with t_yoy:
            yoy_df = comp["yoy_table"]
            if yoy_df.empty:
                st.info("Belum ada data YoY.")
            else:
                show_yoy = yoy_df[["Entitas", "Tahun", "Indikator", "Nilai_Tampil", "Perubahan_Tampil"]].rename(
                    columns={"Nilai_Tampil": "Nilai", "Perubahan_Tampil": "Pertumbuhan YoY"}
                )
                st.dataframe(show_yoy, hide_index=True, width="stretch")

        with t_rasio:
            rk_df = comp["ranking_table"].copy()
            if rk_df.empty:
                st.info("Belum ada ringkasan indikator.")
            else:
                rk_df["Nilai_Awal"] = [format_nilai_indikator(r["Indikator"], r["Nilai_Awal"]) for _, r in rk_df.iterrows()]
                rk_df["Nilai_Akhir"] = [format_nilai_indikator(r["Indikator"], r["Nilai_Akhir"]) for _, r in rk_df.iterrows()]
                rk_df["Rata_Rata"] = [format_nilai_indikator(r["Indikator"], r["Rata_Rata"]) for _, r in rk_df.iterrows()]
                rk_df["Perubahan_Periode_Persen"] = rk_df["Perubahan_Periode_Persen"].map(lambda v: pct(v, 1) if ada(v) else "–")
                st.dataframe(
                    rk_df.rename(columns={
                        "Tahun_Awal": "Th Awal",
                        "Nilai_Awal": "Nilai Awal",
                        "Tahun_Akhir": "Th Akhir",
                        "Nilai_Akhir": "Nilai Akhir",
                        "Perubahan_Periode_Persen": "Perubahan (%)",
                        "Rata_Rata": "Rata-Rata",
                    }),
                    hide_index=True,
                    width="stretch",
                )

        with t_risiko:
            c_r1, c_r2 = st.columns(2)
            with c_r1:
                st.markdown("**Identifikasi Potensi Risiko**")
                if comp["risks"]:
                    for rk in comp["risks"]:
                        st.warning(rk)
                else:
                    st.success("Tidak terdeteksi indikator risiko kritis pada data yang tersedia.")
            with c_r2:
                st.markdown("**Identifikasi Ketidakwajaran / Kelengkapan Data**")
                if comp["anomalies"]:
                    for an in comp["anomalies"]:
                        st.warning(an)
                else:
                    st.success("Tidak ditemukan ketidakwajaran atau celah tahun pada data terpilih.")

        with t_tabel:
            show_cols = ["Entitas", "Tahun", "Jenis_Data", "Sumber_Dokumen", "Tanggal_Upload"] + [
                c for c in (sel_inds or all_inds) if c in df_view.columns
            ]
            disp_df = df_view[show_cols].copy()
            for col in disp_df.columns:
                if col not in ("Entitas", "Tahun", "Jenis_Data", "Sumber_Dokumen", "Tanggal_Upload"):
                    disp_df[col] = disp_df[col].map(lambda v, cname=col: format_nilai_indikator(cname, v))
            st.dataframe(disp_df, hide_index=True, width="stretch")

# ==============================================================
#              INISIALISASI, HALAMAN & TAMPILAN
# ==============================================================

def _df_to_records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    if df is None or df.empty:
        return []
    return json.loads(df.to_json(orient="records"))


def _records_to_df(records: List[Dict[str, Any]], cols: List[str]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(records)
    for c in cols:
        if c not in df.columns:
            df[c] = np.nan
    return df


def _ensure_default_project() -> str:
    projs = list_projects()
    if not projs:
        pid = create_project(
            name="Project Utama RISKOVA",
            description="Workspace awal untuk analisis keuangan, pajak, risiko, dan perbandingan data.",
            category="Keuangan",
            sector="Pemerintah Daerah",
        )
        keu, pajak = contoh_data("Pemerintah Daerah")
        tarif = tarif_kosong(PAJAK_AWAL["Pemerintah Daerah"], 2022)
        save_project_state(
            pid,
            {
                "sector": "Pemerintah Daerah",
                "entity_name": "Kabupaten Bengkalis",
                "daftar_pajak": PAJAK_AWAL["Pemerintah Daerah"],
                "pajak_tambahan": {s: [] for s in SEKTOR},
                "th_awal": 2022,
                "th_akhir": 2024,
                "data_contoh": True,
                "portal": False,
                "keu_records": _df_to_records(keu),
                "pajak_records": _df_to_records(pajak),
                "tarif_records": _df_to_records(tarif),
                "dokumen": "",
            },
        )
        return pid
    return projs[0]["id"]


def _load_project_into_session(project_id: str) -> None:
    proj = get_project(project_id)
    if not proj:
        project_id = _ensure_default_project()
        proj = get_project(project_id)

    st_data = load_project_state(project_id)
    if not st_data:
        sektor = proj["sector"] if proj and proj["sector"] in SEKTOR else SEKTOR[0]
        keu, pajak = contoh_data(sektor)
        tarif = tarif_kosong(PAJAK_AWAL[sektor], 2022)
        st_data = {
            "sector": sektor,
            "entity_name": "Kabupaten Bengkalis" if sektor == "Pemerintah Daerah" else "",
            "daftar_pajak": PAJAK_AWAL[sektor],
            "pajak_tambahan": {s: [] for s in SEKTOR},
            "th_awal": 2022,
            "th_akhir": 2024,
            "data_contoh": True,
            "portal": False,
            "keu_records": _df_to_records(keu),
            "pajak_records": _df_to_records(pajak),
            "tarif_records": _df_to_records(tarif),
            "dokumen": "",
        }
        save_project_state(project_id, st_data)

    sektor = st_data["sector"] if st_data["sector"] in SEKTOR else SEKTOR[0]
    ss.pop("sb_project_pick", None)
    ss.active_project_id = project_id
    ss.loaded_project_id = project_id
    ss.sektor_aktif = sektor
    ss.sektor = sektor
    if sektor == "Pemerintah Daerah":
        ss.nama_pemda = st_data.get("entity_name", "Kabupaten Bengkalis")
        ss.nama_swasta = ""
    else:
        ss.nama_swasta = st_data.get("entity_name", "")
        ss.nama_pemda = "Kabupaten Bengkalis"
    ss.th_awal = int(st_data.get("th_awal", 2022))
    ss.th_akhir = int(st_data.get("th_akhir", 2024))
    ss.data_contoh = bool(st_data.get("data_contoh", True))
    ss.portal = bool(st_data.get("portal", False))
    ss.dokumen = st_data.get("dokumen", "")
    ss.pajak_tambahan = st_data.get("pajak_tambahan") or {s: [] for s in SEKTOR}
    for s in SEKTOR:
        ss.pajak_tambahan.setdefault(s, [])
        ss[f"pajak_{s}"] = list(PAJAK_AWAL[s])
    dp = st_data.get("daftar_pajak") or PAJAK_AWAL[sektor]
    for p in dp:
        if p not in PAJAK_PILIHAN[sektor] and p not in ss.pajak_tambahan[sektor]:
            ss.pajak_tambahan[sektor].append(p)
    ss[f"pajak_{sektor}"] = list(dp)
    ss._saved_panel_sig = (
        sektor,
        st_data.get("entity_name", ""),
        tuple(dp),
        ss.th_awal,
        ss.th_akhir,
    )

    ss.keu = _records_to_df(st_data.get("keu_records", []), KOLOM_KEU[sektor])
    ss.pajak = _records_to_df(st_data.get("pajak_records", []), KOLOM_PAJAK)
    t_recs = st_data.get("tarif_records", [])
    ss.tarif = _records_to_df(t_recs, KOLOM_TARIF) if t_recs else tarif_kosong(PAJAK_AWAL[sektor], ss.th_awal)
    ss.tarif_ver = ss.get("tarif_ver", 0) + 1

    set_setting("active_project_id", project_id)
    try:
        st.query_params["project"] = project_id
    except Exception:
        pass


def _save_active_project_state() -> None:
    pid = ss.get("active_project_id")
    if not pid:
        return
    sektor = ss.get("sektor_aktif", SEKTOR[0])
    entity_name = ss.get("nama_pemda", "") if sektor == "Pemerintah Daerah" else ss.get("nama_swasta", "")
    daftar_pajak = ss.get(f"pajak_{sektor}", PAJAK_AWAL[sektor])
    save_project_state(
        pid,
        {
            "sector": sektor,
            "entity_name": entity_name,
            "daftar_pajak": daftar_pajak,
            "pajak_tambahan": ss.get("pajak_tambahan", {s: [] for s in SEKTOR}),
            "th_awal": int(ss.get("th_awal", 2022)),
            "th_akhir": int(ss.get("th_akhir", 2024)),
            "data_contoh": bool(ss.get("data_contoh", True)),
            "portal": bool(ss.get("portal", False)),
            "keu_records": _df_to_records(ss.keu),
            "pajak_records": _df_to_records(ss.pajak),
            "tarif_records": _df_to_records(ss.tarif),
            "dokumen": ss.get("dokumen", ""),
        },
    )


def _load_or_create_chat(chat_id: Optional[str], project_id: str) -> str:
    if chat_id and get_chat_session(chat_id):
        sid = chat_id
    else:
        existing = list_chat_sessions(project_id=project_id)
        if existing:
            sid = existing[0]["id"]
        else:
            sid = create_chat_session(project_id=project_id, sector=ss.get("sektor_aktif", SEKTOR[0]))
    ss.active_chat_id = sid
    ss.chat = get_chat_messages(sid)
    set_setting("active_chat_id", sid)
    try:
        st.query_params["chat"] = sid
    except Exception:
        pass
    return sid


def _persist_global_settings() -> None:
    set_setting("bobot", ss.bobot)
    set_setting("batas", ss.batas)
    set_setting("model", ss.model)
    set_setting("api_key", ss.api_key)


if "siap" not in ss:
    ss.siap = True
    ss.tarif_ver = 0
    ss.bobot = get_setting("bobot", {"Keuangan": 35, "Kepatuhan": 28, "Operasional": 22, "Indikasi Fraud": 15})
    ss.batas = get_setting("batas", {"Sedang": 40, "Tinggi": 75, "Kritis": 90})
    ss.model = get_setting("model", MODEL_GROQ[0])
    if ss.model not in MODEL_GROQ:
        ss.model = MODEL_GROQ[0]
    ss.api_key = get_setting("api_key", "")

    qp_proj = None
    qp_chat = None
    try:
        qp_proj = st.query_params.get("project")
        qp_chat = st.query_params.get("chat")
    except Exception:
        pass

    init_proj = qp_proj or get_setting("active_project_id")
    if not init_proj or not get_project(init_proj):
        init_proj = _ensure_default_project()

    _load_project_into_session(init_proj)
    init_chat = qp_chat or get_setting("active_chat_id")
    _load_or_create_chat(init_chat, init_proj)

# Tangani permintaan pindah halaman / ganti project / buka chat sebelum widget sidebar dibuat
if "_switch_project" in ss:
    new_pid = ss.pop("_switch_project")
    _load_project_into_session(new_pid)
    _load_or_create_chat(None, new_pid)

if "_switch_chat" in ss:
    cid = ss.pop("_switch_chat")
    csess = get_chat_session(cid)
    if csess:
        if csess.get("project_id") and csess["project_id"] != ss.get("active_project_id"):
            _load_project_into_session(csess["project_id"])
        _load_or_create_chat(cid, ss.active_project_id)

if "_nav_target" in ss:
    target_menu = ss.pop("_nav_target")
    if target_menu in MENU:
        ss["menu"] = target_menu

if "menu" not in ss or ss["menu"] not in MENU:
    ss["menu"] = "Dashboard"


# ==============================================================
#                           SIDEBAR
# ==============================================================
all_projects = list_projects()
active_project = get_project(ss.active_project_id)

with st.sidebar:
    st.markdown(
        "<div class='rk-logo'><div style='font-size:30px'>🛡️</div>"
        "<div><div class='nm'>RISKOVA AI</div><div class='sb'>Risiko · Pajak · Keuangan</div></div></div>",
        unsafe_allow_html=True,
    )

    # Pemilih Project Aktif
    proj_names = [p["name"] for p in all_projects]
    proj_ids = [p["id"] for p in all_projects]
    cur_p_idx = proj_ids.index(ss.active_project_id) if ss.active_project_id in proj_ids else 0
    picked_proj_name = st.selectbox(
        "📁 Project Aktif",
        proj_names,
        index=cur_p_idx,
        key="sb_project_pick",
    )
    picked_proj_id = proj_ids[proj_names.index(picked_proj_name)]
    if picked_proj_id != ss.active_project_id:
        ss._switch_project = picked_proj_id
        st.rerun()

    menu = st.radio("Menu", MENU, label_visibility="collapsed", key="menu")

    st.markdown("<hr style='border-color:rgba(255,255,255,.15);margin:12px 0'>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:12.5px;font-weight:700;color:#AEBEDF;margin-bottom:6px'>💬 RIWAYAT CHAT</div>", unsafe_allow_html=True)
    c_new1, c_new2 = st.columns([1, 1])
    if c_new1.button("➕ Chat Baru", key="sb_new_chat", width="stretch"):
        new_cid = create_chat_session(project_id=ss.active_project_id, sector=ss.sektor_aktif)
        ss._switch_chat = new_cid
        ss._nav_target = "Chat AI"
        st.rerun()
    if c_new2.button("Semua Chat", key="sb_all_chat", width="stretch"):
        ss._nav_target = "Riwayat Chat"
        st.rerun()

    sb_search = st.text_input("Cari chat...", placeholder="Cari topik chat...", label_visibility="collapsed", key="sb_chat_search")
    sb_chats = list_chat_sessions(project_id="ALL", search=sb_search)[:18]
    grouped_sb = group_chats_by_period(sb_chats)
    for grp_lbl, items in grouped_sb.items():
        st.markdown(f"<div style='font-size:11px;color:#8EA3CE;margin:6px 0 2px 2px'>{grp_lbl}</div>", unsafe_allow_html=True)
        for ch in items[:5]:
            prefix = "▶ " if ch["id"] == ss.active_chat_id else "💬 "
            short_t = (ch["title"][:24] + "…") if len(ch["title"]) > 25 else ch["title"]
            if st.button(f"{prefix}{short_t}", key=f"sb_ch_{ch['id']}", width="stretch"):
                ss._switch_chat = ch["id"]
                ss._nav_target = "Chat AI"
                st.rerun()


# ==============================================================
#                   PENGATURAN PANEL KANAN (SINGLE)
# ==============================================================
WIDE_PAGES = {
    "Projects",
    "Riwayat Chat",
    "Perbandingan Daerah",
    "Perbandingan Perusahaan",
    "Data & Grafik",
    "Laporan",
    "Chat AI",
}
use_two_cols = menu not in WIDE_PAGES

if use_two_cols:
    kiri, kanan = st.columns([3.1, 1.15], gap="medium")
else:
    kiri = st.container()
    kanan = None


def _render_right_settings_panel(container_ctx) -> None:
    with container_ctx:
        with kartu("atur", "Pengaturan Analisis"):
            sektor_in = st.selectbox("1. Pilih sektor", SEKTOR, key="sektor")
            if sektor_in != ss.sektor_aktif:
                ss.sektor_aktif = sektor_in
                if ss.data_contoh:
                    ss.keu, ss.pajak = contoh_data(sektor_in)
                ss.tarif = tarif_kosong(PAJAK_AWAL[sektor_in], ss.get("th_awal", 2022))
                ss.tarif_ver += 1
                _save_active_project_state()
                st.rerun()

            pemda_flag = sektor_in == "Pemerintah Daerah"
            st.markdown(pil("Mode: " + sektor_in, "Rendah" if pemda_flag else "Sedang"), unsafe_allow_html=True)
            if pemda_flag:
                nm_cur = st.text_input(
                    "2. Nama daerah (ketik sendiri)",
                    placeholder="Ketik nama daerah",
                    key="nama_pemda",
                )
            else:
                nm_cur = st.text_input(
                    "2. Nama perusahaan (ketik sendiri)",
                    placeholder="Ketik nama perusahaan",
                    key="nama_swasta",
                )

            pilihan = PAJAK_PILIHAN[sektor_in] + [
                p for p in ss.pajak_tambahan[sektor_in] if p not in PAJAK_PILIHAN[sektor_in]
            ]
            if f"pajak_{sektor_in}" not in ss:
                ss[f"pajak_{sektor_in}"] = list(PAJAK_AWAL[sektor_in])
            daftar_pajak_in = st.multiselect(
                "3. Jenis pajak (pilih atau ketik)",
                pilihan,
                accept_new_options=True,
                key=f"pajak_{sektor_in}",
                placeholder="Ketik nama pajak lain, lalu Enter...",
            )
            for p in daftar_pajak_in:
                if p not in pilihan:
                    ss.pajak_tambahan[sektor_in].append(p)

            st.markdown("<div style='font-size:14px;margin-bottom:2px'>4. Periode</div>", unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            tahun_ini = dt.date.today().year
            th_a = c1.number_input("Tahun awal", 2000, tahun_ini + 5, key="th_awal", label_visibility="collapsed")
            th_b = c2.number_input("Tahun akhir", 2000, tahun_ini + 5, key="th_akhir", label_visibility="collapsed")
            periode_ok = th_b >= th_a
            if not periode_ok:
                st.error("Tahun akhir tidak boleh lebih kecil dari tahun awal.")

            cur_sig = (sektor_in, nm_cur, tuple(daftar_pajak_in), int(th_a), int(th_b))
            if ss.get("_saved_panel_sig") != cur_sig:
                ss._saved_panel_sig = cur_sig
                _save_active_project_state()

            berkas = st.file_uploader(
                "Unggah data",
                type=["xlsx", "xls", "csv", "docx", "pdf"],
                accept_multiple_files=True,
                key="berkas",
                help="Excel/CSV dibaca langsung. Word/PDF hanya dibaca teksnya.",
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
                        f.name, 2000, tahun_ini + 5, min(int(th_a) + i, tahun_ini + 5), key=f"th_portal_{f.name}"
                    )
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
                            pesan.append(
                                "Data Portal APBD terbaca. Portal hanya memuat **total Pajak Daerah** "
                                "(tanpa rincian per jenis pajak dan tanpa dasar pengenaan)."
                            )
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
                    _save_active_project_state()
                    set_flash("Analisis & data project diperbarui dan disimpan permanen.")
                    st.rerun()


if kanan is not None:
    _render_right_settings_panel(kanan)

# Variabel aktif (baik saat panel kanan tampil maupun pada halaman lebar)
sektor = ss.get("sektor_aktif", SEKTOR[0])
pemda = sektor == "Pemerintah Daerah"
nama = ss.get("nama_pemda", "Kabupaten Bengkalis") if pemda else ss.get("nama_swasta", "")
daftar_pajak = ss.get(f"pajak_{sektor}", PAJAK_AWAL[sektor])
th_awal = int(ss.get("th_awal", 2022))
th_akhir = int(ss.get("th_akhir", 2024))

# Samakan tabel tarif dengan jenis pajak yang dipilih
_punya = set(ss.tarif["Jenis_Pajak"].astype(str).str.strip().str.lower())
_baru = [p for p in daftar_pajak if p.strip().lower() not in _punya]
if _baru:
    ss.tarif = pd.concat([ss.tarif, tarif_kosong(_baru, th_awal)], ignore_index=True)
    ss.tarif_ver += 1
    _save_active_project_state()


# -------------------------- HITUNG ANALISIS TUNGGAL -----------------------------
def analisis() -> Dict[str, Any]:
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
        catatan.append(
            (
                "warning",
                f"Tarif {r['Jenis_Pajak']} ({angka(r['Tarif_Persen'])}%) melewati batas "
                f"maksimum yang Anda isi ({angka(r['Batas_Maks_Persen'])}%).",
            )
        )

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
            kepatuhan = min(
                100.0,
                bagi(pa.loc[pa["Pajak_Terhitung"].notna(), "Realisasi"].sum(), pa["Pajak_Terhitung"].sum()) * 100,
            )

    h = dict(
        sektor=sektor,
        nama=nama,
        project_name=active_project["name"] if active_project else "Workspace Default",
        data_contoh=ss.data_contoh,
        th_awal=int(th_awal),
        th_akhir=int(th_akhir),
        daftar_pajak=daftar_pajak,
        keu=keu,
        pajak=pajak,
        rasio=rasio,
        pj=pj,
        risiko=risiko,
        catatan=catatan,
        tarif_kosong=tarif_kosong_,
        label_utama=label_utama,
        kol_utama=kol_utama,
        nilai_utama=nilai_utama,
        prediksi=prediksi,
        kepatuhan=kepatuhan,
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


# ----------------------- HELPER CHAT & TABEL ---------------------------
def _comparison_context_text(project_id: str) -> str:
    parts = []
    for etype, elabel in [("daerah", "DAERAH"), ("perusahaan", "PERUSAHAAN")]:
        ds = list_entity_datasets(project_id=project_id, entity_type=etype)
        if ds:
            df = build_entity_dataframe(ds, etype, ss.bobot, ss.tarif)
            if not df.empty:
                comp = analyze_multi_entity(df, etype)
                parts.append(f"PERBANDINGAN {elabel} ({len(comp.get('entities', []))} entitas):")
                parts.extend("- " + c for c in comp.get("conclusions", []))
                parts.extend("- Risiko: " + r for r in comp.get("risks", [])[:5])
    return "\n".join(parts)


def kirim_pertanyaan(teks: str) -> None:
    teks = (teks or "").strip()
    if not teks:
        return
    comp_ctx = _comparison_context_text(ss.active_project_id)
    with st.spinner("RISKOVA AI sedang menyusun jawaban..."):
        jawab = tanya_ai(
            pertanyaan=teks,
            h=H,
            chat_history=ss.chat,
            api_key=ss.api_key,
            model_name=ss.model,
            data_contoh=ss.data_contoh,
            dokumen=ss.dokumen,
            bobot=ss.bobot,
            batas=ss.batas,
            project_info=active_project,
            comparison_summary=comp_ctx,
        )
    append_chat_message(ss.active_chat_id, "user", teks)
    append_chat_message(ss.active_chat_id, "assistant", jawab)
    ss.chat = get_chat_messages(ss.active_chat_id)
    st.rerun()


def kolom_input(key: str) -> None:
    with st.form(f"form_{key}", clear_on_submit=True, border=True):
        a, b = st.columns([7, 1], vertical_alignment="bottom")
        teks = a.text_input("Pertanyaan", placeholder="Tanyakan analisis apa saja...", label_visibility="collapsed")
        kirim = b.form_submit_button("Kirim", width="stretch")
    st.caption("Percakapan tersimpan otomatis ke database dan dikaitkan dengan project aktif.")
    if kirim:
        kirim_pertanyaan(teks)


def tabel_rasio_tampil(h: Dict[str, Any]) -> pd.DataFrame:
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


def tabel_risiko(h: Dict[str, Any]) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "Tahun": r["Tahun"],
            "Skor total": r["Skor"],
            "Tingkat": tingkat_risiko(r["Skor"], ss.batas),
            **r["Kategori"],
        }
        for r in h["risiko"]
    ])


def tabel_tarif_tampil() -> pd.DataFrame:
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
#                          HALAMAN
# ==============================================================
def hal_dashboard() -> None:
    # Strip ringkasan workspace project aktif
    proj_entities = list_entities(project_id=ss.active_project_id)
    proj_daerah = [e for e in proj_entities if e["entity_type"] == "daerah"]
    proj_perusahaan = [e for e in proj_entities if e["entity_type"] == "perusahaan"]
    proj_chats = list_chat_sessions(project_id=ss.active_project_id)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Project Aktif", active_project["category"] if active_project else "Keuangan")
    m2.metric("Daerah Terdaftar", f"{len(proj_daerah)} daerah")
    m3.metric("Perusahaan Terdaftar", f"{len(proj_perusahaan)} entitas")
    m4.metric("Riwayat Chat Project", f"{len(proj_chats)} sesi")

    tanya = next((m["content"] for m in reversed(ss.chat) if m["role"] == "user"), None)
    st.markdown(
        "<div class='rk-bubble'>"
        + (
            tanya
            or f"Tampilkan analisis risiko dan pajak untuk {'sektor pemerintahan' if pemda else 'perusahaan'} "
               "dengan data terbaru, serta rekomendasi strategisnya."
        )
        + "</div>",
        unsafe_allow_html=True,
    )
    if tanya and ss.chat:
        with kartu("jawab", "Jawaban RISKOVA AI"):
            st.markdown(ss.chat[-1]["content"])

    kartu_risiko("beranda", H, ss.bobot, ss.batas)
    a, b = st.columns(2)
    with a:
        with kartu("pajak_bar", "Realisasi Penerimaan Pajak" if pemda else "Realisasi Pembayaran Pajak"):
            if H["pj"].empty:
                st.write("Data pajak belum tersedia.")
            else:
                tot = H["pj"].groupby("Tahun")["Realisasi"].sum()
                gambar(
                    grafik_batang(
                        tot.index,
                        {"Realisasi": tot.values},
                        300,
                        teks=[rp(v).replace("Rp", "") for v in tot.values],
                    ),
                    "bar_beranda",
                )
    with b:
        with kartu("tarif_lihat", "Modul Tarif & Golongan " + ("Pajak Daerah" if pemda else "Pajak")):
            st.dataframe(tabel_tarif_tampil(), hide_index=True, width="stretch")
            st.caption("Tarif bisa diedit per daerah di menu **Analisis Pajak**, lengkap dengan sumber aturan dan tanggal berlaku.")
    kartu_rekomendasi("beranda", H)
    kolom_input("beranda")


def hal_chat() -> None:
    cur_sess = get_chat_session(ss.active_chat_id)
    with kartu(
        "chat_bar",
        f"💬 {cur_sess['title'] if cur_sess else 'Chat AI'}",
        "Setiap percakapan tersimpan otomatis, dapat diberi judul ulang, dan dikaitkan dengan project.",
    ):
        c1, c2, c3, c4 = st.columns([2.2, 1.8, 1.0, 1.0], vertical_alignment="bottom")
        ren_val = c1.text_input("Judul percakapan", value=cur_sess["title"] if cur_sess else "", key="chat_ren_input")
        if c3.button("Simpan Judul", key="btn_ren_chat", width="stretch"):
            if ren_val.strip():
                rename_chat_session(ss.active_chat_id, ren_val.strip())
                set_flash("Judul percakapan berhasil diubah.")
                st.rerun()

        p_opts = ["(Tanpa Project)"] + [p["name"] for p in all_projects]
        p_ids = [None] + [p["id"] for p in all_projects]
        cur_p_idx = p_ids.index(cur_sess["project_id"]) if (cur_sess and cur_sess.get("project_id") in p_ids) else 0
        sel_p_nm = c2.selectbox("Kaitkan ke Project", p_opts, index=cur_p_idx, key="chat_proj_link")
        new_link_pid = p_ids[p_opts.index(sel_p_nm)]
        if cur_sess and new_link_pid != cur_sess.get("project_id"):
            assign_chat_to_project(ss.active_chat_id, new_link_pid)
            set_flash(f"Percakapan dikaitkan ke project '{sel_p_nm}'.")
            st.rerun()

        if c4.button("➕ Chat Baru", key="btn_new_chat_main", width="stretch"):
            new_cid = create_chat_session(project_id=ss.active_project_id, sector=sektor)
            ss._switch_chat = new_cid
            st.rerun()

    with kartu("chat", "Percakapan", "AI menjelaskan angka yang sudah dihitung sistem. Jika data tidak ada, AI akan mengatakannya."):
        if not ss.chat:
            st.markdown("**Contoh pertanyaan:**")
            contoh = (
                [
                    "Bandingkan realisasi PAD dan target selama tiga tahun.",
                    "Apa arti rasio kemandirian daerah ini?",
                    "Buat rekomendasi untuk menekan risiko yang ditemukan.",
                ]
                if pemda
                else [
                    "Bagaimana kesehatan keuangan perusahaan ini?",
                    "Apa arti debt to equity perusahaan ini?",
                    "Buat rekomendasi untuk menekan risiko yang ditemukan.",
                ]
            )
            for i, c in enumerate(contoh):
                if st.button(c, key=f"contoh_{i}"):
                    kirim_pertanyaan(c)
        for m in ss.chat:
            with st.chat_message(m["role"], avatar="👤" if m["role"] == "user" else "🛡️"):
                st.markdown(m["content"])

    kolom_input("chat")
    if ss.chat:
        b1, b2 = st.columns([1.2, 4])
        if b1.button("🗑️ Hapus Isi Chat", key="hapus_chat"):
            clear_chat_messages(ss.active_chat_id)
            ss.chat = []
            set_flash("Isi percakapan dikosongkan.")
            st.rerun()


def hal_riwayat_chat() -> None:
    with kartu(
        "riwayat_hdr",
        "Riwayat Chat & Percakapan",
        "Cari percakapan lama, buka kembali untuk melanjutkan, ubah judul, kaitkan ke project, atau hapus.",
    ):
        c1, c2, c3 = st.columns([2.2, 1.5, 1.0], vertical_alignment="bottom")
        q = c1.text_input("🔍 Cari riwayat chat (judul atau isi pesan)", placeholder="Ketik kata kunci...", key="rch_search")
        proj_filter_opts = ["Semua Project"] + [p["name"] for p in all_projects]
        proj_filter_map = {"Semua Project": "ALL", **{p["name"]: p["id"] for p in all_projects}}
        sel_pf = c2.selectbox("Filter Project", proj_filter_opts, key="rch_proj")
        if c3.button("➕ Mulai Chat Baru", width="stretch", key="rch_new"):
            new_cid = create_chat_session(project_id=ss.active_project_id, sector=sektor)
            ss._switch_chat = new_cid
            ss._nav_target = "Chat AI"
            st.rerun()

    sessions = list_chat_sessions(project_id=proj_filter_map[sel_pf], search=q)
    if not sessions:
        st.info("Belum ada riwayat percakapan yang cocok dengan pencarian/filter.")
        return

    grouped = group_chats_by_period(sessions)
    for grp_name, items in grouped.items():
        st.markdown(f"### 🗓️ {grp_name} ({len(items)})")
        for ch in items:
            cid = ch["id"]
            with kartu(f"rch_item_{cid}"):
                col_info, col_act = st.columns([3.2, 2.2])
                with col_info:
                    p_badge = pil(ch["project_name"] or "Tanpa Project", "Rendah" if ch.get("project_name") else "–")
                    st.markdown(
                        f"<div class='rk-title'>{ch['title']}</div>"
                        f"<div class='rk-sub'>{p_badge} &nbsp;·&nbsp; {ch['message_count']} pesan &nbsp;·&nbsp; "
                        f"Diperbarui: {ch['updated_at']}</div>",
                        unsafe_allow_html=True,
                    )
                with col_act:
                    b1, b2, b3 = st.columns(3)
                    if b1.button("Buka", key=f"rch_open_{cid}", width="stretch"):
                        ss._switch_chat = cid
                        ss._nav_target = "Chat AI"
                        st.rerun()
                    if b2.button("Edit", key=f"rch_edit_{cid}", width="stretch"):
                        st.session_state[f"rch_edit_mode_{cid}"] = not st.session_state.get(f"rch_edit_mode_{cid}", False)
                    if b3.button("Hapus", key=f"rch_del_{cid}", width="stretch"):
                        st.session_state[f"rch_del_confirm_{cid}"] = True

                if st.session_state.get(f"rch_edit_mode_{cid}"):
                    ec1, ec2, ec3 = st.columns([2, 1.5, 0.9], vertical_alignment="bottom")
                    new_t = ec1.text_input("Nama chat baru", value=ch["title"], key=f"rch_nt_{cid}")
                    p_opts = ["(Tanpa Project)"] + [p["name"] for p in all_projects]
                    p_ids = [None] + [p["id"] for p in all_projects]
                    cur_i = p_ids.index(ch["project_id"]) if ch.get("project_id") in p_ids else 0
                    new_p = ec2.selectbox("Project", p_opts, index=cur_i, key=f"rch_np_{cid}")
                    if ec3.button("Simpan", key=f"rch_save_{cid}", width="stretch"):
                        rename_chat_session(cid, new_t)
                        assign_chat_to_project(cid, p_ids[p_opts.index(new_p)])
                        st.session_state[f"rch_edit_mode_{cid}"] = False
                        set_flash("Riwayat chat diperbarui.")
                        st.rerun()

                if st.session_state.get(f"rch_del_confirm_{cid}"):
                    st.warning(f"Hapus permanen percakapan **{ch['title']}**?")
                    dc1, dc2 = st.columns(2)
                    if dc1.button("Ya, Hapus", key=f"rch_ydel_{cid}"):
                        delete_chat_session(cid)
                        st.session_state.pop(f"rch_del_confirm_{cid}", None)
                        if cid == ss.active_chat_id:
                            _load_or_create_chat(None, ss.active_project_id)
                        set_flash("Percakapan dihapus.")
                        st.rerun()
                    if dc2.button("Batal", key=f"rch_ndel_{cid}"):
                        st.session_state.pop(f"rch_del_confirm_{cid}", None)
                        st.rerun()


def hal_projects() -> None:
    with kartu(
        "proj_hdr",
        "Manajemen Projects (Ruang Kerja Terisolasi)",
        "Kelola project terpisah untuk tiap daerah, perusahaan, atau studi analisis agar data tidak tercampur.",
    ):
        c1, c2 = st.columns([2.2, 1.3])
        p_search = c1.text_input("🔍 Cari project", placeholder="Cari nama atau deskripsi project...", key="proj_search")
        p_cat = c2.selectbox("Filter Kategori", ["Semua"] + PROJECT_CATEGORIES, key="proj_cat_flt")

        with st.expander("➕ Buat Project Baru", expanded=False):
            with st.form("form_new_project", clear_on_submit=True):
                fc1, fc2 = st.columns(2)
                np_name = fc1.text_input("Nama Project*", placeholder="Contoh: Audit APBD Riau 2022-2024")
                np_cat = fc2.selectbox("Kategori Project", PROJECT_CATEGORIES)
                fc3, fc4 = st.columns(2)
                np_sec = fc3.selectbox("Sektor Utama", SEKTOR)
                np_desc = fc4.text_input("Deskripsi Singkat", placeholder="Tujuan analisis, ruang lingkup, catatan...")
                if st.form_submit_button("💾 Buat & Buka Project"):
                    if not np_name.strip():
                        st.error("Nama project wajib diisi.")
                    else:
                        new_pid = create_project(np_name.strip(), np_desc.strip(), np_cat, np_sec)
                        ss._switch_project = new_pid
                        set_flash(f"Project '{np_name.strip()}' berhasil dibuat dan diaktifkan.")
                        st.rerun()

    projects_list = list_projects(search=p_search, category=p_cat)
    if not projects_list:
        st.info("Tidak ada project yang cocok dengan pencarian/kategori.")
    else:
        cols_n = 3
        rows = [projects_list[i:i + cols_n] for i in range(0, len(projects_list), cols_n)]
        for row_items in rows:
            cols = st.columns(cols_n)
            for col_w, pr in zip(cols, row_items):
                pid = pr["id"]
                is_active = pid == ss.active_project_id
                with col_w:
                    with kartu(f"proj_card_{pid}"):
                        badge = pil("AKTIF" if is_active else pr["category"], "Rendah" if is_active else "Sedang")
                        st.markdown(
                            f"<div style='display:flex;justify-content:space-between;align-items:center'>"
                            f"<div class='rk-title'>{pr['name']}</div>{badge}</div>"
                            f"<div class='rk-sub' style='margin:4px 0 8px 0'>{pr['description'] or 'Tidak ada deskripsi.'}</div>"
                            f"<div class='rk-sub'>Kategori: <b>{pr['category']}</b> · Sektor: <b>{pr['sector']}</b></div>"
                            f"<div class='rk-sub'>📊 {pr['entity_count']} Entitas · 📅 {pr['dataset_count']} Tahun Data · "
                            f"💬 {pr['chat_count']} Chat · 📄 {pr['item_count']} Dokumen/Laporan</div>",
                            unsafe_allow_html=True,
                        )
                        b1, b2, b3 = st.columns(3)
                        if b1.button("Buka" if not is_active else "Aktif ✓", key=f"p_open_{pid}", width="stretch"):
                            if not is_active:
                                ss._switch_project = pid
                                set_flash(f"Project '{pr['name']}' dibuka.")
                                st.rerun()
                        if b2.button("Edit", key=f"p_edit_{pid}", width="stretch"):
                            st.session_state[f"p_edit_mode_{pid}"] = not st.session_state.get(f"p_edit_mode_{pid}", False)
                        if b3.button("Hapus", key=f"p_del_{pid}", width="stretch"):
                            st.session_state[f"p_del_conf_{pid}"] = True

                        if st.session_state.get(f"p_edit_mode_{pid}"):
                            with st.form(f"form_edit_p_{pid}"):
                                en = st.text_input("Nama Project", value=pr["name"])
                                ed = st.text_area("Deskripsi", value=pr["description"], height=70)
                                ec = st.selectbox(
                                    "Kategori",
                                    PROJECT_CATEGORIES,
                                    index=PROJECT_CATEGORIES.index(pr["category"]) if pr["category"] in PROJECT_CATEGORIES else 0,
                                )
                                if st.form_submit_button("Simpan Perubahan"):
                                    update_project(pid, en, ed, ec)
                                    st.session_state[f"p_edit_mode_{pid}"] = False
                                    set_flash(f"Project '{en}' diperbarui.")
                                    st.rerun()

                        if st.session_state.get(f"p_del_conf_{pid}"):
                            if len(all_projects) <= 1:
                                st.warning("Minimal harus ada 1 project tersisa.")
                                st.session_state.pop(f"p_del_conf_{pid}", None)
                            else:
                                st.warning(f"Hapus permanen project **{pr['name']}** beserta seluruh datanya?")
                                dc1, dc2 = st.columns(2)
                                if dc1.button("Ya, Hapus", key=f"p_ydel_{pid}"):
                                    delete_project(pid)
                                    st.session_state.pop(f"p_del_conf_{pid}", None)
                                    if pid == ss.active_project_id:
                                        rem = list_projects()
                                        if rem:
                                            ss._switch_project = rem[0]["id"]
                                    set_flash(f"Project '{pr['name']}' dihapus.")
                                    st.rerun()
                                if dc2.button("Batal", key=f"p_ndel_{pid}"):
                                    st.session_state.pop(f"p_del_conf_{pid}", None)
                                    st.rerun()

    # Ruang Kerja Detail Project Aktif (Lihat seluruh analisis, dokumen, laporan, chat dalam 1 project)
    if active_project:
        pid = active_project["id"]
        with kartu(
            "proj_workspace",
            f"📂 Isi Workspace Project: {active_project['name']}",
            "Seluruh data, dokumen, laporan tersimpan, dan percakapan AI dalam project ini.",
        ):
            t_ent, t_doc, t_chat = st.tabs([
                "📊 Data Entitas & Tahun",
                "📄 Dokumen & Laporan Project",
                "💬 Percakapan AI Terkait",
            ])

            with t_ent:
                p_ds = list_entity_datasets(project_id=pid)
                if not p_ds:
                    st.info("Belum ada data perbandingan daerah/perusahaan di project ini. Tambahkan di menu **Perbandingan Daerah** atau **Perbandingan Perusahaan**.")
                else:
                    tbl = pd.DataFrame([
                        {
                            "Tipe": "Daerah" if d["entity_type"] == "daerah" else "Perusahaan",
                            "Nama Entitas": d["entity_name"],
                            "Tahun": d["year"],
                            "Jenis Data": d["data_kind"],
                            "Sumber Dokumen": d["source_doc"],
                            "Tanggal Upload": d["upload_date"],
                        }
                        for d in p_ds
                    ])
                    st.dataframe(tbl, hide_index=True, width="stretch")

            with t_doc:
                with st.form("form_add_proj_doc", clear_on_submit=True):
                    dc1, dc2 = st.columns([1.5, 2])
                    doc_type = dc1.selectbox("Tipe Item", ["Dokumen", "Catatan Analisis", "Laporan"])
                    doc_title = dc2.text_input("Judul Dokumen / Catatan", placeholder="Contoh: Ringkasan Perda Pajak Daerah 2024")
                    doc_file = st.file_uploader("Lampirkan File (opsional: PDF, Word, Excel, CSV)", type=["pdf", "docx", "xlsx", "xls", "csv"], key="proj_doc_up")
                    doc_notes = st.text_area("Catatan / Isi Ringkas", height=80)
                    if st.form_submit_button("➕ Tambahkan ke Project"):
                        extracted = doc_notes.strip()
                        src_nm = "Input Manual"
                        if doc_file is not None:
                            src_nm = doc_file.name
                            _, _, txt_ex, _ = baca_unggahan([doc_file])
                            if txt_ex:
                                extracted = (extracted + "\n\n" + txt_ex).strip()
                        if not doc_title.strip() and doc_file is None:
                            st.error("Isi judul atau unggah dokumen.")
                        else:
                            add_project_item(
                                project_id=pid,
                                item_type=doc_type,
                                title=doc_title.strip() or src_nm,
                                source_doc=src_nm,
                                content_text=extracted,
                            )
                            set_flash("Dokumen/item berhasil ditambahkan ke project.")
                            st.rerun()

                items = list_project_items(pid)
                if not items:
                    st.caption("Belum ada dokumen atau laporan tersimpan di project ini.")
                else:
                    for it in items:
                        with st.expander(f"[{it['item_type']}] {it['title']} — ({it['source_doc'] or '-'} · {it['created_at'][:10]})"):
                            if it.get("content_text"):
                                st.text(it["content_text"][:3000])
                            if st.button("🗑️ Hapus Item", key=f"del_pitem_{it['id']}"):
                                delete_project_item(it["id"])
                                set_flash("Item project dihapus.")
                                st.rerun()

            with t_chat:
                p_chats = list_chat_sessions(project_id=pid)
                if not p_chats:
                    st.caption("Belum ada percakapan AI yang dikaitkan ke project ini.")
                else:
                    for ch in p_chats:
                        cc1, cc2 = st.columns([4, 1])
                        cc1.markdown(f"**{ch['title']}** — {ch['message_count']} pesan · {ch['updated_at']}")
                        if cc2.button("Lanjutkan", key=f"p_ch_open_{ch['id']}", width="stretch"):
                            ss._switch_chat = ch["id"]
                            ss._nav_target = "Chat AI"
                            st.rerun()


def hal_risiko() -> None:
    all_ds_d = list_entity_datasets(project_id=ss.active_project_id, entity_type="daerah")
    all_ds_p = list_entity_datasets(project_id=ss.active_project_id, entity_type="perusahaan")
    render_global_filter_bar("risk", all_projects, ss.active_project_id, all_ds_d, all_ds_p, show_analysis_type=False)

    kartu_risiko("hal", H, ss.bobot, ss.batas)
    if not akhir:
        return
    with kartu(
        "risiko_rinci",
        f"Rincian penyebab ({akhir['Tahun']})",
        "Skor 0–100, makin besar makin berisiko. Skor dihitung dari data, bukan oleh AI.",
    ):
        st.dataframe(
            pd.DataFrame([
                {
                    "Kategori": k,
                    "Skor": angka(akhir["Kategori"][k], 1) if akhir["Kategori"][k] is not None else "–",
                    "Tingkat": tingkat_risiko(akhir["Kategori"][k], ss.batas) if akhir["Kategori"][k] is not None else "–",
                    "Bobot": f"{ss.bobot[k]}%",
                    "Data penyebab": akhir["Sebab"][k],
                }
                for k in KATEGORI_RISIKO
            ]),
            hide_index=True,
            width="stretch",
        )
        st.caption("Aplikasi tidak menyimpulkan adanya fraud tanpa bukti. Temuan ditulis sebagai indikasi yang perlu ditinjau.")
    with kartu("risiko_tahun", "Perbandingan antar tahun"):
        tr = tabel_risiko(H)
        gambar(grafik_batang(tr["Tahun"], {k: tr[k].values for k in KATEGORI_RISIKO}, 320, rupiah=False), "bar_risiko")
    kartu_rekomendasi("risiko", H)


def hal_pajak() -> None:
    all_ds_d = list_entity_datasets(project_id=ss.active_project_id, entity_type="daerah")
    all_ds_p = list_entity_datasets(project_id=ss.active_project_id, entity_type="perusahaan")
    render_global_filter_bar("tax", all_projects, ss.active_project_id, all_ds_d, all_ds_p, show_analysis_type=False)

    with kartu(
        "tarif_edit",
        "Tarif & " + ("golongan" if pemda else "dasar pengenaan") + " (isi sendiri)",
        "Tarif tidak dipatok aplikasi. Isi sesuai "
        + ("Perda daerah" if pemda else "aturan pajak")
        + " yang berlaku. Jika tarif berubah, tambah baris baru dengan tahun berlaku yang baru; "
          "data tahun lama tetap dihitung dengan tarif lamanya.",
    ):
        with st.form("form_tarif", border=False):
            edit = st.data_editor(
                ss.tarif,
                num_rows="dynamic",
                hide_index=True,
                width="stretch",
                key=f"tarif_ed_{ss.tarif_ver}",
                column_config={
                    "Jenis_Pajak": st.column_config.TextColumn("Jenis pajak", required=True),
                    "Golongan": st.column_config.TextColumn(
                        "Golongan" if pemda else "Dasar pengenaan",
                        help="Kosongkan bila tarif berlaku untuk semua golongan.",
                    ),
                    "Tarif_Persen": st.column_config.NumberColumn("Tarif (%)", min_value=0.0, max_value=100.0, format="%.2f"),
                    "Batas_Maks_Persen": st.column_config.NumberColumn(
                        "Batas maks (%)",
                        min_value=0.0,
                        max_value=100.0,
                        format="%.2f",
                        help="Opsional. Isi batas maksimum menurut UU HKPD (UU No. 1 Tahun 2022).",
                    ),
                    "Sumber_Aturan": st.column_config.TextColumn("Sumber aturan" + (" (nomor Perda)" if pemda else "")),
                    "Berlaku_Mulai": st.column_config.NumberColumn(
                        "Berlaku mulai (tahun)", min_value=1990, max_value=2100, step=1, format="%d"
                    ),
                },
            )
            if st.form_submit_button("Simpan tarif"):
                e = edit.copy()
                e = e[e["Jenis_Pajak"].fillna("").astype(str).str.strip() != ""]
                e["Golongan"] = e["Golongan"].fillna("").astype(str)
                e["Sumber_Aturan"] = e["Sumber_Aturan"].fillna("").astype(str)
                e["Berlaku_Mulai"] = pd.to_numeric(e["Berlaku_Mulai"], errors="coerce").fillna(th_awal).astype(int)
                ss.tarif = e.reset_index(drop=True)
                ss.tarif_ver += 1
                _save_active_project_state()
                set_flash("Tarif pajak disimpan permanen ke project.")
                st.rerun()

    peringatan(H)
    pj = H["pj"]
    if pj.empty:
        st.info("Data pajak untuk jenis pajak dan periode yang dipilih belum tersedia.")
        return

    with kartu("pajak_hasil", "Perhitungan pajak", "Pajak terhitung = dasar pengenaan × tarif"):
        tampil = pd.DataFrame({
            "Tahun": pj["Tahun"],
            "Jenis pajak": pj["Jenis_Pajak"],
            "Golongan": pj["Golongan"],
            "Dasar pengenaan": pj["Dasar_Pengenaan"].map(rp),
            "Tarif": pj["Tarif_Persen"].map(lambda v: pct(v, 2) if ada(v) else "belum diisi"),
            "Pajak terhitung": pj["Pajak_Terhitung"].map(rp),
            "Target": pj["Target"].map(rp),
            "Realisasi": pj["Realisasi"].map(rp),
            "Selisih (realisasi − terhitung)": pj["Selisih_Realisasi"].map(rp),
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
                    "Target": pa["Target"].values,
                    "Realisasi": pa["Realisasi"].values,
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
            st.caption(
                f"Asumsi: dasar pengenaan sama dengan tahun {th} ({rp(r['Dasar_Pengenaan'])}) dan perilaku "
                "wajib pajak tidak berubah. Ini perkiraan, bukan jaminan."
            )


def hal_keuangan() -> None:
    all_ds_d = list_entity_datasets(project_id=ss.active_project_id, entity_type="daerah")
    all_ds_p = list_entity_datasets(project_id=ss.active_project_id, entity_type="perusahaan")
    render_global_filter_bar("fin", all_projects, ss.active_project_id, all_ds_d, all_ds_p, show_analysis_type=False)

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
            ss._nav_target = "Chat AI"
            kirim_pertanyaan(
                f"Jelaskan arti semua rasio keuangan tahun {th} dengan bahasa sederhana, "
                "apa yang baik, apa yang perlu diwaspadai."
            )
        st.caption("Jawaban akan terbuka langsung di menu **Chat AI** dan tersimpan ke riwayat.")


def hal_perbandingan_daerah() -> None:
    render_multi_entity_comparison_page(
        entity_type="daerah",
        active_project_id=ss.active_project_id,
        projects=all_projects,
        bobot=ss.bobot,
        tarif_df=ss.tarif,
        active_single_H=H,
    )


def hal_perbandingan_perusahaan() -> None:
    render_multi_entity_comparison_page(
        entity_type="perusahaan",
        active_project_id=ss.active_project_id,
        projects=all_projects,
        bobot=ss.bobot,
        tarif_df=ss.tarif,
        active_single_H=H,
    )


def template_excel(sektor_nm: str) -> bytes:
    keu, pajak = contoh_data(sektor_nm)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        keu.to_excel(w, sheet_name="Keuangan", index=False)
        pajak.to_excel(w, sheet_name="Pajak", index=False)
    return buf.getvalue()


def hal_data() -> None:
    # 1. Pengelolaan Data Terstruktur Multi-Entitas (dengan metadata wajib)
    all_ds_d = list_entity_datasets(project_id="ALL", entity_type="daerah")
    all_ds_p = list_entity_datasets(project_id="ALL", entity_type="perusahaan")
    flt = render_global_filter_bar(
        "data_mgr",
        all_projects,
        ss.active_project_id,
        all_ds_d,
        all_ds_p,
        show_analysis_type=True,
    )

    with kartu(
        "data_terstruktur",
        "Pengelolaan Data Terstruktur (Daerah & Perusahaan)",
        "Setiap data menyimpan metadata: Nama Daerah/Perusahaan, Jenis Data, Tahun Data, Sumber Dokumen, Tanggal Upload, dan Project Terkait.",
    ):
        ds_all = list_entity_datasets(
            project_id=flt["project_id"],
            year_min=flt["year_min"],
            year_max=flt["year_max"],
            source_filter=flt["source"],
        )
        if flt["daerah"] or flt["perusahaan"]:
            allowed_names = set(flt["daerah"] + flt["perusahaan"])
            ds_all = [d for d in ds_all if d["entity_name"] in allowed_names]
        if flt["years"]:
            ds_all = [d for d in ds_all if int(d["year"]) in flt["years"]]
        if flt["analysis_type"] == "Perbandingan Daerah":
            ds_all = [d for d in ds_all if d["entity_type"] == "daerah"]
        elif flt["analysis_type"] == "Perbandingan Perusahaan":
            ds_all = [d for d in ds_all if d["entity_type"] == "perusahaan"]

        if not ds_all:
            st.info(
                "Belum ada dataset entitas pada filter ini. Tambahkan melalui **Perbandingan Daerah** atau "
                "**Perbandingan Perusahaan**."
            )
        else:
            meta_df = pd.DataFrame([
                {
                    "ID": d["id"],
                    "Nama Daerah / Perusahaan": d["entity_name"],
                    "Kelompok": "Daerah" if d["entity_type"] == "daerah" else "Perusahaan",
                    "Jenis Data": d["data_kind"],
                    "Tahun Data": d["year"],
                    "Sumber Dokumen": d["source_doc"],
                    "Tanggal Upload": d["upload_date"],
                    "Project Terkait": d["project_name"],
                }
                for d in ds_all
            ])
            st.dataframe(meta_df.drop(columns=["ID"]), hide_index=True, width="stretch")

            # Pilih dataset untuk dilihat, diedit, diganti, diunduh, atau dihapus
            opsi_ds = [
                f"{d['entity_name']} | Tahun {d['year']} | {d['project_name']} ({d['source_doc']})"
                for d in ds_all
            ]
            sel_ds_lbl = st.selectbox("Pilih data untuk dikelola (Lihat / Edit / Unduh / Hapus)", opsi_ds, key="dm_pick")
            sel_ds = ds_all[opsi_ds.index(sel_ds_lbl)]
            a1, a2, _ = st.columns([1.4, 1.4, 2.2], vertical_alignment="bottom")

            # Unduh dataset individual sebagai Excel
            row_export = {"Entitas": sel_ds["entity_name"], "Tahun": sel_ds["year"], **(sel_ds.get("keu") or {}), **(sel_ds.get("custom") or {})}
            exp_buf = io.BytesIO()
            with pd.ExcelWriter(exp_buf, engine="openpyxl") as w:
                pd.DataFrame([row_export]).to_excel(w, sheet_name="Keuangan", index=False)
                if sel_ds.get("pajak"):
                    pd.DataFrame(sel_ds["pajak"]).to_excel(w, sheet_name="Pajak", index=False)
            a1.download_button(
                "⬇️ Unduh Data Ini (.xlsx)",
                exp_buf.getvalue(),
                file_name=f"Data_{sel_ds['entity_name'].replace(' ', '_')}_{sel_ds['year']}.xlsx",
                width="stretch",
                key=f"dm_dl_{sel_ds['id']}",
            )
            if a2.button("🗑️ Hapus Data Ini", key=f"dm_del_{sel_ds['id']}", width="stretch"):
                delete_entity_dataset(sel_ds["id"])
                set_flash(f"Data {sel_ds['entity_name']} tahun {sel_ds['year']} dihapus.")
                st.rerun()

            with st.expander("✏️ Lihat / Edit Nilai Dataset Terpilih", expanded=False):
                with st.form(f"dm_edit_form_{sel_ds['id']}"):
                    keu_json_txt = st.text_area(
                        "Data Keuangan (JSON)",
                        value=json.dumps(sel_ds.get("keu") or {}, indent=2, ensure_ascii=False),
                        height=180,
                    )
                    src_edit = st.text_input("Sumber Dokumen", value=sel_ds["source_doc"])
                    kind_edit = st.text_input("Jenis Data", value=sel_ds["data_kind"])
                    if st.form_submit_button("💾 Simpan Perubahan Data"):
                        try:
                            parsed_k = json.loads(keu_json_txt)
                            upsert_entity_dataset(
                                project_id=sel_ds["project_id"],
                                entity_id=sel_ds["entity_id"],
                                entity_type=sel_ds["entity_type"],
                                entity_name=sel_ds["entity_name"],
                                year=int(sel_ds["year"]),
                                data_kind=kind_edit,
                                source_doc=src_edit,
                                keu_dict=parsed_k,
                                pajak_list=sel_ds.get("pajak") or [],
                                custom_dict=sel_ds.get("custom") or {},
                                doc_text=sel_ds.get("doc_text", ""),
                                raw_filename=sel_ds.get("raw_filename", ""),
                                upload_date=sel_ds["upload_date"],
                            )
                            set_flash("Dataset berhasil diperbarui.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Format JSON tidak valid: {e}")

            # Studio Visualisasi Interaktif Lintas Dataset
            st.divider()
            st.markdown("#### 📊 Studio Visualisasi Interaktif (Multi-Daerah / Multi-Perusahaan)")
            v_mode = st.radio(
                "Kelompok entitas yang divisualisasikan",
                ["Daerah", "Perusahaan"],
                horizontal=True,
                key="dm_viz_mode",
            )
            v_etype = "daerah" if v_mode == "Daerah" else "perusahaan"
            v_ds = [d for d in ds_all if d["entity_type"] == v_etype]
            v_df = build_entity_dataframe(v_ds, v_etype, ss.bobot, ss.tarif) if v_ds else pd.DataFrame()
            if v_df.empty:
                st.caption(f"Belum ada data {v_mode.lower()} pada filter terpilih.")
            else:
                v_inds = available_indicators(v_df)
                v_ents_opts = sorted(v_df["Entitas"].unique())
                v_yrs_opts = sorted(v_df["Tahun"].unique())
                if "dm_v_ents" in ss:
                    ss["dm_v_ents"] = [v for v in ss["dm_v_ents"] if v in v_ents_opts]
                if "dm_v_yrs" in ss:
                    ss["dm_v_yrs"] = [v for v in ss["dm_v_yrs"] if v in v_yrs_opts]
                vc1, vc2, vc3, vc4 = st.columns(4)
                v_ents = vc1.multiselect("Entitas", v_ents_opts, default=v_ents_opts, key="dm_v_ents")
                v_yrs = vc2.multiselect("Tahun", v_yrs_opts, default=v_yrs_opts, key="dm_v_yrs")
                v_chart = vc3.selectbox("Jenis Grafik", CHART_TYPES, key="dm_v_chart")
                v_ind = vc4.selectbox("Indikator", v_inds, key="dm_v_ind")
                v_df_sub = v_df[v_df["Entitas"].isin(v_ents) & v_df["Tahun"].isin(v_yrs)]
                v_comp = analyze_multi_entity(v_df_sub, v_etype, [v_ind])
                fig_v = build_comparison_figure(v_df_sub, v_chart, v_ind, v_inds[:4], v_comp.get("yoy_table"), tinggi=370)
                if fig_v is not None:
                    gambar(fig_v, "dm_v_fig")
                else:
                    st.info("Data untuk grafik ini belum mencukupi.")

    # 2. Data & Grafik Analisis Tunggal (fitur asli tetap dipertahankan)
    with kartu("unggah", f"Data Workspace Tunggal ({sektor})", "Excel dan CSV dibaca langsung. Gunakan template agar format seragam."):
        st.download_button(
            "Unduh template Excel",
            template_excel(sektor),
            f"template_riskova_{'pemda' if pemda else 'swasta'}.xlsx",
            key="unduh_template",
        )
        st.caption(
            "Template berisi 2 lembar: **Keuangan** (satu baris per tahun) dan **Pajak** "
            "(satu baris per tahun, jenis pajak, dan golongan). Semua nilai dalam rupiah penuh."
        )
        peringatan(H)
        if not H["catatan"]:
            st.success("Pemeriksaan data: kolom lengkap, periode lengkap, tidak ada tahun ganda.")
        t1, t2 = st.tabs(["Keuangan", "Pajak"])
        t1.dataframe(H["keu"], hide_index=True, width="stretch")
        t2.dataframe(H["pajak"], hide_index=True, width="stretch")
        if ss.dokumen:
            with st.expander("Teks dari Word / PDF yang diunggah"):
                st.warning(
                    "Angka dari Word/PDF rawan salah baca, jadi **tidak dihitung otomatis**. Periksa teks di bawah, "
                    "lalu masukkan angka yang benar ke template Excel. AI hanya memakainya sebagai bahan bacaan."
                )
                st.text(ss.dokumen[:5000])

    keu = H["keu"]
    if keu.empty:
        return
    a, b = st.columns(2)
    with a:
        with kartu("g_target", "Target vs realisasi"):
            if pemda:
                gambar(
                    grafik_batang(
                        keu["Tahun"],
                        {"Target PAD": keu["PAD_Target"].values, "Realisasi PAD": keu["PAD_Realisasi"].values},
                        300,
                    ),
                    "g1",
                )
            else:
                tot = H["pj"].groupby("Tahun")[["Target", "Realisasi"]].sum() if not H["pj"].empty else pd.DataFrame()
                if tot.empty:
                    st.write("Data pajak belum tersedia.")
                else:
                    gambar(
                        grafik_batang(
                            tot.index,
                            {"Target pajak": tot["Target"].values, "Realisasi pajak": tot["Realisasi"].values},
                            300,
                        ),
                        "g1",
                    )
    with b:
        r = keu.iloc[-1]
        with kartu("g_donut", f"Komposisi ({int(r['Tahun'])})"):
            if pemda:
                lain = max(0, r["Total_Pendapatan"] - r["PAD_Realisasi"] - r["Pendapatan_Transfer"])
                gambar(
                    grafik_donut(
                        ["PAD", "Transfer", "Lain-lain"],
                        [r["PAD_Realisasi"], r["Pendapatan_Transfer"], lain],
                        "Pendapatan",
                        tinggi=300,
                    ),
                    "g2",
                )
            else:
                gambar(
                    grafik_donut(["Utang", "Ekuitas"], [r["Total_Utang"], r["Ekuitas"]], "Pendanaan", tinggi=300),
                    "g2",
                )
    with kartu("g_prediksi", "Tren dan prediksi"):
        kol_num = [c for c in keu.columns if c != "Tahun"]
        c1, c2, c3 = st.columns(3)
        pilih = c1.selectbox("Data", kol_num, index=kol_num.index(H["kol_utama"]), key="pred_data")
        metode = c2.selectbox("Metode", ["Garis tren", "Rata-rata pertumbuhan"], key="pred_metode")
        n = c3.slider("Tahun ke depan", 1, 3, 1, key="pred_n")
        pr = buat_prediksi(keu["Tahun"], keu[pilih], n, metode)
        fig = grafik_garis(
            keu["Tahun"].tolist(),
            (keu[pilih] / 1e9).tolist(),
            "Data nyata (Rp miliar)",
            "",
            pr[0] if pr else None,
            [v / 1e9 for v in pr[1]] if pr else None,
            tinggi=320,
        )
        gambar(fig, "g3")
        if pr:
            st.markdown(" · ".join(f"**{t}**: {rp(v)}" for t, v in zip(*pr)))
            st.caption("Garis putus-putus adalah perkiraan. Prediksi bukan jaminan.")
        else:
            st.warning("Prediksi membutuhkan minimal 3 tahun data.")


def hal_laporan() -> None:
    ds_daerah = list_entity_datasets(project_id=ss.active_project_id, entity_type="daerah")
    ds_perusahaan = list_entity_datasets(project_id=ss.active_project_id, entity_type="perusahaan")

    # Inisialisasi state checkbox bagian laporan
    for s_name in REPORT_SECTIONS:
        ck_key = f"rep_sec_{s_name}"
        if ck_key not in ss:
            ss[ck_key] = s_name in ("Ringkasan Eksekutif", "Analisis Keuangan", "Analisis Risiko", "Rekomendasi", "Kesimpulan")

    with kartu(
        "laporan_builder",
        "Download Laporan yang Bisa Disesuaikan",
        "Pilih bagian laporan, objek analisis (daerah/perusahaan), tahun atau rentang tahun, lihat preview, lalu unduh dalam format PDF, Excel, CSV, atau Word.",
    ):
        b_all, b_none, _ = st.columns([1.3, 1.5, 3])
        if b_all.button("☑️ Pilih Seluruh Laporan", key="rep_sel_all", width="stretch"):
            for s_name in REPORT_SECTIONS:
                ss[f"rep_sec_{s_name}"] = True
            st.rerun()
        if b_none.button("⬜ Batalkan Seluruh Pilihan", key="rep_sel_none", width="stretch"):
            for s_name in REPORT_SECTIONS:
                ss[f"rep_sec_{s_name}"] = False
            st.rerun()

        st.markdown("**1. Pilih Bagian Laporan:**")
        ck_cols = st.columns(3)
        selected_sections: List[str] = []
        for idx, s_name in enumerate(REPORT_SECTIONS):
            checked = ck_cols[idx % 3].checkbox(s_name, key=f"rep_sec_{s_name}")
            if checked:
                selected_sections.append(s_name)

        st.markdown("**2. Filter Objek Analisis & Periode:**")
        f1, f2, f3 = st.columns(3)
        reg_names = sorted({d["entity_name"] for d in ds_daerah})
        comp_names = sorted({d["entity_name"] for d in ds_perusahaan})
        sel_regions = f1.multiselect("Pilih Daerah Tertentu", reg_names, key="rep_regions")
        sel_companies = f2.multiselect("Pilih Perusahaan Tertentu", comp_names, key="rep_companies")

        all_yrs = sorted(
            {int(d["year"]) for d in (ds_daerah + ds_perusahaan)}
            | ({int(y) for y in H["keu"]["Tahun"].tolist()} if not H["keu"].empty else {2022, 2023, 2024})
        )
        yr_min_all, yr_max_all = (min(all_yrs), max(all_yrs)) if all_yrs else (2022, 2024)
        yr_range = f3.slider(
            "Rentang Tahun",
            min_value=yr_min_all,
            max_value=yr_max_all if yr_max_all > yr_min_all else yr_min_all + 1,
            value=(yr_min_all, yr_max_all if yr_max_all >= yr_min_all else yr_min_all),
            key="rep_yr_range",
        )
        yrs_in_range = [y for y in all_yrs if yr_range[0] <= y <= yr_range[1]]
        if "rep_years_specific" in ss:
            ss["rep_years_specific"] = [y for y in ss["rep_years_specific"] if y in yrs_in_range]
        sel_years = st.multiselect(
            "Pilih Tahun Spesifik (kosongkan untuk menggunakan seluruh tahun dalam rentang di atas)",
            yrs_in_range,
            default=yrs_in_range,
            key="rep_years_specific",
        )
        effective_years = sel_years if sel_years else yrs_in_range

        fmt = st.radio("3. Pilih Format File Download:", ["PDF", "Excel (.xlsx)", "CSV (.csv)", "Word (.docx)"], horizontal=True, key="rep_fmt")

    if not selected_sections:
        st.warning("Pilih minimal 1 bagian laporan untuk menampilkan preview dan mengunduh laporan.")
        return

    payload = build_report_payload(
        h=H,
        selected_sections=selected_sections,
        selected_years=effective_years,
        selected_regions=sel_regions,
        selected_companies=sel_companies,
        bobot=ss.bobot,
        batas=ss.batas,
        tarif_df=ss.tarif,
        datasets_daerah=ds_daerah,
        datasets_perusahaan=ds_perusahaan,
    )

    # ---------------- PREVIEW LAPORAN ----------------
    with kartu("laporan_preview", "👁️ Preview Laporan Sebelum Download", "Periksa isi laporan sesuai filter Anda sebelum mengunduh."):
        st.dataframe(pd.DataFrame(list(payload["meta"].items()), columns=["Parameter", "Nilai"]), hide_index=True, width="stretch")
        for b in payload["blocks"]:
            st.markdown(f"### {b['title']}")
            for line in b.get("text") or []:
                st.markdown(f"- {line}")
            if b.get("chart_png"):
                st.image(b["chart_png"], width="stretch")
            if b.get("table") is not None and not b["table"].empty:
                st.dataframe(b["table"], hide_index=True, width="stretch")

    # ---------------- DOWNLOAD & SIMPAN ----------------
    with kartu("laporan_dl", "Unduh & Simpan Laporan"):
        tag_obj = (
            "_".join(sel_regions + sel_companies)[:30]
            if (sel_regions or sel_companies)
            else (nama or sektor)
        ).replace(" ", "_")
        yr_tag = f"{min(effective_years)}-{max(effective_years)}" if effective_years else "all"
        base_fname = f"Laporan_RISKOVA_{tag_obj}_{yr_tag}"

        c_dl, c_save, c_cfg = st.columns([1.4, 1.4, 1.4])
        with c_dl:
            try:
                if fmt == "PDF":
                    st.download_button(
                        "⬇️ Download PDF",
                        export_report_pdf(payload),
                        f"{base_fname}.pdf",
                        "application/pdf",
                        width="stretch",
                        key="dl_rep_pdf",
                    )
                elif fmt == "Excel (.xlsx)":
                    st.download_button(
                        "⬇️ Download Excel",
                        export_report_excel(payload),
                        f"{base_fname}.xlsx",
                        width="stretch",
                        key="dl_rep_xlsx",
                    )
                elif fmt == "CSV (.csv)":
                    st.download_button(
                        "⬇️ Download CSV",
                        export_report_csv(payload),
                        f"{base_fname}.csv",
                        "text/csv",
                        width="stretch",
                        key="dl_rep_csv",
                    )
                else:
                    st.download_button(
                        "⬇️ Download Word (.docx)",
                        export_report_word(payload),
                        f"{base_fname}.docx",
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        width="stretch",
                        key="dl_rep_docx",
                    )
            except Exception as e:
                st.error(f"Gagal membuat file {fmt}: {e}")

        with c_save:
            if st.button("💾 Simpan Arsip Laporan ke Project", width="stretch", key="save_rep_proj"):
                summary_txt = "\n\n".join(
                    f"## {b['title']}\n" + "\n".join(f"- {ln}" for ln in (b.get("text") or []))
                    for b in payload["blocks"]
                )
                add_project_item(
                    project_id=ss.active_project_id,
                    item_type="Laporan",
                    title=f"{base_fname} ({fmt})",
                    source_doc=f"Generator Laporan ({', '.join(selected_sections[:3])}{'...' if len(selected_sections) > 3 else ''})",
                    content_text=summary_txt,
                    metadata=payload["meta"],
                )
                set_flash("Laporan disimpan ke daftar dokumen & laporan project aktif.")
                st.rerun()

        with c_cfg:
            simpan = {
                "sektor": sektor,
                "nama": nama,
                "pajak": daftar_pajak,
                "th_awal": int(th_awal),
                "th_akhir": int(th_akhir),
                "bobot": ss.bobot,
                "batas": ss.batas,
                "tarif": json.loads(ss.tarif.to_json(orient="records")),
            }
            st.download_button(
                "⚙️ Simpan Pengaturan & Tarif (.json)",
                json.dumps(simpan, indent=2),
                f"Pengaturan_RISKOVA_{(nama or sektor).replace(' ', '_')}.json",
                width="stretch",
                key="unduh_json",
            )


def hal_pengaturan() -> None:
    with kartu("set_ai", "Kunci API Groq (untuk Chat AI)"):
        st.write("Status: " + ("✅ kunci tersedia" if kunci_api(ss.api_key) else "❌ belum ada kunci"))
        k = st.text_input(
            "Kunci API Groq",
            value=ss.api_key,
            type="password",
            placeholder="gsk_...",
            key="in_api",
            help="Disimpan secara lokal di database aplikasi atau gunakan GROQ_API_KEY di Streamlit Secrets.",
        )
        m = st.selectbox("Model", MODEL_GROQ, index=MODEL_GROQ.index(ss.model), key="in_model")
        if k != ss.api_key or m != ss.model:
            ss.api_key, ss.model = k, m
            _persist_global_settings()
            set_flash("Pengaturan AI disimpan.")
            st.rerun()

    with kartu("set_bobot", "Bobot risiko (%)", "Menentukan seberapa besar pengaruh tiap kategori pada skor total."):
        kol = st.columns(4)
        baru = {
            kat: kol[i].number_input(kat, 0, 100, int(ss.bobot[kat]), 1, key=f"bobot_{kat}")
            for i, kat in enumerate(KATEGORI_RISIKO)
        }
        if sum(baru.values()) == 0:
            st.error("Total bobot tidak boleh 0.")
        elif baru != ss.bobot:
            ss.bobot = baru
            _persist_global_settings()
            set_flash("Bobot risiko disimpan.")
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
            _persist_global_settings()
            set_flash("Batas tingkat risiko disimpan.")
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
                _persist_global_settings()
                _save_active_project_state()
                set_flash("Bobot, batas, dan tarif sudah diterapkan & disimpan.")
                st.rerun()
            except Exception as e:
                st.error(f"File tidak bisa dibaca: {e}")

    with kartu("set_reset", "Data"):
        if st.button("Kembali ke data contoh", key="btn_reset"):
            ss.keu, ss.pajak = contoh_data(sektor)
            ss.data_contoh, ss.dokumen = True, ""
            _save_active_project_state()
            set_flash("Data workspace tunggal dikembalikan ke data contoh.")
            st.rerun()


HALAMAN = {
    "Dashboard": hal_dashboard,
    "Chat AI": hal_chat,
    "Riwayat Chat": hal_riwayat_chat,
    "Projects": hal_projects,
    "Analisis Risiko": hal_risiko,
    "Analisis Pajak": hal_pajak,
    "Analisis Keuangan": hal_keuangan,
    "Perbandingan Daerah": hal_perbandingan_daerah,
    "Perbandingan Perusahaan": hal_perbandingan_perusahaan,
    "Data & Grafik": hal_data,
    "Laporan": hal_laporan,
    "Pengaturan": hal_pengaturan,
}

with kiri:
    kepala(H, active_project, ss.data_contoh)
    HALAMAN[menu]()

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
                    "Data belum tersedia. "
                    + (
                        "Lengkapi kolom WP_Terdaftar dan WP_Patuh."
                        if pemda
                        else "Isi tarif agar pajak terhitung bisa dibandingkan dengan pembayaran."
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
