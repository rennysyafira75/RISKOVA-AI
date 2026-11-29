# RISKOVA AI - Dari angka ke keputusan
# Jalankan:  pip install -r requirements.txt  lalu  streamlit run app.py
# AI (opsional): isi OPENAI_API_KEY di environment atau .streamlit/secrets.toml
import os, io, json, base64, uuid, datetime as dt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="RISKOVA AI", page_icon="📊", layout="wide")

# ------------------------------------------------------------------ TAMPILAN
TEAL, DARK, SOFT, GOLD, CREAM, RED = "#0F5C57", "#0E2E2C", "#9EC5C0", "#F0B63F", "#F6F4EF", "#C0392B"
st.markdown(f"""
<style>
.stApp {{ background:{CREAM}; }}
section[data-testid="stSidebar"] {{ background:{DARK}; }}
section[data-testid="stSidebar"] * {{ color:#E8F0EE !important; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{ padding:8px 12px; border-radius:8px; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{ background:#1D4A46; font-weight:700; }}
h1,h2,h3 {{ color:{TEAL}; }}
.brand {{ color:{GOLD} !important; font-size:26px; font-weight:800; margin-bottom:0; }}
.tag {{ font-size:12px; opacity:.8; margin-top:-4px; }}
.card {{ background:#fff; border:1px solid #E4E0D6; border-radius:14px; padding:16px 18px; margin-bottom:10px; }}
.card .lbl {{ font-size:13px; color:#555; }}
.card .val {{ font-size:30px; font-weight:800; color:#1b1b1b; }}
.card .sub {{ font-size:12px; color:#666; }}
.pill {{ display:inline-block; padding:2px 10px; border-radius:999px; font-size:12px; font-weight:700; float:right; margin-top:10px; }}
.p-low {{ background:#FCE9C0; color:#8A5A00; }} .p-mid {{ background:#DDEEEB; color:{TEAL}; }}
.p-bad {{ background:#FBDADA; color:{RED}; }} .p-good {{ background:#D8F0DC; color:#1E7A35; }}
.ai {{ background:#E3EEEC; border-radius:14px; padding:16px 18px; line-height:1.6; }}
.note {{ background:#FCF0D4; border-radius:12px; padding:10px 14px; color:#7A5200; font-size:13px; }}
.warn {{ background:#FBDADA; border-radius:12px; padding:10px 14px; color:{RED}; font-size:14px; }}
</style>""", unsafe_allow_html=True)

# ------------------------------------------------------------------ UTIL
def rp(x, juta=False):
    v = x * 1_000_000 if juta else x
    return "Rp" + f"{v:,.0f}".replace(",", ".")

def pct(x, d=1):
    return f"{x:,.{d}f}%".replace(",", "X").replace(".", ",").replace("X", ".")

def num(x, d=1):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")

def pill(text, kind):
    return f'<span class="pill p-{kind}">{text}</span>'

def card(label, value, badge="", kind="mid", sub=""):
    st.markdown(f'<div class="card">{pill(badge, kind) if badge else ""}<div class="lbl">{label}</div>'
                f'<div class="val">{value}</div><div class="sub">{sub}</div></div>', unsafe_allow_html=True)

def level_risk(s):
    b = st.session_state.batas_risiko
    if s < b[0]: return "Rendah", "good"
    if s < b[1]: return "Sedang", "low"
    if s < b[2]: return "Tinggi", "bad"
    return "Kritis", "bad"

def kat_kemandirian(x):
    return ("Rendah", "low") if x < 25 else ("Sedang", "mid") if x < 50 else ("Tinggi", "good")

def kat_efektivitas(x):
    return ("Kurang", "bad") if x < 80 else ("Cukup", "mid") if x < 100 else ("Efektif", "good")

# ------------------------------------------------------------------ BACA FILE
def read_file(f):
    """Kembalikan dict: nama, jenis, teks, tabel(list df), gambar(bytes), status"""
    name = f.name.lower(); data = f.getvalue()
    out = {"nama": f.name, "jenis": "", "teks": "", "tabel": [], "gambar": None, "status": "Terbaca"}
    try:
        if name.endswith((".xlsx", ".xls")):
            out["jenis"] = "Excel"
            for sh, df in pd.read_excel(io.BytesIO(data), sheet_name=None).items():
                out["tabel"].append(df); out["teks"] += f"\n[Sheet {sh}]\n{df.to_csv(index=False)}"
        elif name.endswith(".csv"):
            out["jenis"] = "CSV"; df = pd.read_csv(io.BytesIO(data))
            out["tabel"].append(df); out["teks"] = df.to_csv(index=False)
        elif name.endswith(".pdf"):
            import pdfplumber
            out["jenis"] = "PDF"; out["status"] = "Perlu konfirmasi"
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                for p in pdf.pages[:50]:
                    out["teks"] += (p.extract_text() or "") + "\n"
                    for t in p.extract_tables():
                        if t and len(t) > 1:
                            out["tabel"].append(pd.DataFrame(t[1:], columns=[str(c) for c in t[0]]))
        elif name.endswith(".docx"):
            import docx
            out["jenis"] = "Word"; out["status"] = "Perlu konfirmasi"
            d = docx.Document(io.BytesIO(data))
            out["teks"] = "\n".join(p.text for p in d.paragraphs)
            for t in d.tables:
                rows = [[c.text for c in r.cells] for r in t.rows]
                if len(rows) > 1: out["tabel"].append(pd.DataFrame(rows[1:], columns=rows[0]))
        elif name.endswith((".png", ".jpg", ".jpeg", ".webp")):
            out["jenis"] = "Foto"; out["gambar"] = data; out["status"] = "Perlu konfirmasi"
        else:
            out["status"] = "Format tidak didukung"
    except Exception as e:
        out["status"] = f"Gagal dibaca: {e}"
    return out

def to_number(v):
    if pd.isna(v): return np.nan
    if isinstance(v, (int, float, np.number)): return float(v)
    s = str(v).replace("Rp", "").replace(" ", "").replace(".", "").replace(",", ".")
    try: return float(s)
    except: return np.nan

def find_value(tables, keys):
    """Cari baris yang labelnya memuat salah satu kata kunci, ambil angka pertama."""
    for df in tables:
        for _, r in df.iterrows():
            label = " ".join(str(x).lower() for x in r.values[:2])
            if any(k in label for k in keys):
                for x in r.values[1:]:
                    n = to_number(x)
                    if not np.isnan(n): return n
    return None

UPLOAD_TYPES = ["xlsx", "xls", "csv", "pdf", "docx", "png", "jpg", "jpeg", "webp"]

def show_preview(info):
    st.caption(f"**{info['nama']}** · {info['jenis']} · status: **{info['status']}**")
    if info["gambar"]: st.image(info["gambar"], width=320)
    for i, t in enumerate(info["tabel"][:3]): st.dataframe(t, width="stretch", key=f"pv{info['nama']}{i}")
    if info["teks"] and not info["tabel"]:
        with st.expander("Lihat teks"): st.text(info["teks"][:3000])

# ------------------------------------------------------------------ AI
SYSTEM = ("Kamu RISKOVA AI, asisten analisis keuangan, pajak daerah, risiko, dan perbandingan daerah di Indonesia. "
          "Jawab dalam Bahasa Indonesia sederhana. Struktur: Temuan, Penyebab, Solusi (dengan perkiraan dampak), Asumsi. "
          "Format angka Indonesia (Rp351.000.000.000, 18,4%). Jika data tidak ada, katakan data belum tersedia; jangan mengarang. "
          "Jangan menyimpulkan fraud tanpa bukti; tulis sebagai indikasi yang perlu ditinjau. Hasil adalah alat bantu, bukan pengganti audit.")

def api_key():
    try: k = st.secrets.get("OPENAI_API_KEY")
    except Exception: k = None
    return k or os.getenv("OPENAI_API_KEY") or st.session_state.get("api_key_input")

def ask_ai(messages, images=None):
    key = api_key()
    if not key:
        return "⚠️ AI belum aktif. Isi kunci API OpenAI di menu **Pengaturan** (atau OPENAI_API_KEY). Angka di halaman tetap dihitung sistem."
    try:
        from openai import OpenAI
        client = OpenAI(api_key=key)
        msgs = [{"role": "system", "content": SYSTEM}] + messages
        if images:
            content = [{"type": "text", "text": msgs[-1]["content"]}]
            for img in images:
                content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(img).decode()}})
            msgs[-1] = {"role": "user", "content": content}
        r = client.chat.completions.create(model=st.session_state.model, messages=msgs, temperature=0.3)
        return r.choices[0].message.content
    except Exception as e:
        return f"⚠️ AI gagal menjawab: {e}"

# ------------------------------------------------------------------ STATE
HIST_FILE = "riwayat_chat.json"
def load_hist():
    if os.path.exists(HIST_FILE):
        try: return json.load(open(HIST_FILE, encoding="utf-8"))
        except Exception: pass
    return {}
def save_hist():
    json.dump(st.session_state.chats, open(HIST_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def init():
    ss = st.session_state
    if "ready" in ss: return
    ss.ready = True
    ss.sektor = "Pemerintah Daerah"; ss.entitas = "Kabupaten Contoh"; ss.periode = (2022, 2024)
    ss.model = "gpt-4o-mini"
    ss.chats = load_hist(); ss.chat_id = None
    ss.keu = pd.DataFrame({"Tahun": [2022, 2023, 2024], "Target PAD": [420000, 405000, 381000],
                           "Realisasi PAD": [412000, 389000, 351000], "Transfer pusat": [1850000, 1880000, 1908000],
                           "Lain-lain": [140000, 142000, 145000]})
    ss.swasta = pd.DataFrame({"Tahun": [2023, 2024], "Aset lancar": [5200, 5600], "Utang lancar": [3100, 3500],
                              "Total aset": [15000, 16200], "Total utang": [8200, 9100], "Ekuitas": [6800, 7100],
                              "Penjualan": [12000, 12600], "Laba bersih": [900, 760]})
    ss.tarif = pd.DataFrame({"Jenis pajak": ["Hotel", "Restoran", "Hiburan", "Parkir"],
                             "Golongan": ["Umum", "Umum", "Bioskop / lainnya", "Umum"],
                             "Tarif (%)": [10.0, 10.0, 15.0, 10.0], "Batas HKPD (%)": [10.0, 10.0, 10.0, 10.0],
                             "Sumber aturan": ["Perda No. ... Tahun ..."] * 4, "Berlaku sejak": ["2024-01-01"] * 4})
    ss.pajak = pd.DataFrame({"Jenis pajak": ["Hotel", "Restoran", "Hiburan", "Parkir"],
                             "Dasar pengenaan": [620000, 700000, 200000, 180000],
                             "Realisasi": [48000, 66000, 22000, 17000], "Target": [55000, 68000, 26000, 17500]})
    ss.bobot = {"Keuangan": 35, "Kepatuhan": 28, "Operasional": 22, "Indikasi fraud": 15}
    ss.risiko = pd.DataFrame({"Kategori": list(ss.bobot), "Skor": [80, 76, 66, 58],
                              "Data penyebab": ["PAD turun 2 tahun, kemandirian rendah", "Capaian pajak hotel & hiburan rendah",
                                                "Pencatatan realisasi masih manual", "Selisih data realisasi perlu ditinjau"]})
    ss.tren = pd.DataFrame({"Tahun": [2022, 2023, 2024], "Skor": [60.3, 65.8, 72.5]})
    ss.register = pd.DataFrame({"Kode": ["R1", "R2", "R3"], "Risiko": ["Penerimaan hotel turun", "Selisih data realisasi", "Pencatatan manual"],
                                "Kemungkinan (1-5)": [4, 3, 4], "Dampak (1-5)": [5, 4, 3]})
    ss.batas_risiko = [40, 75, 90]
    ss.daerah = ["Kab. Contoh A", "Kab. Contoh B"]
    ss.banding = {
        "Kab. Contoh A": pd.DataFrame({"Tahun": [2022, 2023, 2024], "Target PAD": [420000, 405000, 381000], "Realisasi PAD": [412000, 389000, 351000],
                                       "Transfer pusat": [1850000, 1880000, 1908000], "Skor risiko": [60.3, 65.8, 72.5], "Status": ["Terbaca"] * 3}),
        "Kab. Contoh B": pd.DataFrame({"Tahun": [2022, 2023, 2024], "Target PAD": [320000, 335000, 361000], "Realisasi PAD": [318000, 330000, 352000],
                                       "Transfer pusat": [1500000, 1540000, 1560000], "Skor risiko": [52.0, 50.1, 48.0], "Status": ["Terbaca"] * 3}),
    }
    ss.hasil = {}  # teks AI per modul untuk laporan
init()
ss = st.session_state

# ------------------------------------------------------------------ SIDEBAR
with st.sidebar:
    st.markdown('<p class="brand">RISKOVA AI</p><p class="tag">Dari angka ke keputusan</p>', unsafe_allow_html=True)
    menu = st.radio("Menu", ["Chat AI", "Analisis Keuangan", "Analisis Pajak", "Analisis Risiko", "Perbandingan", "Laporan", "Pengaturan"],
                    label_visibility="collapsed")
    st.divider()
    ss.sektor = st.selectbox("Sektor", ["Pemerintah Daerah", "Swasta"], index=0 if ss.sektor == "Pemerintah Daerah" else 1)
    ss.entitas = st.text_input("Nama daerah / perusahaan", ss.entitas)
    st.caption("Angka contoh. Hasil adalah alat bantu, bukan pengganti audit atau konsultasi pajak.")

def header(title, badge=None):
    c1, c2 = st.columns([5, 1])
    c1.markdown(f"## {ss.entitas} | {title}")
    c2.markdown(f'<div style="text-align:right;margin-top:18px">{pill(badge or f"{ss.periode[0]}–{ss.periode[1]}", "mid")}</div>', unsafe_allow_html=True)

def ai_box(key, prompt_text, ctx):
    if st.button("🤖 Minta penjelasan AI", key=f"btn_{key}"):
        with st.spinner("AI sedang menganalisis..."):
            ss.hasil[key] = ask_ai([{"role": "user", "content": f"{prompt_text}\n\nDATA (dihitung sistem):\n{ctx}"}])
    if key in ss.hasil:
        st.markdown(f'<div class="ai">{ss.hasil[key]}</div>', unsafe_allow_html=True)

def upload_box(key, label="Unggah data (Excel, CSV, PDF, Word, atau foto)"):
    files = st.file_uploader(label, type=UPLOAD_TYPES, accept_multiple_files=True, key=key)
    infos = [read_file(f) for f in files] if files else []
    for i in infos:
        with st.expander(f"📄 {i['nama']} — {i['status']}"): show_preview(i)
    return infos

# ================================================================== CHAT AI
if menu == "Chat AI":
    st.markdown("## Chat AI")
    left, right = st.columns([1, 3])
    with left:
        st.markdown("**Riwayat chat**")
        if st.button("➕ Chat baru", width="stretch"):
            ss.chat_id = None; st.rerun()
        today = dt.date.today()
        groups = {"Hari ini": [], "Kemarin": [], "7 hari terakhir": [], "Lebih lama": []}
        for cid, c in sorted(ss.chats.items(), key=lambda x: x[1]["waktu"], reverse=True):
            d = dt.date.fromisoformat(c["waktu"][:10]); diff = (today - d).days
            g = "Hari ini" if diff == 0 else "Kemarin" if diff == 1 else "7 hari terakhir" if diff < 7 else "Lebih lama"
            groups[g].append((cid, c))
        for g, items in groups.items():
            if items:
                st.caption(g)
                for cid, c in items:
                    a, b = st.columns([5, 1])
                    if a.button(c["judul"][:32], key=f"open{cid}", width="stretch"):
                        ss.chat_id = cid; st.rerun()
                    if b.button("🗑", key=f"del{cid}"):
                        del ss.chats[cid]; save_hist()
                        if ss.chat_id == cid: ss.chat_id = None
                        st.rerun()
    with right:
        chat = ss.chats.get(ss.chat_id, {"pesan": []})
        if not chat["pesan"]:
            st.info('Tanya dengan bahasa biasa, contoh: "Kenapa PAD turun?" atau "Bandingkan target dan realisasi tiga tahun." '
                    "Lampirkan Excel, CSV, PDF, Word, atau foto bila perlu.")
        for m in chat["pesan"]:
            with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "📊"):
                st.markdown(m["content"])
                if m.get("lampiran"): st.caption("📎 " + ", ".join(m["lampiran"]))
        files = st.file_uploader("Lampirkan file atau foto", type=UPLOAD_TYPES, accept_multiple_files=True, key=f"chatup{ss.chat_id}")
        q = st.chat_input("Ketik pertanyaan...")
        if q:
            infos = [read_file(f) for f in files] if files else []
            ctx = "".join(f"\n\n[Lampiran {i['nama']} ({i['jenis']})]\n{i['teks'][:15000]}" for i in infos if i["teks"])
            imgs = [i["gambar"] for i in infos if i["gambar"]]
            if ss.chat_id is None:
                ss.chat_id = uuid.uuid4().hex[:8]
                ss.chats[ss.chat_id] = {"judul": q[:60], "waktu": dt.datetime.now().isoformat(), "pesan": []}
            c = ss.chats[ss.chat_id]
            c["pesan"].append({"role": "user", "content": q, "lampiran": [i["nama"] for i in infos]})
            hist = [{"role": m["role"], "content": m["content"]} for m in c["pesan"][:-1]][-10:]
            sys_ctx = f"Konteks: sektor {ss.sektor}, entitas {ss.entitas}, data keuangan contoh:\n{ss.keu.to_csv(index=False)}"
            with st.spinner("AI sedang menjawab..."):
                ans = ask_ai(hist + [{"role": "user", "content": f"{sys_ctx}\n\nPertanyaan: {q}{ctx}"}], imgs)
            c["pesan"].append({"role": "assistant", "content": ans}); c["waktu"] = dt.datetime.now().isoformat()
            save_hist(); st.rerun()

# ================================================================== KEUANGAN
elif menu == "Analisis Keuangan":
    header("Keuangan Daerah" if ss.sektor == "Pemerintah Daerah" else "Keuangan Perusahaan")
    with st.expander("📥 Data & unggah file", expanded=False):
        infos = upload_box("up_keu")
        if infos and st.button("Ambil angka dari file (perlu dicek)"):
            tabs = [t for i in infos for t in i["tabel"]]
            last = len(ss.keu) - 1
            for col, keys in {"Target PAD": ["target"], "Realisasi PAD": ["realisasi", "pendapatan asli"],
                              "Transfer pusat": ["transfer"], "Lain-lain": ["lain"]}.items():
                v = find_value(tabs, keys)
                if v is not None and ss.sektor == "Pemerintah Daerah": ss.keu.loc[last, col] = v
            st.success("Angka terisi ke tahun terakhir. Cek dan konfirmasi di tabel di bawah.")
        st.caption("Satuan: Rp juta. Ubah angka langsung di tabel.")
        if ss.sektor == "Pemerintah Daerah":
            ss.keu = st.data_editor(ss.keu, num_rows="dynamic", width="stretch", key="ed_keu")
        else:
            ss.swasta = st.data_editor(ss.swasta, num_rows="dynamic", width="stretch", key="ed_sw")

    if ss.sektor == "Pemerintah Daerah":
        k = ss.keu.dropna().sort_values("Tahun").reset_index(drop=True)
        if len(k) < 1: st.warning("Data belum tersedia."); st.stop()
        r = k.iloc[-1]; prev = k.iloc[-2] if len(k) > 1 else None
        total = r["Realisasi PAD"] + r["Transfer pusat"] + r["Lain-lain"]
        kem = r["Realisasi PAD"] / r["Transfer pusat"] * 100
        efe = r["Realisasi PAD"] / r["Target PAD"] * 100
        gro = (r["Realisasi PAD"] - prev["Realisasi PAD"]) / prev["Realisasi PAD"] * 100 if prev is not None else 0
        des = r["Realisasi PAD"] / total * 100
        c1, c2, c3 = st.columns(3)
        with c1: card("Kemandirian daerah", pct(kem), *kat_kemandirian(kem), sub=f"PAD {rp(r['Realisasi PAD'], True)} dibanding transfer {rp(r['Transfer pusat'], True)}")
        with c2: card("Efektivitas PAD", pct(efe), *kat_efektivitas(efe), sub=f"Realisasi dari target {rp(r['Target PAD'], True)}")
        with c3: card("Pertumbuhan PAD", pct(gro), "Menurun" if gro < 0 else "Naik", "bad" if gro < 0 else "good",
                      sub=f"Dibanding {int(prev['Tahun'])}" if prev is not None else "")
        g1, g2 = st.columns([3, 2])
        with g1:
            f = go.Figure([go.Bar(name="Target", x=k["Tahun"].astype(str), y=k["Target PAD"], marker_color=SOFT, text=k["Target PAD"]),
                           go.Bar(name="Realisasi", x=k["Tahun"].astype(str), y=k["Realisasi PAD"], marker_color=TEAL, text=k["Realisasi PAD"])])
            f.update_layout(title="Target vs realisasi PAD (Rp juta)", barmode="group", height=360, plot_bgcolor="white", margin=dict(t=50, b=20))
            st.plotly_chart(f, width="stretch")
        with g2:
            f = go.Figure(go.Pie(labels=["PAD", "Transfer pusat", "Lain-lain"], values=[r["Realisasi PAD"], r["Transfer pusat"], r["Lain-lain"]],
                                 hole=.55, marker_colors=[TEAL, SOFT, GOLD]))
            f.update_layout(title=f"Komposisi pendapatan {int(r['Tahun'])}", height=360, margin=dict(t=50, b=20))
            st.plotly_chart(f, width="stretch")
        tabel = pd.DataFrame([
            ["Kemandirian daerah", pct(kem), kat_kemandirian(kem)[0], "PAD ÷ Transfer pusat × 100%", "PAD masih kecil dibanding transfer" if kem < 25 else "PAD cukup besar"],
            ["Efektivitas PAD", pct(efe), kat_efektivitas(efe)[0], "Realisasi ÷ Target × 100%", "Target PAD hampir tercapai" if 80 <= efe < 100 else "Lihat target vs realisasi"],
            ["Pertumbuhan PAD", pct(gro), "Menurun" if gro < 0 else "Naik", "(PAD t − PAD t-1) ÷ PAD t-1", "PAD turun dari tahun sebelumnya" if gro < 0 else "PAD naik"],
            ["Derajat desentralisasi", pct(des), kat_kemandirian(des)[0], "PAD ÷ Total pendapatan × 100%", "Porsi PAD dalam total pendapatan"]],
            columns=["Rasio", "Nilai", "Kategori", "Rumus", "Arti sederhana"])
        st.markdown("#### Rasio keuangan dan artinya"); st.dataframe(tabel, hide_index=True, width="stretch")
        gap = r["Target PAD"] - r["Realisasi PAD"]
        pulih = (r["Realisasi PAD"] + gap / 2) / r["Target PAD"] * 100
        st.markdown(f'<div class="ai"><b>Temuan:</b> PAD {rp(r["Realisasi PAD"], True)} baru {pct(efe)} dari target {rp(r["Target PAD"], True)} '
                    f'dan berubah {pct(gro)}. <b>Selisih target:</b> {rp(gap, True)}. <b>Simulasi:</b> jika setengah selisih pulih, efektivitas naik ke {pct(pulih)}. '
                    f'Minta AI untuk penjelasan penyebab dan solusi.</div>', unsafe_allow_html=True)
        ss.hasil["keu_tabel"] = tabel
        ai_box("keu", "Analisis keuangan daerah ini: temuan, penyebab, solusi beserta dampaknya.", k.to_csv(index=False) + "\n" + tabel.to_csv(index=False))
    else:
        s = ss.swasta.dropna().sort_values("Tahun").iloc[-1]
        cr = s["Aset lancar"] / s["Utang lancar"]; der = s["Total utang"] / s["Ekuitas"]
        npm = s["Laba bersih"] / s["Penjualan"] * 100; roa = s["Laba bersih"] / s["Total aset"] * 100; tat = s["Penjualan"] / s["Total aset"]
        c1, c2, c3, c4 = st.columns(4)
        with c1: card("Likuiditas (Current ratio)", num(cr, 2) + "x", "Sehat" if cr >= 1.5 else "Waspada", "good" if cr >= 1.5 else "low")
        with c2: card("Solvabilitas (DER)", num(der, 2) + "x", "Aman" if der <= 1 else "Tinggi", "good" if der <= 1 else "bad")
        with c3: card("Profitabilitas (NPM)", pct(npm), "Baik" if npm >= 10 else "Rendah", "good" if npm >= 10 else "low")
        with c4: card("Aktivitas (TATO)", num(tat, 2) + "x", "", sub=f"ROA {pct(roa)}")
        tabel = pd.DataFrame([["Current ratio", num(cr, 2), "Aset lancar ÷ Utang lancar"], ["DER", num(der, 2), "Total utang ÷ Ekuitas"],
                              ["NPM", pct(npm), "Laba bersih ÷ Penjualan"], ["ROA", pct(roa), "Laba bersih ÷ Total aset"],
                              ["Perputaran aset", num(tat, 2), "Penjualan ÷ Total aset"]], columns=["Rasio", "Nilai", "Rumus"])
        st.dataframe(tabel, hide_index=True, width="stretch"); ss.hasil["keu_tabel"] = tabel
        ai_box("keu", "Analisis laporan keuangan perusahaan ini: temuan, penyebab, solusi.", ss.swasta.to_csv(index=False) + tabel.to_csv(index=False))
    st.markdown('<div class="note">Mode Pemerintah Daerah memakai data APBD/LKPD. Mode Swasta memakai laporan keuangan perusahaan. '
                'Penyebab adalah indikasi dari data dan perlu dicek ke lapangan.</div>', unsafe_allow_html=True)

# ================================================================== PAJAK
elif menu == "Analisis Pajak":
    header("Pajak Daerah", "Tarif bisa diatur")
    st.markdown("#### 1. Tarif dan golongan (diisi pengguna sesuai Perda)")
    ss.tarif = st.data_editor(ss.tarif, num_rows="dynamic", width="stretch", key="ed_tarif")
    st.caption("Jika tarif berubah, tambahkan baris baru dengan tanggal berlaku baru. Data tahun lama tetap memakai tarif lamanya.")
    with st.expander("📥 Data dasar pengenaan & realisasi (Rp juta) / unggah file"):
        infos = upload_box("up_pajak")
        if infos and st.button("Ambil angka realisasi dari file (perlu dicek)"):
            tabs = [t for i in infos for t in i["tabel"]]
            for idx, j in ss.pajak["Jenis pajak"].items():
                v = find_value(tabs, [str(j).lower()])
                if v is not None: ss.pajak.loc[idx, "Realisasi"] = v
            st.success("Cek dan konfirmasi angkanya di tabel.")
        ss.pajak = st.data_editor(ss.pajak, num_rows="dynamic", width="stretch", key="ed_pajak")
    t = ss.tarif.drop_duplicates("Jenis pajak", keep="last").set_index("Jenis pajak")
    p = ss.pajak.dropna(subset=["Jenis pajak"]).copy()
    p["Tarif (%)"] = p["Jenis pajak"].map(t["Tarif (%)"]).fillna(0)
    p["Potensi"] = p["Dasar pengenaan"] * p["Tarif (%)"] / 100
    p["Selisih"] = p["Potensi"] - p["Realisasi"]
    p["Capaian (%)"] = p["Realisasi"] / p["Potensi"] * 100
    pot, rea = p["Potensi"].sum(), p["Realisasi"].sum(); sel = pot - rea
    top = p.loc[p["Selisih"].idxmax()]
    c1, c2, c3, c4 = st.columns(4)
    with c1: card("Potensi pajak", rp(pot, True), sub=f"Dasar × tarif untuk {len(p)} jenis pajak")
    with c2: card("Realisasi", rp(rea, True), sub=f"Capaian {pct(rea / pot * 100)} dari potensi")
    with c3: card("Selisih", rp(sel, True), "Perlu dicek", "low", sub=f"{pct(sel / pot * 100)} belum terealisasi")
    with c4: card("Selisih terbesar", top["Jenis pajak"], sub=f"{rp(top['Selisih'], True)} ({pct(top['Selisih'] / sel * 100)} dari seluruh selisih)")
    g1, g2 = st.columns([3, 2])
    with g1:
        f = go.Figure([go.Bar(name="Potensi", y=p["Jenis pajak"], x=p["Potensi"], orientation="h", marker_color=SOFT),
                       go.Bar(name="Realisasi", y=p["Jenis pajak"], x=p["Realisasi"], orientation="h", marker_color=TEAL)])
        f.update_layout(title="2. Potensi vs realisasi (Rp juta)", barmode="group", height=340, plot_bgcolor="white")
        st.plotly_chart(f, width="stretch")
    with g2:
        st.markdown("#### 3. Langkah hitung")
        j = st.selectbox("Jenis pajak", p["Jenis pajak"].tolist(), key="lh")
        x = p[p["Jenis pajak"] == j].iloc[0]
        st.table(pd.DataFrame({"Langkah": ["Dasar pengenaan", "Tarif", "Pajak = dasar × tarif", "Realisasi", "Selisih"],
                               "Nilai": [rp(x["Dasar pengenaan"], True), pct(x["Tarif (%)"]), rp(x["Potensi"], True), rp(x["Realisasi"], True), rp(x["Selisih"], True)]}))
    st.markdown("#### 4. Simulasi tarif")
    s1, s2 = st.columns([2, 3])
    with s1:
        js = st.selectbox("Jenis pajak simulasi", p["Jenis pajak"].tolist(), index=min(2, len(p) - 1))
        xs = p[p["Jenis pajak"] == js].iloc[0]
        now = float(xs["Tarif (%)"]); batas = float(t.loc[js, "Batas HKPD (%)"]) if js in t.index else 100
        sim = st.slider("Tarif simulasi (%)", 0.0, 50.0, now + 3, 0.5)
        kepatuhan = st.slider("Asumsi kepatuhan wajib pajak (%)", 50, 100, int(min(100, xs["Capaian (%)"])))
    with s2:
        tambah = xs["Dasar pengenaan"] * (sim - now) / 100 * kepatuhan / 100
        card(f"Tarif sekarang {pct(now)} → simulasi {pct(sim)}", ("+" if tambah >= 0 else "") + rp(tambah, True),
             "Risiko kepatuhan naik" if sim > now else "Risiko kepatuhan turun", "bad" if sim > now else "good",
             sub="Perkiraan tambahan penerimaan. Asumsi: transaksi tetap.")
        if sim > batas:
            st.markdown(f'<div class="warn"><b>Peringatan:</b> tarif simulasi {pct(sim)} melewati batas maksimum UU HKPD yang Anda isi ({pct(batas)}). '
                        'Periksa Perda sebelum dipakai.</div>', unsafe_allow_html=True)
    show = p.copy()
    for c in ["Dasar pengenaan", "Realisasi", "Target", "Potensi", "Selisih"]: show[c] = show[c].map(lambda v: rp(v, True))
    show["Capaian (%)"] = show["Capaian (%)"].map(pct); show["Tarif (%)"] = show["Tarif (%)"].map(pct)
    st.dataframe(show, hide_index=True, width="stretch"); ss.hasil["pajak_tabel"] = show
    ai_box("pajak", "Jelaskan kenapa realisasi pajak di bawah potensi, solusi beserta dampak, dan asumsi.", p.to_csv(index=False))
    st.markdown('<div class="note">Tarif pada contoh hanya ilustrasi; isi tarif dari Perda yang berlaku. Hasil perlu ditinjau tenaga pajak sebelum dipakai resmi.</div>', unsafe_allow_html=True)

# ================================================================== RISIKO
elif menu == "Analisis Risiko":
    header("Analisis Risiko")
    with st.expander("📥 Skor per kategori / unggah file"):
        upload_box("up_risiko")
        ss.risiko = st.data_editor(ss.risiko, width="stretch", key="ed_risk", disabled=["Kategori"])
    r = ss.risiko.copy()
    r["Bobot (%)"] = r["Kategori"].map(ss.bobot)
    r["Skor × bobot"] = r["Skor"] * r["Bobot (%)"] / 100
    total = r["Skor × bobot"].sum(); lv, kd = level_risk(total)
    tr = ss.tren.copy(); tr.loc[tr["Tahun"] == tr["Tahun"].max(), "Skor"] = round(total, 1)
    first = tr.iloc[0]
    c1, c2 = st.columns([1, 2])
    with c1:
        card("Skor risiko", pct(total), lv, kd, sub=f"{'Naik' if total >= first['Skor'] else 'Turun'} {num(abs(total - first['Skor']))} poin dari {int(first['Tahun'])} ({pct(first['Skor'])})")
        f = go.Figure(go.Indicator(mode="gauge+number", value=total, number={"suffix": "%"},
                                   gauge={"axis": {"range": [0, 100]}, "bar": {"color": TEAL},
                                          "steps": [{"range": [0, ss.batas_risiko[0]], "color": "#D8F0DC"}, {"range": ss.batas_risiko[:2], "color": "#FCE9C0"},
                                                    {"range": ss.batas_risiko[1:], "color": "#F8C9A0"}, {"range": [ss.batas_risiko[2], 100], "color": "#FBDADA"}]}))
        f.update_layout(height=230, margin=dict(t=10, b=10)); st.plotly_chart(f, width="stretch")
    with c2:
        st.markdown("#### Rincian penyebab (skor × bobot)")
        d = r.sort_values("Skor × bobot", ascending=False).copy()
        d["Porsi dari skor"] = (d["Skor × bobot"] / total * 100).map(pct); d["Skor × bobot"] = d["Skor × bobot"].map(num)
        st.dataframe(d, hide_index=True, width="stretch")
        st.caption("Total: " + " + ".join(d["Skor × bobot"]) + f" = {num(total)}. Indikasi fraud adalah hal yang perlu ditinjau, bukan kesimpulan.")
    g1, g2 = st.columns(2)
    with g1:
        f = go.Figure(go.Scatter(x=tr["Tahun"].astype(str), y=tr["Skor"], mode="lines+markers+text", text=tr["Skor"].map(num),
                                 textposition="top center", line=dict(color=TEAL, width=3)))
        f.update_layout(title="Tren skor antar tahun", height=330, plot_bgcolor="white", yaxis_range=[0, 100]); st.plotly_chart(f, width="stretch")
        with st.expander("Ubah data tren"): ss.tren = st.data_editor(ss.tren, num_rows="dynamic", key="ed_tren")
    with g2:
        reg = ss.register
        z = np.array([[i * j for i in range(1, 6)] for j in range(1, 6)])
        f = go.Figure(go.Heatmap(z=z, x=[1, 2, 3, 4, 5], y=[1, 2, 3, 4, 5], colorscale=[[0, "#D8F0DC"], [.5, "#FCE9C0"], [1, "#F29A9A"]], showscale=False))
        f.add_trace(go.Scatter(x=reg["Kemungkinan (1-5)"], y=reg["Dampak (1-5)"], mode="markers+text", text=reg["Kode"],
                               marker=dict(size=26, color=DARK), textfont=dict(color="white")))
        f.update_layout(title="Peta panas: kemungkinan × dampak", xaxis_title="Kemungkinan", yaxis_title="Dampak", height=330, showlegend=False)
        st.plotly_chart(f, width="stretch")
        with st.expander("Ubah daftar risiko"): ss.register = st.data_editor(ss.register, num_rows="dynamic", key="ed_reg")
    st.markdown("#### Rekomendasi (urut prioritas)")
    reg2 = ss.register.copy(); reg2["Nilai"] = reg2["Kemungkinan (1-5)"] * reg2["Dampak (1-5)"]
    for _, x in reg2.sort_values("Nilai", ascending=False).iterrows():
        pr, k = ("Tinggi", "bad") if x["Nilai"] >= 15 else ("Sedang", "low") if x["Nilai"] >= 9 else ("Pantau", "mid")
        st.markdown(f'<div class="card">{pill(pr, k)}<b>{x["Kode"]} – {x["Risiko"]}</b><div class="sub">Kemungkinan {x["Kemungkinan (1-5)"]} × dampak {x["Dampak (1-5)"]} = {x["Nilai"]}</div></div>', unsafe_allow_html=True)
    st.markdown("#### Simulasi perbaikan")
    sc = {c: st.slider(f"Skor {c} setelah perbaikan", 0, 100, int(v), key=f"sim{c}") for c, v in zip(r["Kategori"], r["Skor"])}
    after = sum(sc[c] * ss.bobot[c] / 100 for c in sc)
    st.markdown(f'<div class="ai">Skor total setelah perbaikan: <b>{pct(after)}</b> ({level_risk(after)[0]}), berubah {num(after - total)} poin.</div>', unsafe_allow_html=True)
    ss.hasil["risiko_tabel"] = d
    ai_box("risiko", "Jelaskan dari mana skor risiko berasal, solusi urut prioritas beserta dampak. Jangan menyimpulkan fraud.", r.to_csv(index=False) + reg2.to_csv(index=False) + tr.to_csv(index=False))

# ================================================================== PERBANDINGAN
elif menu == "Perbandingan":
    st.markdown("## Bandingkan beberapa daerah dan tahun")
    tab1, tab2 = st.tabs(["Langkah 1–3: Input data", "Hasil perbandingan"])
    cols = ["Tahun", "Target PAD", "Realisasi PAD", "Transfer pusat", "Skor risiko", "Status"]
    with tab1:
        st.markdown("**1. Nama daerah** (ketik lalu tekan Enter)")
        a, b = st.columns([4, 1])
        nd = a.text_input("Tambah daerah", key="nd", label_visibility="collapsed", placeholder="contoh: Kab. Contoh C")
        if nd and nd not in ss.daerah:
            ss.daerah.append(nd); ss.banding[nd] = pd.DataFrame(columns=cols)
        ss.daerah = st.multiselect("Daerah yang dibandingkan", list(ss.banding), default=ss.daerah)
        st.markdown("**2. Unggah data per tahun** · **3. Status pembacaan file**")
        for nama in ss.daerah:
            with st.container(border=True):
                st.markdown(f"**{nama}**")
                c1, c2 = st.columns([1, 3])
                th = c1.number_input("Tahun", 2000, 2100, 2024, key=f"th{nama}")
                fs = c2.file_uploader("File tahun ini", type=UPLOAD_TYPES, key=f"bf{nama}{th}")
                if fs and st.button(f"Baca file → {th}", key=f"rd{nama}"):
                    info = read_file(fs); tabs = info["tabel"]
                    row = {"Tahun": th, "Target PAD": find_value(tabs, ["target"]), "Realisasi PAD": find_value(tabs, ["realisasi", "pendapatan asli"]),
                           "Transfer pusat": find_value(tabs, ["transfer"]), "Skor risiko": find_value(tabs, ["risiko"]), "Status": info["status"]}
                    df = ss.banding[nama]; df = df[df["Tahun"] != th]
                    ss.banding[nama] = pd.concat([df, pd.DataFrame([row])]).sort_values("Tahun").reset_index(drop=True)
                ss.banding[nama] = st.data_editor(ss.banding[nama], num_rows="dynamic", width="stretch", key=f"ed{nama}",
                                                  column_config={"Status": st.column_config.SelectboxColumn(options=["Terbaca", "Perlu konfirmasi", "Dikonfirmasi"])})
        semua = sorted({int(t) for n in ss.daerah for t in ss.banding[n]["Tahun"].dropna()})
        kurang = [f"{n}: data {t} belum ada" for n in ss.daerah for t in semua if t not in set(ss.banding[n]["Tahun"].dropna().astype(int))]
        perlu = [n for n in ss.daerah if (ss.banding[n]["Status"] == "Perlu konfirmasi").any()]
        for k in kurang: st.warning("⚠️ " + k)
        if perlu: st.info("Perlu konfirmasi (angka dari PDF/Word/foto): " + ", ".join(perlu) + ". Ubah status menjadi 'Dikonfirmasi'.")
        ss.siap = len(ss.daerah) >= 2 and not perlu
        st.button("Bandingkan →", disabled=not ss.siap, type="primary", help="Buka tab Hasil perbandingan")
    with tab2:
        if not ss.get("siap"):
            st.warning("Lengkapi dan konfirmasi data di tab Input dulu (minimal 2 daerah).")
        else:
            met = st.radio("Pilih yang dibandingkan", ["Realisasi PAD", "Pertumbuhan PAD", "Efektivitas PAD", "Kemandirian", "Skor risiko"], horizontal=True)
            rows = []
            for n in ss.daerah:
                df = ss.banding[n].copy().sort_values("Tahun")
                for c in cols[1:5]: df[c] = pd.to_numeric(df[c], errors="coerce")
                df["Pertumbuhan PAD"] = df["Realisasi PAD"].pct_change() * 100
                df["Efektivitas PAD"] = df["Realisasi PAD"] / df["Target PAD"] * 100
                df["Kemandirian"] = df["Realisasi PAD"] / df["Transfer pusat"] * 100
                df["Daerah"] = n; rows.append(df)
            allr = pd.concat(rows)
            colors = [TEAL, GOLD, "#6C8EBF", "#B85450", "#82B366"]
            f = go.Figure([go.Scatter(x=g["Tahun"].astype(int).astype(str), y=g[met], name=n, mode="lines+markers", line=dict(width=3, color=colors[i % 5]))
                           for i, (n, g) in enumerate(allr.groupby("Daerah", sort=False))])
            f.update_layout(title=f"{met} per tahun" + (" (Rp juta)" if met == "Realisasi PAD" else " (%)"), height=380, plot_bgcolor="white")
            st.plotly_chart(f, width="stretch")
            pv = allr.pivot_table(index="Tahun", columns="Daerah", values=met)[ss.daerah]
            if len(ss.daerah) >= 2: pv[f"Selisih ({ss.daerah[1]} − {ss.daerah[0]})"] = pv[ss.daerah[1]] - pv[ss.daerah[0]]
            st.markdown("#### Tabel selisih (rumus sama untuk semua daerah)")
            st.dataframe(pv.round(1), width="stretch"); ss.hasil["banding_tabel"] = pv.round(1).reset_index()
            ai_box("banding", "Bandingkan daerah-daerah ini: kenapa berbeda, saran, hal yang perlu dicek, asumsi dan batas data.",
                   allr.drop(columns=["Status"]).to_csv(index=False))
            st.markdown('<div class="note">Perbandingan paling adil untuk daerah sejenis dengan definisi data yang sama.</div>', unsafe_allow_html=True)

# ================================================================== LAPORAN
elif menu == "Laporan":
    st.markdown("## Laporan")
    st.write("Susun hasil analisis lalu unduh sebagai **Excel** atau **PDF**. Buka menu analisis terlebih dahulu agar hasilnya ikut.")
    bagian = {"keu": "Analisis Keuangan", "pajak": "Analisis Pajak", "risiko": "Analisis Risiko", "banding": "Perbandingan"}
    pilih = st.multiselect("Bagian laporan", list(bagian.values()), default=list(bagian.values()))
    catatan = st.text_area("Catatan tambahan")
    keys = [k for k, v in bagian.items() if v in pilih]

    xbuf = io.BytesIO()
    with pd.ExcelWriter(xbuf, engine="openpyxl") as w:
        pd.DataFrame({"Item": ["Entitas", "Sektor", "Dibuat"], "Nilai": [ss.entitas, ss.sektor, dt.datetime.now().strftime("%d-%m-%Y %H:%M")]}).to_excel(w, sheet_name="Ringkasan", index=False)
        for k in keys:
            if f"{k}_tabel" in ss.hasil: ss.hasil[f"{k}_tabel"].to_excel(w, sheet_name=bagian[k][:30], index=False)
        if ss.sektor == "Pemerintah Daerah": ss.keu.to_excel(w, sheet_name="Data keuangan", index=False)
        ss.pajak.to_excel(w, sheet_name="Data pajak", index=False); ss.tarif.to_excel(w, sheet_name="Tarif", index=False)
    st.download_button("⬇️ Unduh Excel", xbuf.getvalue(), f"Laporan_RISKOVA_{ss.entitas}.xlsx")

    def make_pdf():
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40)
        stl = getSampleStyleSheet(); el = [Paragraph("RISKOVA AI — Laporan Analisis", stl["Title"]),
                                           Paragraph(f"{ss.entitas} · {ss.sektor} · {dt.date.today():%d-%m-%Y}", stl["Normal"]), Spacer(1, 12)]
        for k in keys:
            el.append(Paragraph(bagian[k], stl["Heading2"]))
            tb = ss.hasil.get(f"{k}_tabel")
            if tb is not None:
                data = [list(map(str, tb.columns))] + [[Paragraph(str(v), stl["BodyText"]) for v in r] for r in tb.astype(str).values.tolist()]
                t = Table(data, repeatRows=1)
                t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(DARK)), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                                       ("FONTSIZE", (0, 0), (-1, -1), 8), ("GRID", (0, 0), (-1, -1), .3, colors.grey)]))
                el.append(t)
            else:
                el.append(Paragraph("Belum ada hasil. Buka menu ini dulu.", stl["Italic"]))
            if k in ss.hasil:
                el.append(Spacer(1, 6))
                for line in str(ss.hasil[k]).split("\n"):
                    if line.strip(): el.append(Paragraph(line.replace("**", "").replace("&", "&amp;").replace("<", "&lt;"), stl["BodyText"]))
            el.append(Spacer(1, 12))
        if catatan: el += [Paragraph("Catatan", stl["Heading2"]), Paragraph(catatan, stl["BodyText"])]
        el.append(Paragraph("Hasil aplikasi adalah alat bantu, bukan pengganti audit atau konsultasi pajak.", stl["Italic"]))
        doc.build(el); return buf.getvalue()
    st.download_button("⬇️ Unduh PDF", make_pdf(), f"Laporan_RISKOVA_{ss.entitas}.pdf", mime="application/pdf")

# ================================================================== PENGATURAN
elif menu == "Pengaturan":
    st.markdown("## Pengaturan")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Umum")
        ss.periode = st.slider("Periode analisis", 2015, 2030, ss.periode)
        st.markdown("#### AI")
        ss.api_key_input = st.text_input("Kunci API OpenAI (opsional)", type="password", value=ss.get("api_key_input", ""))
        ss.model = st.selectbox("Model", ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"], index=0)
        st.caption("Status AI: " + ("✅ aktif" if api_key() else "❌ belum ada kunci"))
    with c2:
        st.markdown("#### Bobot risiko (%)")
        for kk in ss.bobot: ss.bobot[kk] = st.number_input(kk, 0, 100, ss.bobot[kk], key=f"bb{kk}")
        tot = sum(ss.bobot.values())
        (st.success if tot == 100 else st.error)(f"Total bobot: {tot}%" + ("" if tot == 100 else " (harus 100%)"))
        st.markdown("#### Batas tingkat risiko")
        b1, b2, b3 = st.columns(3)
        ss.batas_risiko = [b1.number_input("Sedang mulai", 0, 100, ss.batas_risiko[0]), b2.number_input("Tinggi mulai", 0, 100, ss.batas_risiko[1]),
                           b3.number_input("Kritis mulai", 0, 100, ss.batas_risiko[2])]
    st.markdown("#### Daftar pajak & tarif")
    ss.tarif = st.data_editor(ss.tarif, num_rows="dynamic", width="stretch", key="ed_tarif2")
    if st.button("🗑 Hapus semua riwayat chat"):
        ss.chats = {}; save_hist(); st.success("Riwayat dihapus.")
