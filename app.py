import json
import os
import re
from datetime import datetime

import docx
from groq import Groq
import pandas as pd
from pypdf import PdfReader
import streamlit as st

# ==========================================
# KONFIGURASI HALAMAN & GAYA VISUAL DASHBOARD
# ==========================================
st.set_page_config(
    page_title="RISKOVA AI",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .stApp {
            background-color: #f4f7fb;
            color: #132238;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0d2342 0%, #163663 100%);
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
            color: #0d2342 !important;
            background-color: #e2e8f0 !important;
            border: none !important;
            font-weight: 600 !important;
        }
        .riskova-header {
            background: #ffffff;
            border: 1px solid #dbe4f0;
            border-left: 6px solid #163663;
            border-radius: 12px;
            padding: 16px 22px;
            margin-bottom: 16px;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }
        .riskova-title {
            font-size: 1.5rem;
            font-weight: 700;
            color: #0d2342;
            margin: 0;
        }
        .riskova-sub {
            font-size: 0.9rem;
            color: #475569;
            margin: 4px 0 0 0;
        }
        .riskova-card {
            background: #ffffff;
            border: 1px solid #dbe4f0;
            border-radius: 12px;
            padding: 16px 18px;
            margin-bottom: 14px;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }
        .riskova-card-title {
            font-size: 1rem;
            font-weight: 700;
            color: #0d2342;
            margin-bottom: 8px;
        }
        [data-testid="stMetric"] {
            background-color: #ffffff;
            border: 1px solid #dbe4f0;
            border-radius: 12px;
            padding: 12px 16px;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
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


def slugify_id(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip().lower()).strip("_")
    return cleaned or "riskova_project"


def default_project(proj_id: str, proj_name: str) -> dict:
    return {
        "id": proj_id,
        "name": proj_name,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "active_menu": "Beranda & Chat AI",
        "sector": "Pemerintah Daerah",
        "entity_name": "",
        "sub_sector": "Keuangan Daerah / Sektor Publik",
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
                    f"Selamat datang di **RISKOVA AI** (Project: **{proj_name}**). "
                    "Pilih sektor dan isi parameter analisis di sebelah kanan, unggah data jika ada, "
                    "lalu ajukan pertanyaan di chat ini. Jika data atau aturan belum tersedia, "
                    "saya akan menyampaikannya secara jujur."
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
        summary_lines.append(f"Jumlah baris: {len(df)}, kolom: {', '.join(map(str, df.columns[:10]))}")

        if df.duplicated().sum() > 0:
            warnings.append(f"Ditemukan {int(df.duplicated().sum())} baris duplikat persis.")

        null_cols = [f"{c} ({int(n)} kosong)" for c, n in df.isna().sum().items() if n > 0]
        if null_cols:
            warnings.append("Nilai kosong terdeteksi pada: " + ", ".join(null_cols[:5]) + ".")

        year_col = next((c for c in df.columns if "tahun" in str(c).lower() or "year" in str(c).lower()), None)
        if year_col is not None:
            yrs = pd.to_numeric(df[year_col], errors="coerce").dropna().astype(int).unique().tolist()
            expected_yrs = list(range(min(start_year, end_year), max(start_year, end_year) + 1))
            missing_yrs = [y for y in expected_yrs if y not in yrs]
            if missing_yrs:
                warnings.append(f"Data periode {', '.join(map(str, missing_yrs))} belum ada di file.")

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
                warnings.append(f"Ada {int((df[main_col] < 0).sum())} nilai negatif pada kolom '{main_col}'.")

            estimated_total = max(0.0, float(df[main_col].sum(skipna=True)))
            summary_lines.append(f"Kolom utama '{main_col}' -> Total: Rp {estimated_total:,.2f}")

            label_col = year_col if year_col else next((c for c in df.columns if c != main_col and df[c].dtype == object), None)
            for idx, row in df.head(25).iterrows():
                lbl = str(row[label_col])[:28] if label_col else f"Baris {idx + 1}"
                val = float(row[main_col]) if pd.notna(row[main_col]) else 0.0
                chart_records.append({"label": lbl if lbl.strip() else f"Baris {idx + 1}", "value": val})
        else:
            warnings.append("Tidak ditemukan kolom numerik yang jelas untuk dihitung otomatis.")

        summary_lines.append("Cuplikan data:\n" + df.head(8).to_string(index=False))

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
            summary_lines.append(f"Angka terdeteksi di Word ({len(nums)} angka), total kasar: Rp {estimated_total:,.2f}")
            for i, v in enumerate(nums[:20]):
                chart_records.append({"label": f"Angka {i + 1}", "value": v})
        else:
            warnings.append("Tidak ada angka nominal jelas yang terbaca dari dokumen Word.")
        warnings.append("File Word perlu dikonfirmasi pengguna sebelum angka dipakai sebagai dasar perhitungan resmi.")
        summary_lines.append("Isi ringkas:\n" + full_txt[:1600])

    elif ext == ".pdf":
        reader = PdfReader(uploaded_file)
        pages = []
        for i, p in enumerate(reader.pages[:15]):
            t = (p.extract_text() or "").strip()
            if t:
                pages.append(f"[Hal {i + 1}] {t}")
        full_txt = "\n".join(pages)
        if not full_txt.strip():
            warnings.append("PDF tidak memiliki teks yang bisa diekstrak (kemungkinan hasil scan).")
        else:
            nums = extract_numbers(full_txt)
            if nums:
                estimated_total = sum(nums)
                summary_lines.append(f"Angka terdeteksi di PDF ({len(nums)} angka), total kasar: Rp {estimated_total:,.2f}")
                for i, v in enumerate(nums[:20]):
                    chart_records.append({"label": f"Angka {i + 1}", "value": v})
            else:
                warnings.append("Tidak ada angka nominal jelas yang terbaca dari teks PDF.")
        warnings.append("File PDF perlu dikonfirmasi pengguna sebelum angka dipakai sebagai dasar perhitungan resmi.")
        summary_lines.append("Isi ringkas:\n" + full_txt[:1600])

    else:
        warnings.append(f"Ekstensi '{ext}' belum didukung.")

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


def compute_deterministic_metrics(proj: dict) -> dict:
    rows = proj.get("tax_rows", [])
    dpp = float(proj.get("dpp_amount", 0.0))
    realized = float(proj.get("realized_tax", 0.0))
    target = float(proj.get("target_tax", 0.0))

    calc_rows = []
    total_calc_tax = 0.0
    for r in rows:
        rate = float(r.get("tarif", 0.0))
        pajak_item = dpp * (rate / 100.0)
        total_calc_tax += pajak_item
        calc_rows.append({
            "Jenis Pajak": r.get("jenis", "-"),
            "Golongan / Dasar": r.get("golongan_atau_dasar") or "-",
            "Tarif (%)": round(rate, 2),
            "Estimasi Pajak (Rp)": round(pajak_item, 2),
        })

    selisih = realized - total_calc_tax
    capaian_pct = (realized / target * 100.0) if target > 0 else None

    score = 15
    reasons = []

    if not str(proj.get("entity_name", "")).strip():
        score += 10
        reasons.append("Nama daerah/perusahaan belum diisi.")
    if not str(proj.get("rule_source", "")).strip() or not str(proj.get("rule_effective_date", "")).strip():
        score += 15
        reasons.append("Sumber aturan/Perda atau tanggal berlaku belum dilengkapi.")
    if all(float(r.get("tarif", 0.0)) <= 0 for r in rows):
        score += 10
        reasons.append("Tarif pajak belum diisi atau masih 0%.")
    if proj.get("doc_ext") in [".docx", ".pdf"] and not proj.get("doc_confirmed", False):
        score += 15
        reasons.append("Angka dari file Word/PDF belum dikonfirmasi pengguna.")
    if not proj.get("doc_name") and dpp <= 0 and realized <= 0:
        score += 15
        reasons.append("Belum ada data dokumen maupun nominal DPP/realisasi yang diinput.")

    for w in proj.get("doc_warnings", []):
        if "belum dikonfirmasi" not in w.lower():
            score += 10
            reasons.append(w)

    if realized > 0 and total_calc_tax > 0 and abs(selisih) / max(total_calc_tax, 1.0) > 0.10:
        score += 15
        reasons.append(f"Selisih realisasi terhadap pajak terhitung melebihi 10% (Rp {selisih:,.0f}).")

    score = max(0, min(100, score))
    level = "Tinggi" if score >= 70 else ("Sedang" if score >= 40 else "Rendah")

    return {
        "total_calc_tax": total_calc_tax,
        "calc_rows": calc_rows,
        "selisih": selisih,
        "capaian_pct": capaian_pct,
        "risk_score": score,
        "risk_level": level,
        "risk_reasons": reasons,
    }


def ask_ai(api_key: str, proj: dict, metrics: dict, question: str) -> str:
    client = Groq(api_key=api_key)
    period_span = max(1, int(proj.get("end_year", 2024)) - int(proj.get("start_year", 2022)) + 1)

    sys_prompt = f"""Anda adalah **RISKOVA AI**, asisten analitik keuangan, pajak, dan risiko.

ATURAN WAJIB:
1. Angka perhitungan pajak, selisih, dan skor risiko sudah dihitung oleh sistem Python—gunakan angka tersebut secara konsisten dan jangan mengarang angka baru.
2. Jika informasi, dokumen, atau aturan spesifik belum tersedia atau belum diisi pengguna, katakan terus terang bahwa data/aturan tersebut belum tersedia—JANGAN mengarang dan jangan menyimpulkan fraud tanpa bukti.
3. Jelaskan dengan bahasa yang jelas, terstruktur, dan mencantumkan asumsi/keterbatasan data.

KONTEKS PROJECT:
- Nama Project: {proj.get("name")}
- Sektor: {proj.get("sector")} ({proj.get("sub_sector")})
- Nama Daerah / Perusahaan: {proj.get("entity_name") or "Belum diisi"}
- Periode: {proj.get("start_year")} s.d. {proj.get("end_year")} ({period_span} tahun)
- Sumber Aturan & Tanggal Berlaku: {proj.get("rule_source") or "Belum diisi"} | {proj.get("rule_effective_date") or "Belum diisi"}
- DPP / Dasar Pengenaan: Rp {float(proj.get("dpp_amount", 0.0)):,.2f}
- Pajak Terhitung Sistem: Rp {metrics["total_calc_tax"]:,.2f}
- Realisasi Pajak: Rp {float(proj.get("realized_tax", 0.0)):,.2f}
- Target Pajak: Rp {float(proj.get("target_tax", 0.0)):,.2f}
- Selisih (Realisasi - Terhitung): Rp {metrics["selisih"]:,.2f}
- Skor & Tingkat Risiko: {metrics["risk_score"]}/100 ({metrics["risk_level"]})
- Faktor Risiko: {"; ".join(metrics["risk_reasons"]) or "Tidak ada faktor khusus"}
- Ringkasan Dokumen:
{(proj.get("doc_summary") or "Belum ada dokumen terunggah.")[:2200]}
"""

    history = [
        {"role": m["role"], "content": m["content"]}
        for m in proj.get("messages", [])[-10:]
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]

    models = ["llama-3.1-8b-instant", "gemma2-9b-it", "llama-3.3-70b-versatile"]
    last_err = None
    for m_name in models:
        try:
            resp = client.chat.completions.create(
                model=m_name,
                messages=[{"role": "system", "content": sys_prompt}] + history + [{"role": "user", "content": question}],
                temperature=0.2,
                max_tokens=1600,
            )
            return resp.choices[0].message.content or "Tidak ada respons teks."
        except Exception as e:
            last_err = e
            continue
    raise last_err if last_err else RuntimeError("Gagal memanggil model AI.")


# ==========================================
# INISIALISASI PROJECT AKTIF
# ==========================================
saved_projects = list_projects()
if "riskova_active_id" not in st.session_state:
    st.session_state.riskova_active_id = (
        saved_projects[0]["id"] if saved_projects else load_project("riskova_utama", "Project Utama")["id"]
    )

proj = load_project(st.session_state.riskova_active_id)

# ==========================================
# SIDEBAR KIRI: BRANDING, NAVIGASI & PROJECT
# ==========================================
with st.sidebar:
    st.markdown("### 🛡️ RISKOVA AI")
    st.caption("Risk & Tax Analytics")

    api_key = get_groq_api_key()
    if api_key:
        st.success("Groq API aktif")
    else:
        st.warning("GROQ_API_KEY belum di Secrets")

    menu_items = ["Beranda & Chat AI", "Analisis Pajak & Rasio", "Analisis Risiko & Data"]
    curr_menu = proj.get("active_menu", "Beranda & Chat AI")
    chosen_menu = st.radio(
        "Navigasi",
        options=menu_items,
        index=menu_items.index(curr_menu) if curr_menu in menu_items else 0,
    )
    if chosen_menu != proj.get("active_menu"):
        proj["active_menu"] = chosen_menu
        save_project(proj)

    st.divider()
    st.markdown("**Manajemen Project**")
    saved_projects = list_projects()
    proj_map = {p["id"]: f"{p['name']} ({p['updated_at']})" for p in saved_projects}
    if proj["id"] not in proj_map:
        proj_map[proj["id"]] = f"{proj['name']} ({proj['updated_at']})"

    chosen_id = st.selectbox(
        "Project Tersimpan",
        options=list(proj_map.keys()),
        index=list(proj_map.keys()).index(proj["id"]),
        format_func=lambda k: proj_map[k],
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


# ==========================================
# HEADER ATAS
# ==========================================
st.markdown(
    f"""
    <div class="riskova-header">
        <div class="riskova-title">RISKOVA AI — {proj.get("name")}</div>
        <div class="riskova-sub">
            Data yang tepat, keputusan yang lebih baik • Sektor: <b>{proj.get("sector")}</b> •
            Entitas: <b>{proj.get("entity_name") or "Belum diisi"}</b> •
            Periode: <b>{proj.get("start_year")}–{proj.get("end_year")}</b>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==========================================
# TATA LETAK 2 KOLOM: KIRI (ANALISIS & CHAT), KANAN (PENGATURAN SEKTOR & DATA)
# ==========================================
col_main, col_cfg = st.columns([1.45, 1.0], gap="large")

with col_cfg:
    st.markdown('<div class="riskova-card"><div class="riskova-card-title">⚙️ Pengaturan Analisis & Tarif</div>', unsafe_allow_html=True)

    sector_opts = ["Pemerintah Daerah", "Swasta"]
    curr_sector = proj.get("sector", "Pemerintah Daerah")
    sector = st.selectbox("1. Pilih Sektor", options=sector_opts, index=sector_opts.index(curr_sector))

    if sector == "Pemerintah Daerah":
        sub_opts = ["Keuangan Daerah / Sektor Publik", "PAD & Pajak Daerah", "Realisasi APBD"]
        ent_label = "2. Nama Daerah (ketik sendiri)"
        ent_ph = "Contoh: Kabupaten Bengkalis"
        tax_pool_base = DEFAULT_GOV_TAXES
        col2_title = "Golongan"
        rule_ph = "Contoh: Perda No. ... / UU HKPD"
    else:
        sub_opts = ["Manufaktur & Industri", "Jasa & Perdagangan", "Korporasi Umum"]
        ent_label = "2. Nama Perusahaan (ketik sendiri)"
        ent_ph = "Contoh: PT Maju Jaya"
        tax_pool_base = DEFAULT_PRIVATE_TAXES
        col2_title = "Dasar Pengenaan"
        rule_ph = "Contoh: UU HPP / PP / PMK"

    curr_sub = proj.get("sub_sector", sub_opts[0])
    sub_sector = st.selectbox("Sub-Sektor", options=sub_opts, index=sub_opts.index(curr_sub) if curr_sub in sub_opts else 0)
    entity_name = st.text_input(ent_label, value=proj.get("entity_name", ""), placeholder=ent_ph)

    all_taxes = list(dict.fromkeys(tax_pool_base + proj.get("custom_tax_pool", []) + proj.get("selected_taxes", [])))
    selected_taxes = st.multiselect(
        "3. Jenis Pajak (pilih/hapus)",
        options=all_taxes,
        default=[t for t in proj.get("selected_taxes", []) if t in all_taxes],
    )

    c_add1, c_add2 = st.columns([2, 1])
    new_tax = c_add1.text_input("Tambah jenis pajak", placeholder="Ketik nama pajak", label_visibility="collapsed")
    if c_add2.button("Tambah", use_container_width=True) and new_tax.strip():
        t_clean = new_tax.strip()
        if t_clean not in proj["custom_tax_pool"]:
            proj["custom_tax_pool"].append(t_clean)
        if t_clean not in selected_taxes:
            selected_taxes.append(t_clean)
        proj["selected_taxes"] = selected_taxes
        save_project(proj)
        st.rerun()

    cy1, cy2 = st.columns(2)
    start_year = cy1.number_input("4. Tahun Awal", min_value=2000, max_value=2035, value=int(proj.get("start_year", 2022)), step=1)
    end_year = cy2.number_input("Tahun Akhir", min_value=2000, max_value=2035, value=int(proj.get("end_year", 2024)), step=1)
    if end_year < start_year:
        st.warning("Tahun akhir tidak boleh lebih kecil dari tahun awal.")

    existing_map = {r.get("jenis"): r for r in proj.get("tax_rows", [])}
    rows_for_editor = []
    for t_name in (selected_taxes or ["Pajak Umum"]):
        old = existing_map.get(t_name, {})
        rows_for_editor.append({
            "jenis": t_name,
            "golongan_atau_dasar": old.get("golongan_atau_dasar", ""),
            "tarif": float(old.get("tarif", 0.0)),
        })

    st.caption("5. Tarif & golongan/dasar (diisi sesuai aturan):")
    edited_tax_df = st.data_editor(
        pd.DataFrame(rows_for_editor),
        column_config={
            "jenis": st.column_config.TextColumn("Jenis Pajak", disabled=True),
            "golongan_atau_dasar": st.column_config.TextColumn(col2_title),
            "tarif": st.column_config.NumberColumn("Tarif (%)", min_value=0.0, max_value=100.0, step=0.25),
        },
        use_container_width=True,
        hide_index=True,
        key="cfg_tax_editor",
    )

    rule_source = st.text_input("Sumber Aturan / Perda", value=proj.get("rule_source", ""), placeholder=rule_ph)
    rule_effective_date = st.text_input("Tanggal Berlaku", value=proj.get("rule_effective_date", ""), placeholder="Contoh: 2024-01-01")

    dpp_amount = st.number_input("DPP / Dasar Pengenaan (Rp)", min_value=0.0, value=float(proj.get("dpp_amount", 0.0)), step=100000.0)
    realized_tax = st.number_input("Realisasi Pajak (Rp)", min_value=0.0, value=float(proj.get("realized_tax", 0.0)), step=100000.0)
    target_tax = st.number_input("Target Pajak / Anggaran (Rp)", min_value=0.0, value=float(proj.get("target_tax", 0.0)), step=100000.0)

    if st.button("Simpan & Terapkan Pengaturan", use_container_width=True, type="primary"):
        proj["sector"] = sector
        proj["sub_sector"] = sub_sector
        proj["entity_name"] = entity_name
        proj["selected_taxes"] = selected_taxes
        proj["start_year"] = int(start_year)
        proj["end_year"] = int(end_year)
        proj["tax_rows"] = edited_tax_df.to_dict(orient="records")
        proj["rule_source"] = rule_source
        proj["rule_effective_date"] = rule_effective_date
        proj["dpp_amount"] = float(dpp_amount)
        proj["realized_tax"] = float(realized_tax)
        proj["target_tax"] = float(target_tax)
        save_project(proj)
        st.success("Pengaturan tersimpan.")
        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="riskova-card"><div class="riskova-card-title">📁 Unggah Data (Excel / CSV / Word / PDF)</div>', unsafe_allow_html=True)
    up_file = st.file_uploader("Pilih file data", type=["xlsx", "xls", "csv", "docx", "pdf"], key="cfg_file_uploader")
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
        st.caption(f"File aktif: **{proj['doc_name']}**")
        if proj.get("doc_ext") in [".docx", ".pdf"] and not proj.get("doc_confirmed", False):
            st.warning("Angka dari Word/PDF belum dikonfirmasi. Harap periksa dan konfirmasi sebelum dipakai menghitung.")
            if st.button("Konfirmasi Angka Dokumen", use_container_width=True):
                proj["doc_confirmed"] = True
                save_project(proj)
                st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)


metrics = compute_deterministic_metrics(proj)

with col_main:
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Pajak Terhitung", f"Rp {metrics['total_calc_tax']:,.0f}")
    m2.metric("Realisasi Pajak", f"Rp {float(proj.get('realized_tax', 0.0)):,.0f}")
    m3.metric("Selisih", f"Rp {metrics['selisih']:,.0f}")
    m4.metric("Tingkat Risiko", f"{metrics['risk_level']} ({metrics['risk_score']}/100)")

    for w in proj.get("doc_warnings", []):
        st.info(f"Catatan data: {w}")

    st.markdown('<div class="riskova-card"><div class="riskova-card-title">📌 Ringkasan Perhitungan & Risiko</div>', unsafe_allow_html=True)
    if metrics["calc_rows"]:
        st.dataframe(pd.DataFrame(metrics["calc_rows"]), use_container_width=True, hide_index=True)

    if metrics["risk_reasons"]:
        st.markdown("**Faktor Risiko / Catatan Validasi:**")
        for r_item in metrics["risk_reasons"]:
            st.write(f"- {r_item}")
    else:
        st.caption("Belum ada catatan risiko tambahan.")

    if proj.get("chart_df_records"):
        st.markdown("**Grafik Data Terunggah:**")
        c_df = pd.DataFrame(proj["chart_df_records"])
        st.bar_chart(c_df.set_index("label")["value"], height=200)
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="riskova-card"><div class="riskova-card-title">💬 Chat AI RISKOVA</div>', unsafe_allow_html=True)
    for msg in proj.get("messages", []):
        with st.chat_message(msg.get("role", "assistant")):
            st.markdown(msg.get("content", ""))

    user_q = st.chat_input("Tanyakan analisis pajak, risiko, rasio, atau data yang sudah diunggah...")
    if user_q is not None and user_q.strip():
        if not api_key:
            st.error("GROQ_API_KEY belum tersedia di Secrets.")
        else:
            proj["messages"].append({"role": "user", "content": user_q.strip()})
            with st.chat_message("user"):
                st.markdown(user_q.strip())

            with st.chat_message("assistant"):
                with st.spinner("Menganalisis berdasarkan data & aturan yang tersedia..."):
                    try:
                        reply = ask_ai(api_key, proj, metrics, user_q.strip())
                    except Exception as e:
                        reply = f"Maaf, terjadi kendala saat menghubungi AI: `{e}`"
                st.markdown(reply)

            proj["messages"].append({"role": "assistant", "content": reply})
            save_project(proj)
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
