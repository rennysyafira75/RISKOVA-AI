import json
import os
import re
from datetime import datetime

import docx
from groq import Groq
import pandas as pd
from pypdf import PdfReader
import streamlit as st

st.set_page_config(
    page_title="RISKOVA AI",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .stApp {
            background-color: #eef3f9;
            color: #0f2342;
        }
        .block-container {
            padding-top: 1.1rem;
            padding-bottom: 2rem;
            max-width: 100%;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0d2647 0%, #143763 100%);
        }
        [data-testid="stSidebar"] * {
            color: #f8fafc !important;
        }
        [data-testid="stSidebar"] input,
        [data-testid="stSidebar"] textarea,
        [data-testid="stSidebar"] [data-baseweb="select"] > div {
            color: #0f172a !important;
            background-color: #ffffff !important;
        }
        [data-testid="stSidebar"] [data-baseweb="select"] span,
        [data-testid="stSidebar"] [data-baseweb="tag"] span {
            color: #0f172a !important;
        }
        [data-testid="stSidebar"] button {
            color: #0d2647 !important;
            background-color: #e6eef8 !important;
            border: 1px solid #cbd5e1 !important;
            font-weight: 600 !important;
        }
        .top-tagline-bar {
            background: #ffffff;
            border: 1px solid #d7e2f0;
            border-radius: 10px;
            padding: 10px 18px;
            margin-bottom: 14px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 1px 4px rgba(13, 38, 71, 0.04);
        }
        .tagline-italic {
            font-style: italic;
            color: #334155;
            font-size: 0.95rem;
        }
        .card-box {
            background: #ffffff;
            border: 1px solid #d7e2f0;
            border-radius: 12px;
            padding: 14px 16px;
            margin-bottom: 12px;
            box-shadow: 0 2px 6px rgba(13, 38, 71, 0.04);
        }
        .card-hdr {
            font-size: 0.98rem;
            font-weight: 700;
            color: #0d2647;
            margin-bottom: 10px;
        }
        .kpi-mini {
            background: #f8fbff;
            border: 1px solid #dce6f2;
            border-radius: 10px;
            padding: 10px 12px;
            margin-bottom: 8px;
        }
        .kpi-lbl {
            font-size: 0.78rem;
            color: #475569;
            font-weight: 600;
            white-space: nowrap;
        }
        .kpi-val {
            font-size: 1.05rem;
            font-weight: 700;
            color: #0d2647;
            margin-top: 2px;
        }
        .badge-soft {
            display: inline-block;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            background: #e0f2fe;
            color: #0369a1;
        }
        .badge-warn {
            display: inline-block;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            background: #fef3c7;
            color: #92400e;
        }
        .badge-high {
            display: inline-block;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            background: #fee2e2;
            color: #991b1b;
        }
        [data-baseweb="tag"] {
            background-color: #1e40af !important;
            color: #ffffff !important;
        }
        [data-baseweb="tag"] span {
            color: #ffffff !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

PROJECTS_DIR = "riskova_projects"
os.makedirs(PROJECTS_DIR, exist_ok=True)

DEFAULT_GOV_TAXES = [
    "Pajak Hotel",
    "Pajak Restoran",
    "Pajak Hiburan",
    "Parkir",
    "Reklame",
    "PBB-P2",
    "BPHTB",
]
DEFAULT_PRIVATE_TAXES = [
    "PPh Badan",
    "PPN",
    "PPh 21",
    "PPh 22",
    "PPh 23",
    "PPh Final",
    "PBB",
]
SIDEBAR_MENUS = [
    "Beranda",
    "Chat AI",
    "Analisis Risiko",
    "Analisis Pajak",
    "Analisis Keuangan",
    "Data & Grafik",
    "Laporan",
    "Pengaturan",
]


def slugify_id(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip().lower()).strip("_")
    return cleaned or "riskova_project"


def default_project(proj_id: str, proj_name: str) -> dict:
    return {
        "id": proj_id,
        "name": proj_name,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "active_menu": "Beranda",
        "sector": "Pemerintah Daerah",
        "entity_name": "",
        "selected_taxes": ["Pajak Hotel", "Pajak Restoran", "Pajak Hiburan"],
        "custom_tax_pool": [],
        "start_year": 2022,
        "end_year": 2024,
        "dpp_amount": 0.0,
        "realized_tax": 0.0,
        "target_tax": 0.0,
        "tax_rows": [
            {"jenis": "Pajak Hotel", "golongan_atau_dasar": "", "tarif": 0.0},
            {"jenis": "Pajak Restoran", "golongan_atau_dasar": "", "tarif": 0.0},
            {"jenis": "Pajak Hiburan", "golongan_atau_dasar": "", "tarif": 0.0},
        ],
        "rule_source": "",
        "rule_effective_date": "",
        "doc_name": "",
        "doc_ext": "",
        "doc_confirmed": True,
        "doc_summary": "",
        "doc_warnings": [],
        "chart_df_records": [],
        "messages": [
            {
                "role": "assistant",
                "content": (
                    "Halo! Saya **RISKOVA AI**. Silakan atur sektor, nama daerah/perusahaan, "
                    "periode, dan tarif di **Pengaturan Analisis** (panel kanan), unggah data jika ada, "
                    "lalu ajukan pertanyaan. Jika data atau aturan belum tersedia, saya akan menyampaikannya apa adanya."
                ),
            }
        ],
    }


def list_projects() -> list[dict]:
    result = []
    for fname in sorted(os.listdir(PROJECTS_DIR)):
        if fname.endswith(".json"):
            fpath = os.path.join(PROJECTS_DIR, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                result.append({
                    "id": data.get("id", fname[:-5]),
                    "name": data.get("name", fname[:-5]),
                    "updated_at": data.get("updated_at", "-"),
                })
            except Exception:
                continue
    return result


def load_project(proj_id: str, fallback_name: str = "Project Utama") -> dict:
    fpath = os.path.join(PROJECTS_DIR, f"{proj_id}.json")
    if os.path.exists(fpath):
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                raw = json.load(f)
            base = default_project(proj_id, raw.get("name", fallback_name))
            base.update(raw)
            return base
        except Exception:
            pass
    proj = default_project(proj_id, fallback_name)
    save_project(proj)
    return proj


def save_project(proj: dict) -> None:
    proj["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    fpath = os.path.join(PROJECTS_DIR, f"{proj['id']}.json")
    with open(fpath, "w", encoding="utf-8") as f:
        json.dump(proj, f, ensure_ascii=False, indent=2)


def get_groq_api_key() -> str:
    try:
        if "GROQ_API_KEY" in st.secrets and st.secrets["GROQ_API_KEY"]:
            return str(st.secrets["GROQ_API_KEY"]).strip()
    except Exception:
        pass
    return os.environ.get("GROQ_API_KEY", "").strip()


def clean_num_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    s = (
        series.astype(str)
        .str.replace("Rp", "", regex=False)
        .str.replace("rp", "", regex=False)
        .str.replace(" ", "", regex=False)
    )
    both_sep = s.str.contains(r"\.") & s.str.contains(",")
    s = s.where(~both_sep, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    dot_thousands = (~both_sep) & s.str.match(r"^-?\d{1,3}(\.\d{3})+$")
    s = s.where(~dot_thousands, s.str.replace(".", "", regex=False))
    s = s.str.replace(",", "", regex=False)
    return pd.to_numeric(s, errors="coerce")


def extract_numbers(text: str) -> list[float]:
    out = []
    for m in re.findall(r"(?:Rp\s*)?-?\d[\d.,]{2,}", text):
        raw = re.sub(r"(?i)^rp\s*", "", m).strip()
        if "." in raw and "," in raw:
            raw = raw.replace(".", "").replace(",", ".")
        elif re.match(r"^-?\d{1,3}(\.\d{3})+$", raw):
            raw = raw.replace(".", "")
        else:
            raw = raw.replace(",", "")
        try:
            val = float(raw)
            if abs(val) >= 100:
                out.append(val)
        except ValueError:
            continue
    return out


def parse_uploaded_file(uploaded_file, start_year: int, end_year: int) -> dict:
    name = uploaded_file.name
    ext = os.path.splitext(name)[1].lower()
    warnings = []
    chart_records = []
    estimated_total = None
    needs_confirmation = ext in [".docx", ".pdf"]
    summary_lines = [f"Nama file: {name}"]

    if ext in [".xlsx", ".xls", ".csv"]:
        df = pd.read_csv(uploaded_file) if ext == ".csv" else pd.read_excel(uploaded_file)
        summary_lines.append(f"Baris: {len(df)}, Kolom: {', '.join(map(str, df.columns[:10]))}")

        if df.duplicated().sum() > 0:
            warnings.append(f"Terdapat {int(df.duplicated().sum())} baris duplikat persis.")

        null_cols = [f"{c} ({int(n)} kosong)" for c, n in df.isna().sum().items() if n > 0]
        if null_cols:
            warnings.append("Nilai kosong pada: " + ", ".join(null_cols[:5]) + ".")

        year_col = next((c for c in df.columns if "tahun" in str(c).lower() or "year" in str(c).lower()), None)
        if year_col is not None:
            yrs = pd.to_numeric(df[year_col], errors="coerce").dropna().astype(int).unique().tolist()
            expected_yrs = list(range(min(start_year, end_year), max(start_year, end_year) + 1))
            missing_yrs = [y for y in expected_yrs if y not in yrs]
            if missing_yrs:
                warnings.append(f"Data tahun {', '.join(map(str, missing_yrs))} belum ada di file.")

        num_cols = []
        for col in df.columns:
            s_num = clean_num_series(df[col])
            if s_num.notna().mean() >= 0.4 and s_num.notna().sum() > 0:
                df[col] = s_num
                num_cols.append(col)

        if num_cols:
            main_col = num_cols[0]
            for col in num_cols:
                if any(k in str(col).lower() for k in ["realisasi", "nilai", "nominal", "jumlah", "total", "dpp", "pendapatan", "omzet"]):
                    main_col = col
                    break

            if (df[main_col] < 0).sum() > 0:
                warnings.append(f"Ada {int((df[main_col] < 0).sum())} angka negatif pada kolom '{main_col}'.")

            estimated_total = max(0.0, float(df[main_col].sum(skipna=True)))
            summary_lines.append(f"Kolom '{main_col}' -> Total: Rp {estimated_total:,.2f}")

            label_col = year_col if year_col else next((c for c in df.columns if c != main_col and df[c].dtype == object), None)
            for idx, row in df.head(25).iterrows():
                lbl = str(row[label_col])[:25] if label_col else f"Item {idx + 1}"
                val = float(row[main_col]) if pd.notna(row[main_col]) else 0.0
                chart_records.append({"label": lbl if lbl.strip() else f"Item {idx + 1}", "value": val})
        else:
            warnings.append("Tidak ada kolom numerik yang jelas untuk dihitung otomatis.")

        summary_lines.append("Cuplikan:\n" + df.head(8).to_string(index=False))

    elif ext == ".docx":
        doc = docx.Document(uploaded_file)
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for tbl in doc.tables:
            for r in tbl.rows:
                parts.append(" | ".join(c.text.strip().replace("\n", " ") for c in r.cells))
        full_txt = "\n".join(parts)
        nums = extract_numbers(full_txt)
        if nums:
            estimated_total = sum(nums)
            summary_lines.append(f"Terbaca {len(nums)} angka di Word, jumlah kasar: Rp {estimated_total:,.2f}")
        else:
            warnings.append("Tidak ditemukan angka nominal yang jelas di dokumen Word.")
        warnings.append("Dokumen Word perlu dikonfirmasi pengguna sebelum angka dipakai sebagai dasar hitung.")
        summary_lines.append("Ringkasan teks:\n" + full_txt[:1500])

    elif ext == ".pdf":
        reader = PdfReader(uploaded_file)
        pages = []
        for i, p in enumerate(reader.pages[:15]):
            t = (p.extract_text() or "").strip()
            if t:
                pages.append(f"[Hal {i + 1}] {t}")
        full_txt = "\n".join(pages)
        if not full_txt.strip():
            warnings.append("Teks PDF tidak terbaca (kemungkinan hasil scan gambar).")
        else:
            nums = extract_numbers(full_txt)
            if nums:
                estimated_total = sum(nums)
                summary_lines.append(f"Terbaca {len(nums)} angka di PDF, jumlah kasar: Rp {estimated_total:,.2f}")
            else:
                warnings.append("Tidak ditemukan angka nominal yang jelas di teks PDF.")
        warnings.append("Dokumen PDF perlu dikonfirmasi pengguna sebelum angka dipakai sebagai dasar hitung.")
        summary_lines.append("Ringkasan teks:\n" + full_txt[:1500])

    else:
        warnings.append(f"Format '{ext}' belum didukung.")

    return {
        "name": name,
        "ext": ext,
        "needs_confirmation": needs_confirmation,
        "confirmed": not needs_confirmation,
        "summary": "\n".join(summary_lines),
        "warnings": warnings,
        "chart_records": chart_records,
        "estimated_total": estimated_total,
    }


def compute_metrics(proj: dict) -> dict:
    rows = proj.get("tax_rows", [])
    dpp = float(proj.get("dpp_amount", 0.0))
    realized = float(proj.get("realized_tax", 0.0))
    target = float(proj.get("target_tax", 0.0))

    calc_rows = []
    total_tax = 0.0
    for r in rows:
        rate = float(r.get("tarif", 0.0))
        pajak = dpp * (rate / 100.0)
        total_tax += pajak
        calc_rows.append({
            "Jenis Pajak": r.get("jenis", "-"),
            "Golongan / Dasar": r.get("golongan_atau_dasar") or "-",
            "Tarif (%)": round(rate, 2),
            "Pajak Terhitung (Rp)": round(pajak, 2),
        })

    selisih = realized - total_tax
    capaian_pct = (realized / target * 100.0) if target > 0 else None

    score = 15
    reasons = []
    if not str(proj.get("entity_name", "")).strip():
        score += 10
        reasons.append("Nama daerah/perusahaan belum diisi.")
    if not str(proj.get("rule_source", "")).strip() or not str(proj.get("rule_effective_date", "")).strip():
        score += 15
        reasons.append("Sumber aturan/Perda atau tanggal berlaku belum diisi.")
    if all(float(r.get("tarif", 0.0)) <= 0 for r in rows):
        score += 10
        reasons.append("Tarif pajak belum diisi atau masih 0%.")
    if proj.get("doc_ext") in [".docx", ".pdf"] and not proj.get("doc_confirmed", False):
        score += 15
        reasons.append("Angka dari Word/PDF belum dikonfirmasi.")
    if not proj.get("doc_name") and dpp <= 0 and realized <= 0:
        score += 15
        reasons.append("Belum ada data dokumen maupun nominal DPP/realisasi.")

    for w in proj.get("doc_warnings", []):
        if "belum dikonfirmasi" not in w.lower():
            score += 10
            reasons.append(w)

    if realized > 0 and total_tax > 0 and abs(selisih) / max(total_tax, 1.0) > 0.10:
        score += 15
        reasons.append(f"Selisih realisasi terhadap pajak terhitung > 10% (Rp {selisih:,.0f}).")

    score = max(0, min(100, score))
    level = "Tinggi" if score >= 70 else ("Sedang" if score >= 40 else "Rendah")

    return {
        "total_tax": total_tax,
        "calc_rows": calc_rows,
        "selisih": selisih,
        "capaian_pct": capaian_pct,
        "risk_score": score,
        "risk_level": level,
        "risk_reasons": reasons,
    }


def render_gauge_svg(score: int, level: str) -> str:
    pct = max(0, min(100, score))
    color = "#dc2626" if level == "Tinggi" else ("#d97706" if level == "Sedang" else "#059669")
    return f"""
    <div style="text-align:center; padding:4px 0;">
        <div style="font-size:1.6rem; font-weight:800; color:{color};">{score}/100</div>
        <div style="font-size:0.85rem; font-weight:700; color:#334155; margin-bottom:8px;">Tingkat Risiko: {level}</div>
        <div style="width:100%; height:10px; background:#e2e8f0; border-radius:999px; overflow:hidden;">
            <div style="width:{pct}%; height:100%; background:{color};"></div>
        </div>
    </div>
    """


def ask_ai(api_key: str, proj: dict, metrics: dict, question: str) -> str:
    client = Groq(api_key=api_key)
    period_span = max(1, int(proj.get("end_year", 2024)) - int(proj.get("start_year", 2022)) + 1)
    tax_detail = ", ".join(
        f"{r.get('jenis')} ({r.get('golongan_atau_dasar') or 'tanpa golongan/dasar'}, {r.get('tarif', 0)}%)"
        for r in proj.get("tax_rows", [])
    ) or "Belum ada"

    sys_prompt = f"""Anda adalah **RISKOVA AI**, asisten analitik keuangan, pajak, dan risiko.

ATURAN WAJIB:
1. Gunakan angka perhitungan dari sistem Python secara konsisten dan jangan mengarang angka baru.
2. Jika data, dokumen, atau aturan spesifik belum tersedia atau belum diisi oleh pengguna, katakan terus terang bahwa informasi/data tersebut belum tersedia—JANGAN mengarang dan jangan menyimpulkan fraud tanpa bukti.
3. Cantumkan asumsi atau keterbatasan data bila relevan.

KONTEKS AKTIF:
- Project: {proj.get("name")}
- Sektor: {proj.get("sector")}
- Nama Daerah / Perusahaan: {proj.get("entity_name") or "Belum diisi"}
- Periode: {proj.get("start_year")} s.d. {proj.get("end_year")} ({period_span} tahun)
- Jenis & Tarif Pajak: {tax_detail}
- Sumber Aturan & Tanggal Berlaku: {proj.get("rule_source") or "Belum diisi"} | {proj.get("rule_effective_date") or "Belum diisi"}
- DPP / Dasar Pengenaan: Rp {float(proj.get("dpp_amount", 0.0)):,.2f}
- Pajak Terhitung Sistem: Rp {metrics["total_tax"]:,.2f}
- Realisasi Pajak: Rp {float(proj.get("realized_tax", 0.0)):,.2f}
- Target Pajak: Rp {float(proj.get("target_tax", 0.0)):,.2f}
- Selisih (Realisasi - Terhitung): Rp {metrics["selisih"]:,.2f}
- Skor & Tingkat Risiko: {metrics["risk_score"]}/100 ({metrics["risk_level"]})
- Faktor Risiko: {"; ".join(metrics["risk_reasons"]) or "Tidak ada"}
- Ringkasan Dokumen:
{(proj.get("doc_summary") or "Belum ada dokumen terunggah.")[:2000]}
"""

    history = [
        {"role": m["role"], "content": m["content"]}
        for m in proj.get("messages", [])[-8:]
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]

    candidate_models = [
        "llama-3.1-8b-instant",
        "gemma2-9b-it",
        "llama3-8b-8192",
        "llama-3.3-70b-versatile",
    ]
    last_err = None
    for m_name in candidate_models:
        try:
            resp = client.chat.completions.create(
                model=m_name,
                messages=[{"role": "system", "content": sys_prompt}] + history + [{"role": "user", "content": question}],
                temperature=0.2,
                max_tokens=1500,
            )
            return resp.choices[0].message.content or "Tidak ada respons teks."
        except Exception as e:
            last_err = e
            continue
    raise last_err if last_err else RuntimeError("Semua model tidak dapat diakses.")


# ==========================================
# INISIALISASI PROJECT
# ==========================================
saved_projects = list_projects()
if "riskova_active_id" not in st.session_state:
    st.session_state.riskova_active_id = (
        saved_projects[0]["id"] if saved_projects else load_project("riskova_utama", "Project Utama")["id"]
    )

proj = load_project(st.session_state.riskova_active_id)
api_key = get_groq_api_key()

# ==========================================
# SIDEBAR KIRI: BRANDING, NAVIGASI & PROJECT
# ==========================================
with st.sidebar:
    st.markdown("## 🛡️ RISKOVA AI")
    st.caption("Risk & Tax Analytics • Analyze • Monitor • Plan")

    curr_menu = proj.get("active_menu", "Beranda")
    chosen_menu = st.radio(
        "Menu",
        options=SIDEBAR_MENUS,
        index=SIDEBAR_MENUS.index(curr_menu) if curr_menu in SIDEBAR_MENUS else 0,
    )
    if chosen_menu != proj.get("active_menu"):
        proj["active_menu"] = chosen_menu
        save_project(proj)

    st.divider()
    st.caption("Project Tersimpan")
    saved_projects = list_projects()
    proj_map = {p["id"]: f"{p['name']}" for p in saved_projects}
    if proj["id"] not in proj_map:
        proj_map[proj["id"]] = proj["name"]

    chosen_id = st.selectbox(
        "Pilih Project",
        options=list(proj_map.keys()),
        index=list(proj_map.keys()).index(proj["id"]),
        format_func=lambda k: proj_map[k],
        label_visibility="collapsed",
    )
    if chosen_id != proj["id"]:
        st.session_state.riskova_active_id = chosen_id
        st.rerun()

    new_p_name = st.text_input("Nama Project Baru", placeholder="Contoh: Pemda / PT X")
    if st.button("Buat Project Baru", use_container_width=True):
        if new_p_name.strip():
            base = slugify_id(new_p_name)
            cid = base
            idx = 2
            while os.path.exists(os.path.join(PROJECTS_DIR, f"{cid}.json")):
                cid = f"{base}_{idx}"
                idx += 1
            created = default_project(cid, new_p_name.strip())
            save_project(created)
            st.session_state.riskova_active_id = cid
            st.rerun()

    st.divider()
    if api_key:
        st.caption("Status AI: Groq Terhubung")
    else:
        st.caption("Status AI: GROQ_API_KEY belum ada")


# ==========================================
# TOP BAR TAGLINE
# ==========================================
badge_cls = "badge-high" if compute_metrics(proj)["risk_level"] == "Tinggi" else (
    "badge-warn" if compute_metrics(proj)["risk_level"] == "Sedang" else "badge-soft"
)
metrics = compute_metrics(proj)

st.markdown(
    f"""
    <div class="top-tagline-bar">
        <div class="tagline-italic">“Data yang tepat, keputusan yang lebih baik”</div>
        <div>
            <span class="badge-soft">{proj.get("sector")}</span>
            <span class="{badge_cls}" style="margin-left:6px;">Risiko: {metrics["risk_level"]} ({metrics["risk_score"]})</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==========================================
# 3 KOLOM: KARTU VISUAL | CHAT AI & TABEL | PENGATURAN & KESIMPULAN
# ==========================================
col_vis, col_chat, col_cfg = st.columns([1.0, 1.35, 1.05], gap="medium")

# --- KOLOM 1: ANALISIS RISIKO & ANALISIS PAJAK ---
with col_vis:
    st.markdown('<div class="card-box"><div class="card-hdr">🛡️ Analisis Risiko</div>', unsafe_allow_html=True)
    st.markdown(render_gauge_svg(metrics["risk_score"], metrics["risk_level"]), unsafe_allow_html=True)
    if metrics["risk_reasons"]:
        st.caption("Catatan / Faktor Risiko:")
        for r_txt in metrics["risk_reasons"]:
            st.markdown(f"- {r_txt}")
    else:
        st.caption("Belum ada catatan risiko tambahan.")
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="card-box"><div class="card-hdr">🏛️ Analisis Pajak & Angka</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="kpi-mini"><div class="kpi-lbl">Pajak Terhitung</div><div class="kpi-val">Rp {metrics["total_tax"]:,.0f}</div></div>
        <div class="kpi-mini"><div class="kpi-lbl">Realisasi Pajak</div><div class="kpi-val">Rp {float(proj.get("realized_tax", 0.0)):,.0f}</div></div>
        <div class="kpi-mini"><div class="kpi-lbl">Selisih (Realisasi - Hitung)</div><div class="kpi-val">Rp {metrics["selisih"]:,.0f}</div></div>
        """,
        unsafe_allow_html=True,
    )
    if metrics["calc_rows"]:
        st.dataframe(pd.DataFrame(metrics["calc_rows"]), use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)

# --- KOLOM 2: CHAT AI, GRAFIK & CATATAN DATA ---
with col_chat:
    for w in proj.get("doc_warnings", []):
        st.info(f"Catatan data: {w}")

    if proj.get("chart_df_records"):
        st.markdown('<div class="card-box"><div class="card-hdr">📈 Grafik Data Terunggah</div>', unsafe_allow_html=True)
        c_df = pd.DataFrame(proj["chart_df_records"])
        st.bar_chart(c_df.set_index("label")["value"], height=180)
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="card-box"><div class="card-hdr">💬 Chat AI — RISKOVA</div>', unsafe_allow_html=True)
    for msg in proj.get("messages", []):
        with st.chat_message(msg.get("role", "assistant")):
            st.markdown(msg.get("content", ""))

    user_q = st.chat_input("Tanyakan analisis apa saja...")
    if user_q is not None and user_q.strip():
        if not api_key:
            st.error("GROQ_API_KEY belum tersedia di Secrets.")
        else:
            proj["messages"].append({"role": "user", "content": user_q.strip()})
            with st.chat_message("user"):
                st.markdown(user_q.strip())

            with st.chat_message("assistant"):
                with st.spinner("Menganalisis..."):
                    try:
                        reply = ask_ai(api_key, proj, metrics, user_q.strip())
                    except Exception as e:
                        reply = f"Maaf, terjadi kendala saat menghubungi AI: `{e}`"
                st.markdown(reply)

            proj["messages"].append({"role": "assistant", "content": reply})
            save_project(proj)
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

# --- KOLOM 3: PENGATURAN ANALISIS, UNGGAH FILE & KESIMPULAN ---
with col_cfg:
    st.markdown('<div class="card-box"><div class="card-hdr">⚙️ Pengaturan Analisis</div>', unsafe_allow_html=True)

    sector_opts = ["Pemerintah Daerah", "Swasta"]
    curr_sector = proj.get("sector", "Pemerintah Daerah")
    sector = st.selectbox("1. Pilih Sektor", options=sector_opts, index=sector_opts.index(curr_sector))

    if sector == "Pemerintah Daerah":
        ent_lbl = "2. Nama Daerah (ketik sendiri)"
        ent_ph = "Contoh: Kabupaten Bengkalis"
        pool_base = DEFAULT_GOV_TAXES
        col2_hdr = "Golongan"
        rule_ph = "Contoh: Perda No. ... / UU HKPD"
    else:
        ent_lbl = "2. Nama Perusahaan (ketik sendiri)"
        ent_ph = "Contoh: PT Maju Jaya"
        pool_base = DEFAULT_PRIVATE_TAXES
        col2_hdr = "Dasar Pengenaan"
        rule_ph = "Contoh: UU HPP / PP / PMK"

    entity_name = st.text_input(ent_lbl, value=proj.get("entity_name", ""), placeholder=ent_ph)

    all_taxes = list(dict.fromkeys(pool_base + proj.get("custom_tax_pool", []) + proj.get("selected_taxes", [])))
    selected_taxes = st.multiselect(
        "3. Jenis Pajak",
        options=all_taxes,
        default=[t for t in proj.get("selected_taxes", []) if t in all_taxes],
    )

    add_c1, add_c2 = st.columns([2, 1])
    new_tax_txt = add_c1.text_input("Tambah pajak", placeholder="Ketik pajak baru", label_visibility="collapsed")
    if add_c2.button("Tambah", use_container_width=True) and new_tax_txt.strip():
        t_clean = new_tax_txt.strip()
        if t_clean not in proj["custom_tax_pool"]:
            proj["custom_tax_pool"].append(t_clean)
        if t_clean not in selected_taxes:
            selected_taxes.append(t_clean)
        proj["selected_taxes"] = selected_taxes
        save_project(proj)
        st.rerun()

    y_c1, y_c2 = st.columns(2)
    start_year = y_c1.number_input("4. Tahun Awal", min_value=2000, max_value=2035, value=int(proj.get("start_year", 2022)), step=1)
    end_year = y_c2.number_input("Tahun Akhir", min_value=2000, max_value=2035, value=int(proj.get("end_year", 2024)), step=1)
    if end_year < start_year:
        st.warning("Tahun akhir tidak boleh lebih kecil dari tahun awal.")

    existing_map = {r.get("jenis"): r for r in proj.get("tax_rows", [])}
    rows_editor = []
    for t_name in (selected_taxes or ["Pajak Umum"]):
        old = existing_map.get(t_name, {})
        rows_editor.append({
            "jenis": t_name,
            "golongan_atau_dasar": old.get("golongan_atau_dasar", ""),
            "tarif": float(old.get("tarif", 0.0)),
        })

    st.caption("5. Tarif & golongan/dasar (diisi dari aturan):")
    edited_df = st.data_editor(
        pd.DataFrame(rows_editor),
        column_config={
            "jenis": st.column_config.TextColumn("Pajak", disabled=True),
            "golongan_atau_dasar": st.column_config.TextColumn(col2_hdr),
            "tarif": st.column_config.NumberColumn("Tarif (%)", min_value=0.0, max_value=100.0, step=0.25),
        },
        use_container_width=True,
        hide_index=True,
        key="main_tax_editor",
    )

    rule_source = st.text_input("Sumber Aturan / Perda", value=proj.get("rule_source", ""), placeholder=rule_ph)
    rule_effective_date = st.text_input("Tanggal Berlaku", value=proj.get("rule_effective_date", ""), placeholder="Contoh: 2024-01-01")

    dpp_amount = st.number_input("DPP / Dasar Pengenaan (Rp)", min_value=0.0, value=float(proj.get("dpp_amount", 0.0)), step=100000.0)
    realized_tax = st.number_input("Realisasi Pajak (Rp)", min_value=0.0, value=float(proj.get("realized_tax", 0.0)), step=100000.0)
    target_tax = st.number_input("Target Pajak / Anggaran (Rp)", min_value=0.0, value=float(proj.get("target_tax", 0.0)), step=100000.0)

    if st.button("Analisis / Simpan", use_container_width=True, type="primary"):
        proj["sector"] = sector
        proj["entity_name"] = entity_name
        proj["selected_taxes"] = selected_taxes
        proj["start_year"] = int(start_year)
        proj["end_year"] = int(end_year)
        proj["tax_rows"] = edited_df.to_dict(orient="records")
        proj["rule_source"] = rule_source
        proj["rule_effective_date"] = rule_effective_date
        proj["dpp_amount"] = float(dpp_amount)
        proj["realized_tax"] = float(realized_tax)
        proj["target_tax"] = float(target_tax)
        save_project(proj)
        st.success("Pengaturan tersimpan.")
        st.rerun()

    st.divider()
    up_file = st.file_uploader("Unggah Excel / CSV / Word / PDF", type=["xlsx", "xls", "csv", "docx", "pdf"], key="main_uploader")
    if up_file is not None and up_file.name != proj.get("doc_name"):
        parsed = parse_uploaded_file(up_file, int(start_year), int(end_year))
        proj["doc_name"] = parsed["name"]
        proj["doc_ext"] = parsed["ext"]
        proj["doc_confirmed"] = parsed["confirmed"]
        proj["doc_summary"] = parsed["summary"]
        proj["doc_warnings"] = parsed["warnings"]
        proj["chart_df_records"] = parsed["chart_records"]
        if parsed["estimated_total"] is not None and float(proj.get("dpp_amount", 0.0)) == 0.0:
            proj["dpp_amount"] = round(parsed["estimated_total"], 2)
        save_project(proj)
        st.rerun()

    if proj.get("doc_name"):
        st.caption(f"File: **{proj['doc_name']}**")
        if proj.get("doc_ext") in [".docx", ".pdf"] and not proj.get("doc_confirmed", False):
            st.warning("Angka dari Word/PDF belum dikonfirmasi.")
            if st.button("Konfirmasi Angka Dokumen", use_container_width=True):
                proj["doc_confirmed"] = True
                save_project(proj)
                st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="card-box"><div class="card-hdr">✅ Kesimpulan Umum</div>', unsafe_allow_html=True)
    ent_txt = proj.get("entity_name") or "Entitas belum diisi"
    st.write(
        f"**{ent_txt}** ({proj.get('sector')}, periode {proj.get('start_year')}–{proj.get('end_year')}) "
        f"saat ini memiliki tingkat risiko **{metrics['risk_level']} ({metrics['risk_score']}/100)** "
        f"dengan pajak terhitung sistem sebesar **Rp {metrics['total_tax']:,.0f}**."
    )
    st.caption("Catatan: Hasil analisis bersifat alat bantu; data/aturan yang belum tersedia tidak dikarang oleh AI.")
    st.markdown("</div>", unsafe_allow_html=True)
