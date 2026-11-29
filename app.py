#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RISKOVA AI - versi terminal (Termux / Linux / Windows)
======================================================

" Dari angka ke keputusan "

Agen analisis keuangan, pajak, risiko, dan perbandingan daerah.
Semua angka dihitung Python dengan rumus yang ditampilkan di layar;
AI hanya menjelaskan angka itu dengan bahasa sederhana.

Cara pakai
----------
    pip install -r requirements.txt
    export OPENAI_API_KEY="sk-..."     # opsional, untuk fitur AI
    python app.py

Variabel lingkungan
-------------------
    OPENAI_API_KEY     API key (OpenAI, Groq, OpenRouter, DeepSeek, dll.)
    OPENAI_BASE_URL    alamat API kompatibel-OpenAI
                       mis. https://openrouter.ai/api/v1
    RISKOVA_MODEL      model default, mis. gpt-4o-mini
    RISKOVA_API_KEY    nama alternatif untuk API key
    RISKOVA_BASE_URL   nama alternatif untuk base URL

Catatan
-------
- Data disimpan di folder data/ (JSON), jadi tetap ada saat aplikasi ditutup.
- Impor/unggah data: CSV/TSV, Excel (.xlsx/.xlsm/.xls), Word (.docx), PDF (tabel teks).
  Semua sheet/tabel dalam satu berkas dibaca; boleh pilih banyak berkas sekaligus.
  Paket opsional: pip install openpyxl xlrd pypdf (Word cukup pustaka bawaan).
- Hasil aplikasi adalah alat bantu, bukan pengganti audit atau konsultasi pajak.
"""

import copy
import csv
import json
import os
import re
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Lokasi file
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LAPORAN_DIR = BASE_DIR / "laporan"
STORE_FILE = DATA_DIR / "riskova.json"
CHAT_FILE = DATA_DIR / "riwayat_chat.json"

try:  # python-dotenv opsional
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except Exception:  # pragma: no cover
    pass

try:
    from openai import OpenAI
except ImportError:  # AI dimatikan kalau paket belum terpasang
    OpenAI = None


# ---------------------------------------------------------------------------
# Tampilan
# ---------------------------------------------------------------------------

PAKAI_WARNA = sys.stdout.isatty() and not os.getenv("NO_COLOR")


def warna(teks, kode):
    teks = str(teks)
    if not PAKAI_WARNA:
        return teks
    return "\033[" + kode + "m" + teks + "\033[0m"


def tebal(t):
    return warna(t, "1")


def hijau(t):
    return warna(t, "32")


def merah(t):
    return warna(t, "31")


def kuning(t):
    return warna(t, "33")


def biru(t):
    return warna(t, "36")


def redup(t):
    return warna(t, "90")


def judul(teks, sub=None):
    print()
    print(biru("=" * 52))
    print(tebal(" " + teks))
    if sub:
        print(redup(" " + sub))
    print(biru("=" * 52))


def bagian(teks):
    print()
    print(tebal("  " + teks))


def catatan(teks):
    print(redup("  " + teks))


def sekarang():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------------------
# Format dan baca angka (gaya Indonesia: titik ribuan, koma desimal)
# ---------------------------------------------------------------------------

def angka_id(x, desimal=1):
    if x is None:
        return "-"
    teks = f"{x:,.{desimal}f}"
    return teks.replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")


def rp(x):
    if x is None:
        return "-"
    return "Rp" + f"{x:,.0f}".replace(",", ".")


def rp_tanda(x):
    if x is None:
        return "-"
    tanda = "+" if x > 0 else ("-" if x < 0 else "")
    return tanda + rp(abs(x))


def persen(x, desimal=1):
    if x is None:
        return "-"
    return angka_id(x, desimal) + "%"


def poin(x, desimal=1):
    if x is None:
        return "-"
    tanda = "+" if x > 0 else ""
    return tanda + angka_id(x, desimal)


def keterangan_porsi(p):
    if p["porsi"] is None:
        return "-"
    if p["porsi"] < 0:
        return "menahan " + persen(abs(p["porsi"]))
    return persen(p["porsi"]) + " dari perubahan"


def angka(teks):
    """Baca angka dari input: '351000000000', '351 miliar', '18,4', 'Rp 12.500'."""
    if isinstance(teks, (int, float)):
        return float(teks)
    asli = str(teks).strip()
    if not asli:
        raise ValueError("kosong")
    teks = asli.lower().replace("rp", "").replace(" ", "").replace("%", "")
    faktor = 1.0
    for akhiran, nilai in (
        ("triliun", 1e12),
        ("miliar", 1e9),
        ("milyar", 1e9),
        ("juta", 1e6),
        ("ribu", 1e3),
        ("rb", 1e3),
    ):
        if teks.endswith(akhiran):
            faktor = nilai
            teks = teks[: -len(akhiran)]
            break
    if "," in teks:
        teks = teks.replace(".", "").replace(",", ".")
    elif teks.count(".") == 1 and len(teks.split(".")[1]) != 3:
        pass  # desimal, mis. 18.4
    else:
        teks = teks.replace(".", "")
    return float(teks) * faktor


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

def tanya(label, bawaan=None):
    petunjuk = "" if bawaan is None else f" [{bawaan}]"
    try:
        jawab = input(f"  {label}{petunjuk}: ").strip()
    except EOFError:
        print()
        raise SystemExit(0)
    if not jawab:
        return "" if bawaan is None else str(bawaan)
    return jawab


def tanya_angka(label, bawaan=None):
    bawaan_teks = None
    if bawaan is not None:
        bawaan_teks = f"{bawaan:.0f}" if isinstance(bawaan, (int, float)) else str(bawaan)
    while True:
        jawab = tanya(label, bawaan_teks)
        if jawab == "":
            return None
        try:
            return angka(jawab)
        except ValueError:
            print(merah("  ! Angka tidak dikenali. Contoh: 351000000000, 351 miliar, 18,4"))


def tanya_ya(label, bawaan="t"):
    return tanya(label + " (y/t)", bawaan).lower().startswith("y")


# ---------------------------------------------------------------------------
# Data tersimpan
# ---------------------------------------------------------------------------

BOBOT_BAWAAN = {"keuangan": 35, "kepatuhan": 28, "operasional": 22, "fraud": 15}
BATAS_BAWAAN = {"sedang": 40, "tinggi": 75, "kritis": 90}

KOMPONEN_RISIKO = [
    ("keuangan", "Keuangan"),
    ("kepatuhan", "Kepatuhan"),
    ("operasional", "Operasional"),
    ("fraud", "Indikasi fraud"),
]

INSTRUKSI_BAWAAN = (
    "Kamu adalah RISKOVA AI, asisten analisis keuangan, pajak, dan risiko untuk "
    "pemerintah daerah maupun perusahaan. Aturan: "
    "(1) gunakan hanya angka dari KONTEKS DATA yang diberikan, jangan mengarang angka; "
    "(2) jika data tidak ada, tulis 'data belum tersedia'; "
    "(3) jawab dengan pola temuan, penyebab, solusi, dan dampak; "
    "(4) sebutkan asumsi dan batas data; "
    "(5) jangan menyimpulkan fraud tanpa bukti, tulis sebagai indikasi yang perlu ditinjau; "
    "(6) pakai format angka Indonesia (titik ribuan, koma desimal); "
    "(7) jawab ringkas dalam bahasa Indonesia."
)


def pengaturan_bawaan():
    return {
        "bobot": dict(BOBOT_BAWAAN),
        "batas": dict(BATAS_BAWAAN),
        "model": os.getenv("RISKOVA_MODEL", "gpt-4o-mini"),
        "instruksi": INSTRUKSI_BAWAAN,
    }


def store_kosong():
    return {"versi": 1, "aktif": None, "daerah": {}, "pengaturan": pengaturan_bawaan()}


def muat_store():
    if not STORE_FILE.exists():
        return store_kosong()
    try:
        data = json.loads(STORE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        print(kuning("! File data tidak bisa dibaca, mulai dari kosong."))
        return store_kosong()
    if not isinstance(data, dict):
        return store_kosong()
    data.setdefault("versi", 1)
    data.setdefault("aktif", None)
    data.setdefault("daerah", {})
    setelan = data.setdefault("pengaturan", {})
    bawaan = pengaturan_bawaan()
    setelan.setdefault("bobot", bawaan["bobot"])
    setelan.setdefault("batas", bawaan["batas"])
    setelan.setdefault("model", bawaan["model"])
    setelan.setdefault("instruksi", bawaan["instruksi"])
    return data


def simpan_store(store):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STORE_FILE.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")


def ambil_daerah(store):
    nama = store.get("aktif")
    if nama and nama in store["daerah"]:
        return nama, store["daerah"][nama]
    return None, None


def tambah_daerah(store):
    nama = tanya("Nama daerah/perusahaan")
    while not nama:
        nama = tanya("Nama daerah/perusahaan (wajib diisi)")
    if nama in store["daerah"]:
        store["aktif"] = nama
        return nama, store["daerah"][nama]
    sektor = tanya("Sektor (Pemerintah Daerah / Swasta)", "Pemerintah Daerah")
    store["daerah"][nama] = {
        "nama": nama,
        "sektor": sektor,
        "keuangan": [],
        "pajak": [],
        "risiko": [],
    }
    store["aktif"] = nama
    print(hijau(f"  Daerah '{nama}' dibuat dan dijadikan daerah aktif."))
    return nama, store["daerah"][nama]


def pastikan_daerah(store):
    nama, d = ambil_daerah(store)
    if d:
        return nama, d
    if store["daerah"]:
        nama = sorted(store["daerah"])[0]
        store["aktif"] = nama
        return nama, store["daerah"][nama]
    return tambah_daerah(store)


def semua_tahun(d):
    kumpulan = set()
    for bagian_data in ("keuangan", "pajak", "risiko"):
        for r in d.get(bagian_data, []):
            try:
                kumpulan.add(int(r["tahun"]))
            except (KeyError, TypeError, ValueError):
                continue
    return sorted(kumpulan)


def pilih_tahun(d, label="Tahun analisis"):
    tahun = semua_tahun(d)
    if not tahun:
        return None
    jawab = tanya(label + " (" + ", ".join(str(t) for t in tahun) + ")", str(tahun[-1]))
    try:
        return int(jawab)
    except ValueError:
        return tahun[-1]


# ---------------------------------------------------------------------------
# Analisis keuangan
# ---------------------------------------------------------------------------

def baris_keuangan(d, tahun):
    for r in d.get("keuangan", []):
        if int(r["tahun"]) == int(tahun):
            return r
    return None


def baris_keuangan_sebelum(d, tahun):
    kandidat = [r for r in d.get("keuangan", []) if int(r["tahun"]) < int(tahun)]
    if not kandidat:
        return None
    return max(kandidat, key=lambda r: int(r["tahun"]))


def rasio_keuangan(d, tahun):
    kini = baris_keuangan(d, tahun)
    if not kini:
        return None
    lalu = baris_keuangan_sebelum(d, tahun)
    pad = float(kini.get("pad") or 0)
    target = float(kini.get("target_pad") or 0)
    transfer = float(kini.get("transfer") or 0)
    total = float(kini.get("total_pendapatan") or 0)
    hasil = {
        "tahun": int(tahun),
        "pad": pad,
        "target": target,
        "transfer": transfer,
        "total": total,
        "kemandirian": (pad / transfer * 100) if transfer else None,
        "efektivitas": (pad / target * 100) if target else None,
        "desentralisasi": (pad / total * 100) if total else None,
        "pertumbuhan": None,
        "pad_lalu": None,
        "tahun_lalu": None,
        "delta_pad": None,
    }
    if lalu and float(lalu.get("pad") or 0):
        pad_lalu = float(lalu["pad"])
        hasil["pad_lalu"] = pad_lalu
        hasil["tahun_lalu"] = int(lalu["tahun"])
        hasil["delta_pad"] = pad - pad_lalu
        hasil["pertumbuhan"] = (pad - pad_lalu) / pad_lalu * 100
    return hasil


def kategori(nilai, batas, label=("Rendah", "Sedang", "Tinggi")):
    if nilai is None:
        return "-"
    if nilai < batas[0]:
        return label[0]
    if nilai < batas[1]:
        return label[1]
    return label[2]


def kategori_kemandirian(x):
    return kategori(x, (20, 50))


def kategori_desentralisasi(x):
    return kategori(x, (20, 50))


def kategori_efektivitas(x):
    if x is None:
        return "-"
    if x >= 100:
        return "Tercapai"
    if x >= 90:
        return "Cukup"
    if x >= 75:
        return "Kurang"
    return "Rendah"


def kategori_pertumbuhan(x):
    if x is None:
        return "-"
    if x > 0:
        return "Naik"
    if x < 0:
        return "Menurun"
    return "Stabil"


def realisasi_pajak_per_jenis(d, tahun):
    hasil = {}
    for r in d.get("pajak", []):
        if int(r["tahun"]) != int(tahun):
            continue
        jenis = r.get("jenis", "Lainnya")
        hasil[jenis] = hasil.get(jenis, 0.0) + float(r.get("realisasi") or 0)
    return hasil


def penyebab_perubahan_pad(d, tahun):
    """Deteksi penyebab: perubahan realisasi tiap jenis pajak + sisanya."""
    keu = rasio_keuangan(d, tahun)
    if not keu or keu.get("delta_pad") is None:
        return []
    tahun_lalu = keu["tahun_lalu"]
    kini = realisasi_pajak_per_jenis(d, tahun)
    lalu = realisasi_pajak_per_jenis(d, tahun_lalu)
    delta_total = keu["delta_pad"]
    hasil = []
    for jenis in sorted(set(kini) | set(lalu)):
        delta = kini.get(jenis, 0.0) - lalu.get(jenis, 0.0)
        if abs(delta) < 1:
            continue
        porsi = (delta / delta_total * 100) if delta_total else None
        hasil.append({"jenis": jenis, "delta": delta, "porsi": porsi})
    sisa = delta_total - sum(h["delta"] for h in hasil)
    if abs(sisa) >= 1:
        porsi = (sisa / delta_total * 100) if delta_total else None
        hasil.append({"jenis": "PAD lainnya", "delta": sisa, "porsi": porsi})
    hasil.sort(key=lambda h: h["delta"])
    return hasil


def saran_keuangan(keu, penyebab):
    saran = []
    if penyebab:
        utama = min(penyebab, key=lambda p: p["delta"])
        if utama["delta"] < 0:
            pulih = abs(utama["delta"]) / 2
            efektivitas_baru = (
                (keu["pad"] + pulih) / keu["target"] * 100 if keu["target"] else None
            )
            teks = (
                f"Prioritas tinggi: periksa {utama['jenis']} yang turun "
                f"{rp(abs(utama['delta']))}. Jika pulih setengahnya, PAD naik {rp(pulih)}"
            )
            if efektivitas_baru:
                teks += f" dan efektivitas menjadi {persen(efektivitas_baru)}."
            else:
                teks += "."
            saran.append(teks)
    if keu["efektivitas"] is not None and keu["efektivitas"] < 90:
        kurang = max(0.0, keu["target"] - keu["pad"])
        saran.append(
            f"Kejar kekurangan target {rp(kurang)}: pantau realisasi bulanan dan beri "
            "peringatan dini bila capaian di bawah 90% target bulanan."
        )
    if keu["kemandirian"] is not None and keu["kemandirian"] < 20:
        saran.append(
            "Kemandirian masih rendah: tambah sumber PAD lain (retribusi dan pajak daerah) "
            "agar tidak bergantung pada transfer."
        )
    if keu["pertumbuhan"] is not None and keu["pertumbuhan"] < 0:
        saran.append(
            "Tinjau target PAD terhadap tren realisasi agar ukuran efektivitas realistis, "
            "tanpa mengendurkan pengawasan."
        )
    if not saran:
        saran.append("Pertahankan kinerja: lanjutkan pemantauan bulanan dan dokumentasi penerimaan.")
    return saran


def tampil_keuangan(store, nama, d):
    judul("Analisis Keuangan", f"{nama} | {d.get('sektor', '-')}")
    tahun = pilih_tahun(d)
    if tahun is None:
        print(kuning("  Data keuangan belum ada. Tambahkan lewat menu 7 (Data & Impor)."))
        return
    keu = rasio_keuangan(d, tahun)
    if not keu:
        print(kuning(f"  Data keuangan tahun {tahun} belum ada."))
        return

    bagian("Kartu rasio utama")
    print(f"  {'Kemandirian daerah':<22}{persen(keu['kemandirian']):>9}  {kategori_kemandirian(keu['kemandirian'])}")
    print(f"  {'Efektivitas PAD':<22}{persen(keu['efektivitas']):>9}  {kategori_efektivitas(keu['efektivitas'])}")
    print(f"  {'Pertumbuhan PAD':<22}{persen(keu['pertumbuhan']):>9}  {kategori_pertumbuhan(keu['pertumbuhan'])}")
    print(f"  {'Desentralisasi fiskal':<22}{persen(keu['desentralisasi']):>9}  {kategori_desentralisasi(keu['desentralisasi'])}")
    catatan(f"PAD {rp(keu['pad'])} | target {rp(keu['target'])} | transfer {rp(keu['transfer'])}")

    bagian("Target vs realisasi PAD")
    baris = sorted(d.get("keuangan", []), key=lambda x: int(x["tahun"]))
    skala = max([max(float(r.get("pad") or 0), float(r.get("target_pad") or 0)) for r in baris] + [1])
    for r in baris:
        th = int(r["tahun"])
        pad = float(r.get("pad") or 0)
        target = float(r.get("target_pad") or 0)
        print(f"  {th}  target    {biru('#' * max(0, int(round(target / skala * 16))))} {rp(target)}")
        print(f"        realisasi {hijau('#' * max(0, int(round(pad / skala * 16))))} {rp(pad)}")

    if keu["total"]:
        bagian(f"Komposisi pendapatan {tahun}")
        porsi_pad = keu["pad"] / keu["total"] * 100
        porsi_transfer = keu["transfer"] / keu["total"] * 100
        porsi_lain = max(0.0, 100 - porsi_pad - porsi_transfer)
        print(f"  PAD              {persen(porsi_pad):>8}")
        print(f"  Transfer pusat   {persen(porsi_transfer):>8}")
        print(f"  Lain-lain        {persen(porsi_lain):>8}")

    penyebab = penyebab_perubahan_pad(d, tahun)
    bagian("Temuan dan penyebab")
    if keu["pertumbuhan"] is None:
        print("  Belum ada data tahun sebelumnya, jadi pertumbuhan belum bisa dihitung.")
    else:
        arah = "turun" if keu["pertumbuhan"] < 0 else ("naik" if keu["pertumbuhan"] > 0 else "stabil")
        print(f"  PAD {arah} {rp(abs(keu['delta_pad']))} ({persen(keu['pertumbuhan'])}) dibanding {keu['tahun_lalu']}.")
    if keu["efektivitas"] is not None and keu["efektivitas"] < 100:
        print(f"  Efektivitas {persen(keu['efektivitas'])}: kurang {rp(keu['target'] - keu['pad'])} dari target.")
    if penyebab:
        print("  Penyebab per jenis pajak (urut dari yang terbesar):")
        for p in penyebab:
            print(f"    - {p['jenis']:<14} {rp_tanda(p['delta']):>18}  ({keterangan_porsi(p)})")

    bagian("Solusi yang disarankan")
    for i, s in enumerate(saran_keuangan(keu, penyebab), 1):
        print(f"  {i}. {s}")

    bagian("Penjelasan angka (cara hitung)")
    print(f"  Kemandirian    = PAD / Transfer          = {rp(keu['pad'])} / {rp(keu['transfer'])} = {persen(keu['kemandirian'])}")
    print(f"  Efektivitas    = Realisasi / Target      = {rp(keu['pad'])} / {rp(keu['target'])} = {persen(keu['efektivitas'])}")
    if keu["pertumbuhan"] is not None:
        print(f"  Pertumbuhan    = (PAD - PAD lalu) / PAD lalu = ({rp(keu['pad'])} - {rp(keu['pad_lalu'])}) / {rp(keu['pad_lalu'])} = {persen(keu['pertumbuhan'])}")
    print(f"  Desentralisasi = PAD / Total pendapatan  = {rp(keu['pad'])} / {rp(keu['total'])} = {persen(keu['desentralisasi'])}")
    catatan("Penyebab adalah indikasi dari data yang diunggah dan perlu dicek ke lapangan.")

    if ai_aktif() and tanya_ya("Penjelasan AI untuk hasil ini?", "y"):
        jelaskan_dengan_ai(
            store,
            nama,
            tahun,
            "Jelaskan hasil analisis keuangan ini dengan bahasa sederhana: temuan, penyebab "
            "terbesar, solusi berurutan prioritas, dan dampaknya. Sebutkan asumsi dan batas data.",
        )


# ---------------------------------------------------------------------------
# Analisis pajak
# ---------------------------------------------------------------------------

def analisis_pajak(d, tahun):
    baris = []
    for r in d.get("pajak", []):
        if int(r["tahun"]) != int(tahun):
            continue
        dasar = float(r.get("dasar") or 0)
        tarif = float(r.get("tarif") or 0)
        realisasi = float(r.get("realisasi") or 0)
        potensi = dasar * tarif / 100
        baris.append(
            {
                "jenis": r.get("jenis", "Lainnya"),
                "golongan": r.get("golongan", "-"),
                "tarif": tarif,
                "dasar": dasar,
                "potensi": potensi,
                "realisasi": realisasi,
                "selisih": potensi - realisasi,
                "capaian": (realisasi / potensi * 100) if potensi else None,
                "sumber": r.get("sumber", "-"),
                "batas_hkpd": r.get("batas_hkpd"),
            }
        )
    baris.sort(key=lambda b: -b["selisih"])
    total_potensi = sum(b["potensi"] for b in baris)
    total_realisasi = sum(b["realisasi"] for b in baris)
    return {
        "tahun": int(tahun),
        "baris": baris,
        "potensi": total_potensi,
        "realisasi": total_realisasi,
        "selisih": total_potensi - total_realisasi,
        "capaian": (total_realisasi / total_potensi * 100) if total_potensi else None,
    }


def simulasi_tarif(hasil):
    if not hasil["baris"]:
        return
    bagian("Simulasi tarif")
    pilihan = tanya("Jenis pajak (kosongkan untuk lewati)", hasil["baris"][0]["jenis"])
    if not pilihan:
        return
    baris = next((b for b in hasil["baris"] if b["jenis"].lower() == pilihan.lower()), None)
    if not baris:
        print(kuning("  Jenis pajak tidak ditemukan."))
        return
    tarif_baru = tanya_angka(f"Tarif baru {baris['jenis']} dalam %", baris["tarif"])
    if tarif_baru is None:
        return
    potensi_baru = baris["dasar"] * tarif_baru / 100
    tambahan = potensi_baru - baris["potensi"]
    print(f"  Tarif {angka_id(baris['tarif'], 2)}% -> {angka_id(tarif_baru, 2)}%")
    print(f"  Potensi baru {rp(potensi_baru)}; tambahan {rp_tanda(tambahan)} (asumsi transaksi tetap).")
    batas = baris.get("batas_hkpd")
    if batas not in (None, "") and tarif_baru > float(batas):
        print(kuning(f"  ! Peringatan: tarif melewati batas maksimum yang diisi ({angka_id(float(batas), 2)}%)."))
    catatan("Periksa Perda sebelum tarif dipakai; simulasi bukan jaminan penerimaan.")


def tampil_pajak(store, nama, d):
    judul("Analisis Pajak", f"{nama} | {d.get('sektor', '-')}")
    tahun = pilih_tahun(d)
    if tahun is None:
        print(kuning("  Data pajak belum ada. Tambahkan lewat menu 7 (Data & Impor)."))
        return
    hasil = analisis_pajak(d, tahun)
    if not hasil["baris"]:
        print(kuning(f"  Data pajak tahun {tahun} belum ada."))
        return

    bagian("Ringkasan")
    print(f"  Potensi pajak      {rp(hasil['potensi'])}")
    print(f"  Realisasi          {rp(hasil['realisasi'])}")
    print(f"  Selisih            {rp(hasil['selisih'])}  ({persen(100 - (hasil['capaian'] or 0))} dari potensi)")
    print(f"  Capaian            {persen(hasil['capaian'])}  {kategori_efektivitas(hasil['capaian'])}")

    bagian("Potensi vs realisasi per jenis")
    skala = max([b["potensi"] for b in hasil["baris"]] + [1])
    for b in hasil["baris"]:
        print(f"  {b['jenis']:<12} potensi   {biru('#' * max(0, int(round(b['potensi'] / skala * 16))))} {rp(b['potensi'])}")
        print(f"  {'':<12} realisasi {hijau('#' * max(0, int(round(b['realisasi'] / skala * 16))))} {rp(b['realisasi'])}")

    bagian("Rincian")
    for b in hasil["baris"]:
        print(
            f"  {b['jenis']:<10} tarif {angka_id(b['tarif'], 2):>5}%  "
            f"potensi {rp(b['potensi']):>18}  realisasi {rp(b['realisasi']):>18}  "
            f"capaian {persen(b['capaian']):>7}"
        )
        catatan(f"golongan {b['golongan']} | sumber {b['sumber']} | selisih {rp(b['selisih'])}")

    bagian("Penyebab terdeteksi")
    if not hasil["baris"]:
        print("  Belum ada data.")
    else:
        terbesar = hasil["baris"][0]
        porsi = (terbesar["selisih"] / hasil["selisih"] * 100) if hasil["selisih"] else None
        print(
            f"  Selisih terbesar: {terbesar['jenis']} {rp(terbesar['selisih'])}"
            + (f" ({persen(porsi)} dari seluruh selisih)" if porsi else "")
        )
        for b in hasil["baris"]:
            if b["capaian"] is None:
                continue
            if b["capaian"] >= 90:
                print(f"  - {b['jenis']}: capaian {persen(b['capaian'])}. Selisih kecil, cukup dipantau.")
            else:
                print(
                    f"  - {b['jenis']}: capaian {persen(b['capaian'])}. Indikasi: objek pajak "
                    "belum terdata lengkap atau dasar pengenaan kurang terlapor."
                )

    bagian("Langkah hitung (contoh)")
    contoh = hasil["baris"][0]
    print(f"  {contoh['jenis']}")
    print(f"    Dasar pengenaan        {rp(contoh['dasar'])}")
    print(f"    Tarif                  {angka_id(contoh['tarif'], 2)}%")
    print(f"    Pajak = dasar x tarif  {rp(contoh['potensi'])}")
    print(f"    Realisasi              {rp(contoh['realisasi'])}")
    print(f"    Selisih                {rp(contoh['selisih'])}")

    simulasi_tarif(hasil)

    bagian("Solusi yang disarankan")
    if hasil["selisih"] > 0:
        prioritas = hasil["baris"][0]
        pulih = prioritas["selisih"] / 2
        print(f"  1. Prioritas tinggi: cocokkan omzet {prioritas['jenis'].lower()} dengan data pendukung. "
              f"Jika selisih pulih setengahnya: {rp_tanda(pulih)}.")
        print("  2. Periksa golongan dan pendataan objek pajak; dorong pelaporan digital agar omzet tercatat.")
        print("  3. Naikkan tarif hanya sebagai pilihan terakhir; cek batas UU HKPD yang berlaku.")
        print("  4. Bandingkan potensi dan realisasi tiap bulan sebagai peringatan dini.")
    else:
        print("  1. Realisasi sudah setara potensi: jaga kualitas data dan pengawasan.")
    catatan("Hasil perhitungan pajak perlu ditinjau tenaga pajak sebelum dipakai untuk keputusan resmi.")

    if ai_aktif() and tanya_ya("Penjelasan AI untuk hasil ini?", "y"):
        jelaskan_dengan_ai(
            store,
            nama,
            tahun,
            "Jelaskan hasil analisis pajak ini: temuan, penyebab selisih terbesar, solusi "
            "berurutan prioritas, dan dampaknya. Sebutkan asumsi dan batas data.",
        )


# ---------------------------------------------------------------------------
# Analisis risiko
# ---------------------------------------------------------------------------

def baris_risiko(d, tahun):
    for r in d.get("risiko", []):
        if int(r["tahun"]) == int(tahun):
            return r
    return None


def level_risiko(skor, batas):
    if skor is None:
        return "-"
    if skor < batas["sedang"]:
        return "Rendah"
    if skor < batas["tinggi"]:
        return "Sedang"
    if skor < batas["kritis"]:
        return "Tinggi"
    return "Kritis"


def skor_risiko(d, tahun, bobot):
    r = baris_risiko(d, tahun)
    if not r:
        return None
    rincian = []
    total = 0.0
    for kunci, label in KOMPONEN_RISIKO:
        skor = float(r.get(kunci) or 0)
        bobot_k = float(bobot.get(kunci, 0))
        kontribusi = skor * bobot_k / 100
        total += kontribusi
        rincian.append({"kunci": kunci, "label": label, "skor": skor, "bobot": bobot_k, "kontribusi": kontribusi})
    return {"tahun": int(tahun), "total": total, "rincian": rincian}


def tren_risiko(d, bobot):
    hasil = []
    for r in sorted(d.get("risiko", []), key=lambda x: int(x["tahun"])):
        s = skor_risiko(d, r["tahun"], bobot)
        if s:
            hasil.append((int(r["tahun"]), s["total"]))
    return hasil


def tampil_risiko(store, nama, d):
    setelan = store["pengaturan"]
    judul("Analisis Risiko", f"{nama} | bobot dan batas bisa diatur di menu 8")
    tahun = pilih_tahun(d)
    if tahun is None:
        print(kuning("  Data risiko belum ada. Tambahkan lewat menu 7 (Data & Impor)."))
        return
    hasil = skor_risiko(d, tahun, setelan["bobot"])
    if not hasil:
        print(kuning(f"  Skor risiko tahun {tahun} belum ada."))
        return

    level = level_risiko(hasil["total"], setelan["batas"])
    bagian("Skor risiko")
    print(f"  Total {persen(hasil['total'])}  {tebal(level)}")

    bagian("Rincian (skor x bobot)")
    for r in hasil["rincian"]:
        print(f"  {r['label']:<16} {angka_id(r['skor'], 0):>5} x {angka_id(r['bobot'], 0):>3}% = {angka_id(r['kontribusi'], 1):>5}")
    catatan(
        "Total: "
        + " + ".join(angka_id(r["kontribusi"], 1) for r in hasil["rincian"])
        + " = "
        + angka_id(hasil["total"], 1)
    )

    tren = tren_risiko(d, setelan["bobot"])
    if tren:
        bagian("Tren skor")
        skala = max([s for _, s in tren] + [1])
        for th, skor in tren:
            print(f"  {th}  {biru('#' * max(1, int(round(skor / skala * 20))))} {persen(skor)}")
        if len(tren) > 1:
            print(f"  Perubahan {tren[0][0]} ke {tren[-1][0]}: {poin(tren[-1][1] - tren[0][1])} poin")

    bagian("Rekomendasi (urut prioritas)")
    urut = sorted(hasil["rincian"], key=lambda r: -r["kontribusi"])
    for i, r in enumerate(urut, 1):
        if r["kunci"] == "fraud":
            print(f"  {i}. Ditinjau: periksa selisih data realisasi dengan bukti pendukung "
                  f"(kontribusi {angka_id(r['kontribusi'], 1)} poin). Ini indikasi, bukan kesimpulan fraud.")
        elif r["kunci"] == "keuangan":
            print(f"  {i}. Perkuat penerimaan daerah: kejar realisasi pajak dan tinjau target "
                  f"(kontribusi {angka_id(r['kontribusi'], 1)} poin).")
        elif r["kunci"] == "kepatuhan":
            print(f"  {i}. Perkuat pengawasan kepatuhan wajib pajak dan pendataan objek pajak "
                  f"(kontribusi {angka_id(r['kontribusi'], 1)} poin).")
        else:
            print(f"  {i}. Digitalkan pencatatan realisasi agar tidak manual dan tidak terlambat "
                  f"(kontribusi {angka_id(r['kontribusi'], 1)} poin).")
    catatan("Aplikasi tidak menyimpulkan fraud tanpa bukti; temuan ditulis sebagai indikasi.")

    if ai_aktif() and tanya_ya("Penjelasan AI untuk hasil ini?", "y"):
        jelaskan_dengan_ai(
            store,
            nama,
            tahun,
            "Jelaskan hasil analisis risiko ini: dari mana skor berasal, penyebab terbesar, "
            "rekomendasi berurutan prioritas, dan perkiraan skor setelah perbaikan. Sebutkan asumsi.",
        )


# ---------------------------------------------------------------------------
# Perbandingan
# ---------------------------------------------------------------------------

def tampil_perbandingan(store):
    judul("Perbandingan Daerah", "Semua daerah memakai rumus dan definisi data yang sama")
    nama_semua = sorted(store["daerah"])
    if len(nama_semua) < 2:
        print(kuning("  Butuh minimal 2 daerah. Tambah lewat menu 7 (Data & Impor)."))
        catatan("Data contoh (menu 7 > 5) berisi Kab. Contoh A dan Kab. Contoh B.")
        return
    for i, n in enumerate(nama_semua, 1):
        print(f"  {i}) {n}")
    jawab = tanya("Pilih daerah (pisahkan dengan koma, mis. 1,2)", "1,2")
    pilihan = []
    for potong in jawab.replace(" ", "").split(","):
        if potong.isdigit() and 1 <= int(potong) <= len(nama_semua):
            nama = nama_semua[int(potong) - 1]
            if nama not in pilihan:
                pilihan.append(nama)
    if len(pilihan) < 2:
        print(kuning("  Pilih minimal 2 daerah."))
        return

    tahun_semua = sorted({t for n in pilihan for t in semua_tahun(store["daerah"][n])})
    if not tahun_semua:
        print(kuning("  Belum ada data untuk dibandingkan."))
        return
    jawab = tanya("Tahun (" + ", ".join(str(t) for t in tahun_semua) + ")", str(tahun_semua[-1]))
    try:
        tahun = int(jawab)
    except ValueError:
        tahun = tahun_semua[-1]

    bobot = store["pengaturan"]["bobot"]
    data = []
    for n in pilihan:
        d = store["daerah"][n]
        keu = rasio_keuangan(d, tahun) or {}
        risiko = skor_risiko(d, tahun, bobot) or {}
        pajak = analisis_pajak(d, tahun)
        data.append(
            {
                "nama": n,
                "pad": keu.get("pad"),
                "pertumbuhan": keu.get("pertumbuhan"),
                "kemandirian": keu.get("kemandirian"),
                "efektivitas": keu.get("efektivitas"),
                "desentralisasi": keu.get("desentralisasi"),
                "risiko": risiko.get("total"),
                "capaian_pajak": pajak.get("capaian"),
            }
        )

    bagian(f"Indikator {tahun}")
    dasar = data[0]
    for d in data[1:]:
        print(redup(f"  {d['nama']} dibanding {dasar['nama']}"))
        print(f"    PAD            {rp(d['pad'])}  ({rp_tanda((d['pad'] or 0) - (dasar['pad'] or 0))})")
        print(f"    Pertumbuhan    {persen(d['pertumbuhan'])}  ({poin((d['pertumbuhan'] or 0) - (dasar['pertumbuhan'] or 0))} poin)")
        print(f"    Kemandirian    {persen(d['kemandirian'])}  ({poin((d['kemandirian'] or 0) - (dasar['kemandirian'] or 0))} poin)")
        print(f"    Efektivitas    {persen(d['efektivitas'])}  ({poin((d['efektivitas'] or 0) - (dasar['efektivitas'] or 0))} poin)")
        print(f"    Capaian pajak  {persen(d['capaian_pajak'])}  ({poin((d['capaian_pajak'] or 0) - (dasar['capaian_pajak'] or 0))} poin)")
        print(f"    Skor risiko    {persen(d['risiko'])}  ({poin((d['risiko'] or 0) - (dasar['risiko'] or 0))} poin)")

    bagian("Tren PAD")
    skala = max([max([float(r.get("pad") or 0) for r in store["daerah"][n].get("keuangan", [])] + [1]) for n in pilihan])
    for n in pilihan:
        print(f"  {tebal(n)}")
        for r in sorted(store["daerah"][n].get("keuangan", []), key=lambda x: int(x["tahun"])):
            pad = float(r.get("pad") or 0)
            print(f"    {int(r['tahun'])}  {biru('#' * max(1, int(round(pad / skala * 18))))} {rp(pad)}")

    bagian("Temuan")
    if dasar.get("pad") is not None and data[1].get("pad") is not None:
        selisih_pad = data[1]["pad"] - dasar["pad"]
        if selisih_pad > 0:
            posisi = "lebih rendah " + rp(abs(selisih_pad))
        elif selisih_pad < 0:
            posisi = "lebih tinggi " + rp(abs(selisih_pad))
        else:
            posisi = "sama besar"
        print(f"  PAD {dasar['nama']} {posisi} dibanding {data[1]['nama']} pada {tahun}.")
    print("  Perbandingan paling adil untuk daerah sejenis dengan definisi data yang sama.")
    catatan("Aplikasi tidak menebak penyebab tanpa data: unggah rincian pajak tiap daerah untuk analisis lebih dalam.")

    if ai_aktif() and tanya_ya("Penjelasan AI perbandingan ini?", "y"):
        jelaskan_dengan_ai(
            store,
            pilihan[0],
            tahun,
            "Bandingkan " + " dan ".join(pilihan) + ": sebut perbedaan utama, penyebab yang bisa "
            "dibaca dari data, apa yang perlu dicek, dan solusi. Sebutkan asumsi dan batas data.",
        )


# ---------------------------------------------------------------------------
# Chat AI
# ---------------------------------------------------------------------------

def ai_aktif():
    if OpenAI is None:
        return False
    return bool(os.getenv("OPENAI_API_KEY") or os.getenv("RISKOVA_API_KEY"))


def ai_klien():
    kunci = os.getenv("OPENAI_API_KEY") or os.getenv("RISKOVA_API_KEY")
    if OpenAI is None or not kunci:
        return None
    argumen = {"api_key": kunci}
    alamat = os.getenv("OPENAI_BASE_URL") or os.getenv("RISKOVA_BASE_URL")
    if alamat:
        argumen["base_url"] = alamat
    return OpenAI(**argumen)


def pesan_galat(e):
    kode = getattr(e, "status_code", None)
    if kode == 401:
        return "API key ditolak (401). Periksa OPENAI_API_KEY / RISKOVA_API_KEY."
    if kode == 403:
        return "Akses ditolak (403). Cek izin key atau akses model."
    if kode == 404:
        return "Model atau alamat API tidak ditemukan (404). Cek OPENAI_BASE_URL dan nama model."
    if kode == 429:
        return "Batas pemakaian atau kuota (429). Coba lagi nanti atau cek saldo."
    return f"Gagal menghubungi AI ({type(e).__name__}): {e}"


def tanya_ai(pesan, model):
    klien = ai_klien()
    if klien is None:
        return None
    try:
        aliran = klien.chat.completions.create(
            model=model, messages=pesan, temperature=0.3, stream=True
        )
        kumpulan = []
        for potong in aliran:
            if not potong.choices:
                continue
            isi = potong.choices[0].delta.content
            if isi:
                print(isi, end="", flush=True)
                kumpulan.append(isi)
        print()
        hasil = "".join(kumpulan).strip()
        return hasil or None
    except Exception as e:  # pesan galat dibuat ramah untuk pengguna
        print(merah("  ! " + pesan_galat(e)))
        return None


def konteks_data(store, nama, tahun):
    if not nama or nama not in store["daerah"]:
        return "Belum ada daerah aktif."
    d = store["daerah"][nama]
    if tahun is None:
        daftar = semua_tahun(d)
        tahun = daftar[-1] if daftar else None
    baris = [f"DAERAH: {nama}", f"SEKTOR: {d.get('sektor', '-')}", f"TAHUN ANALISIS: {tahun}", ""]

    keu = rasio_keuangan(d, tahun) if tahun else None
    if keu:
        baris.append("KEUANGAN")
        baris.append(
            f"- PAD {rp(keu['pad'])}; target {rp(keu['target'])}; transfer {rp(keu['transfer'])}; "
            f"total pendapatan {rp(keu['total'])}"
        )
        baris.append(f"- Kemandirian {persen(keu['kemandirian'])} ({kategori_kemandirian(keu['kemandirian'])})")
        baris.append(f"- Efektivitas PAD {persen(keu['efektivitas'])} ({kategori_efektivitas(keu['efektivitas'])})")
        if keu["pertumbuhan"] is not None:
            baris.append(
                f"- Pertumbuhan PAD {persen(keu['pertumbuhan'])} ({kategori_pertumbuhan(keu['pertumbuhan'])}), "
                f"selisih {rp_tanda(keu['delta_pad'])} dari {keu['tahun_lalu']}"
            )
        baris.append(f"- Desentralisasi {persen(keu['desentralisasi'])}")
        penyebab = penyebab_perubahan_pad(d, tahun)
        if penyebab:
            baris.append("- Penyebab perubahan PAD per jenis pajak:")
            for p in penyebab:
                porsi = persen(p["porsi"]) if p["porsi"] is not None else "-"
                baris.append(f"  * {p['jenis']}: {rp_tanda(p['delta'])} ({porsi} dari perubahan)")
    else:
        baris.append("KEUANGAN: data belum tersedia")

    pajak = analisis_pajak(d, tahun) if tahun else {"baris": []}
    if pajak["baris"]:
        baris.append("")
        baris.append("PAJAK")
        baris.append(
            f"- Potensi {rp(pajak['potensi'])}; realisasi {rp(pajak['realisasi'])}; "
            f"selisih {rp(pajak['selisih'])}; capaian {persen(pajak['capaian'])}"
        )
        for b in pajak["baris"]:
            baris.append(
                f"  * {b['jenis']} tarif {angka_id(b['tarif'], 2)}%; potensi {rp(b['potensi'])}; "
                f"realisasi {rp(b['realisasi'])}; capaian {persen(b['capaian'])}; selisih {rp(b['selisih'])}"
            )
    else:
        baris.append("PAJAK: data belum tersedia")

    risiko = skor_risiko(d, tahun, store["pengaturan"]["bobot"]) if tahun else None
    if risiko:
        baris.append("")
        baris.append("RISIKO")
        baris.append(
            f"- Skor total {persen(risiko['total'])} "
            f"({level_risiko(risiko['total'], store['pengaturan']['batas'])})"
        )
        for r in risiko["rincian"]:
            baris.append(
                f"  * {r['label']}: skor {angka_id(r['skor'], 0)}, bobot {angka_id(r['bobot'], 0)}%, "
                f"kontribusi {angka_id(r['kontribusi'], 1)}"
            )
    else:
        baris.append("RISIKO: data belum tersedia")

    return "\n".join(baris)


def jelaskan_dengan_ai(store, nama, tahun, pertanyaan):
    print()
    print(tebal(biru("Penjelasan AI:")))
    pesan = [
        {"role": "system", "content": store["pengaturan"]["instruksi"]},
        {
            "role": "system",
            "content": "KONTEKS DATA (dihitung sistem, jangan diubah angkanya):\n"
            + konteks_data(store, nama, tahun),
        },
        {"role": "user", "content": pertanyaan},
    ]
    tanya_ai(pesan, store["pengaturan"]["model"])


def muat_chat():
    if not CHAT_FILE.exists():
        return []
    try:
        isi = json.loads(CHAT_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    sesi = isi.get("sesi", []) if isinstance(isi, dict) else []
    return sesi if isinstance(sesi, list) else []


def simpan_chat(sesi_semua):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CHAT_FILE.write_text(json.dumps({"sesi": sesi_semua}, ensure_ascii=False, indent=2), encoding="utf-8")


def menu_chat(store):
    judul("Chat AI", "Tanya bebas soal data yang sudah dimasukkan")
    if not ai_aktif():
        print(kuning("  AI belum aktif."))
        catatan("Set OPENAI_API_KEY (atau RISKOVA_API_KEY), lalu jalankan ulang app.py.")
        catatan("Tanpa AI, menu analisis dan laporan tetap berfungsi penuh.")
        if not tanya_ya("Tetap buka chat tanpa AI?", "t"):
            return

    nama, d = ambil_daerah(store)
    sesi_semua = muat_chat()
    sesi = None
    if sesi_semua:
        print()
        print(tebal("  Riwayat chat (terbaru di bawah):"))
        tampil = sesi_semua[-8:]
        for i, s in enumerate(tampil, 1):
            print(f"   {i}) {s.get('judul', '(tanpa judul)')}  {redup(s.get('diubah', ''))}")
        print(f"   {tebal('b')}) Chat baru")
        pilihan = tanya("Pilih nomor atau b", "b")
        if pilihan.lower() != "b" and pilihan.isdigit():
            indeks = int(pilihan) - 1
            if 0 <= indeks < len(tampil):
                sesi = tampil[indeks]

    if sesi is None:
        tahun = semua_tahun(d)[-1] if d else None
        sesi = {
            "id": uuid.uuid4().hex[:8],
            "judul": "(chat baru)",
            "dibuat": sekarang(),
            "diubah": sekarang(),
            "daerah": nama,
            "tahun": tahun,
            "pesan": [],
        }
        sesi_semua.append(sesi)
        simpan_chat(sesi_semua)

    print()
    catatan("Perintah: /ringkasan  /hapus  /menu  /keluar")
    while True:
        try:
            teks = input("\n" + tebal(biru("kamu > "))).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not teks:
            continue
        if teks in ("/keluar", "/menu", "/exit", "/q"):
            simpan_chat(sesi_semua)
            return
        if teks == "/ringkasan":
            print(konteks_data(store, sesi.get("daerah") or nama, sesi.get("tahun")))
            continue
        if teks == "/hapus":
            if tanya_ya("Hapus seluruh isi chat ini?", "t"):
                sesi["pesan"] = []
                sesi["judul"] = "(chat baru)"
                simpan_chat(sesi_semua)
                print(hijau("  Riwayat chat dihapus."))
            continue
        if teks == "/bantuan":
            print("  /ringkasan  lihat data yang dipakai AI")
            print("  /hapus      hapus isi chat ini")
            print("  /keluar     kembali ke menu utama")
            continue

        pesan = [{"role": "system", "content": store["pengaturan"]["instruksi"]}]
        if sesi.get("daerah") in store["daerah"]:
            pesan.append(
                {
                    "role": "system",
                    "content": "KONTEKS DATA (dihitung sistem, jangan diubah angkanya):\n"
                    + konteks_data(store, sesi["daerah"], sesi.get("tahun")),
                }
            )
        pesan.extend(sesi["pesan"][-16:])
        pesan.append({"role": "user", "content": teks})

        print(tebal(biru("riskova > ")), end="")
        jawab = tanya_ai(pesan, store["pengaturan"]["model"])
        if jawab is None:
            if not ai_aktif():
                print(kuning("  (AI tidak aktif, pesan tidak disimpan)"))
            continue
        sesi["pesan"].append({"role": "user", "content": teks})
        sesi["pesan"].append({"role": "assistant", "content": jawab})
        if sesi["judul"] in ("(chat baru)", ""):
            sesi["judul"] = teks[:48]
        sesi["diubah"] = sekarang()
        simpan_chat(sesi_semua)


# ---------------------------------------------------------------------------
# Laporan
# ---------------------------------------------------------------------------

def tabel_md(kepala, baris):
    teks = ["| " + " | ".join(kepala) + " |", "|" + "---|" * len(kepala)]
    for b in baris:
        teks.append("| " + " | ".join(str(x) for x in b) + " |")
    return teks


def buat_laporan(store, nama, d, tahun, narasi=None):
    keu = rasio_keuangan(d, tahun)
    pajak = analisis_pajak(d, tahun)
    risiko = skor_risiko(d, tahun, store["pengaturan"]["bobot"])
    penyebab = penyebab_perubahan_pad(d, tahun)

    baris = [
        "# RISKOVA AI - Laporan Analisis",
        "",
        f"- Daerah/perusahaan: **{nama}**",
        f"- Sektor: {d.get('sektor', '-')}",
        f"- Tahun analisis: **{tahun}**",
        f"- Dibuat: {sekarang()}",
        "",
        "> Angka dihitung sistem dengan rumus yang ditulis di bawah. Hasil ini alat bantu,",
        "> bukan pengganti audit atau konsultasi pajak.",
        "",
        "## 1. Keuangan",
        "",
    ]
    if keu:
        baris += tabel_md(
            ["Ukuran", "Nilai", "Kategori", "Cara hitung"],
            [
                ["Kemandirian daerah", persen(keu["kemandirian"]), kategori_kemandirian(keu["kemandirian"]),
                 f"{rp(keu['pad'])} / {rp(keu['transfer'])}"],
                ["Efektivitas PAD", persen(keu["efektivitas"]), kategori_efektivitas(keu["efektivitas"]),
                 f"{rp(keu['pad'])} / {rp(keu['target'])}"],
                ["Pertumbuhan PAD", persen(keu["pertumbuhan"]), kategori_pertumbuhan(keu["pertumbuhan"]),
                 f"({rp(keu['pad'])} - {rp(keu['pad_lalu'])}) / {rp(keu['pad_lalu'])}"
                 if keu["pertumbuhan"] is not None else "butuh data tahun sebelumnya"],
                ["Desentralisasi fiskal", persen(keu["desentralisasi"]),
                 kategori_desentralisasi(keu["desentralisasi"]), f"{rp(keu['pad'])} / {rp(keu['total'])}"],
            ],
        )
        baris += ["", f"**Temuan:** PAD {rp(keu['pad'])} dari target {rp(keu['target'])} "
                      f"(efektivitas {persen(keu['efektivitas'])})."]
        if penyebab:
            baris += ["", "**Penyebab (urut dari yang terbesar):**", ""]
            for p in penyebab:
                baris.append(f"- {p['jenis']}: {rp_tanda(p['delta'])} ({keterangan_porsi(p)})")
        baris += ["", "**Solusi:**", ""]
        for s in saran_keuangan(keu, penyebab):
            baris.append(f"- {s}")
    else:
        baris.append("Data keuangan belum tersedia.")

    baris += ["", "## 2. Pajak", ""]
    if pajak["baris"]:
        baris += tabel_md(
            ["Jenis", "Golongan", "Tarif", "Dasar pengenaan", "Potensi", "Realisasi", "Capaian", "Selisih"],
            [
                [b["jenis"], b["golongan"], angka_id(b["tarif"], 2) + "%", rp(b["dasar"]),
                 rp(b["potensi"]), rp(b["realisasi"]), persen(b["capaian"]), rp(b["selisih"])]
                for b in pajak["baris"]
            ],
        )
        baris += [
            "",
            f"**Total:** potensi {rp(pajak['potensi'])}, realisasi {rp(pajak['realisasi'])}, "
            f"selisih {rp(pajak['selisih'])}, capaian {persen(pajak['capaian'])}.",
            "",
            "Tarif bersifat ilustrasi dan harus diisi dari Perda yang berlaku. Hasil perhitungan "
            "pajak perlu ditinjau tenaga pajak sebelum dipakai untuk pelaporan resmi.",
        ]
    else:
        baris.append("Data pajak belum tersedia.")

    baris += ["", "## 3. Risiko", ""]
    if risiko:
        baris += tabel_md(
            ["Komponen", "Skor", "Bobot", "Kontribusi"],
            [[r["label"], angka_id(r["skor"], 0), angka_id(r["bobot"], 0) + "%", angka_id(r["kontribusi"], 1)]
             for r in risiko["rincian"]]
            + [["**Total**", "", "", f"**{persen(risiko['total'])}**"]],
        )
        baris += ["", f"Tingkat risiko: **{level_risiko(risiko['total'], store['pengaturan']['batas'])}**.",
                  "", "Indikasi fraud hanya untuk ditinjau, bukan kesimpulan."]
        tren = tren_risiko(d, store["pengaturan"]["bobot"])
        if tren:
            baris += ["", "Tren skor: " + ", ".join(f"{th} {persen(s)}" for th, s in tren) + "."]
    else:
        baris.append("Data risiko belum tersedia.")

    if narasi:
        baris += ["", "## 4. Ringkasan AI", "", narasi]

    baris += ["", "---", "", "RISKOVA AI - dari angka ke keputusan."]

    LAPORAN_DIR.mkdir(parents=True, exist_ok=True)
    slug = "".join(ch if ch.isalnum() else "_" for ch in nama.lower()).strip("_") or "daerah"
    jalur = LAPORAN_DIR / f"riskova_{slug}_{tahun}.md"
    jalur.write_text("\n".join(baris) + "\n", encoding="utf-8")

    csv_jalur = LAPORAN_DIR / f"riskova_{slug}_{tahun}.csv"
    with csv_jalur.open("w", newline="", encoding="utf-8") as berkas:
        penulis = csv.writer(berkas)
        penulis.writerow(["indikator", "nilai"])
        penulis.writerow(["daerah", nama])
        penulis.writerow(["tahun", tahun])
        if keu:
            penulis.writerow(["pad", f"{keu['pad']:.0f}"])
            penulis.writerow(["target_pad", f"{keu['target']:.0f}"])
            penulis.writerow(["kemandirian_persen", f"{keu['kemandirian']:.2f}" if keu["kemandirian"] is not None else ""])
            penulis.writerow(["efektivitas_persen", f"{keu['efektivitas']:.2f}" if keu["efektivitas"] is not None else ""])
            penulis.writerow(["pertumbuhan_persen", f"{keu['pertumbuhan']:.2f}" if keu["pertumbuhan"] is not None else ""])
            penulis.writerow(["desentralisasi_persen", f"{keu['desentralisasi']:.2f}" if keu["desentralisasi"] is not None else ""])
        if risiko:
            penulis.writerow(["skor_risiko", f"{risiko['total']:.2f}"])
        penulis.writerow(["capaian_pajak_persen", f"{pajak['capaian']:.2f}" if pajak["capaian"] is not None else ""])

    return jalur, csv_jalur


def menu_laporan(store):
    judul("Laporan", "Menyusun laporan Markdown dan CSV ringkasan")
    nama, d = pastikan_daerah(store)
    tahun = pilih_tahun(d)
    if tahun is None:
        print(kuning("  Belum ada data untuk dilaporkan."))
        return
    narasi = None
    if ai_aktif() and tanya_ya("Tambahkan ringkasan AI ke laporan?", "y"):
        print(tebal(biru("riskova > ")), end="")
        narasi = tanya_ai(
            [
                {"role": "system", "content": store["pengaturan"]["instruksi"]},
                {
                    "role": "system",
                    "content": "KONTEKS DATA (dihitung sistem):\n" + konteks_data(store, nama, tahun),
                },
                {
                    "role": "user",
                    "content": "Tulis ringkasan 5-8 kalimat untuk laporan: temuan utama, penyebab, "
                    "solusi berurutan prioritas, dan batas data.",
                },
            ],
            store["pengaturan"]["model"],
        )
    jalur, csv_jalur = buat_laporan(store, nama, d, tahun, narasi)
    print()
    print(hijau(f"  Laporan: {jalur}"))
    print(hijau(f"  Ringkasan CSV: {csv_jalur}"))


# ---------------------------------------------------------------------------
# Data dan impor
# ---------------------------------------------------------------------------

def isi_keuangan(d):
    tahun = tanya_angka("Tahun data keuangan")
    if tahun is None:
        return
    tahun = int(tahun)
    lama = baris_keuangan(d, tahun) or {}
    pad = tanya_angka("PAD realisasi", lama.get("pad"))
    target = tanya_angka("Target PAD", lama.get("target_pad"))
    transfer = tanya_angka("Transfer pusat/daerah", lama.get("transfer"))
    total = tanya_angka("Total pendapatan", lama.get("total_pendapatan"))
    baru = {
        "tahun": tahun,
        "pad": pad or 0,
        "target_pad": target or 0,
        "transfer": transfer or 0,
        "total_pendapatan": total or 0,
    }
    d["keuangan"] = [r for r in d.get("keuangan", []) if int(r["tahun"]) != tahun]
    d["keuangan"].append(baru)
    d["keuangan"].sort(key=lambda r: int(r["tahun"]))
    print(hijau(f"  Data keuangan {tahun} disimpan."))


def isi_pajak(d):
    tahun = tanya_angka("Tahun data pajak")
    if tahun is None:
        return
    tahun = int(tahun)
    jenis = tanya("Jenis pajak (mis. Hotel)")
    if not jenis:
        print(kuning("  Jenis pajak wajib diisi."))
        return
    golongan = tanya("Golongan", "umum")
    tarif = tanya_angka("Tarif (%)", 10) or 0
    dasar = tanya_angka("Dasar pengenaan (omzet/perkiraan)", 0) or 0
    realisasi = tanya_angka("Realisasi pajak", 0) or 0
    batas = tanya_angka("Batas maksimum tarif menurut UU HKPD (%)", 10)
    sumber = tanya("Sumber aturan (Perda No./Tahun)", "-")
    d["pajak"] = [
        r
        for r in d.get("pajak", [])
        if not (int(r["tahun"]) == tahun and str(r.get("jenis", "")).lower() == jenis.lower())
    ]
    d["pajak"].append(
        {
            "tahun": tahun,
            "jenis": jenis,
            "golongan": golongan,
            "tarif": tarif,
            "dasar": dasar,
            "realisasi": realisasi,
            "batas_hkpd": batas,
            "sumber": sumber,
        }
    )
    d["pajak"].sort(key=lambda r: (int(r["tahun"]), str(r["jenis"])))
    print(hijau(f"  Data pajak {jenis} {tahun} disimpan."))


def isi_risiko(d):
    tahun = tanya_angka("Tahun skor risiko")
    if tahun is None:
        return
    tahun = int(tahun)
    lama = baris_risiko(d, tahun) or {}
    print(redup("  Skor 0-100 untuk tiap komponen."))
    keuangan = tanya_angka("Skor keuangan", lama.get("keuangan")) or 0
    kepatuhan = tanya_angka("Skor kepatuhan", lama.get("kepatuhan")) or 0
    operasional = tanya_angka("Skor operasional", lama.get("operasional")) or 0
    fraud = tanya_angka("Skor indikasi fraud", lama.get("fraud")) or 0
    d["risiko"] = [r for r in d.get("risiko", []) if int(r["tahun"]) != tahun]
    d["risiko"].append(
        {
            "tahun": tahun,
            "keuangan": keuangan,
            "kepatuhan": kepatuhan,
            "operasional": operasional,
            "fraud": fraud,
        }
    )
    d["risiko"].sort(key=lambda r: int(r["tahun"]))
    print(hijau(f"  Skor risiko {tahun} disimpan."))


# ---------------------------------------------------------------------------
# Impor berkas: CSV, Excel, PDF, Word
#
# Satu berkas bisa berisi banyak tabel (banyak sheet Excel, banyak tabel Word,
# beberapa tabel dalam satu PDF). Semua tabel dibaca, jenisnya ditebak, lalu
# diimpor sekaligus. Berkas dipilih dari daftar folder umum, jadi tidak perlu
# mengetik path panjang.
#
# Pustaka di bawah ini opsional. Kalau belum terpasang, aplikasi tetap jalan
# dan hanya format itu yang menampilkan pesan "pip install ...".
# ---------------------------------------------------------------------------

ALIAS_KOLOM = {
    # kolom umum
    "tahun": "tahun",
    "tahun anggaran": "tahun",
    "tahun data": "tahun",
    "tahun pajak": "tahun",
    "ta": "tahun",
    "periode": "tahun",
    "year": "tahun",
    "daerah": "daerah",
    "nama daerah": "daerah",
    "nama pemda": "daerah",
    "pemda": "daerah",
    "kabupaten": "daerah",
    "kota": "daerah",
    "instansi": "daerah",
    "perusahaan": "daerah",
    "unit": "daerah",
    # keuangan
    "pad": "pad",
    "pendapatan asli daerah": "pad",
    "realisasi pad": "pad",
    "pad realisasi": "pad",
    "pendapatan asli daerah pad": "pad",
    "target pad": "target_pad",
    "target pendapatan asli daerah": "target_pad",
    "target": "target_pad",
    "target penerimaan": "target_pad",
    "anggaran pad": "target_pad",
    "transfer": "transfer",
    "dana transfer": "transfer",
    "transfer pusat": "transfer",
    "transfer ke daerah": "transfer",
    "tkd": "transfer",
    "total pendapatan": "total_pendapatan",
    "pendapatan total": "total_pendapatan",
    "jumlah pendapatan": "total_pendapatan",
    "total penerimaan": "total_pendapatan",
    "total": "total_pendapatan",
    # pajak
    "jenis": "jenis",
    "jenis pajak": "jenis",
    "jenis pajak daerah": "jenis",
    "nama pajak": "jenis",
    "pajak": "jenis",
    "objek pajak": "jenis",
    "golongan": "golongan",
    "kategori": "golongan",
    "sub jenis": "golongan",
    "tarif": "tarif",
    "tarif pajak": "tarif",
    "tarif pajak persen": "tarif",
    "persentase": "tarif",
    "dasar": "dasar",
    "dasar pengenaan": "dasar",
    "dasar pengenaan pajak": "dasar",
    "dpp": "dasar",
    "omzet": "dasar",
    "perkiraan omzet": "dasar",
    "nilai dasar": "dasar",
    "potensi dasar": "dasar",
    "realisasi": "realisasi",
    "realisasi pajak": "realisasi",
    "penerimaan pajak": "realisasi",
    "realisasi penerimaan": "realisasi",
    "batas hkpd": "batas_hkpd",
    "batas hkpd persen": "batas_hkpd",
    "batas maksimum": "batas_hkpd",
    "batas maksimum tarif": "batas_hkpd",
    "batas tarif": "batas_hkpd",
    "batas uu hkpd": "batas_hkpd",
    "sumber": "sumber",
    "sumber aturan": "sumber",
    "perda": "sumber",
    "dasar hukum": "sumber",
    "aturan": "sumber",
    # risiko
    "keuangan": "keuangan",
    "skor keuangan": "keuangan",
    "kepatuhan": "kepatuhan",
    "skor kepatuhan": "kepatuhan",
    "operasional": "operasional",
    "skor operasional": "operasional",
    "fraud": "fraud",
    "indikasi fraud": "fraud",
    "skor fraud": "fraud",
    "skor indikasi fraud": "fraud",
}

KUNCI_BAKU = set(ALIAS_KOLOM.values())

EKSTENSI_IMPOR = (".csv", ".tsv", ".txt", ".xlsx", ".xlsm", ".xls", ".docx", ".pdf")


class BacaError(Exception):
    """Kesalahan baca berkas; pesannya sudah siap ditampilkan ke pengguna."""


def _butuh_paket(paket, format_):
    return (
        f"Format {format_} butuh paket '{paket}'.\n"
        f"     Pasang dulu: pip install {paket}"
    )


def normal_kolom(judul):
    """'Target PAD (Rp)' -> target_pad, 'Tarif (%)' -> tarif."""
    teks = str(judul if judul is not None else "").lower().replace("%", " persen ")
    teks = re.sub(r"[^0-9a-z]+", " ", teks)
    teks = re.sub(r"\brp\b", " ", teks)
    teks = " ".join(teks.split())
    if teks in ALIAS_KOLOM:
        return ALIAS_KOLOM[teks]
    if teks.endswith(" persen") and teks[:-7].strip() in ALIAS_KOLOM:
        return ALIAS_KOLOM[teks[:-7].strip()]
    return teks.replace(" ", "_")


def _judul_cocok(sel):
    kunci = [normal_kolom(x) for x in sel]
    if "tahun" in kunci:
        return True
    return len({k for k in kunci if k in KUNCI_BAKU}) >= 3


def _cari_judul(grid):
    for i, baris in enumerate(grid[:20]):
        if _judul_cocok(baris):
            return i
    return None


def _pecah_tabel(grid):
    """Bagi grid jadi beberapa tabel: setiap baris judul memulai tabel baru."""
    tabel = []
    sekarang = None
    for baris in grid:
        if not any(str(x).strip() for x in baris):
            continue
        if _judul_cocok(baris):
            if sekarang is not None and len(sekarang) >= 2:
                tabel.append(sekarang)
            sekarang = [baris]
        elif sekarang is not None:
            sekarang.append(baris)
    if sekarang is not None and len(sekarang) >= 2:
        tabel.append(sekarang)
    return tabel


def _tabel_dari_grid(grid):
    """Ubah grid baris/kolom (list list) jadi (kolom baku, list dict)."""
    grid = [b for b in grid if any(str(x).strip() for x in b)]
    if not grid:
        raise BacaError("Tidak ada baris yang bisa dibaca.")
    idx = _cari_judul(grid)
    if idx is None:
        idx = 0
    kolom = [normal_kolom(x) for x in grid[idx]]
    baris = []
    for b in grid[idx + 1:]:
        if not any(str(x).strip() for x in b):
            continue
        rek = {}
        for i, kunci in enumerate(kolom):
            if not kunci or kunci == "no":
                continue
            if kunci in rek and str(rek[kunci]).strip():
                continue
            rek[kunci] = b[i] if i < len(b) else ""
        baris.append(rek)
    return kolom, baris


def _tabel_dari_grid_berkas(grid, sumber, cadangan=False):
    """Grid satu lembar/tabel -> daftar tabel siap impor."""
    hasil = []
    for potong in _pecah_tabel(grid):
        kolom, baris = _tabel_dari_grid(potong)
        if baris:
            hasil.append({"sumber": sumber, "kolom": kolom, "baris": baris})
    if not hasil and cadangan:
        kolom, baris = _tabel_dari_grid(grid)
        if baris:
            hasil.append({"sumber": sumber, "kolom": kolom, "baris": baris})
    return hasil


def _beri_nomor(tabel_semua):
    """Beri akhiran 'tabel 1/2' bila satu sumber berisi beberapa tabel."""
    if len(tabel_semua) < 2:
        return tabel_semua
    for i, tabel in enumerate(tabel_semua, 1):
        tabel["sumber"] = f"{tabel['sumber']} · tabel {i}"
    return tabel_semua


def _pecah_baris(teks):
    if "\t" in teks:
        sel = [x.strip() for x in teks.split("\t")]
        while sel and not sel[-1]:
            sel.pop()
        return sel
    for pembatas in ("|", ";"):
        if pembatas in teks:
            sel = [x.strip() for x in teks.split(pembatas)]
            while sel and not sel[0]:
                sel.pop(0)
            while sel and not sel[-1]:
                sel.pop()
            return sel
    if re.search(r"\s{2,}", teks):
        return [x.strip() for x in re.split(r"\s{2,}", teks.strip())]
    return [teks.strip()]


def _tabel_dari_teks(teks, sumber="teks"):
    """Tebak tabel dari teks polos (hasil ekstraksi PDF / paragraf Word)."""
    baris = [b.strip() for b in teks.splitlines() if b.strip()]
    judul = None
    sisa = []
    for i, b in enumerate(baris):
        sel = _pecah_baris(b)
        if len(sel) >= 2 and _judul_cocok(sel):
            judul = sel
            sisa = baris[i + 1:]
            break
    if judul is None:
        raise BacaError(
            "Tabel tidak bisa dipisah otomatis dari teks berkas ini.\n"
            "     Simpan ulang sebagai Excel/CSV, atau pakai tabel berpemisah\n"
            "     tab / titik koma / garis tegak (|) supaya bisa dibaca."
        )
    grid = [judul]
    for b in sisa:
        sel = _pecah_baris(b)
        if len(sel) < 2:
            continue
        if len(sel) > len(judul):
            sel = sel[: len(judul) - 1] + [" ".join(sel[len(judul) - 1:])]
        elif len(sel) < len(judul):
            sel = sel + [""] * (len(judul) - len(sel))
        grid.append(sel)
    return _tabel_dari_grid_berkas(grid, sumber, cadangan=True)


def baca_tabel_csv(path):
    try:
        teks = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        teks = path.read_text(encoding="latin-1")
    if not teks.strip():
        raise BacaError("Berkas kosong.")
    contoh = "\n".join(teks.splitlines()[:20])
    try:
        pembatas = csv.Sniffer().sniff(contoh, delimiters=",;\t|").delimiter
    except csv.Error:
        pembatas = ","
    grid = [
        r for r in csv.reader(teks.splitlines(), delimiter=pembatas)
        if any(str(x).strip() for x in r)
    ]
    return _tabel_dari_grid_berkas(grid, path.name, cadangan=True)


def baca_tabel_excel(path):
    """Baca SEMUA sheet; tiap sheet bisa berisi beberapa tabel."""
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise BacaError(_butuh_paket("openpyxl", "Excel (.xlsx/.xlsm)"))
    try:
        buku = load_workbook(path, read_only=True, data_only=True)
    except Exception as e:  # berkas rusak / terkunci
        raise BacaError(f"Excel tidak bisa dibuka: {e}")
    hasil = []
    for nama in list(buku.sheetnames):
        grid = []
        for baris_sel in buku[nama].iter_rows():
            nilai = []
            for sel in baris_sel:
                v = sel.value
                format_sel = str(getattr(sel, "number_format", "") or "")
                if isinstance(v, (int, float)) and "%" in format_sel:
                    v = v * 100 if abs(v) <= 1 else v
                nilai.append("" if v is None else v)
            while nilai and str(nilai[-1]).strip() == "":
                nilai.pop()
            if any(str(x).strip() for x in nilai):
                grid.append(nilai)
        if grid:
            hasil += _beri_nomor(_tabel_dari_grid_berkas(grid, f"{path.name} · {nama}"))
    buku.close()
    if not hasil:
        raise BacaError(
            "Tidak ada tabel data di Excel ini.\n"
            "     Judul kolom harus memuat nama seperti: tahun, pad, target pad,\n"
            "     jenis, tarif, dasar, realisasi, keuangan, kepatuhan."
        )
    return hasil


def baca_tabel_xls(path):
    try:
        import xlrd
    except ImportError:
        raise BacaError(_butuh_paket("xlrd", "Excel lama (.xls)"))
    try:
        buku = xlrd.open_workbook(str(path))
    except Exception as e:
        raise BacaError(f"File .xls tidak bisa dibuka: {e}")
    hasil = []
    for idx in range(buku.nsheets):
        lembar = buku.sheet_by_index(idx)
        grid = []
        for r in range(lembar.nrows):
            nilai = [lembar.cell_value(r, c) for c in range(lembar.ncols)]
            if any(str(x).strip() for x in nilai):
                grid.append(nilai)
        if grid:
            for tabel in _beri_nomor(_tabel_dari_grid_berkas(grid, f"{path.name} · {lembar.name}")):
                # xlrd menyimpan sel persen sebagai pecahan (0,1 = 10%)
                for kunci in ("tarif", "batas_hkpd"):
                    for b in tabel["baris"]:
                        v = b.get(kunci)
                        if isinstance(v, (int, float)) and 0 < v < 1:
                            b[kunci] = v * 100
                hasil.append(tabel)
    if not hasil:
        raise BacaError("Tidak ada tabel data di file .xls ini.")
    return hasil


def baca_tabel_word(path):
    """Baca .docx tanpa python-docx: cukup zip + XML (aman di Termux)."""
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    try:
        with zipfile.ZipFile(path) as berkas:
            isi = berkas.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        raise BacaError("Berkas bukan .docx yang valid (format .doc lama belum didukung).")
    try:
        akar = ET.fromstring(isi)
    except ET.ParseError as e:
        raise BacaError(f"XML Word tidak bisa dibaca: {e}")

    def teks_paragraf(p):
        return "".join(t.text or "" for t in p.iter(ns + "t")).strip()

    hasil = []
    nomor = 0
    for tbl in akar.iter(ns + "tbl"):
        isi_tabel = []
        for tr in tbl.findall(ns + "tr"):
            sel = []
            for tc in tr.findall(ns + "tc"):
                bagian_sel = [teks_paragraf(p) for p in tc.iter(ns + "p")]
                sel.append(" ".join(x for x in bagian_sel if x).strip())
            if any(sel):
                isi_tabel.append(sel)
        if not isi_tabel:
            continue
        nomor += 1
        hasil += _tabel_dari_grid_berkas(isi_tabel, f"{path.name} · tabel {nomor}")
    if hasil:
        return hasil

    teks = "\n".join(teks_paragraf(p) for p in akar.iter(ns + "p"))
    if not teks.strip():
        raise BacaError("Dokumen Word kosong.")
    return _tabel_dari_teks(teks, path.name)


def _pdf_grid(pembaca):
    """Susun grid dari posisi teks PDF: kolom dipisah jarak horizontal."""
    grid = []
    for hal in pembaca.pages:
        potongan = []

        def sebelum(operator, args, cm, tm):
            nama = operator.decode("latin-1") if isinstance(operator, bytes) else str(operator)
            teks = None
            if nama == "Tj" and args:
                teks = args[0]
            elif nama == "TJ" and args and isinstance(args[0], (list, tuple)):
                teks = "".join(
                    (x.decode("latin-1", "replace") if isinstance(x, bytes) else x)
                    for x in args[0]
                    if isinstance(x, (str, bytes))
                )
            if isinstance(teks, bytes):
                teks = teks.decode("latin-1", "replace")
            if isinstance(teks, str) and teks.strip():
                potongan.append((round(float(tm[5]), 1), round(float(tm[4]), 1), teks.strip()))

        try:
            hal.extract_text(visitor_operand_before=sebelum)
        except Exception:
            continue
        potongan.sort(key=lambda x: (-x[0], x[1]))
        kelompok = []
        for y, x, t in potongan:
            if kelompok and abs(kelompok[-1][0] - y) <= 3:
                kelompok[-1][1].append((x, t))
            else:
                kelompok.append([y, [(x, t)]])
        for _, isi in kelompok:
            isi.sort()
            bagian = []
            x_akhir = None
            for x, t in isi:
                if x_akhir is not None and x - x_akhir > 9:
                    bagian.append(t)
                elif bagian:
                    bagian[-1] = (bagian[-1] + " " + t).strip()
                else:
                    bagian.append(t)
                x_akhir = x + 3.2 * len(t)
            sel = bagian
            if len(sel) == 1:
                sel = _pecah_baris(sel[0])
            grid.append(sel)
    return grid


def baca_tabel_pdf(path):
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            from PyPDF2 import PdfReader
        except ImportError:
            raise BacaError(_butuh_paket("pypdf", "PDF"))
    try:
        pembaca = PdfReader(str(path))
    except Exception as e:
        raise BacaError(f"PDF tidak bisa dibaca: {e}")
    grid = _pdf_grid(pembaca)
    hasil = _beri_nomor(_tabel_dari_grid_berkas(grid, path.name)) if grid else []
    if hasil:
        return hasil
    try:
        teks = "\n".join((hal.extract_text() or "") for hal in pembaca.pages)
    except Exception as e:
        raise BacaError(f"Teks PDF tidak bisa dibaca: {e}")
    if not teks.strip():
        raise BacaError(
            "PDF tidak punya teks yang bisa diambil (kemungkinan hasil scan/gambar).\n"
            "     Salin tabelnya ke Excel/CSV, atau pakai PDF yang teksnya bisa dipilih."
        )
    return _tabel_dari_teks(teks, path.name)


def baca_semua_tabel(path):
    """Kembalikan daftar tabel dari satu berkas apa pun yang didukung."""
    akhiran = path.suffix.lower()
    if akhiran in (".csv", ".tsv", ".txt"):
        return baca_tabel_csv(path)
    if akhiran in (".xlsx", ".xlsm"):
        return baca_tabel_excel(path)
    if akhiran == ".xls":
        return baca_tabel_xls(path)
    if akhiran == ".docx":
        return baca_tabel_word(path)
    if akhiran == ".pdf":
        return baca_tabel_pdf(path)
    if akhiran in (".doc", ".odt", ".ods"):
        raise BacaError("Format .doc/.odt/.ods belum didukung. Simpan ulang sebagai .docx / .xlsx / .pdf.")
    raise BacaError(
        f"Format '{akhiran or 'tanpa akhiran'}' belum didukung.\n"
        "     Gunakan: .csv .tsv .xlsx .xls .docx .pdf"
    )


def tebak_jenis(kolom):
    kunci = {k for k in kolom if k}
    if "jenis" in kunci and ({"dasar", "tarif", "realisasi"} & kunci):
        return "pajak"
    if len({"keuangan", "kepatuhan", "operasional", "fraud"} & kunci) >= 2:
        return "risiko"
    if {"pad", "target_pad", "transfer", "total_pendapatan"} & kunci:
        return "keuangan"
    return None


def _tahun_teks(nilai):
    if hasattr(nilai, "year") and not isinstance(nilai, str):
        return int(nilai.year)
    teks = "" if nilai is None else str(nilai).strip()
    if not teks:
        raise ValueError("kolom tahun kosong")
    try:
        return int(float(teks.replace(",", ".")))
    except ValueError:
        cocok = re.search(r"(19|20)\d{2}", teks)
        if cocok:
            return int(cocok.group(0))
        raise ValueError(f"tahun '{teks}' tidak dikenali")


def _angka_sel(nilai, bawaan=0.0):
    if nilai is None:
        return bawaan
    if isinstance(nilai, str) and not nilai.strip():
        return bawaan
    return angka(nilai)


def _teks_sel(nilai, bawaan="-"):
    teks = "" if nilai is None else str(nilai).strip()
    return teks or bawaan


def urutkan_data(d):
    if d.get("keuangan"):
        d["keuangan"].sort(key=lambda r: int(r["tahun"]))
    if d.get("pajak"):
        d["pajak"].sort(key=lambda r: (int(r["tahun"]), str(r.get("jenis", ""))))
    if d.get("risiko"):
        d["risiko"].sort(key=lambda r: int(r["tahun"]))


def terapkan_baris(d, jenis, baris):
    """Masukkan satu baris hasil baca berkas ke data satu daerah."""
    tahun = _tahun_teks(baris.get("tahun"))
    if jenis == "keuangan":
        d.setdefault("keuangan", [])
        d["keuangan"] = [r for r in d["keuangan"] if int(r["tahun"]) != tahun]
        d["keuangan"].append(
            {
                "tahun": tahun,
                "pad": _angka_sel(baris.get("pad")),
                "target_pad": _angka_sel(baris.get("target_pad")),
                "transfer": _angka_sel(baris.get("transfer")),
                "total_pendapatan": _angka_sel(baris.get("total_pendapatan")),
            }
        )
    elif jenis == "pajak":
        nama_jenis = _teks_sel(baris.get("jenis"), "Lainnya")
        d.setdefault("pajak", [])
        d["pajak"] = [
            r
            for r in d["pajak"]
            if not (int(r["tahun"]) == tahun and str(r.get("jenis", "")).lower() == nama_jenis.lower())
        ]
        d["pajak"].append(
            {
                "tahun": tahun,
                "jenis": nama_jenis,
                "golongan": _teks_sel(baris.get("golongan")),
                "tarif": _angka_sel(baris.get("tarif")),
                "dasar": _angka_sel(baris.get("dasar")),
                "realisasi": _angka_sel(baris.get("realisasi")),
                "batas_hkpd": _angka_sel(baris.get("batas_hkpd")),
                "sumber": _teks_sel(baris.get("sumber")),
            }
        )
    elif jenis == "risiko":
        d.setdefault("risiko", [])
        d["risiko"] = [r for r in d["risiko"] if int(r["tahun"]) != tahun]
        d["risiko"].append(
            {
                "tahun": tahun,
                "keuangan": _angka_sel(baris.get("keuangan")),
                "kepatuhan": _angka_sel(baris.get("kepatuhan")),
                "operasional": _angka_sel(baris.get("operasional")),
                "fraud": _angka_sel(baris.get("fraud")),
            }
        )
    else:
        raise ValueError(f"jenis data '{jenis}' tidak dikenal")


def _daerah_impor(store, nama):
    nama = str(nama if nama is not None else "").strip()
    if not nama:
        return None
    if nama not in store["daerah"]:
        store["daerah"][nama] = {
            "nama": nama,
            "sektor": "Pemerintah Daerah",
            "keuangan": [],
            "pajak": [],
            "risiko": [],
        }
        print(hijau(f"  Daerah baru dari berkas: {nama}"))
    return store["daerah"][nama]


# ---------------------------------------------------------------------------
# Unggah berkas (pilih dari folder, tanpa mengetik path)
# ---------------------------------------------------------------------------

def folder_unggah():
    """Folder yang biasa berisi berkas unduhan / dokumen."""
    rumah = Path.home()
    kandidat = [
        BASE_DIR,
        rumah / "Download",
        rumah / "Downloads",
        rumah / "Documents",
        rumah / "Dokumen",
        rumah / "storage" / "downloads",
        rumah / "storage" / "shared",
        Path("/sdcard/Download"),
        Path("/sdcard/Documents"),
        Path("/storage/emulated/0/Download"),
        Path("/storage/emulated/0/Documents"),
    ]
    hasil = []
    for folder in kandidat:
        try:
            if folder.is_dir() and folder not in hasil:
                hasil.append(folder)
        except OSError:
            continue
    return hasil


def _ukuran_berkas(byte):
    if byte >= 1_000_000:
        return f"{byte / 1_000_000:.1f} MB"
    return f"{max(1, byte // 1000)} KB"


def _daftar_berkas_unggah():
    """Berkas yang didukung di folder umum, terbaru dulu."""
    unik = {}
    for folder in folder_unggah():
        try:
            isi = list(folder.iterdir())
        except OSError:
            continue
        for p in isi:
            try:
                if not p.is_file() or p.suffix.lower() not in EKSTENSI_IMPOR:
                    continue
                kunci = str(p.resolve()).lower()
                if kunci in unik:
                    continue
                stat = p.stat()
            except OSError:
                continue
            unik[kunci] = (stat.st_mtime, p, stat.st_size)
    urut = sorted(unik.values(), key=lambda x: -x[0])[:30]
    return urut


def pilih_berkas_unggah():
    """Pilih satu/banyak berkas: nomor dari daftar, path, atau folder."""
    while True:
        urut = _daftar_berkas_unggah()
        print()
        if urut:
            print(tebal("  Berkas yang bisa diunggah:"))
            for i, (_, p, ukuran) in enumerate(urut, 1):
                print(f"  {i:>2}) {p.name[:38]:<38} {_ukuran_berkas(ukuran):>7}  {redup(str(p.parent))}")
        else:
            print(kuning("  Tidak ada berkas CSV/Excel/Word/PDF di folder umum."))
        print(redup("  Ketik nomor (boleh 1,3), path lengkap, atau folder untuk semua berkas."))
        jawab = tanya("Berkas", "").strip().strip('"').strip("'")
        if not jawab:
            return []
        if re.fullmatch(r"[\d,\s]+", jawab):
            dipilih = []
            for potong in jawab.replace(" ", "").split(","):
                if potong.isdigit() and 1 <= int(potong) <= len(urut):
                    p = urut[int(potong) - 1][1]
                    if p not in dipilih:
                        dipilih.append(p)
            if not dipilih:
                print(kuning("  Nomor itu tidak ada di daftar."))
                continue
            return dipilih

        path = Path(jawab).expanduser()
        if not path.is_absolute() and not path.exists():
            for dasar in (BASE_DIR, Path.home(), Path("/sdcard"), Path("/storage/emulated/0")):
                if (dasar / path).exists():
                    path = dasar / path
                    break
        if path.is_dir():
            isi = []
            for p in sorted(path.iterdir(), key=lambda x: -x.stat().st_mtime if x.is_file() else 0):
                if p.is_file() and p.suffix.lower() in EKSTENSI_IMPOR:
                    isi.append(p)
            if not isi:
                print(kuning(f"  Tidak ada berkas yang didukung di {path}"))
                continue
            print(hijau(f"  {len(isi)} berkas ditemukan di {path}"))
            return isi[:50]
        if path.is_file():
            if path.suffix.lower() not in EKSTENSI_IMPOR:
                print(kuning(f"  Format {path.suffix or '(tanpa akhiran)'} belum didukung. "
                             "Gunakan: " + " ".join(EKSTENSI_IMPOR)))
                continue
            return [path]
        print(merah(f"  Berkas tidak ditemukan: {path}"))
        print(redup("  Contoh: /sdcard/Download/data.xlsx"))


def impor_berkas(store, d):
    """Unggah berkas, baca SEMUA tabelnya, lalu impor sekaligus."""
    print(redup("  Format: CSV, Excel (.xlsx/.xlsm/.xls), Word (.docx), PDF bertabel teks."))
    paths = pilih_berkas_unggah()
    if not paths:
        print(kuning("  Tidak ada berkas dipilih."))
        return

    siap = []
    tanpa_jenis = []
    for path in paths:
        try:
            tabel_semua = baca_semua_tabel(path)
        except BacaError as e:
            print(merah(f"  {path.name}: {e}"))
            continue
        except Exception as e:  # jaring pengaman: jangan sampai aplikasi mati
            print(merah(f"  {path.name}: gagal dibaca ({type(e).__name__}: {e})"))
            continue
        if not tabel_semua:
            print(kuning(f"  {path.name}: tidak ada tabel data yang dikenali."))
            continue
        print()
        print(tebal(f"  {path.name}: {len(tabel_semua)} tabel ditemukan"))
        for tabel in tabel_semua:
            jenis = tebak_jenis(tabel["kolom"])
            kolom_teks = ", ".join(k for k in tabel["kolom"] if k) or "-"
            print(f"    - {tabel['sumber']}: {len(tabel['baris'])} baris | {jenis or 'jenis belum dikenali'}")
            print(redup(f"      kolom: {kolom_teks}"))
            if jenis:
                siap.append((tabel, jenis))
            else:
                tanpa_jenis.append(tabel)

    for tabel in list(tanpa_jenis):
        print()
        print(kuning(f"  Tabel ini jenisnya belum dikenali: {tabel['sumber']}"))
        print(redup("    kolom: " + (", ".join(k for k in tabel["kolom"] if k) or "-")))
        jawab = tanya("Jenis data (keuangan/pajak/risiko, kosongkan untuk lewati)", "").strip().lower()
        if jawab in ("keuangan", "pajak", "risiko"):
            siap.append((tabel, jawab))
        else:
            print(redup("    tabel dilewati."))

    if not siap:
        print()
        print(kuning("  Tidak ada data yang bisa diimpor."))
        catatan("Judul kolom yang dikenali: tahun, pad, target pad, transfer, total pendapatan,")
        catatan("jenis, golongan, tarif, dasar, realisasi, batas hkpd, sumber, keuangan,")
        catatan("kepatuhan, operasional, fraud — plus kolom 'daerah' kalau berkas berisi banyak daerah.")
        return

    jumlah = {}
    for tabel, jenis in siap:
        jumlah[jenis] = jumlah.get(jenis, 0) + len(tabel["baris"])
    ringkasan = ", ".join(f"{j} {n} baris" for j, n in jumlah.items())
    print()
    print(tebal(f"  Akan diimpor: {ringkasan} dari {len(paths)} berkas"))
    print(redup(f"  Daerah tujuan: {d.get('nama', '-')} (kecuali baris yang punya kolom 'daerah')"))
    if not tanya_ya("Lanjut impor?", "y"):
        return

    masuk, lewat = 0, 0
    for tabel, jenis in siap:
        pakai_daerah = "daerah" in {k for k in tabel["kolom"] if k}
        for b in tabel["baris"]:
            target = d
            if pakai_daerah:
                target = _daerah_impor(store, b.get("daerah")) or d
            try:
                terapkan_baris(target, jenis, b)
                masuk += 1
            except (ValueError, KeyError, TypeError) as e:
                lewat += 1
                if lewat <= 5:
                    print(kuning(f"  Baris dilewati ({e})."))
    for data_daerah in store.get("daerah", {}).values():
        urutkan_data(data_daerah)
    print(hijau(f"  Selesai: {masuk} baris masuk ke data."))
    if lewat:
        print(kuning(f"  {lewat} baris dilewati karena tahun/nilai tidak lengkap."))


def ekspor_template():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    template = {
        "template_keuangan.csv": [
            ["tahun", "pad", "target_pad", "transfer", "total_pendapatan"],
            ["2025", "351000000000", "381000000000", "1908000000000", "2399000000000"],
        ],
        "template_pajak.csv": [
            ["tahun", "jenis", "golongan", "tarif", "dasar", "realisasi", "batas_hkpd", "sumber"],
            ["2025", "Hotel", "umum", "10", "620000000000", "48000000000", "10", "Perda No. 1 Tahun 2023"],
        ],
        "template_risiko.csv": [
            ["tahun", "keuangan", "kepatuhan", "operasional", "fraud"],
            ["2025", "80", "76", "66", "58"],
        ],
    }
    for nama_berkas, isi in template.items():
        with (DATA_DIR / nama_berkas).open("w", newline="", encoding="utf-8") as berkas:
            csv.writer(berkas).writerows(isi)
        print(hijau(f"  Template: {DATA_DIR / nama_berkas}"))
    try:
        from openpyxl import Workbook
    except ImportError:
        print(kuning("  Template Excel dilewati: pasang dulu 'pip install openpyxl'."))
        return
    for nama_berkas, isi in template.items():
        buku = Workbook()
        lembar = buku.active
        lembar.title = nama_berkas.replace("template_", "").replace(".csv", "")
        for baris in isi:
            lembar.append(baris)
        jalur_xlsx = DATA_DIR / nama_berkas.replace(".csv", ".xlsx")
        buku.save(jalur_xlsx)
        print(hijau(f"  Template: {jalur_xlsx}"))
    catatan("Isi berkas template, lalu impor lewat menu Data & Impor > pilihan 4.")


def muat_contoh(store):
    """Data contoh sesuai dokumen konsep (semua angka hanya ilustrasi)."""
    a = {
        "nama": "Kab. Contoh A",
        "sektor": "Pemerintah Daerah",
        "keuangan": [
            {"tahun": 2022, "pad": 412e9, "target_pad": 420e9, "transfer": 2000e9, "total_pendapatan": 2500e9},
            {"tahun": 2023, "pad": 389e9, "target_pad": 405e9, "transfer": 1950e9, "total_pendapatan": 2450e9},
            {"tahun": 2024, "pad": 351e9, "target_pad": 381e9, "transfer": 1908e9, "total_pendapatan": 2399e9},
        ],
        "pajak": [
            {"tahun": 2023, "jenis": "Hotel", "golongan": "umum", "tarif": 10, "dasar": 720e9, "realisasi": 72e9, "batas_hkpd": 10, "sumber": "Perda (contoh)"},
            {"tahun": 2023, "jenis": "Restoran", "golongan": "umum", "tarif": 10, "dasar": 750e9, "realisasi": 75e9, "batas_hkpd": 10, "sumber": "Perda (contoh)"},
            {"tahun": 2023, "jenis": "Hiburan", "golongan": "bioskop", "tarif": 15, "dasar": 220e9, "realisasi": 33e9, "batas_hkpd": 15, "sumber": "Perda (contoh)"},
            {"tahun": 2023, "jenis": "Parkir", "golongan": "umum", "tarif": 10, "dasar": 140e9, "realisasi": 14e9, "batas_hkpd": 10, "sumber": "Perda (contoh)"},
            {"tahun": 2024, "jenis": "Hotel", "golongan": "umum", "tarif": 10, "dasar": 620e9, "realisasi": 48e9, "batas_hkpd": 10, "sumber": "Perda (contoh)"},
            {"tahun": 2024, "jenis": "Restoran", "golongan": "umum", "tarif": 10, "dasar": 700e9, "realisasi": 66e9, "batas_hkpd": 10, "sumber": "Perda (contoh)"},
            {"tahun": 2024, "jenis": "Hiburan", "golongan": "bioskop", "tarif": 15, "dasar": 200e9, "realisasi": 22e9, "batas_hkpd": 15, "sumber": "Perda (contoh)"},
            {"tahun": 2024, "jenis": "Parkir", "golongan": "umum", "tarif": 10, "dasar": 180e9, "realisasi": 17e9, "batas_hkpd": 10, "sumber": "Perda (contoh)"},
        ],
        "risiko": [
            {"tahun": 2022, "keuangan": 68, "kepatuhan": 64, "operasional": 51, "fraud": 49},
            {"tahun": 2023, "keuangan": 72, "kepatuhan": 72, "operasional": 58, "fraud": 51},
            {"tahun": 2024, "keuangan": 80, "kepatuhan": 76, "operasional": 66, "fraud": 58},
        ],
    }
    b = {
        "nama": "Kab. Contoh B",
        "sektor": "Pemerintah Daerah",
        "keuangan": [
            {"tahun": 2022, "pad": 305e9, "target_pad": 300e9, "transfer": 1700e9, "total_pendapatan": 2100e9},
            {"tahun": 2023, "pad": 330e9, "target_pad": 320e9, "transfer": 1680e9, "total_pendapatan": 2080e9},
            {"tahun": 2024, "pad": 352e9, "target_pad": 361e9, "transfer": 1676e9, "total_pendapatan": 2058e9},
        ],
        "pajak": [
            {"tahun": 2024, "jenis": "Hotel", "golongan": "umum", "tarif": 10, "dasar": 560e9, "realisasi": 51e9, "batas_hkpd": 10, "sumber": "Perda (contoh)"},
            {"tahun": 2024, "jenis": "Restoran", "golongan": "umum", "tarif": 10, "dasar": 620e9, "realisasi": 60e9, "batas_hkpd": 10, "sumber": "Perda (contoh)"},
            {"tahun": 2024, "jenis": "Hiburan", "golongan": "bioskop", "tarif": 15, "dasar": 150e9, "realisasi": 21e9, "batas_hkpd": 15, "sumber": "Perda (contoh)"},
        ],
        "risiko": [
            {"tahun": 2022, "keuangan": 46, "kepatuhan": 48, "operasional": 40, "fraud": 36},
            {"tahun": 2023, "keuangan": 48, "kepatuhan": 50, "operasional": 42, "fraud": 38},
            {"tahun": 2024, "keuangan": 50, "kepatuhan": 53, "operasional": 44, "fraud": 40},
        ],
    }
    store["daerah"][a["nama"]] = a
    store["daerah"][b["nama"]] = b
    store["aktif"] = a["nama"]


def hapus_daerah(store):
    nama_semua = sorted(store["daerah"])
    if not nama_semua:
        print(kuning("  Belum ada daerah."))
        return
    for i, n in enumerate(nama_semua, 1):
        print(f"  {i}) {n}")
    jawab = tanya("Hapus nomor berapa (kosongkan untuk batal)")
    if not jawab.isdigit() or not (1 <= int(jawab) <= len(nama_semua)):
        return
    nama = nama_semua[int(jawab) - 1]
    if tanya_ya(f"Hapus '{nama}' dan semua datanya?", "t"):
        store["daerah"].pop(nama, None)
        if store.get("aktif") == nama:
            store["aktif"] = sorted(store["daerah"])[0] if store["daerah"] else None
        print(hijau("  Daerah dihapus."))


def menu_data(store):
    while True:
        judul("Data & Impor")
        print("  1) Tambah/ubah data keuangan")
        print("  2) Tambah/ubah data pajak")
        print("  3) Tambah/ubah skor risiko")
        print("  4) Unggah / impor berkas (CSV, Excel, PDF, Word)")
        print("  5) Muat data contoh (Kab. Contoh A & B)")
        print("  6) Tambah daerah / ganti daerah aktif")
        print("  7) Hapus daerah")
        print("  8) Ekspor template CSV/Excel")
        print("  0) Kembali")
        catatan("Format: .csv .tsv .xlsx .xls .docx .pdf | satu berkas boleh berisi banyak tabel")
        pilihan = tanya("Pilih", "0")
        if pilihan == "0":
            return
        if pilihan == "5":
            muat_contoh(store)
            simpan_store(store)
            print(hijau("  Data contoh dimuat."))
            continue
        if pilihan == "8":
            ekspor_template()
            continue
        nama, d = pastikan_daerah(store)
        if pilihan == "1":
            isi_keuangan(d)
        elif pilihan == "2":
            isi_pajak(d)
        elif pilihan == "3":
            isi_risiko(d)
        elif pilihan == "4":
            impor_berkas(store, d)
        elif pilihan == "6":
            if store["daerah"]:
                print(redup("  Daerah yang ada: " + ", ".join(sorted(store["daerah"]))))
            tambah_daerah(store)
        elif pilihan == "7":
            hapus_daerah(store)
        simpan_store(store)


# ---------------------------------------------------------------------------
# Pengaturan
# ---------------------------------------------------------------------------

def menu_pengaturan(store):
    setelan = store["pengaturan"]
    while True:
        judul("Pengaturan")
        bobot = setelan["bobot"]
        batas = setelan["batas"]
        print(f"  Bobot risiko     keuangan {bobot.get('keuangan')}%, kepatuhan {bobot.get('kepatuhan')}%, "
              f"operasional {bobot.get('operasional')}%, fraud {bobot.get('fraud')}%")
        print(f"  Batas tingkat    sedang >= {batas.get('sedang')}, tinggi >= {batas.get('tinggi')}, "
              f"kritis >= {batas.get('kritis')}")
        print(f"  Model AI         {setelan.get('model')}")
        print(f"  AI aktif         {'ya' if ai_aktif() else 'belum (set OPENAI_API_KEY)'}")
        print("  1) Ubah bobot risiko")
        print("  2) Ubah batas tingkat risiko")
        print("  3) Ubah model AI")
        print("  4) Ubah instruksi AI")
        print("  5) Daftar tarif pajak (lihat)")
        print("  6) Hapus semua riwayat chat")
        print("  0) Kembali")
        pilihan = tanya("Pilih", "0")
        if pilihan == "0":
            return
        if pilihan == "1":
            total = 0.0
            baru = {}
            for kunci, label in KOMPONEN_RISIKO:
                nilai = tanya_angka(f"Bobot {label} (%)", bobot.get(kunci, 0))
                baru[kunci] = nilai if nilai is not None else 0
                total += baru[kunci]
            if abs(total - 100) > 0.01:
                print(kuning(f"  ! Total bobot {angka_id(total, 1)}%, sebaiknya 100% agar skor mudah dibaca."))
            setelan["bobot"] = baru
            simpan_store(store)
            print(hijau("  Bobot disimpan."))
        elif pilihan == "2":
            for kunci in ("sedang", "tinggi", "kritis"):
                nilai = tanya_angka(f"Batas {kunci} (skor >= nilai ini)", batas.get(kunci, 0))
                if nilai is not None:
                    batas[kunci] = nilai
            setelan["batas"] = batas
            simpan_store(store)
            print(hijau("  Batas tingkat disimpan."))
        elif pilihan == "3":
            setelan["model"] = tanya("Model AI", setelan["model"])
            simpan_store(store)
            print(hijau("  Model disimpan."))
        elif pilihan == "4":
            print(redup("  Kosongkan untuk kembali ke instruksi bawaan."))
            jawab = tanya("Instruksi baru")
            setelan["instruksi"] = jawab if jawab else INSTRUKSI_BAWAAN
            simpan_store(store)
            print(hijau("  Instruksi disimpan."))
        elif pilihan == "5":
            nama, d = pastikan_daerah(store)
            if d and d.get("pajak"):
                for r in sorted(d["pajak"], key=lambda x: (int(x["tahun"]), str(x["jenis"]))):
                    print(f"  {int(r['tahun'])}  {r['jenis']:<12} tarif {angka_id(float(r.get('tarif') or 0), 2):>5}%  "
                          f"batas {angka_id(float(r.get('batas_hkpd') or 0), 2):>5}%  {r.get('sumber', '-')}")
                catatan("Ubah tarif lewat menu 7 > 2 (Tambah/ubah data pajak).")
            else:
                print(kuning("  Belum ada data pajak."))
        elif pilihan == "6":
            if tanya_ya("Hapus semua riwayat chat?", "t"):
                simpan_chat([])
                print(hijau("  Riwayat chat dihapus."))


# ---------------------------------------------------------------------------
# Aplikasi utama
# ---------------------------------------------------------------------------

def sambut():
    print()
    print(tebal(biru("  RISKOVA AI  ") + "Dari angka ke keputusan"))
    print(redup("  Analisis keuangan, pajak, risiko, dan perbandingan daerah."))
    print(redup("  Angka dihitung sistem; AI menjelaskan artinya."))
    if not ai_aktif():
        print()
        print(kuning("  AI belum aktif. Analisis angka tetap bisa dipakai."))
        if OpenAI is None:
            print(redup("  Paket openai belum terpasang: pip install -r requirements.txt"))
        else:
            print(redup("  Aktifkan: export OPENAI_API_KEY=... lalu jalankan ulang."))


def garis_status(store):
    nama, d = ambil_daerah(store)
    print()
    if not nama:
        print(kuning("  Belum ada daerah aktif."))
        return
    tahun = semua_tahun(d)
    rentang = f" | data {tahun[0]}-{tahun[-1]}" if tahun else " | belum ada data"
    print(redup(f"  Daerah aktif: {nama}{rentang}"))


def utama():
    store = muat_store()
    sambut()

    if not store["daerah"]:
        if tanya_ya("Muat data contoh (Kab. Contoh A & B)?", "y"):
            muat_contoh(store)
            simpan_store(store)
            print(hijau("  Data contoh dimuat. Coba menu 2 sampai 5."))
        else:
            tambah_daerah(store)
            simpan_store(store)

    while True:
        garis_status(store)
        print()
        print(f"  {tebal('1')}) Chat AI            {tebal('5')}) Perbandingan")
        print(f"  {tebal('2')}) Analisis Keuangan  {tebal('6')}) Laporan")
        print(f"  {tebal('3')}) Analisis Pajak     {tebal('7')}) Data & Impor")
        print(f"  {tebal('4')}) Analisis Risiko    {tebal('8')}) Pengaturan")
        print(f"  {tebal('0')}) Keluar")
        pilihan = tanya("Menu", "0")

        if pilihan == "0":
            print()
            print("  Sampai jumpa. Data tersimpan di data/riskova.json")
            return
        if pilihan == "1":
            menu_chat(store)
        elif pilihan == "2":
            nama, d = pastikan_daerah(store)
            tampil_keuangan(store, nama, d)
        elif pilihan == "3":
            nama, d = pastikan_daerah(store)
            tampil_pajak(store, nama, d)
        elif pilihan == "4":
            nama, d = pastikan_daerah(store)
            tampil_risiko(store, nama, d)
        elif pilihan == "5":
            tampil_perbandingan(store)
        elif pilihan == "6":
            menu_laporan(store)
        elif pilihan == "7":
            menu_data(store)
        elif pilihan == "8":
            menu_pengaturan(store)
        else:
            print(kuning("  Menu tidak dikenal."))
        simpan_store(store)


if __name__ == "__main__":
    try:
        utama()
    except KeyboardInterrupt:
        print("\n  Dibatalkan. Data yang sudah disimpan tetap aman.")
