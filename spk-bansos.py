import hashlib
import math
import os
import random
import re
import shutil
import sqlite3
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import pandas as pd
from fpdf import FPDF


# ==============================================================================
# 1. KONFIGURASI TEMA & PALET WARNA SOFT
# ==============================================================================
class Theme:
    BG_MAIN = "#F5F7F6"          # Soft off-white latar utama
    BG_SIDEBAR = "#FFFFFF"       # Putih bersih sidebar & card
    BG_CARD = "#FFFFFF"
    BG_SUBTLE = "#F8FAFC"        # Permukaan tabel / input halus
    BORDER = "#E2E8F0"           # Border halus card

    PRIMARY = "#26705F"          # Deep teal utama dengan kontras teks yang kuat
    PRIMARY_HOVER = "#1F584B"
    PRIMARY_LIGHT = "#E6F2EF"    # Soft sage tint untuk highlight

    SECONDARY = "#2D64B3"        # Blue TOPSIS dengan kontras teks yang lebih baik
    SECONDARY_LIGHT = "#EFF6FF"

    TEXT_DARK = "#1E293B"        # Teks utama kontras tinggi
    TEXT_MUTED = "#64748B"       # Teks sekunder / keterangan
    TEXT_WHITE = "#FFFFFF"

    SUCCESS = "#15803D"
    SUCCESS_BG = "#DCFCE7"
    WARNING = "#B45309"
    WARNING_BG = "#FEF3C7"
    DANGER = "#B91C1C"
    DANGER_BG = "#FEE2E2"

    FONT_BODY = "Segoe UI"
    FONT_HEADING = "Bahnschrift"
    FONT_FAMILY = FONT_BODY  # alias; gunakan FONT_BODY untuk teks biasa


matplotlib.rcParams["font.family"] = Theme.FONT_BODY


# ==============================================================================
# 2. ATURAN SKORING & KONVERSI 10 KRITERIA (SKALA 1 - 5)
# ==============================================================================
class ScoringConverter:
    """
    Mengelola definisi 10 kriteria baku dan konversi otomatis dari input mentah
    (numerik maupun kategori) menjadi skala penilaian standar 1 - 5.
    """

    DEFAULT_CRITERIA = [
        {
            "code": "C1",
            "key": "umur",
            "name": "Umur",
            "weight": 8.0,
            "ctype": "Benefit",
            "input_type": "numeric",
            "unit": "Tahun",
            "description": "Usia kepala keluarga/pemohon. Lansia (>=60 th) mendapat prioritas skor tertinggi.",
            "options": [
                ("Lansia (>= 60 Tahun)", 5),
                ("Pra-Lansia (50 - 59 Tahun)", 4),
                ("Dewasa Madya (40 - 49 Tahun)", 3),
                ("Dewasa Muda (30 - 39 Tahun)", 2),
                ("Usia Produktif Awal (< 30 Tahun)", 1),
            ],
        },
        {
            "code": "C2",
            "key": "pekerjaan",
            "name": "Pekerjaan",
            "weight": 10.0,
            "ctype": "Benefit",
            "input_type": "choice",
            "unit": "Kategori",
            "description": "Tingkat kerentanan mata pencaharian. Tidak bekerja/serabutan mendapat skor tertinggi.",
            "options": [
                ("Tidak Bekerja / Lansia Tidak Produktif", 5),
                ("Buruh Harian Lepas / Pekerja Serabutan", 4),
                ("Petani / Nelayan Kecil / Pedagang Mikro", 3),
                ("Karyawan Swasta / Wiraswasta Kecil", 2),
                ("ASN / TNI / Polri / Pegawai Tetap BUMN", 1),
            ],
        },
        {
            "code": "C3",
            "key": "status_perkawinan",
            "name": "Status Perkawinan",
            "weight": 7.0,
            "ctype": "Benefit",
            "input_type": "choice",
            "unit": "Kategori",
            "description": "Kerentanan struktur keluarga. Kepala keluarga tunggal/janda/duda lansia lebih rentan.",
            "options": [
                ("Janda / Duda Lansia (Kepala Keluarga Tunggal)", 5),
                ("Cerai Mati (Menanggung Keluarga)", 4),
                ("Cerai Hidup", 3),
                ("Kawin / Menikah", 2),
                ("Belum Kawin", 1),
            ],
        },
        {
            "code": "C4",
            "key": "pendapatan",
            "name": "Pendapatan",
            "weight": 18.0,
            "ctype": "Cost",
            "input_type": "numeric",
            "unit": "Rp/Bulan",
            "description": "Total penghasilan bulanan rumah tangga (Rp). Bertipe Cost: pendapatan kecil lebih diprioritaskan.",
            "options": [
                ("< Rp 750.000 / bulan (Sangat Rendah)", 1),
                ("Rp 750.000 - Rp 1.500.000 / bulan (Rendah)", 2),
                ("Rp 1.500.001 - Rp 2.500.000 / bulan (Menengah Bawah)", 3),
                ("Rp 2.500.001 - Rp 4.000.000 / bulan (Cukup)", 4),
                ("> Rp 4.000.000 / bulan (Tinggi)", 5),
            ],
        },
        {
            "code": "C5",
            "key": "desil",
            "name": "Desil",
            "weight": 17.0,
            "ctype": "Cost",
            "input_type": "choice",
            "unit": "Peringkat",
            "description": "Kelompok desil kesejahteraan DTKS/P3KE. Bertipe Cost: Desil 1 (10% termiskin) paling diprioritaskan.",
            "options": [
                ("Desil 1 (Sangat Miskin / Ekstrem)", 1),
                ("Desil 2 (Miskin)", 2),
                ("Desil 3 (Hampir Miskin)", 3),
                ("Desil 4 (Rentan Miskin)", 4),
                ("Desil 5+ (Menengah / Sejahtera)", 5),
            ],
        },
        {
            "code": "C6",
            "key": "kondisi_rumah",
            "name": "Kondisi Rumah",
            "weight": 12.0,
            "ctype": "Benefit",
            "input_type": "choice",
            "unit": "Kategori",
            "description": "Kelayakan fisik tempat tinggal (lantai, dinding, atap, sanitasi). Tidak layak huni = skor 5.",
            "options": [
                ("Tidak Layak Huni (Lantai Tanah, Dinding Bambu/Kayu Lapuk)", 5),
                ("Semi Permanen Rusak / Atap Bocor", 4),
                ("Semi Permanen Sederhana Layak", 3),
                ("Permanen Sederhana", 2),
                ("Permanen Layak & Baik", 1),
            ],
        },
        {
            "code": "C7",
            "key": "jumlah_tanggungan",
            "name": "Jumlah Tanggungan",
            "weight": 10.0,
            "ctype": "Benefit",
            "input_type": "numeric",
            "unit": "Orang",
            "description": "Jumlah anggota keluarga yang menjadi tanggungan penuh kepala keluarga.",
            "options": [
                (">= 4 Orang Tanggungan", 5),
                ("3 Orang Tanggungan", 4),
                ("2 Orang Tanggungan", 3),
                ("1 Orang Tanggungan", 2),
                ("0 Orang Tanggungan", 1),
            ],
        },
        {
            "code": "C8",
            "key": "pendidikan",
            "name": "Pendidikan",
            "weight": 5.0,
            "ctype": "Benefit",
            "input_type": "choice",
            "unit": "Jenjang",
            "description": "Pendidikan terakhir kepala keluarga. Pendidikan rendah memiliki kerentanan ekonomi lebih tinggi.",
            "options": [
                ("Tidak Sekolah / SD Sederajat", 5),
                ("SMP / MTs Sederajat", 4),
                ("SMA / SMK / MA Sederajat", 3),
                ("Diploma (D1 / D2 / D3)", 2),
                ("Sarjana (S1 / D4) ke Atas", 1),
            ],
        },
        {
            "code": "C9",
            "key": "aset",
            "name": "Aset",
            "weight": 5.0,
            "ctype": "Cost",
            "input_type": "choice",
            "unit": "Kepemilikan",
            "description": "Kepemilikan aset berharga/kendaraan. Bertipe Cost: kepemilikan aset minimal lebih diprioritaskan.",
            "options": [
                ("Tidak Memiliki Aset Produktif / Kendaraan", 1),
                ("Sepeda / Aset Rumah Tangga Minimal (< Rp 2 Juta)", 2),
                ("Motor Tua / Aset Menengah (Rp 2 - 5 Juta)", 3),
                ("Motor Layak / Emas / Ternak (Rp 5 - 15 Juta)", 4),
                ("Mobil / Tanah Luas / Aset Tinggi (> Rp 15 Juta)", 5),
            ],
        },
        {
            "code": "C10",
            "key": "disabilitas",
            "name": "Disabilitas",
            "weight": 8.0,
            "ctype": "Benefit",
            "input_type": "choice",
            "unit": "Kondisi",
            "description": "Keberadaan anggota keluarga penyandang disabilitas atau penyakit kronis berat.",
            "options": [
                ("Disabilitas Berat / Ganda (>1 Anggota / Terlantar)", 5),
                ("Disabilitas Berat (1 Anggota Keluarga)", 4),
                ("Disabilitas Ringan / Sedang", 3),
                ("Penyakit Kronis Ringan / Lansia Rentan", 2),
                ("Tidak Ada Anggota Disabilitas", 1),
            ],
        },
    ]

    @classmethod
    def to_score(cls, key: str, raw_value) -> int:
        """Convert a valid raw value to a score; reject missing or ambiguous inputs."""
        if raw_value is None or str(raw_value).strip() == "":
            raise ValueError("Nilai wajib diisi.")

        val_str = str(raw_value).strip()
        crit_def = next((c for c in cls.DEFAULT_CRITERIA if c["key"] == key), None)
        if crit_def is None:
            raise ValueError(f"Kriteria '{key}' tidak dikenal.")

        if key in ("pekerjaan", "status_perkawinan", "kondisi_rumah", "pendidikan", "aset", "disabilitas"):
            try:
                num = float(val_str)
                if math.isfinite(num) and num.is_integer() and 1 <= num <= 5:
                    return int(num)
            except ValueError:
                pass

        if key == "umur":
            try:
                age = float(val_str.lower().replace("tahun", "").replace("th", "").strip())
                if not math.isfinite(age) or age < 0 or age > 120:
                    raise ValueError
                if age >= 60:
                    return 5
                if age >= 50:
                    return 4
                if age >= 40:
                    return 3
                if age >= 30:
                    return 2
                return 1
            except ValueError:
                raise ValueError("Umur harus berupa angka antara 0 dan 120 tahun.")

        if key == "pendapatan":
            try:
                clean_num = (
                    val_str.lower()
                    .replace("rp", "")
                    .replace(".", "")
                    .replace(",", "")
                    .replace("/bulan", "")
                    .strip()
                )
                inc = float(clean_num)
                if not math.isfinite(inc) or inc < 0:
                    raise ValueError
                if inc < 750000:
                    return 1
                if inc <= 1500000:
                    return 2
                if inc <= 2500000:
                    return 3
                if inc <= 4000000:
                    return 4
                return 5
            except ValueError:
                raise ValueError("Pendapatan harus berupa angka Rupiah yang tidak negatif.")

        if key == "desil":
            low = val_str.lower().strip()
            for desil, score in ((1, 1), (2, 2), (3, 3), (4, 4), (5, 5)):
                if desil == 5 and re.fullmatch(r"desil\s*5\+(?:\s.*)?|desil\s*5(?:\s.*)?", low):
                    return score
                if desil < 5 and re.fullmatch(rf"desil\s*{desil}(?:\b.*)?", low):
                    return score
            raise ValueError("Desil harus dipilih antara Desil 1 sampai Desil 5+.")

        if key == "jumlah_tanggungan":
            try:
                clean_t = val_str.lower().replace("orang", "").replace("tanggungan", "").strip()
                number = float(clean_t)
                if not math.isfinite(number) or not number.is_integer() or number < 0:
                    raise ValueError
                t = int(number)
                if t >= 4:
                    return 5
                if t == 3:
                    return 4
                if t == 2:
                    return 3
                if t == 1:
                    return 2
                return 1
            except ValueError:
                raise ValueError("Jumlah tanggungan harus berupa bilangan bulat >= 0.")

        low = val_str.lower()
        exact_matches = [
            score for label, score in crit_def["options"]
            if low == label.lower()
        ]
        if len(set(exact_matches)) == 1:
            return exact_matches[0]

        matches = [
            score for label, score in crit_def["options"]
            if low in label.lower()
            or label.lower().split("(")[0].strip() in low
        ]
        if len(set(matches)) == 1:
            return matches[0]
        raise ValueError(f"Nilai '{val_str}' tidak cocok dengan opsi kriteria {crit_def['name']}.")

    @classmethod
    def get_option_labels(cls, key: str) -> list[str]:
        crit = next((c for c in cls.DEFAULT_CRITERIA if c["key"] == key), None)
        return [opt[0] for opt in crit["options"]] if crit else []


# ==============================================================================
# 3. GENERATOR DATA DUMMY REALISTIS
# ==============================================================================
class DummyDataGenerator:
    FIRST_NAMES = [
        "Siti", "Budi", "Ahmad", "Sri", "Slamet", "Nurhayati", "Joko", "Sulastri",
        "Hendra", "Ratna", "Mulyadi", "Kartini", "Hasan", "Yuniarti", "Dedi",
        "Sumarni", "Ridwan", "Aminah", "Supriyadi", "Rohani", "Syamsul", "Marlina",
        "Zulkifli", "Halimah", "Rudi", "Ningsih", "Fauzi", "Mariani", "Irfan", "Lestari"
    ]
    LAST_NAMES = [
        "Santoso", "Wahyuni", "Hidayat", "Rahayu", "Siregar", "Nasution", "Pratama",
        "Wijaya", "Lubis", "Kusuma", "Saputra", "Handayani", "Simanjuntak", "Utami",
        "Harahap", "Setiawan", "Purba", "Nugroho", "Tarigan", "Permana"
    ]
    STREETS = [
        "Jl. Melati No. 12, Kel. Sukamaju",
        "Jl. Kenanga Gg. II No. 5, Kel. Merdeka",
        "Jl. Sudirman Blk. C No. 8, Kel. Karangsari",
        "Jl. Flamboyan No. 21, Kel. Bahagia",
        "Jl. Diponegoro Gg. Damai No. 3, Kel. Setia",
        "Jl. Mawar No. 17, Kel. Harapan Jaya",
        "Jl. Cempaka No. 9, Kel. Tanjung",
        "Jl. Anggrek No. 14, Kel. Bukit Indah",
    ]

    @classmethod
    def generate(cls, count: int = 15, existing_count: int = 0) -> list[dict]:
        """Menghasilkan daftar dictionary calon penerima bantuan sosial yang realistis."""
        records = []
        used_names = set()

        for idx in range(1, count + 1):
            seq = existing_count + idx
            code = f"ALT-{seq:03d}"
            nik = f"12720{random.randint(10000000000, 99999999999)}"

            while True:
                full_name = f"{random.choice(cls.FIRST_NAMES)} {random.choice(cls.LAST_NAMES)}"
                if full_name not in used_names:
                    used_names.add(full_name)
                    break

            alamat = random.choice(cls.STREETS)

            tier = random.choices(
                ["sangat_rentan", "rentan", "menengah_bawah", "cukup"],
                weights=[0.32, 0.33, 0.22, 0.13],
                k=1,
            )[0]

            if tier == "sangat_rentan":
                umur = random.randint(56, 78)
                pekerjaan = random.choice([
                    "Tidak Bekerja / Lansia Tidak Produktif",
                    "Buruh Harian Lepas / Pekerja Serabutan",
                ])
                status = random.choice([
                    "Janda / Duda Lansia (Kepala Keluarga Tunggal)",
                    "Cerai Mati (Menanggung Keluarga)",
                    "Kawin / Menikah",
                ])
                pendapatan = random.randrange(300000, 850000, 50000)
                desil = random.choice(["Desil 1 (Sangat Miskin / Ekstrem)", "Desil 2 (Miskin)"])
                rumah = random.choice([
                    "Tidak Layak Huni (Lantai Tanah, Dinding Bambu/Kayu Lapuk)",
                    "Semi Permanen Rusak / Atap Bocor",
                ])
                tanggungan = random.randint(2, 6)
                pendidikan = random.choice(["Tidak Sekolah / SD Sederajat", "SMP / MTs Sederajat"])
                aset = random.choice([
                    "Tidak Memiliki Aset Produktif / Kendaraan",
                    "Sepeda / Aset Rumah Tangga Minimal (< Rp 2 Juta)",
                ])
                disabilitas = random.choice([
                    "Disabilitas Berat / Ganda (>1 Anggota / Terlantar)",
                    "Disabilitas Berat (1 Anggota Keluarga)",
                    "Penyakit Kronis Ringan / Lansia Rentan",
                    "Tidak Ada Anggota Disabilitas",
                ])
            elif tier == "rentan":
                umur = random.randint(38, 62)
                pekerjaan = random.choice([
                    "Buruh Harian Lepas / Pekerja Serabutan",
                    "Petani / Nelayan Kecil / Pedagang Mikro",
                ])
                status = random.choice([
                    "Kawin / Menikah",
                    "Cerai Mati (Menanggung Keluarga)",
                    "Cerai Hidup",
                ])
                pendapatan = random.randrange(800000, 1650000, 50000)
                desil = random.choice(["Desil 2 (Miskin)", "Desil 3 (Hampir Miskin)"])
                rumah = random.choice([
                    "Semi Permanen Rusak / Atap Bocor",
                    "Semi Permanen Sederhana Layak",
                ])
                tanggungan = random.randint(2, 5)
                pendidikan = random.choice(["Tidak Sekolah / SD Sederajat", "SMP / MTs Sederajat", "SMA / SMK / MA Sederajat"])
                aset = random.choice([
                    "Sepeda / Aset Rumah Tangga Minimal (< Rp 2 Juta)",
                    "Motor Tua / Aset Menengah (Rp 2 - 5 Juta)",
                ])
                disabilitas = random.choice([
                    "Disabilitas Ringan / Sedang",
                    "Penyakit Kronis Ringan / Lansia Rentan",
                    "Tidak Ada Anggota Disabilitas",
                ])
            elif tier == "menengah_bawah":
                umur = random.randint(28, 52)
                pekerjaan = random.choice([
                    "Petani / Nelayan Kecil / Pedagang Mikro",
                    "Karyawan Swasta / Wiraswasta Kecil",
                ])
                status = random.choice(["Kawin / Menikah", "Cerai Hidup"])
                pendapatan = random.randrange(1600000, 2800000, 100000)
                desil = random.choice(["Desil 3 (Hampir Miskin)", "Desil 4 (Rentan Miskin)"])
                rumah = random.choice(["Semi Permanen Sederhana Layak", "Permanen Sederhana"])
                tanggungan = random.randint(1, 3)
                pendidikan = random.choice(["SMP / MTs Sederajat", "SMA / SMK / MA Sederajat"])
                aset = random.choice([
                    "Motor Tua / Aset Menengah (Rp 2 - 5 Juta)",
                    "Motor Layak / Emas / Ternak (Rp 5 - 15 Juta)",
                ])
                disabilitas = "Tidak Ada Anggota Disabilitas"
            else:
                umur = random.randint(25, 48)
                pekerjaan = random.choice([
                    "Karyawan Swasta / Wiraswasta Kecil",
                    "ASN / TNI / Polri / Pegawai Tetap BUMN",
                ])
                status = random.choice(["Kawin / Menikah", "Belum Kawin"])
                pendapatan = random.randrange(2800000, 5200000, 200000)
                desil = random.choice(["Desil 4 (Rentan Miskin)", "Desil 5+ (Menengah / Sejahtera)"])
                rumah = random.choice(["Permanen Sederhana", "Permanen Layak & Baik"])
                tanggungan = random.randint(0, 2)
                pendidikan = random.choice(["SMA / SMK / MA Sederajat", "Diploma (D1 / D2 / D3)", "Sarjana (S1 / D4) ke Atas"])
                aset = random.choice([
                    "Motor Layak / Emas / Ternak (Rp 5 - 15 Juta)",
                    "Mobil / Tanah Luas / Aset Tinggi (> Rp 15 Juta)",
                ])
                disabilitas = "Tidak Ada Anggota Disabilitas"

            raw_map = {
                "umur": str(umur),
                "pekerjaan": pekerjaan,
                "status_perkawinan": status,
                "pendapatan": str(pendapatan),
                "desil": desil,
                "kondisi_rumah": rumah,
                "jumlah_tanggungan": str(tanggungan),
                "pendidikan": pendidikan,
                "aset": aset,
                "disabilitas": disabilitas,
            }
            scores = {k: ScoringConverter.to_score(k, v) for k, v in raw_map.items()}

            records.append({
                "code": code,
                "nik": nik,
                "name": full_name,
                "alamat": alamat,
                "raw": raw_map,
                "scores": scores,
            })

        return records


# ==============================================================================
# 4. PENGELOLA DATABASE SQLITE LOKAL
# ==============================================================================
class ClosingSQLiteConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


class DatabaseManager:
    def __init__(self, db_path: str = "spk_bansos.db"):
        self.db_path = db_path
        self.init_db()

    def connect(self):
        conn = sqlite3.connect(self.db_path, factory=ClosingSQLiteConnection)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def hash_password(password: str) -> str:
        return hashlib.sha256(password.encode("utf-8")).hexdigest()

    def init_db(self):
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS criteria (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT UNIQUE NOT NULL,
                    key_name TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    weight REAL NOT NULL,
                    ctype TEXT NOT NULL,
                    description TEXT
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS alternatives (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT UNIQUE NOT NULL,
                    nik TEXT NOT NULL,
                    name TEXT NOT NULL,
                    alamat TEXT,
                    c1_raw TEXT, c2_raw TEXT, c3_raw TEXT, c4_raw TEXT, c5_raw TEXT,
                    c6_raw TEXT, c7_raw TEXT, c8_raw TEXT, c9_raw TEXT, c10_raw TEXT,
                    c1 INTEGER NOT NULL, c2 INTEGER NOT NULL, c3 INTEGER NOT NULL,
                    c4 INTEGER NOT NULL, c5 INTEGER NOT NULL, c6 INTEGER NOT NULL,
                    c7 INTEGER NOT NULL, c8 INTEGER NOT NULL, c9 INTEGER NOT NULL,
                    c10 INTEGER NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

            cur.execute("SELECT 1 FROM users WHERE username = 'admin' LIMIT 1")
            if cur.fetchone() is None:
                cur.execute(
                    "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
                    ("admin", self.hash_password("admin123"), "Pengguna SELEKTA", "Pengguna"),
                )
            cur.execute("UPDATE users SET role = 'Pengguna'")

            cur.execute("SELECT COUNT(*) FROM criteria")
            if cur.fetchone()[0] == 0:
                for c in ScoringConverter.DEFAULT_CRITERIA:
                    cur.execute(
                        """INSERT INTO criteria (code, key_name, name, weight, ctype, description)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (c["code"], c["key"], c["name"], c["weight"], c["ctype"], c["description"]),
                    )

            defaults = {
                "program_name": "Bantuan Sosial Tunai & Pangan Terpadu",
                "quota": "10",
                "min_score": "0.00",
                "institution": "Dinas Sosial & Pemberdayaan Masyarakat",
            }
            for k, v in defaults.items():
                cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

            conn.commit()

    def _insert_alternative_row(self, cur, item: dict):
        keys = [c["key"] for c in ScoringConverter.DEFAULT_CRITERIA]
        raw_vals = [str(item["raw"].get(k, "")) for k in keys]
        score_vals = [int(item["scores"].get(k, 1)) for k in keys]
        cur.execute(
            """INSERT INTO alternatives (
                code, nik, name, alamat,
                c1_raw, c2_raw, c3_raw, c4_raw, c5_raw, c6_raw, c7_raw, c8_raw, c9_raw, c10_raw,
                c1, c2, c3, c4, c5, c6, c7, c8, c9, c10
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [item["code"], item["nik"], item["name"], item.get("alamat", "-")] + raw_vals + score_vals,
        )

    def authenticate(self, username: str, password: str):
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM users WHERE username = ? AND password_hash = ?",
                (username.strip(), self.hash_password(password)),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    def get_criteria(self) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM criteria ORDER BY id ASC").fetchall()
            return [dict(r) for r in rows]

    def update_criteria(self, updated_list: list[dict]):
        with self.connect() as conn:
            cur = conn.cursor()
            for item in updated_list:
                cur.execute(
                    """UPDATE criteria
                       SET weight = ?, ctype = ?, description = ?
                       WHERE code = ?""",
                    (float(item["weight"]), item["ctype"], item["description"], item["code"]),
                )
            conn.commit()

    def reset_criteria_defaults(self):
        with self.connect() as conn:
            cur = conn.cursor()
            for c in ScoringConverter.DEFAULT_CRITERIA:
                cur.execute(
                    """UPDATE criteria
                       SET weight = ?, ctype = ?, description = ?
                       WHERE code = ?""",
                    (c["weight"], c["ctype"], c["description"], c["code"]),
                )
            conn.commit()

    def get_alternatives(self) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM alternatives ORDER BY id ASC").fetchall()
            return [dict(r) for r in rows]

    def nik_exists(self, nik: str, exclude_id: int = None) -> bool:
        with self.connect() as conn:
            if exclude_id is None:
                row = conn.execute("SELECT 1 FROM alternatives WHERE nik = ? LIMIT 1", (nik,)).fetchone()
            else:
                row = conn.execute(
                    "SELECT 1 FROM alternatives WHERE nik = ? AND id != ? LIMIT 1",
                    (nik, exclude_id),
                ).fetchone()
            return row is not None

    def add_alternative(self, item: dict):
        with self.connect() as conn:
            cur = conn.cursor()
            self._insert_alternative_row(cur, item)
            conn.commit()

    def update_alternative(self, alt_id: int, item: dict):
        keys = [c["key"] for c in ScoringConverter.DEFAULT_CRITERIA]
        raw_vals = [str(item["raw"].get(k, "")) for k in keys]
        score_vals = [int(item["scores"].get(k, 1)) for k in keys]
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """UPDATE alternatives SET
                    code = ?, nik = ?, name = ?, alamat = ?,
                    c1_raw = ?, c2_raw = ?, c3_raw = ?, c4_raw = ?, c5_raw = ?,
                    c6_raw = ?, c7_raw = ?, c8_raw = ?, c9_raw = ?, c10_raw = ?,
                    c1 = ?, c2 = ?, c3 = ?, c4 = ?, c5 = ?,
                    c6 = ?, c7 = ?, c8 = ?, c9 = ?, c10 = ?
                   WHERE id = ?""",
                [item["code"], item["nik"], item["name"], item.get("alamat", "-")]
                + raw_vals
                + score_vals
                + [alt_id],
            )
            conn.commit()

    def delete_alternative(self, alt_id: int):
        with self.connect() as conn:
            conn.execute("DELETE FROM alternatives WHERE id = ?", (alt_id,))
            conn.commit()

    def bulk_insert_alternatives(self, items: list[dict]) -> int:
        inserted = 0
        with self.connect() as conn:
            cur = conn.cursor()
            for item in items:
                try:
                    self._insert_alternative_row(cur, item)
                    inserted += 1
                except sqlite3.IntegrityError:
                    item["code"] = f"ALT-{random.randint(1000, 9999)}"
                    self._insert_alternative_row(cur, item)
                    inserted += 1
            conn.commit()
        return inserted

    def clear_alternatives(self):
        with self.connect() as conn:
            conn.execute("DELETE FROM alternatives")
            conn.execute("DELETE FROM sqlite_sequence WHERE name='alternatives'")
            conn.commit()

    def delete_simulation_alternatives(self) -> int:
        """Hapus hanya baris yang kodenya diawali 'ALT-' dan merupakan data simulasi (bukan data manual)."""
        with self.connect() as conn:
            cur = conn.cursor()
            # Data simulasi selalu menggunakan kode ALT-NNN yang di-generate otomatis
            # dan NIK-nya panjang 17 digit (awalan '12720' + 12 digit acak dari generator)
            cur.execute(
                "SELECT COUNT(*) FROM alternatives WHERE nik LIKE '12720%' AND length(nik) = 17"
            )
            count = cur.fetchone()[0]
            cur.execute(
                "DELETE FROM alternatives WHERE nik LIKE '12720%' AND length(nik) = 17"
            )
            conn.commit()
            return count

    def get_settings(self) -> dict:
        with self.connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def save_settings(self, settings_dict: dict):
        with self.connect() as conn:
            cur = conn.cursor()
            for k, v in settings_dict.items():
                cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, str(v)))
            conn.commit()


# ==============================================================================
# 5. MESIN PERHITUNGAN SPK (SAW & TOPSIS) + ANALISIS PERBANDINGAN
# ==============================================================================
class SPKEngine:
    """
    Melaksanakan perhitungan transparan SAW dan TOPSIS beserta setiap matriks
    perantara (X, R, Y, A+, A-, D+, D-, Vi) dan analisis korelasi peringkat.
    """

    @staticmethod
    def _rank_desc(values: np.ndarray) -> np.ndarray:
        order = np.argsort(-values, kind="stable")
        ranks = np.empty(len(values), dtype=float)
        start = 0
        while start < len(order):
            end = start + 1
            while end < len(order) and values[order[end]] == values[order[start]]:
                end += 1
            ranks[order[start:end]] = (start + 1 + end) / 2.0
            start = end
        return ranks

    @staticmethod
    def compute(criteria: list[dict], alternatives: list[dict], quota: int = 10, min_score: float = 0.0) -> dict:
        if quota < 1 or not 0.0 <= min_score <= 1.0:
            return {"valid": False, "error": "Kuota harus >= 1 dan skor minimum harus antara 0 dan 1."}
        if not criteria or any(
            not math.isfinite(float(c["weight"])) or float(c["weight"]) <= 0
            or c["ctype"] not in ("Benefit", "Cost")
            for c in criteria
        ):
            return {"valid": False, "error": "Kriteria harus memiliki bobot positif dan tipe Benefit/Cost yang valid."}

        total_weight = sum(float(c["weight"]) for c in criteria)
        if abs(total_weight - 100.0) > 1e-4:
            return {
                "valid": False,
                "error": f"Total bobot kriteria saat ini {total_weight:.2f}%. Harus tepat 100.00% sebelum menghitung.",
            }

        if len(alternatives) < 2:
            return {
                "valid": False,
                "error": "Minimal diperlukan 2 data alternatif (warga) untuk melakukan pemeringkatan.",
            }

        m = len(alternatives)
        n = len(criteria)
        weights = np.array([float(c["weight"]) / 100.0 for c in criteria], dtype=float)
        ctypes = [c["ctype"] for c in criteria]
        c_codes = [c["code"] for c in criteria]

        # Matriks Keputusan X (m x n)
        X = np.zeros((m, n), dtype=float)
        for i, alt in enumerate(alternatives):
            for j in range(n):
                val = float(alt[f"c{j+1}"])
                X[i, j] = max(val, 1e-6)

        # ------------------------------------------------------------------
        # A. METODE SAW (Simple Additive Weighting)
        # ------------------------------------------------------------------
        R_saw = np.zeros((m, n), dtype=float)
        for j in range(n):
            col = X[:, j]
            if ctypes[j] == "Benefit":
                max_val = np.max(col)
                R_saw[:, j] = col / max_val if max_val > 0 else 0.0
            else:
                min_val = np.min(col)
                R_saw[:, j] = min_val / col

        V_saw = R_saw @ weights

        # ------------------------------------------------------------------
        # B. METODE TOPSIS
        # ------------------------------------------------------------------
        denom = np.sqrt(np.sum(X ** 2, axis=0))
        denom = np.where(denom == 0, 1.0, denom)
        R_topsis = X / denom

        Y_topsis = R_topsis * weights

        A_pos = np.zeros(n, dtype=float)
        A_neg = np.zeros(n, dtype=float)
        for j in range(n):
            if ctypes[j] == "Benefit":
                A_pos[j] = np.max(Y_topsis[:, j])
                A_neg[j] = np.min(Y_topsis[:, j])
            else:
                A_pos[j] = np.min(Y_topsis[:, j])
                A_neg[j] = np.max(Y_topsis[:, j])

        D_pos = np.sqrt(np.sum((Y_topsis - A_pos) ** 2, axis=1))
        D_neg = np.sqrt(np.sum((Y_topsis - A_neg) ** 2, axis=1))

        denom_d = D_pos + D_neg
        V_topsis = np.divide(D_neg, denom_d, out=np.zeros_like(D_neg), where=denom_d != 0)

        # ------------------------------------------------------------------
        # C. PEMERINGKATAN & PERBANDINGAN
        # ------------------------------------------------------------------
        rank_saw = SPKEngine._rank_desc(V_saw)
        rank_topsis = SPKEngine._rank_desc(V_topsis)
        if np.std(rank_saw) > 0 and np.std(rank_topsis) > 0:
            spearman_rho = float(np.corrcoef(rank_saw, rank_topsis)[0, 1])
        else:
            spearman_rho = None

        effective_k = min(quota, m)
        saw_top_indices = set(sorted(
            range(m), key=lambda i: (-V_saw[i], str(alternatives[i]["code"]))
        )[:effective_k])
        topsis_top_indices = set(sorted(
            range(m), key=lambda i: (-V_topsis[i], str(alternatives[i]["code"]))
        )[:effective_k])

        results = []
        for i, alt in enumerate(alternatives):
            r_s = float(rank_saw[i])
            r_t = float(rank_topsis[i])
            s_s = float(V_saw[i])
            s_t = float(V_topsis[i])
            avg_score = (s_s + s_t) / 2.0
            rank_diff = abs(r_s - r_t)

            in_quota_saw = i in saw_top_indices and s_s >= min_score
            in_quota_topsis = i in topsis_top_indices and s_t >= min_score

            if in_quota_saw and in_quota_topsis:
                status = "LAYAK PRIORITAS (Konsisten)"
            elif in_quota_saw or in_quota_topsis:
                status = "LAYAK PERTIMBANGAN (1 Metode)"
            else:
                status = "TIDAK MASUK KUOTA"

            results.append({
                "id": alt["id"],
                "code": alt["code"],
                "nik": alt["nik"],
                "name": alt["name"],
                "alamat": alt.get("alamat", "-"),
                "scores_1_5": [int(alt[f"c{j+1}"]) for j in range(n)],
                "saw_score": s_s,
                "saw_rank": r_s,
                "topsis_score": s_t,
                "topsis_rank": r_t,
                "rank_diff": rank_diff,
                "avg_score": avg_score,
                "d_pos": float(D_pos[i]),
                "d_neg": float(D_neg[i]),
                "status": status,
                "in_both_quota": in_quota_saw and in_quota_topsis,
            })

        results_sorted = sorted(
            results,
            key=lambda x: (
                x["saw_rank"] + x["topsis_rank"],
                -x["avg_score"],
                str(x["code"]),
            ),
        )
        for combined_rank, result in enumerate(results_sorted, start=1):
            result["combined_rank"] = combined_rank

        saw_top_k = {alternatives[i]["code"] for i in saw_top_indices}
        topsis_top_k = {alternatives[i]["code"] for i in topsis_top_indices}
        overlap_count = len(saw_top_k.intersection(topsis_top_k))
        agreement_pct = (overlap_count / effective_k * 100.0) if effective_k > 0 else 100.0

        return {
            "valid": True,
            "criteria_codes": c_codes,
            "criteria_names": [c["name"] for c in criteria],
            "weights": weights,
            "X": X,
            "R_saw": R_saw,
            "V_saw": V_saw,
            "R_topsis": R_topsis,
            "Y_topsis": Y_topsis,
            "A_pos": A_pos,
            "A_neg": A_neg,
            "D_pos": D_pos,
            "D_neg": D_neg,
            "V_topsis": V_topsis,
            "results": results,
            "results_sorted": results_sorted,
            "spearman_rho": spearman_rho,
            "agreement_pct": agreement_pct,
            "overlap_count": overlap_count,
            "effective_k": effective_k,
        }


# ==============================================================================
# 6. EKSPOR LAPORAN (EXCEL, CSV, PDF)
# ==============================================================================
class ReportExporter:
    @staticmethod
    def _safe_latin1(text: str) -> str:
        return str(text).encode("latin-1", "replace").decode("latin-1")

    @staticmethod
    def _masked_nik(nik: str) -> str:
        nik = str(nik)
        return f"{'*' * max(0, len(nik) - 4)}{nik[-4:]}"

    @classmethod
    def export_excel(cls, filepath: str, criteria: list[dict], spk_result: dict, settings: dict, include_full_nik: bool = False):
        with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
            rows_rank = []
            for r in spk_result["results_sorted"]:
                rows_rank.append({
                    "Kode": r["code"],
                    "NIK": r["nik"] if include_full_nik else cls._masked_nik(r["nik"]),
                    "Nama Lengkap": r["name"],
                    "Alamat": r["alamat"],
                    "Peringkat Gabungan": r["combined_rank"],
                    "Skor SAW": round(r["saw_score"], 4),
                    "Rank SAW": r["saw_rank"],
                    "Skor TOPSIS": round(r["topsis_score"], 4),
                    "Rank TOPSIS": r["topsis_rank"],
                    "Selisih Rank": r["rank_diff"],
                    "Rata-Rata Skor": round(r["avg_score"], 4),
                    "Status Rekomendasi": r["status"],
                })
            df_rank = pd.DataFrame(rows_rank)
            df_rank.to_excel(writer, sheet_name="Hasil_Ranking_Perbandingan", index=False)

            df_crit = pd.DataFrame([
                {
                    "Kode": c["code"],
                    "Nama Kriteria": c["name"],
                    "Bobot (%)": c["weight"],
                    "Tipe": c["ctype"],
                    "Keterangan": c["description"],
                }
                for c in criteria
            ])
            df_crit.to_excel(writer, sheet_name="Bobot_Kriteria", index=False)

            cols = ["Kode", "Nama"] + [f"{c['code']} ({c['name']})" for c in criteria]
            mat_rows = [[r["code"], r["name"]] + r["scores_1_5"] for r in spk_result["results"]]
            df_mat = pd.DataFrame(mat_rows, columns=cols)
            df_mat.to_excel(writer, sheet_name="Matriks_Keputusan_X", index=False)

            for sheet_name, matrix in (
                ("Normalisasi_SAW_R", spk_result["R_saw"]),
                ("Normalisasi_TOPSIS_R", spk_result["R_topsis"]),
                ("Terbobot_TOPSIS_Y", spk_result["Y_topsis"]),
            ):
                matrix_rows = [
                    [r["code"], r["name"]] + [round(float(value), 6) for value in matrix[i]]
                    for i, r in enumerate(spk_result["results"])
                ]
                pd.DataFrame(matrix_rows, columns=cols).to_excel(writer, sheet_name=sheet_name, index=False)

            ideal_rows = [
                ["A+", "Solusi ideal positif"] + [round(float(value), 6) for value in spk_result["A_pos"]],
                ["A-", "Solusi ideal negatif"] + [round(float(value), 6) for value in spk_result["A_neg"]],
            ]
            pd.DataFrame(ideal_rows, columns=cols).to_excel(writer, sheet_name="Solusi_Ideal_TOPSIS", index=False)

            detail_rows = [
                {
                    "Kode": r["code"],
                    "Nama": r["name"],
                    "D+ (TOPSIS)": round(r["d_pos"], 5),
                    "D- (TOPSIS)": round(r["d_neg"], 5),
                    "Preferensi SAW": round(r["saw_score"], 5),
                    "Preferensi TOPSIS": round(r["topsis_score"], 5),
                }
                for r in spk_result["results"]
            ]
            pd.DataFrame(detail_rows).to_excel(writer, sheet_name="Detail_Jarak_Preferensi", index=False)
            pd.DataFrame([
                {"Informasi": "Urutan gabungan", "Keterangan": "Jumlah peringkat SAW dan TOPSIS; jika seri, rata-rata skor menjadi pemecah seri."},
                {"Informasi": "Tie-break kuota", "Keterangan": "Jika skor sama tepat di batas kuota, kode alternatif digunakan agar jumlah terpilih tetap sesuai kuota."},
                {"Informasi": "Batas penggunaan", "Keterangan": "Hasil adalah rekomendasi sistem; kriteria, bobot, dan ambang perlu disahkan serta hasil diverifikasi terhadap data lapangan."},
                {"Informasi": "Instansi", "Keterangan": settings.get("institution", "")},
                {"Informasi": "Program", "Keterangan": settings.get("program_name", "")},
                {"Informasi": "Kuota", "Keterangan": settings.get("quota", "10")},
                {"Informasi": "Skor minimum", "Keterangan": settings.get("min_score", "0.00")},
            ]).to_excel(writer, sheet_name="Catatan_Metode", index=False)

    @classmethod
    def export_csv(cls, filepath: str, spk_result: dict, include_full_nik: bool = False):
        rows = [
            {
                "Kode": r["code"],
                "NIK": r["nik"] if include_full_nik else cls._masked_nik(r["nik"]),
                "Nama_Lengkap": r["name"],
                "Peringkat_Gabungan": r["combined_rank"],
                "Skor_SAW": round(r["saw_score"], 4),
                "Rank_SAW": r["saw_rank"],
                "Skor_TOPSIS": round(r["topsis_score"], 4),
                "Rank_TOPSIS": r["topsis_rank"],
                "Selisih_Rank": r["rank_diff"],
                "Status_Rekomendasi": r["status"],
            }
            for r in spk_result["results_sorted"]
        ]
        pd.DataFrame(rows).to_csv(filepath, index=False, encoding="utf-8-sig")

    @classmethod
    def export_pdf(cls, filepath: str, criteria: list[dict], spk_result: dict, settings: dict, include_full_nik: bool = False):
        pdf = FPDF(orientation="L", unit="mm", format="A4")
        pdf.set_auto_page_break(auto=True, margin=14)
        pdf.add_page()

        # Header Dokumen SELEKTA
        pdf.set_fill_color(46, 125, 107)
        pdf.rect(10, 10, 277, 24, style="F")
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_xy(14, 13)
        pdf.cell(0, 7, cls._safe_latin1("SELEKTA - LAPORAN HASIL EVALUASI PENERIMA BANTUAN SOSIAL"), ln=True)
        pdf.set_font("Helvetica", "", 9.2)
        pdf.set_x(14)
        sub = (
            f"Sistem Evaluasi Kelayakan & Transparansi Bantuan (SAW & TOPSIS)  |  "
            f"{settings.get('institution', '')} - {settings.get('program_name', '')}"
        )
        pdf.cell(0, 6, cls._safe_latin1(sub), ln=True)

        # Ringkasan Statistik
        pdf.set_text_color(30, 41, 59)
        pdf.set_xy(10, 38)
        pdf.set_font("Helvetica", "B", 9.5)
        now_str = datetime.now().strftime("%d-%m-%Y %H:%M")
        rho_label = (
            f"{spk_result['spearman_rho']:.4f}"
            if spk_result["spearman_rho"] is not None
            else "tidak terdefinisi"
        )
        info = (
            f"Tanggal Cetak: {now_str}   |   Total Calon: {len(spk_result['results'])} Warga   |   "
            f"Kuota Prioritas: {settings.get('quota', '10')} Orang   |   "
            f"Korelasi Spearman (SAW vs TOPSIS): {rho_label}   |   "
            f"Kesepakatan Top-Kuota: {spk_result['agreement_pct']:.1f}%"
        )
        pdf.cell(0, 6, cls._safe_latin1(info), ln=True)
        pdf.ln(3)
        pdf.set_font("Helvetica", "", 8)
        pdf.cell(
            0,
            5,
            cls._safe_latin1(
                "Urutan tabel adalah gabungan jumlah peringkat SAW dan TOPSIS; hasil tetap perlu verifikasi data lapangan."
            ),
            ln=True,
        )
        pdf.ln(2)

        # Tabel Ranking
        headers = [
            ("Kode", 22),
            ("NIK", 36),
            ("Nama Lengkap", 54),
            ("Skor SAW", 24),
            ("Rank SAW", 22),
            ("Skor TOPSIS", 26),
            ("Rank TOPSIS", 24),
            ("Selisih", 17),
            ("Status Rekomendasi", 52),
        ]

        pdf.set_fill_color(230, 242, 239)
        pdf.set_text_color(30, 41, 59)
        pdf.set_font("Helvetica", "B", 8.5)
        for title, w in headers:
            pdf.cell(w, 8, cls._safe_latin1(title), border=1, align="C", fill=True)
        pdf.ln()

        pdf.set_font("Helvetica", "", 8.2)
        for idx, r in enumerate(spk_result["results_sorted"]):
            fill = idx % 2 == 1
            pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
            row_vals = [
                (r["code"], "C"),
                (r["nik"] if include_full_nik else cls._masked_nik(r["nik"]), "C"),
                (r["name"][:28], "L"),
                (f"{r['saw_score']:.4f}", "C"),
                (f"#{r['saw_rank']:g}", "C"),
                (f"{r['topsis_score']:.4f}", "C"),
                (f"#{r['topsis_rank']:g}", "C"),
                (f"{r['rank_diff']:g}", "C"),
                (r["status"], "L"),
            ]
            for (val, align), (_, w) in zip(row_vals, headers):
                pdf.cell(w, 7, cls._safe_latin1(val), border=1, align=align, fill=fill)
            pdf.ln()

        # Blok Tanda Tangan
        pdf.ln(10)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(195, 6, "", border=0)
        pdf.cell(80, 6, cls._safe_latin1("Mengetahui, Penanggung Jawab Program"), ln=True, align="C")
        pdf.ln(14)
        pdf.cell(195, 6, "", border=0)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(80, 6, cls._safe_latin1("( ____________________________________ )"), ln=True, align="C")

        pdf.output(filepath)


# ==============================================================================
# 7. MODAL TAMBAH / EDIT DATA WARGA (ALTERNATIF)
# ==============================================================================
class AlternativeFormModal(ctk.CTkToplevel):
    def __init__(self, parent, on_save_callback, existing_data: dict = None, next_code: str = "ALT-001"):
        super().__init__(parent)
        self.parent_app = parent
        self.on_save = on_save_callback
        self.existing_data = existing_data
        self.is_edit = existing_data is not None

        edit_name = existing_data.get("name", "").strip() if existing_data else ""
        modal_title = (
            f"SELEKTA — Edit: {edit_name}" if (self.is_edit and edit_name)
            else "SELEKTA — Edit Data Calon Penerima" if self.is_edit
            else "SELEKTA — Tambah Data Calon Penerima Baru"
        )
        self.title(modal_title)
        # Lebar adaptif: maks 760px atau 90% lebar layar, mana yang lebih kecil
        screen_w = parent.winfo_screenwidth()
        modal_w = min(760, max(680, int(screen_w * 0.90)))
        self.geometry(f"{modal_w}x680")
        self.configure(fg_color=Theme.BG_MAIN)
        self.resizable(True, True)
        self.minsize(640, 560)
        self.transient(parent)
        self.grab_set()

        self.inputs = {}
        self.score_badges = {}
        self._initial_values: dict = {}  # snapshot nilai awal untuk deteksi perubahan

        self._build_ui(next_code)
        # Simpan snapshot nilai awal setelah UI dibangun
        self.after(50, self._snapshot_initial_values)

    def _snapshot_initial_values(self):
        self._initial_values = {k: v.get() for k, v in self.inputs.items()}
        self._initial_values["__code__"] = self.ent_code.get()
        self._initial_values["__nik__"] = self.ent_nik.get()
        self._initial_values["__name__"] = self.ent_name.get()
        self._initial_values["__alamat__"] = self.ent_alamat.get()

    def _has_unsaved_changes(self) -> bool:
        if not self._initial_values:
            return False
        if self.ent_code.get() != self._initial_values.get("__code__", ""):
            return True
        if self.ent_nik.get() != self._initial_values.get("__nik__", ""):
            return True
        if self.ent_name.get() != self._initial_values.get("__name__", ""):
            return True
        if self.ent_alamat.get() != self._initial_values.get("__alamat__", ""):
            return True
        return any(
            self.inputs[k].get() != self._initial_values.get(k, "")
            for k in self.inputs
        )

    def _on_cancel(self):
        if self._has_unsaved_changes():
            if not messagebox.askyesno(
                "Batalkan Perubahan?",
                "Anda memiliki perubahan yang belum disimpan.\nYakin ingin menutup dan membuang perubahan ini?",
                parent=self,
            ):
                return
        self.destroy()

    def _build_ui(self, next_code: str):
        header = ctk.CTkFrame(self, fg_color=Theme.BG_CARD, corner_radius=0, border_width=1, border_color=Theme.BORDER)
        header.pack(fill="x")
        ctk.CTkLabel(
            header,
            text="Data Warga",
            font=(Theme.FONT_HEADING, 18, "bold"),
            text_color=Theme.TEXT_DARK,
        ).pack(anchor="w", padx=20, pady=(14, 2))
        ctk.CTkLabel(
            header,
            text="Isi identitas dan nilai 10 kriteria. Skor dikonversi otomatis.",
            font=(Theme.FONT_BODY, 12),
            text_color=Theme.TEXT_MUTED,
        ).pack(anchor="w", padx=20, pady=(0, 12))

        scroll = ctk.CTkScrollableFrame(self, fg_color=Theme.BG_MAIN, corner_radius=0)
        scroll.pack(fill="both", expand=True, padx=16, pady=12)

        # Card Identitas
        id_card = ctk.CTkFrame(scroll, fg_color=Theme.BG_CARD, corner_radius=10, border_width=1, border_color=Theme.BORDER)
        id_card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            id_card, text="Identitas Warga", font=(Theme.FONT_HEADING, 14, "bold"), text_color=Theme.PRIMARY
        ).grid(row=0, column=0, columnspan=4, sticky="w", padx=16, pady=(12, 8))

        ctk.CTkLabel(id_card, text="Kode Alternatif", font=(Theme.FONT_FAMILY, 12), text_color=Theme.TEXT_DARK).grid(
            row=1, column=0, sticky="w", padx=(16, 8), pady=4
        )
        self.ent_code = ctk.CTkEntry(id_card, width=160, fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK, font=(Theme.FONT_BODY, 12))
        self.ent_code.grid(row=2, column=0, sticky="w", padx=(16, 12), pady=(0, 10))
        self.ent_code.insert(0, self.existing_data["code"] if self.is_edit else next_code)

        ctk.CTkLabel(id_card, text="NIK (16 Digit)", font=(Theme.FONT_FAMILY, 12), text_color=Theme.TEXT_DARK).grid(
            row=1, column=1, sticky="w", padx=8, pady=4
        )
        self.ent_nik = ctk.CTkEntry(
            id_card,
            width=220,
            placeholder_text="Masukkan 16 digit NIK",
            fg_color=Theme.BG_SUBTLE,
            border_color=Theme.BORDER,
            text_color=Theme.TEXT_DARK,
            font=(Theme.FONT_BODY, 12),
        )
        self.ent_nik.grid(row=2, column=1, sticky="w", padx=8, pady=(0, 10))
        if self.is_edit:
            self.ent_nik.insert(0, self.existing_data["nik"])

        ctk.CTkLabel(id_card, text="Nama Lengkap", font=(Theme.FONT_FAMILY, 12), text_color=Theme.TEXT_DARK).grid(
            row=1, column=2, sticky="w", padx=(8, 16), pady=4
        )
        self.ent_name = ctk.CTkEntry(id_card, width=260, fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK, font=(Theme.FONT_BODY, 12))
        self.ent_name.grid(row=2, column=2, sticky="w", padx=(8, 16), pady=(0, 10))
        if self.is_edit:
            self.ent_name.insert(0, self.existing_data["name"])

        ctk.CTkLabel(id_card, text="Alamat Domisili", font=(Theme.FONT_FAMILY, 12), text_color=Theme.TEXT_DARK).grid(
            row=3, column=0, columnspan=3, sticky="w", padx=16, pady=(2, 4)
        )
        self.ent_alamat = ctk.CTkEntry(id_card, width=676, fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK, font=(Theme.FONT_BODY, 12))
        self.ent_alamat.grid(row=4, column=0, columnspan=3, sticky="w", padx=16, pady=(0, 14))
        if self.is_edit:
            self.ent_alamat.insert(0, self.existing_data.get("alamat", ""))

        # Card 10 Kriteria
        crit_card = ctk.CTkFrame(scroll, fg_color=Theme.BG_CARD, corner_radius=10, border_width=1, border_color=Theme.BORDER)
        crit_card.pack(fill="x")

        ctk.CTkLabel(
            crit_card, text="Penilaian Kriteria",
            font=(Theme.FONT_HEADING, 14, "bold"), text_color=Theme.PRIMARY
        ).pack(anchor="w", padx=16, pady=(12, 8))

        for idx, cdef in enumerate(ScoringConverter.DEFAULT_CRITERIA):
            key = cdef["key"]
            row_frame = ctk.CTkFrame(crit_card, fg_color=Theme.BG_SUBTLE, corner_radius=8)
            row_frame.pack(fill="x", padx=14, pady=4)

            lbl_title = f"{cdef['code']} - {cdef['name']} ({cdef['ctype']})"
            ctk.CTkLabel(
                row_frame, text=lbl_title, width=220, anchor="w",
                font=(Theme.FONT_FAMILY, 12, "bold"), text_color=Theme.TEXT_DARK
            ).pack(side="left", padx=(12, 8), pady=8)

            existing_raw = self.existing_data.get(f"c{idx+1}_raw", "") if self.is_edit else ""

            if cdef["input_type"] == "numeric":
                var = tk.StringVar(value=str(existing_raw) if existing_raw else "")
                entry = ctk.CTkEntry(
                    row_frame, textvariable=var, width=320,
                    placeholder_text=f"Masukkan angka ({cdef['unit']})",
                    fg_color="#FFFFFF", border_color=Theme.BORDER, text_color=Theme.TEXT_DARK,
                    font=(Theme.FONT_BODY, 12)
                )
                entry.pack(side="left", padx=6, pady=8)
                self.inputs[key] = var
                var.trace_add("write", lambda *_args, k=key: self._refresh_badge(k))
            else:
                options = ScoringConverter.get_option_labels(key)
                option_values = ["Pilih kategori"] + options
                default_opt = existing_raw if existing_raw in options else "Pilih kategori"
                var = tk.StringVar(value=default_opt)
                combo = ctk.CTkOptionMenu(
                    row_frame, variable=var, values=option_values, width=320,
                    fg_color="#FFFFFF", button_color=Theme.PRIMARY_LIGHT, button_hover_color="#D1EAE3",
                    text_color=Theme.PRIMARY, dropdown_fg_color="#FFFFFF", dropdown_text_color=Theme.TEXT_DARK,
                    font=(Theme.FONT_BODY, 12),
                    command=lambda _val, k=key: self._refresh_badge(k)
                )
                combo.pack(side="left", padx=6, pady=8)
                self.inputs[key] = var

            badge = ctk.CTkLabel(
                row_frame, text="Skor: 1", width=85, corner_radius=6,
                fg_color=Theme.PRIMARY_LIGHT, text_color=Theme.PRIMARY,
                font=(Theme.FONT_FAMILY, 11, "bold")
            )
            badge.pack(side="right", padx=12, pady=8)
            self.score_badges[key] = badge
            self._refresh_badge(key)

        footer = ctk.CTkFrame(self, fg_color=Theme.BG_CARD, corner_radius=0, border_width=1, border_color=Theme.BORDER)
        footer.pack(fill="x")

        ctk.CTkButton(
            footer, text="Batal", width=110, fg_color="#E2E8F0", hover_color="#CBD5E1",
            text_color=Theme.TEXT_DARK, font=(Theme.FONT_BODY, 12, "bold"), command=self._on_cancel
        ).pack(side="right", padx=(8, 20), pady=12)

        ctk.CTkButton(
            footer, text="Simpan Data Warga", width=160, fg_color=Theme.PRIMARY,
            hover_color=Theme.PRIMARY_HOVER, text_color="#FFFFFF", font=(Theme.FONT_FAMILY, 12, "bold"),
            command=self._submit
        ).pack(side="right", padx=8, pady=12)

    def _refresh_badge(self, key: str):
        raw = self.inputs[key].get().strip()
        # Jangan tampilkan error sebelum user mengisi field apapun
        if not raw or raw == "Pilih kategori":
            self.score_badges[key].configure(
                text="Isi nilai",
                fg_color=Theme.BG_SUBTLE,
                text_color=Theme.TEXT_MUTED,
            )
            return
        try:
            score = ScoringConverter.to_score(key, raw)
            self.score_badges[key].configure(
                text=f"Skor: {score} / 5",
                fg_color=Theme.PRIMARY_LIGHT,
                text_color=Theme.PRIMARY,
            )
        except ValueError:
            self.score_badges[key].configure(
                text="Tidak valid",
                fg_color=Theme.DANGER_BG,
                text_color=Theme.DANGER,
            )

    def _submit(self):
        code = self.ent_code.get().strip()
        nik = self.ent_nik.get().strip()
        name = self.ent_name.get().strip()
        alamat = self.ent_alamat.get().strip() or "-"

        if not code or not nik or not name:
            messagebox.showwarning("Validasi Input", "Kode Alternatif, NIK, dan Nama Lengkap wajib diisi.", parent=self)
            return

        if not re.fullmatch(r"\d{16}", nik):
            messagebox.showwarning("Validasi NIK", "NIK harus terdiri dari tepat 16 digit angka.", parent=self)
            return
        existing_id = self.existing_data["id"] if self.is_edit else None
        if self.parent_app.db.nik_exists(nik, exclude_id=existing_id):
            messagebox.showwarning("NIK Duplikat", "NIK tersebut sudah digunakan oleh data warga lain.", parent=self)
            return

        raw_map = {}
        scores_map = {}
        for cdef in ScoringConverter.DEFAULT_CRITERIA:
            k = cdef["key"]
            raw_val = self.inputs[k].get().strip()
            try:
                scores_map[k] = ScoringConverter.to_score(k, raw_val)
            except ValueError as exc:
                messagebox.showwarning(
                    "Validasi Input",
                    f"Nilai untuk kriteria {cdef['name']} tidak valid: {exc}",
                    parent=self,
                )
                return
            raw_map[k] = raw_val

        payload = {
            "code": code,
            "nik": nik,
            "name": name,
            "alamat": alamat,
            "raw": raw_map,
            "scores": scores_map,
        }
        self.on_save(payload, self.existing_data["id"] if self.is_edit else None)
        self.destroy()


# ==============================================================================
# 8. APLIKASI UTAMA SELEKTA (LOGIN + WORKSPACE 7 MODUL)
# ==============================================================================
class SPKBansosApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("green")

        self.title("SELEKTA — Sistem Evaluasi Kelayakan & Transparansi Bantuan Sosial (SAW & TOPSIS)")
        self.geometry("1360x820")
        self.minsize(1180, 720)
        self.configure(fg_color=Theme.BG_MAIN)

        self.db = DatabaseManager()
        self.current_user = None
        self.active_page = "dashboard"
        self.nav_buttons = {}
        self.current_figures = []
        # Widget pengaturan (hanya ada saat halaman settings aktif)
        self.ent_inst = None
        self.ent_prog = None
        self.ent_quota = None
        self.ent_min_sc = None

        self._configure_treeview_style()
        self.show_login_screen()

    def _configure_treeview_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Soft.Treeview",
            background="#FFFFFF",
            foreground=Theme.TEXT_DARK,
            fieldbackground="#FFFFFF",
            rowheight=34,
            borderwidth=0,
            font=(Theme.FONT_BODY, 11),
        )
        style.configure(
            "Soft.Treeview.Heading",
            background="#F1F5F9",
            foreground=Theme.TEXT_DARK,
            relief="flat",
            font=(Theme.FONT_BODY, 11, "bold"),
            padding=(8, 7),
        )
        style.map(
            "Soft.Treeview",
            background=[("selected", Theme.PRIMARY_LIGHT)],
            foreground=[("selected", Theme.PRIMARY)],
        )

    def _clear_window(self):
        for fig in self.current_figures:
            plt.close(fig)
        self.current_figures.clear()
        for widget in self.winfo_children():
            widget.destroy()

    def _draw_brand_logo(self, parent, size: int = 80, bg_color: str = Theme.BG_CARD) -> tk.Canvas:
        """
        Menggambar logo vektor minimalis SELEKTA secara dinamis:
        Perisai perlindungan sosial + dua batang komparasi (SAW & TOPSIS).
        """
        canvas = tk.Canvas(parent, width=size, height=size, bg=bg_color, highlightthickness=0)
        s = size / 80.0

        # 1. Siluet perisai perlindungan sosial
        shield_points = [
            40 * s, 16 * s,   # Puncak atas
            59 * s, 23 * s,   # Kanan atas
            57 * s, 43 * s,   # Kanan tengah
            40 * s, 63 * s,   # Ujung bawah perisai
            23 * s, 43 * s,   # Kiri tengah
            21 * s, 23 * s,   # Kiri atas
        ]
        canvas.create_polygon(shield_points, fill=Theme.PRIMARY, smooth=True)

        # 2. Dua batang grafik presisi (simbol metode SAW & TOPSIS)
        canvas.create_rectangle(31 * s, 35 * s, 36.5 * s, 49 * s, fill="#FFFFFF", outline="")
        canvas.create_rectangle(43.5 * s, 27 * s, 49 * s, 49 * s, fill="#A7F3D0", outline="")

        # 3. Titik aksen keseimbangan di atas batang kiri
        canvas.create_oval(31.5 * s, 28 * s, 36 * s, 32.5 * s, fill="#A7F3D0", outline="")

        return canvas

    # --------------------------------------------------------------------------
    # HALAMAN LOGIN
    # --------------------------------------------------------------------------
    def show_login_screen(self):
        self._clear_window()
        container = ctk.CTkFrame(self, fg_color=Theme.BG_MAIN)
        container.pack(fill="both", expand=True)

        card = ctk.CTkFrame(
            container, width=560, height=600, fg_color=Theme.BG_CARD, corner_radius=18,
            border_width=1, border_color=Theme.BORDER
        )
        card.pack_propagate(False)
        card.place(relx=0.5, rely=0.5, anchor="center")

        # Logo Vektor SELEKTA
        logo_canvas = self._draw_brand_logo(card, size=120, bg_color=Theme.BG_CARD)
        logo_canvas.pack(pady=(26, 6))

        ctk.CTkLabel(
            card, text="SELEKTA",
            font=(Theme.FONT_HEADING, 30, "bold"), text_color=Theme.PRIMARY
        ).pack(pady=(0, 2))

        ctk.CTkLabel(
            card, text="Sistem Pendukung Keputusan Bantuan Sosial",
            font=(Theme.FONT_BODY, 13), text_color=Theme.TEXT_MUTED
        ).pack(pady=(0, 8))

        badge = ctk.CTkLabel(
            card, text="SAW  •  TOPSIS",
            fg_color=Theme.PRIMARY_LIGHT, text_color=Theme.PRIMARY,
            corner_radius=8, font=(Theme.FONT_BODY, 11, "bold"), padx=14, pady=5
        )
        badge.pack(pady=(0, 18))

        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(fill="x", padx=40)

        ctk.CTkLabel(form, text="Username", font=(Theme.FONT_FAMILY, 12, "bold"), text_color=Theme.TEXT_DARK).pack(anchor="w")
        self.ent_user = ctk.CTkEntry(
            form, height=44, placeholder_text="Masukkan username",
            fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK,
            font=(Theme.FONT_BODY, 12)
        )
        self.ent_user.pack(fill="x", pady=(4, 14))

        ctk.CTkLabel(form, text="Password", font=(Theme.FONT_FAMILY, 12, "bold"), text_color=Theme.TEXT_DARK).pack(anchor="w")
        self.ent_pass = ctk.CTkEntry(
            form, height=44, placeholder_text="Masukkan password", show="*",
            fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK,
            font=(Theme.FONT_BODY, 12)
        )
        self.ent_pass.pack(fill="x", pady=(4, 10))
        self.ent_pass.bind("<Return>", lambda _e: self._handle_login())

        self.var_show_pw = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            form, text="Tampilkan password", variable=self.var_show_pw,
            font=(Theme.FONT_BODY, 12), text_color=Theme.TEXT_MUTED,
            fg_color=Theme.PRIMARY, hover_color=Theme.PRIMARY_HOVER,
            command=lambda: self.ent_pass.configure(show="" if self.var_show_pw.get() else "*")
        ).pack(anchor="w", pady=(0, 18))

        ctk.CTkButton(
            form, text="Masuk ke SELEKTA", height=42, fg_color=Theme.PRIMARY,
            hover_color=Theme.PRIMARY_HOVER, text_color=Theme.TEXT_WHITE,
            font=(Theme.FONT_BODY, 13, "bold"),
            command=self._handle_login
        ).pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            card,
            text="© 2026 SELEKTA • Sistem Pendukung Keputusan Bantuan Sosial",
            font=(Theme.FONT_BODY, 11), text_color=Theme.TEXT_MUTED,
            justify="center", wraplength=480
        ).pack(pady=(12, 24))

    def _handle_login(self):
        user = self.db.authenticate(self.ent_user.get(), self.ent_pass.get())
        if user:
            self.current_user = user
            self.build_main_workspace()
        else:
            messagebox.showerror("Autentikasi Gagal", "Username atau password tidak sesuai. Periksa kembali kredensial Anda.")

    # --------------------------------------------------------------------------
    # KERANGKA WORKSPACE UTAMA (SIDEBAR + KONTEN)
    # --------------------------------------------------------------------------
    def build_main_workspace(self):
        self._clear_window()

        # Sidebar Kiri
        sidebar = ctk.CTkFrame(
            self, width=254, fg_color=Theme.BG_SIDEBAR, corner_radius=0,
            border_width=1, border_color=Theme.BORDER
        )
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        # Brand Header SELEKTA di Sidebar
        brand_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand_frame.pack(fill="x", padx=16, pady=(20, 16))

        mini_logo = self._draw_brand_logo(brand_frame, size=52, bg_color=Theme.BG_SIDEBAR)
        mini_logo.pack(side="left", padx=(0, 10))

        brand_text_box = ctk.CTkFrame(brand_frame, fg_color="transparent")
        brand_text_box.pack(side="left", fill="x")

        ctk.CTkLabel(
            brand_text_box, text="SELEKTA",
            font=(Theme.FONT_HEADING, 20, "bold"), text_color=Theme.PRIMARY
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand_text_box, text="SPK Bansos • SAW & TOPSIS",
            font=(Theme.FONT_BODY, 11), text_color=Theme.TEXT_MUTED
        ).pack(anchor="w")

        # Profil User Aktif
        user_card = ctk.CTkFrame(sidebar, fg_color=Theme.BG_SUBTLE, corner_radius=10, border_width=1, border_color=Theme.BORDER)
        user_card.pack(fill="x", padx=16, pady=(0, 16))
        ctk.CTkLabel(
            user_card, text=self.current_user["full_name"],
            font=(Theme.FONT_FAMILY, 12, "bold"), text_color=Theme.TEXT_DARK, wraplength=195, justify="left"
        ).pack(anchor="w", padx=12, pady=(10, 2))
        ctk.CTkLabel(
            user_card, text=f"@{self.current_user['username']}  •  Akun aktif",
            font=(Theme.FONT_BODY, 11), text_color=Theme.TEXT_MUTED
        ).pack(anchor="w", padx=12, pady=(0, 10))

        menu_items = [
            ("dashboard", "Ringkasan"),
            ("criteria", "Kriteria & Bobot"),
            ("alternatives", "Data Warga"),
            ("steps", "Perhitungan"),
            ("comparison", "Perbandingan Metode"),
            ("reports", "Laporan"),
            ("settings", "Pengaturan"),
        ]

        self.nav_buttons.clear()
        for key, label in menu_items:
            btn = ctk.CTkButton(
                sidebar, text=label, anchor="w", height=42, corner_radius=8,
                font=(Theme.FONT_BODY, 12, "bold"),
                command=lambda k=key: self.navigate_to(k)
            )
            btn.pack(fill="x", padx=16, pady=3)
            self.nav_buttons[key] = btn

        ctk.CTkButton(
            sidebar, text="Keluar (Logout)", height=38, corner_radius=8,
            fg_color=Theme.DANGER_BG, hover_color="#FECACA", text_color=Theme.DANGER,
            font=(Theme.FONT_FAMILY, 12, "bold"),
            command=self.show_login_screen
        ).pack(side="bottom", fill="x", padx=16, pady=20)

        # Area Kanan (Header + Konten Dinamis)
        right_panel = ctk.CTkFrame(self, fg_color=Theme.BG_MAIN, corner_radius=0)
        right_panel.pack(side="right", fill="both", expand=True)

        self.topbar = ctk.CTkFrame(
            right_panel, height=66, fg_color=Theme.BG_CARD, corner_radius=0,
            border_width=1, border_color=Theme.BORDER
        )
        self.topbar.pack(fill="x")
        self.topbar.pack_propagate(False)

        self.lbl_page_title = ctk.CTkLabel(
            self.topbar, text="Ringkasan",
            font=(Theme.FONT_HEADING, 20, "bold"), text_color=Theme.TEXT_DARK
        )
        self.lbl_page_title.pack(side="left", padx=24)

        self.top_status_frame = ctk.CTkFrame(self.topbar, fg_color="transparent")
        self.top_status_frame.pack(side="right", padx=20)

        self.content_area = ctk.CTkFrame(right_panel, fg_color=Theme.BG_MAIN, corner_radius=0)
        self.content_area.pack(fill="both", expand=True, padx=20, pady=16)

        self.navigate_to("dashboard")

    def _update_top_badges(self):
        for w in self.top_status_frame.winfo_children():
            w.destroy()

        criteria = self.db.get_criteria()
        alts = self.db.get_alternatives()
        settings = self.db.get_settings()
        total_w = sum(c["weight"] for c in criteria)

        w_ok = abs(total_w - 100.0) <= 1e-4
        w_bg = Theme.SUCCESS_BG if w_ok else Theme.DANGER_BG
        w_fg = Theme.SUCCESS if w_ok else Theme.DANGER

        ctk.CTkLabel(
            self.top_status_frame, text=f"Bobot: {total_w:.1f}%",
            fg_color=w_bg, text_color=w_fg, corner_radius=6,
            font=(Theme.FONT_FAMILY, 11, "bold"), padx=10, pady=4
        ).pack(side="left", padx=5)

        ctk.CTkLabel(
            self.top_status_frame, text=f"Warga: {len(alts)}",
            fg_color=Theme.PRIMARY_LIGHT, text_color=Theme.PRIMARY, corner_radius=6,
            font=(Theme.FONT_FAMILY, 11, "bold"), padx=10, pady=4
        ).pack(side="left", padx=5)

        ctk.CTkLabel(
            self.top_status_frame, text=f"Kuota: {settings.get('quota', '10')} Penerima",
            fg_color=Theme.SECONDARY_LIGHT, text_color=Theme.SECONDARY, corner_radius=6,
            font=(Theme.FONT_FAMILY, 11, "bold"), padx=10, pady=4
        ).pack(side="left", padx=5)

    def navigate_to(self, page_key: str):
        # Periksa unsaved changes di halaman Pengaturan sebelum pindah
        if self.active_page == "settings" and page_key != "settings":
            if self._settings_has_unsaved_changes():
                if not messagebox.askyesno(
                    "Perubahan Belum Disimpan",
                    "Anda memiliki pengaturan yang belum disimpan.\nYakin ingin meninggalkan halaman ini dan membuang perubahan?",
                ):
                    return
        self.active_page = page_key
        for fig in self.current_figures:
            plt.close(fig)
        self.current_figures.clear()

        for k, btn in self.nav_buttons.items():
            if k == page_key:
                btn.configure(fg_color=Theme.PRIMARY, hover_color=Theme.PRIMARY_HOVER, text_color="#FFFFFF")
            else:
                btn.configure(fg_color="transparent", hover_color=Theme.PRIMARY_LIGHT, text_color=Theme.TEXT_DARK)

        for w in self.content_area.winfo_children():
            w.destroy()

        self._update_top_badges()

        titles = {
            "dashboard": "Ringkasan",
            "criteria": "Kriteria & Bobot",
            "alternatives": "Data Warga",
            "steps": "Langkah Perhitungan",
            "comparison": "Perbandingan Metode",
            "reports": "Laporan",
            "settings": "Pengaturan",
        }
        self.lbl_page_title.configure(text=titles.get(page_key, ""))

        if page_key == "dashboard":
            self._render_dashboard()
        elif page_key == "criteria":
            self._render_criteria()
        elif page_key == "alternatives":
            self._render_alternatives()
        elif page_key == "steps":
            self._render_steps()
        elif page_key == "comparison":
            self._render_comparison()
        elif page_key == "reports":
            self._render_reports()
        elif page_key == "settings":
            self._render_settings()

    def _run_spk(self) -> dict:
        criteria = self.db.get_criteria()
        alts = self.db.get_alternatives()
        settings = self.db.get_settings()
        quota = int(float(settings.get("quota", 10)))
        min_score = float(settings.get("min_score", 0.0))
        return SPKEngine.compute(criteria, alts, quota=quota, min_score=min_score)

    def _settings_has_unsaved_changes(self) -> bool:
        """Kembalikan True jika field pengaturan sudah diubah tapi belum disimpan."""
        if self.ent_inst is None:
            return False
        try:
            saved = self.db.get_settings()
            if self.ent_inst.get().strip() != saved.get("institution", ""):
                return True
            if self.ent_prog.get().strip() != saved.get("program_name", ""):
                return True
            if self.ent_quota.get().strip() != saved.get("quota", "10"):
                return True
            if self.ent_min_sc.get().strip() != saved.get("min_score", "0.00"):
                return True
        except Exception:
            pass
        return False

    # --------------------------------------------------------------------------
    # MODUL 1: DASHBOARD UTAMA
    # --------------------------------------------------------------------------
    def _render_dashboard(self):
        res = self._run_spk()

        kpi_row = ctk.CTkFrame(self.content_area, fg_color="transparent")
        kpi_row.pack(fill="x", pady=(0, 14))
        for col in range(3):
            kpi_row.columnconfigure(col, weight=1)

        top_saw_txt = "-"
        top_topsis_txt = "-"
        rho_txt = "-"
        agree_txt = "-"

        if res["valid"]:
            best_saw = min(res["results"], key=lambda x: x["saw_rank"])
            best_top = min(res["results"], key=lambda x: x["topsis_rank"])
            saw_leaders = [r["name"] for r in res["results"] if r["saw_rank"] == best_saw["saw_rank"]]
            topsis_leaders = [r["name"] for r in res["results"] if r["topsis_rank"] == best_top["topsis_rank"]]
            top_saw_txt = f"{', '.join(saw_leaders)} ({best_saw['saw_score']:.3f})"
            top_topsis_txt = f"{', '.join(topsis_leaders)} ({best_top['topsis_score']:.3f})"
            rho_txt = (
                f"r = {res['spearman_rho']:.3f}"
                if res["spearman_rho"] is not None
                else "r tidak terdefinisi"
            )
            agree_txt = f"{res['overlap_count']}/{res['effective_k']} ({res['agreement_pct']:.0f}%)"

        cards_data = [
            ("Teratas • SAW", top_saw_txt, "Simple Additive Weighting", Theme.PRIMARY),
            ("Teratas • TOPSIS", top_topsis_txt, "Metode solusi ideal", Theme.SECONDARY),
            ("Kesepakatan Metode", agree_txt, f"Korelasi Spearman {rho_txt}", Theme.SUCCESS),
        ]

        for idx, (title, value, sub, accent) in enumerate(cards_data):
            c = ctk.CTkFrame(kpi_row, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
            c.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 6, 0 if idx == 2 else 6))
            ctk.CTkLabel(c, text=title, font=(Theme.FONT_BODY, 12, "bold"), text_color=Theme.TEXT_MUTED).pack(
                anchor="w", padx=16, pady=(15, 5)
            )
            ctk.CTkLabel(c, text=value, font=(Theme.FONT_HEADING, 18, "bold"), text_color=accent, wraplength=240, justify="left").pack(
                anchor="w", padx=16, pady=2
            )
            ctk.CTkLabel(c, text=sub, font=(Theme.FONT_BODY, 11), text_color=Theme.TEXT_MUTED).pack(
                anchor="w", padx=16, pady=(3, 15)
            )

        if not res["valid"]:
            warn = ctk.CTkFrame(self.content_area, fg_color=Theme.WARNING_BG, corner_radius=10, border_width=1, border_color=Theme.WARNING)
            warn.pack(fill="x", pady=10)
            ctk.CTkLabel(warn, text=res["error"], font=(Theme.FONT_FAMILY, 13, "bold"), text_color=Theme.WARNING).pack(
                padx=20, pady=16
            )
            return

        mid_row = ctk.CTkFrame(self.content_area, fg_color="transparent")
        mid_row.pack(fill="both", expand=True)
        mid_row.columnconfigure(0, weight=3)
        mid_row.columnconfigure(1, weight=2)
        mid_row.rowconfigure(0, weight=1)

        chart_card = ctk.CTkFrame(mid_row, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        chart_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(
            chart_card, text="Skor 10 Warga Teratas • SAW & TOPSIS",
            font=(Theme.FONT_HEADING, 15, "bold"), text_color=Theme.TEXT_DARK
        ).pack(anchor="w", padx=16, pady=(12, 4))

        top_n = res["results_sorted"][:10]
        labels = [f"{r['code']}\n{r['name'].split()[0]}" for r in top_n]
        saw_vals = [r["saw_score"] for r in top_n]
        top_vals = [r["topsis_score"] for r in top_n]

        fig, ax = plt.subplots(figsize=(6.4, 3.8), dpi=100)
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        x = np.arange(len(labels))
        width = 0.36
        ax.bar(x - width / 2, saw_vals, width, label="Skor SAW", color=Theme.PRIMARY)
        ax.bar(x + width / 2, top_vals, width, label="Skor TOPSIS", color=Theme.SECONDARY)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=9.5, color=Theme.TEXT_DARK)
        ax.set_ylim(0, 1.08)
        ax.set_ylabel("Nilai preferensi (Vi)", fontsize=10, color=Theme.TEXT_MUTED)
        ax.grid(axis="y", linestyle="--", alpha=0.4, color="#CBD5E1")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(frameon=False, fontsize=10)
        fig.tight_layout()
        self.current_figures.append(fig)

        canvas = FigureCanvasTkAgg(fig, master=chart_card)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=12, pady=(0, 12))

        list_card = ctk.CTkFrame(mid_row, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        list_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        ctk.CTkLabel(
            list_card, text="Prioritas Penerima",
            font=(Theme.FONT_HEADING, 15, "bold"), text_color=Theme.TEXT_DARK
        ).pack(anchor="w", padx=16, pady=(12, 8))
        ctk.CTkLabel(
            list_card,
            text="Peringkat gabungan. Verifikasi data lapangan sebelum keputusan.",
            font=(Theme.FONT_BODY, 11), text_color=Theme.TEXT_MUTED, wraplength=380, justify="left"
        ).pack(anchor="w", padx=16, pady=(0, 4))

        scroll_top = ctk.CTkScrollableFrame(list_card, fg_color="transparent")
        scroll_top.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        for idx, r in enumerate(res["results_sorted"][:10], start=1):
            row_f = ctk.CTkFrame(scroll_top, fg_color=Theme.BG_SUBTLE, corner_radius=8)
            row_f.pack(fill="x", pady=3, padx=4)

            badge_col = Theme.PRIMARY if r["in_both_quota"] else Theme.WARNING
            ctk.CTkLabel(
                row_f, text=f"#{idx}", width=34, corner_radius=6,
                fg_color=badge_col, text_color="#FFFFFF", font=(Theme.FONT_FAMILY, 11, "bold")
            ).pack(side="left", padx=(8, 10), pady=8)

            info_f = ctk.CTkFrame(row_f, fg_color="transparent")
            info_f.pack(side="left", fill="x", expand=True, pady=6)
            ctk.CTkLabel(
                info_f, text=f"{r['name']} ({r['code']})",
                font=(Theme.FONT_FAMILY, 12, "bold"), text_color=Theme.TEXT_DARK, anchor="w"
            ).pack(fill="x")
            ctk.CTkLabel(
                info_f, text=f"SAW: {r['saw_score']:.4f} (#{r['saw_rank']:g})  |  TOPSIS: {r['topsis_score']:.4f} (#{r['topsis_rank']:g})",
                font=(Theme.FONT_FAMILY, 10.5), text_color=Theme.TEXT_MUTED, anchor="w"
            ).pack(fill="x")

    # --------------------------------------------------------------------------
    # MODUL 2: MANAJEMEN KRITERIA & PANDUAN SKORING
    # --------------------------------------------------------------------------
    def _render_criteria(self):
        criteria = self.db.get_criteria()

        policy_note = ctk.CTkFrame(
            self.content_area,
            fg_color=Theme.WARNING_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.WARNING,
        )
        policy_note.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(
            policy_note,
            text="Bobot dan aturan skor adalah contoh. Validasi dengan kebijakan instansi sebelum digunakan.",
            font=(Theme.FONT_BODY, 12),
            text_color=Theme.TEXT_DARK,
            wraplength=1050,
            justify="left",
        ).pack(anchor="w", padx=14, pady=10)

        top_bar = ctk.CTkFrame(self.content_area, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        top_bar.pack(fill="x", pady=(0, 12))

        self.lbl_weight_sum = ctk.CTkLabel(
            top_bar, text="Total bobot: 100% • Valid",
            font=(Theme.FONT_BODY, 13, "bold"), text_color=Theme.SUCCESS
        )
        self.lbl_weight_sum.pack(side="left", padx=18, pady=14)

        ctk.CTkButton(
            top_bar, text="Simpan Perubahan", fg_color=Theme.PRIMARY,
            hover_color=Theme.PRIMARY_HOVER, text_color=Theme.TEXT_WHITE,
            font=(Theme.FONT_FAMILY, 12, "bold"),
            command=self._save_criteria_changes
        ).pack(side="right", padx=(8, 18), pady=12)

        ctk.CTkButton(
            top_bar, text="Reset Default", fg_color="#E2E8F0",
            hover_color="#CBD5E1", text_color=Theme.TEXT_DARK, font=(Theme.FONT_FAMILY, 12),
            command=self._reset_criteria_defaults
        ).pack(side="right", padx=6, pady=12)

        tabview = ctk.CTkTabview(
            self.content_area, fg_color=Theme.BG_CARD, border_width=1, border_color=Theme.BORDER,
            segmented_button_fg_color="#E2E8F0", segmented_button_selected_color=Theme.PRIMARY,
            segmented_button_selected_hover_color=Theme.PRIMARY_HOVER,
            segmented_button_unselected_color="#64748B",
            segmented_button_unselected_hover_color="#475569",
            segmented_button_font=(Theme.FONT_BODY, 11, "bold"),
            text_color=Theme.TEXT_WHITE
        )
        tabview.pack(fill="both", expand=True)
        tab_edit = tabview.add("Bobot & Jenis")
        tab_guide = tabview.add("Aturan Skor 1–5")

        scroll = ctk.CTkScrollableFrame(tab_edit, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=6, pady=6)

        header_row = ctk.CTkFrame(scroll, fg_color="#F1F5F9", corner_radius=8)
        header_row.pack(fill="x", pady=(0, 6))
        columns = [("Kode", 1, 90), ("Kriteria", 3, 220), ("Bobot (%)", 2, 150), ("Jenis", 2, 170)]
        for col, (text, weight, minsize) in enumerate(columns):
            header_row.grid_columnconfigure(col, weight=weight, minsize=minsize)
            ctk.CTkLabel(
                header_row, text=text, anchor="w",
                font=(Theme.FONT_FAMILY, 11, "bold"), text_color=Theme.TEXT_DARK
            ).grid(row=0, column=col, sticky="ew", padx=10, pady=8)

        self.crit_widgets = []
        for c in criteria:
            r = ctk.CTkFrame(scroll, fg_color=Theme.BG_SUBTLE, corner_radius=8)
            r.pack(fill="x", pady=3)
            for col, (_text, weight, minsize) in enumerate(columns):
                r.grid_columnconfigure(col, weight=weight, minsize=minsize)

            ctk.CTkLabel(
                r, text=c["code"], anchor="w", font=(Theme.FONT_FAMILY, 12, "bold"),
                text_color=Theme.PRIMARY
            ).grid(row=0, column=0, sticky="ew", padx=10, pady=8)
            ctk.CTkLabel(
                r, text=c["name"], anchor="w", font=(Theme.FONT_FAMILY, 12, "bold"),
                text_color=Theme.TEXT_DARK
            ).grid(row=0, column=1, sticky="ew", padx=10, pady=8)

            w_var = tk.StringVar(value=f"{c['weight']:.1f}")
            ent_w = ctk.CTkEntry(
                r, textvariable=w_var, width=110, fg_color="#FFFFFF",
                border_color=Theme.BORDER, text_color=Theme.TEXT_DARK,
                font=(Theme.FONT_BODY, 12)
            )
            ent_w.grid(row=0, column=2, sticky="ew", padx=10, pady=8)
            w_var.trace_add("write", lambda *_a: self._recalc_weight_indicator())

            t_var = tk.StringVar(value=c["ctype"])
            opt_t = ctk.CTkOptionMenu(
                r, variable=t_var, values=["Benefit", "Cost"], width=140,
                fg_color="#FFFFFF", button_color=Theme.PRIMARY_LIGHT, button_hover_color="#D1EAE3",
                text_color=Theme.PRIMARY, dropdown_fg_color="#FFFFFF", dropdown_text_color=Theme.TEXT_DARK,
                font=(Theme.FONT_BODY, 12)
            )
            opt_t.grid(row=0, column=3, sticky="ew", padx=10, pady=8)

            self.crit_widgets.append({
                "code": c["code"],
                "w_var": w_var,
                "t_var": t_var,
                "description": c["description"],
            })

        self._recalc_weight_indicator()

        guide_scroll = ctk.CTkScrollableFrame(tab_guide, fg_color="transparent")
        guide_scroll.pack(fill="both", expand=True, padx=8, pady=8)

        for cdef in ScoringConverter.DEFAULT_CRITERIA:
            card = ctk.CTkFrame(guide_scroll, fg_color=Theme.BG_SUBTLE, corner_radius=8, border_width=1, border_color=Theme.BORDER)
            card.pack(fill="x", pady=4, padx=4)
            ctk.CTkLabel(
                card,
                text=f"{cdef['code']} — {cdef['name']}  •  {cdef['ctype']}  •  Input: {cdef['unit']}",
                font=(Theme.FONT_HEADING, 14, "bold"), text_color=Theme.PRIMARY
            ).pack(anchor="w", padx=12, pady=(8, 2))
            ctk.CTkLabel(
                card, text=cdef["description"], font=(Theme.FONT_FAMILY, 11), text_color=Theme.TEXT_MUTED
            ).pack(anchor="w", padx=12, pady=(0, 6))

            opts_frame = ctk.CTkFrame(card, fg_color="transparent")
            opts_frame.pack(anchor="w", padx=12, pady=(0, 10))
            for lbl, sc in cdef["options"]:
                row_opt = ctk.CTkFrame(opts_frame, fg_color="transparent")
                row_opt.pack(anchor="w", pady=1)
                ctk.CTkLabel(
                    row_opt,
                    text=f"Skor {sc}",
                    width=52,
                    font=(Theme.FONT_BODY, 11, "bold"),
                    text_color=Theme.PRIMARY,
                    anchor="e",
                ).pack(side="left")
                ctk.CTkLabel(
                    row_opt,
                    text=f"  —  {lbl}",
                    font=(Theme.FONT_BODY, 11),
                    text_color=Theme.TEXT_DARK,
                    anchor="w",
                ).pack(side="left")

    def _recalc_weight_indicator(self):
        total = 0.0
        for item in self.crit_widgets:
            try:
                total += float(item["w_var"].get())
            except ValueError:
                pass
        if abs(total - 100.0) <= 1e-4:
            self.lbl_weight_sum.configure(text=f"Bobot {total:.2f}% • Siap hitung", text_color=Theme.SUCCESS)
        else:
            diff = 100.0 - total
            self.lbl_weight_sum.configure(
                text=f"Bobot {total:.2f}% • Selisih {diff:+.2f}% • Harus 100%", text_color=Theme.DANGER
            )

    def _save_criteria_changes(self):
        payload = []
        total = 0.0
        for item in self.crit_widgets:
            try:
                w = float(item["w_var"].get())
                if w <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Bobot Tidak Valid", f"Bobot untuk {item['code']} harus berupa angka positif > 0.")
                return
            total += w
            payload.append({
                "code": item["code"],
                "weight": w,
                "ctype": item["t_var"].get(),
                "description": item["description"],
            })

        if abs(total - 100.0) > 1e-4:
            messagebox.showerror("Validasi Total Bobot", f"Total bobot adalah {total:.2f}%. Sesuaikan agar jumlahnya tepat 100.00%.")
            return

        self.db.update_criteria(payload)
        self._update_top_badges()
        messagebox.showinfo("Berhasil", "Perubahan bobot dan jenis kriteria berhasil disimpan.")

    def _reset_criteria_defaults(self):
        if messagebox.askyesno("Konfirmasi Reset", "Kembalikan seluruh bobot dan jenis kriteria ke pengaturan awal?"):
            self.db.reset_criteria_defaults()
            self.navigate_to("criteria")

    # --------------------------------------------------------------------------
    # MODUL 3: MANAJEMEN DATA WARGA / ALTERNATIF (CRUD + DUMMY + EXCEL/CSV)
    # --------------------------------------------------------------------------
    def _render_alternatives(self):
        toolbar = ctk.CTkFrame(self.content_area, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        toolbar.pack(fill="x", pady=(0, 10))

        self.var_search = tk.StringVar()
        self.var_search.trace_add("write", lambda *_a: self._populate_alt_table())

        ent_search = ctk.CTkEntry(
            toolbar, textvariable=self.var_search, width=250,
            placeholder_text="Cari kode, NIK, nama, atau alamat...",
            fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK,
            font=(Theme.FONT_BODY, 12)
        )
        ent_search.pack(side="left", padx=(14, 8), pady=12)

        self.var_view_mode = tk.StringVar(value="Skor Konversi (1-5)")
        ctk.CTkOptionMenu(
            toolbar, variable=self.var_view_mode,
            values=["Skor Konversi (1-5)", "Data Mentah Lapangan"],
            width=185, fg_color=Theme.BG_SUBTLE, button_color=Theme.PRIMARY_LIGHT, button_hover_color="#D1EAE3",
            text_color=Theme.PRIMARY, dropdown_fg_color="#FFFFFF", dropdown_text_color=Theme.TEXT_DARK,
            font=(Theme.FONT_BODY, 12),
            command=lambda _v: self._populate_alt_table()
        ).pack(side="left", padx=6, pady=12)

        ctk.CTkButton(
            toolbar, text="+ Tambah Warga", width=130, fg_color=Theme.PRIMARY,
            hover_color=Theme.PRIMARY_HOVER, text_color=Theme.TEXT_WHITE,
            font=(Theme.FONT_BODY, 12, "bold"),
            command=self._open_add_alt_modal
        ).pack(side="right", padx=(6, 14), pady=12)

        ctk.CTkButton(
            toolbar, text="Tambah 15 Data Simulasi", width=170, fg_color=Theme.SECONDARY,
            hover_color="#1D4ED8", text_color=Theme.TEXT_WHITE, font=(Theme.FONT_BODY, 12, "bold"),
            command=self._generate_dummy_action
        ).pack(side="right", padx=6, pady=12)

        ctk.CTkButton(
            toolbar, text="Hapus Data Simulasi", width=150, fg_color=Theme.WARNING_BG,
            hover_color="#FDE68A", text_color=Theme.WARNING, font=(Theme.FONT_BODY, 12, "bold"),
            command=self._delete_simulation_action
        ).pack(side="right", padx=6, pady=12)

        sub_bar = ctk.CTkFrame(self.content_area, fg_color=Theme.BG_CARD, corner_radius=10, border_width=1, border_color=Theme.BORDER)
        sub_bar.pack(fill="x", pady=(0, 10))

        ctk.CTkButton(
            sub_bar, text="Edit Terpilih", width=115, height=32, fg_color="#E2E8F0",
            hover_color="#CBD5E1", text_color=Theme.TEXT_DARK, font=(Theme.FONT_FAMILY, 11, "bold"),
            command=self._open_edit_alt_modal
        ).pack(side="left", padx=(14, 6), pady=8)

        ctk.CTkButton(
            sub_bar, text="Hapus Terpilih", width=115, height=32, fg_color=Theme.DANGER_BG,
            hover_color="#FECACA", text_color=Theme.DANGER, font=(Theme.FONT_FAMILY, 11, "bold"),
            command=self._delete_selected_alt
        ).pack(side="left", padx=6, pady=8)

        ctk.CTkButton(
            sub_bar, text="Ekspor Data", width=130, height=32, fg_color=Theme.PRIMARY_LIGHT,
            hover_color="#D1EAE3", text_color=Theme.PRIMARY, font=(Theme.FONT_FAMILY, 11, "bold"),
            command=self._export_alternatives_file
        ).pack(side="right", padx=(6, 14), pady=8)

        ctk.CTkButton(
            sub_bar, text="Impor Data", width=130, height=32, fg_color=Theme.PRIMARY_LIGHT,
            hover_color="#D1EAE3", text_color=Theme.PRIMARY, font=(Theme.FONT_FAMILY, 11, "bold"),
            command=self._import_alternatives_file
        ).pack(side="right", padx=6, pady=8)

        table_card = ctk.CTkFrame(self.content_area, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        table_card.pack(fill="both", expand=True)

        cols = ["id", "code", "nik", "name"] + [f"c{i}" for i in range(1, 11)]
        self.alt_tree = ttk.Treeview(table_card, columns=cols, show="headings", style="Soft.Treeview")

        headers_map = {
            "id": ("ID", 36),
            "code": ("Kode", 68),
            "nik": ("NIK", 112),
            "name": ("Nama", 132),
            "c1": ("C1 Umur", 64),
            "c2": ("C2 Kerja", 68),
            "c3": ("C3 Kawin", 68),
            "c4": ("C4 Pendapatan", 100),
            "c5": ("C5 Desil", 68),
            "c6": ("C6 Rumah", 72),
            "c7": ("C7 Tanggungan", 116),
            "c8": ("C8 Didik", 68),
            "c9": ("C9 Aset", 68),
            "c10": ("C10 Disabilitas", 100),
        }
        for col_id, (title, width) in headers_map.items():
            self.alt_tree.heading(col_id, text=title)
            self.alt_tree.column(col_id, width=width, anchor="w" if col_id in ("nik", "name") else "center")

        vsb = ttk.Scrollbar(table_card, orient="vertical", command=self.alt_tree.yview)
        hsb = ttk.Scrollbar(table_card, orient="horizontal", command=self.alt_tree.xview)
        self.alt_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        vsb.pack(side="right", fill="y", pady=6, padx=(0, 6))
        hsb.pack(side="bottom", fill="x", padx=6, pady=(0, 6))
        self.alt_tree.pack(fill="both", expand=True, padx=(8, 0), pady=(8, 0))
        self.alt_tree.bind("<Double-1>", lambda _e: self._open_edit_alt_modal())

        self._populate_alt_table()

    def _populate_alt_table(self):
        for row in self.alt_tree.get_children():
            self.alt_tree.delete(row)

        q = self.var_search.get().strip().lower()
        show_raw = self.var_view_mode.get() == "Data Mentah Lapangan"
        alts = self.db.get_alternatives()

        for a in alts:
            haystack = f"{a['code']} {a['nik']} {a['name']} {a.get('alamat', '')}".lower()
            if q and q not in haystack:
                continue

            if show_raw:
                c_vals = [str(a.get(f"c{i}_raw", a[f"c{i}"]))[:22] for i in range(1, 11)]
            else:
                c_vals = [a[f"c{i}"] for i in range(1, 11)]

            masked_nik = f"{'*' * max(0, len(a['nik']) - 4)}{a['nik'][-4:]}"
            self.alt_tree.insert("", "end", values=[a["id"], a["code"], masked_nik, a["name"]] + c_vals)

    def _open_add_alt_modal(self):
        existing = self.db.get_alternatives()
        next_code = f"ALT-{len(existing) + 1:03d}"
        AlternativeFormModal(self, on_save_callback=self._save_alt_from_modal, next_code=next_code)

    def _open_edit_alt_modal(self):
        sel = self.alt_tree.selection()
        if not sel:
            messagebox.showinfo("Pilih Data", "Klik salah satu baris data warga terlebih dahulu.")
            return
        alt_id = int(self.alt_tree.item(sel[0])["values"][0])
        target = next((a for a in self.db.get_alternatives() if a["id"] == alt_id), None)
        if target:
            AlternativeFormModal(self, on_save_callback=self._save_alt_from_modal, existing_data=target)

    def _save_alt_from_modal(self, payload: dict, alt_id=None):
        if alt_id is None:
            self.db.add_alternative(payload)
        else:
            self.db.update_alternative(alt_id, payload)
        self._update_top_badges()
        self._populate_alt_table()

    def _delete_selected_alt(self):
        sel = self.alt_tree.selection()
        if not sel:
            messagebox.showinfo("Pilih Data", "Pilih baris warga yang ingin dihapus.")
            return
        vals = self.alt_tree.item(sel[0])["values"]
        if messagebox.askyesno("Konfirmasi Hapus", f"Hapus data warga {vals[3]} ({vals[1]})?"):
            self.db.delete_alternative(int(vals[0]))
            self._update_top_badges()
            self._populate_alt_table()

    def _generate_dummy_action(self):
        if not messagebox.askyesno(
            "Tambahkan Data Simulasi?",
            "Data simulasi akan disimpan bersama data warga dan dapat memengaruhi peringkat serta laporan. Lanjutkan hanya untuk pengujian.",
        ):
            return
        existing_count = len(self.db.get_alternatives())
        dummies = DummyDataGenerator.generate(15, existing_count)
        added = self.db.bulk_insert_alternatives(dummies)
        self._update_top_badges()
        self._populate_alt_table()
        messagebox.showinfo("Generate Simulasi Berhasil", f"{added} data warga simulasi berhasil ditambahkan.")

    def _delete_simulation_action(self):
        if not messagebox.askyesno(
            "Hapus Data Simulasi?",
            "Hanya data yang digenerate otomatis (simulasi) yang akan dihapus.\nData warga yang diinput manual tidak terpengaruh. Lanjutkan?",
        ):
            return
        removed = self.db.delete_simulation_alternatives()
        self._update_top_badges()
        self._populate_alt_table()
        if removed:
            messagebox.showinfo("Selesai", f"{removed} data simulasi berhasil dihapus.")
        else:
            messagebox.showinfo("Tidak Ada Data", "Tidak ditemukan data simulasi untuk dihapus.")

    def _export_alternatives_file(self):
        path = filedialog.asksaveasfilename(
            title="Ekspor Data Warga SELEKTA",
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx"), ("CSV File", "*.csv")],
            initialfile="data_warga_selekta.xlsx",
        )
        if not path:
            return
        include_full_nik = messagebox.askyesnocancel(
            "Perlindungan Data Pribadi",
            "Sertakan NIK lengkap dalam file?\n\nPilih Tidak untuk menyamarkan NIK.",
            default=messagebox.NO,
        )
        if include_full_nik is None:
            return
        alts = self.db.get_alternatives()
        rows = []
        for a in alts:
            nik = a["nik"] if include_full_nik else ReportExporter._masked_nik(a["nik"])
            row = {"Kode": a["code"], "NIK": nik, "Nama": a["name"], "Alamat": a.get("alamat", "-")}
            for idx, c in enumerate(ScoringConverter.DEFAULT_CRITERIA, start=1):
                row[c["name"]] = a.get(f"c{idx}_raw", a[f"c{idx}"])
            rows.append(row)
        df = pd.DataFrame(rows)
        if path.lower().endswith(".csv"):
            df.to_csv(path, index=False, encoding="utf-8-sig")
        else:
            df.to_excel(path, index=False)
        messagebox.showinfo("Ekspor Selesai", f"Data warga berhasil diekspor ke:\n{path}")

    def _import_alternatives_file(self):
        path = filedialog.askopenfilename(
            title="Import Data Warga (Excel / CSV)",
            filetypes=[("Excel & CSV", "*.xlsx *.xls *.csv")],
        )
        if not path:
            return
        try:
            df = pd.read_csv(path) if path.lower().endswith(".csv") else pd.read_excel(path)
            existing = self.db.get_alternatives()
            existing_count = len(existing)
            known_codes = {a["code"] for a in existing}
            known_niks = {a["nik"] for a in existing}
            items = []
            for idx, row in df.iterrows():
                code = str(row.get("Kode", f"ALT-{existing_count + idx + 1:03d}")).strip()
                nik_value = row.get("NIK")
                name_value = row.get("Nama", row.get("Nama Lengkap"))
                if pd.isna(nik_value) or pd.isna(name_value):
                    raise ValueError(f"Baris {idx + 2}: NIK dan Nama wajib diisi.")
                nik = str(nik_value).strip()
                name = str(name_value).strip()
                if not re.fullmatch(r"\d{16}", nik):
                    raise ValueError(f"Baris {idx + 2}: NIK harus tepat 16 digit angka.")
                if nik in known_niks:
                    raise ValueError(f"Baris {idx + 2}: NIK {nik} duplikat.")
                if not code or code in known_codes:
                    raise ValueError(f"Baris {idx + 2}: Kode alternatif kosong atau duplikat.")
                if not name:
                    raise ValueError(f"Baris {idx + 2}: Nama wajib diisi.")
                known_niks.add(nik)
                known_codes.add(code)
                address_value = row.get("Alamat", "-")
                alamat = "-" if pd.isna(address_value) else str(address_value).strip()

                raw_map = {}
                scores_map = {}
                for cdef in ScoringConverter.DEFAULT_CRITERIA:
                    k = cdef["key"]
                    raw_val = row.get(cdef["name"], row.get(cdef["code"], row.get(k)))
                    if pd.isna(raw_val):
                        raise ValueError(f"Baris {idx + 2}: nilai kriteria {cdef['name']} wajib diisi.")
                    raw_map[k] = str(raw_val)
                    try:
                        scores_map[k] = ScoringConverter.to_score(k, raw_val)
                    except ValueError as exc:
                        raise ValueError(f"Baris {idx + 2}, {cdef['name']}: {exc}")

                items.append({"code": code, "nik": nik, "name": name, "alamat": alamat, "raw": raw_map, "scores": scores_map})

            added = self.db.bulk_insert_alternatives(items)
            self._update_top_badges()
            self._populate_alt_table()
            messagebox.showinfo("Import Berhasil", f"{added} data warga berhasil diimpor dan dikonversi ke skor 1-5.")
        except Exception as exc:
            messagebox.showerror("Gagal Import", f"Terjadi kesalahan saat membaca file:\n{exc}")

    # --------------------------------------------------------------------------
    # MODUL 4: TRANSPARANSI LANGKAH PERHITUNGAN (MATRIKS X, R, Y, A+/A-, D+/D-)
    # --------------------------------------------------------------------------
    def _render_steps(self):
        res = self._run_spk()
        if not res["valid"]:
            ctk.CTkLabel(self.content_area, text=res["error"], font=(Theme.FONT_FAMILY, 14, "bold"), text_color=Theme.DANGER).pack(pady=40)
            return

        tabview = ctk.CTkTabview(
            self.content_area, fg_color=Theme.BG_CARD, border_width=1, border_color=Theme.BORDER,
            segmented_button_fg_color="#E2E8F0", segmented_button_selected_color=Theme.PRIMARY,
            segmented_button_selected_hover_color=Theme.PRIMARY_HOVER,
            segmented_button_unselected_color="#64748B",
            segmented_button_unselected_hover_color="#475569",
            segmented_button_font=(Theme.FONT_BODY, 11, "bold"),
            text_color=Theme.TEXT_WHITE
        )
        tabview.pack(fill="both", expand=True)

        t1 = tabview.add("1. Matriks X")
        t2 = tabview.add("2. SAW • Normalisasi")
        t3 = tabview.add("3. TOPSIS • Normalisasi & Bobot")
        t4 = tabview.add("4. TOPSIS • Jarak & Peringkat")

        c_codes = res["criteria_codes"]
        alts = res["results"]

        cols_x = ["Kode", "Nama"] + c_codes
        rows_x = [[a["code"], a["name"]] + [f"{int(v)}" for v in res["X"][i]] for i, a in enumerate(alts)]
        self._build_matrix_table(t1, cols_x, rows_x, "Matriks keputusan (X) • skor kriteria 1–5")

        cols_saw = ["Kode", "Nama"] + c_codes + ["Skor SAW (Vi)", "Peringkat"]
        rows_saw = [
            [a["code"], a["name"]]
            + [f"{v:.4f}" for v in res["R_saw"][i]]
            + [f"{a['saw_score']:.4f}", f"#{a['saw_rank']}"]
            for i, a in enumerate(alts)
        ]
        self._build_matrix_table(t2, cols_saw, rows_saw, "Normalisasi SAW (R) dan nilai preferensi (V)")

        cols_y = ["Kode", "Nama"] + c_codes
        rows_y = [[a["code"], a["name"]] + [f"{v:.4f}" for v in res["Y_topsis"][i]] for i, a in enumerate(alts)]
        self._build_matrix_table(t3, cols_y, rows_y, "Normalisasi terbobot TOPSIS (Y)")

        ideal_box = ctk.CTkFrame(t4, fg_color=Theme.BG_SUBTLE, corner_radius=8, border_width=1, border_color=Theme.BORDER)
        ideal_box.pack(fill="x", padx=10, pady=(8, 4))

        apos_str = "   ".join([f"{c}:{v:.4f}" for c, v in zip(c_codes, res["A_pos"])])
        aneg_str = "   ".join([f"{c}:{v:.4f}" for c, v in zip(c_codes, res["A_neg"])])
        ctk.CTkLabel(
            ideal_box, text=f"Solusi Ideal Positif (A+):   {apos_str}",
            font=(Theme.FONT_FAMILY, 11, "bold"), text_color=Theme.PRIMARY
        ).pack(anchor="w", padx=12, pady=(8, 2))
        ctk.CTkLabel(
            ideal_box, text=f"Solusi Ideal Negatif (A-):   {aneg_str}",
            font=(Theme.FONT_FAMILY, 11, "bold"), text_color=Theme.DANGER
        ).pack(anchor="w", padx=12, pady=(2, 8))

        cols_d = ["Kode", "Nama", "Jarak D+", "Jarak D-", "TOPSIS (Vi)", "Peringkat"]
        rows_d = [
            [a["code"], a["name"], f"{a['d_pos']:.5f}", f"{a['d_neg']:.5f}", f"{a['topsis_score']:.4f}", f"#{a['topsis_rank']}"]
            for a in alts
        ]
        self._build_matrix_table(t4, cols_d, rows_d, "Jarak ke solusi ideal (D+ dan D−) serta nilai preferensi")

    def _build_matrix_table(self, parent, columns: list[str], rows: list[list], subtitle: str):
        ctk.CTkLabel(parent, text=subtitle, font=(Theme.FONT_HEADING, 14, "bold"), text_color=Theme.TEXT_DARK).pack(
            anchor="w", padx=12, pady=(8, 6)
        )
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        tree = ttk.Treeview(frame, columns=columns, show="headings", style="Soft.Treeview")
        for col in columns:
            if col == "Nama":
                w = 150
            elif col == "Kode":
                w = 78
            elif "Skor" in col or "Preferensi" in col or "TOPSIS (Vi)" in col:
                w = 118
            elif "Rank" in col or "Peringkat" in col:
                w = 90
            elif "Jarak" in col:
                w = 105
            else:
                w = 68
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor="w" if col == "Nama" else "center")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        tree.pack(fill="both", expand=True)

        for r in rows:
            tree.insert("", "end", values=r)

    # --------------------------------------------------------------------------
    # MODUL 5: PERBANDINGAN HASIL SAW VS TOPSIS & VISUALISASI GRAFIK
    # --------------------------------------------------------------------------
    def _render_comparison(self):
        res = self._run_spk()
        if not res["valid"]:
            ctk.CTkLabel(self.content_area, text=res["error"], font=(Theme.FONT_FAMILY, 14, "bold"), text_color=Theme.DANGER).pack(pady=40)
            return

        banner = ctk.CTkFrame(self.content_area, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        banner.pack(fill="x", pady=(0, 10))

        rho = res["spearman_rho"]
        if rho is None:
            rho_label = "tidak terdefinisi (peringkat tidak bervariasi)"
        else:
            rho_label = f"{rho:.4f}"
        interpret = (
            "Tidak dapat dihitung"
            if rho is None
            else "Sangat Konsisten" if rho >= 0.85
            else "Cukup Konsisten" if rho >= 0.65
            else "Terdapat Variasi Peringkat"
        )

        stats_text = (
            f"Spearman r: {rho_label} ({interpret})  •  "
            f"Kesepakatan kuota: {res['overlap_count']}/{res['effective_k']} warga ({res['agreement_pct']:.1f}%)"
        )
        ctk.CTkLabel(banner, text=stats_text, font=(Theme.FONT_BODY, 12, "bold"), text_color=Theme.PRIMARY).pack(
            side="left", padx=18, pady=12
        )

        split = ctk.CTkFrame(self.content_area, fg_color="transparent")
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=1)
        split.columnconfigure(1, weight=1)
        split.rowconfigure(0, weight=1)

        left_card = ctk.CTkFrame(split, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(
            left_card, text="Peringkat & Selisih Skor",
            font=(Theme.FONT_HEADING, 15, "bold"), text_color=Theme.TEXT_DARK
        ).pack(anchor="w", padx=14, pady=(12, 6))

        t_frame = ctk.CTkFrame(left_card, fg_color="transparent")
        t_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        cols = ["Kode", "Nama", "SAW", "R.SAW", "TOPSIS", "R.TOP", "Selisih", "Status"]
        tree = ttk.Treeview(t_frame, columns=cols, show="headings", style="Soft.Treeview")
        col_widths = {"Kode": 72, "Nama": 115, "SAW": 64, "R.SAW": 54, "TOPSIS": 68, "R.TOP": 54, "Selisih": 58, "Status": 112}
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=col_widths[c], anchor="w" if c in ("Nama", "Status") else "center")

        vsb = ttk.Scrollbar(t_frame, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(t_frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        tree.pack(fill="both", expand=True)

        for r in res["results_sorted"]:
            tree.insert(
                "",
                "end",
                values=[
                    r["code"],
                    r["name"],
                    f"{r['saw_score']:.4f}",
                    f"#{r['saw_rank']:g}",
                    f"{r['topsis_score']:.4f}",
                    f"#{r['topsis_rank']:g}",
                    f"{r['rank_diff']:g}",
                    {
                        "LAYAK PRIORITAS (Konsisten)": "Layak • 2 metode",
                        "LAYAK PERTIMBANGAN (1 Metode)": "Layak • 1 metode",
                        "TIDAK MASUK KUOTA": "Di luar kuota",
                    }[r["status"]],
                ],
            )

        right_card = ctk.CTkFrame(split, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        ctk.CTkLabel(
            right_card, text="Skor & Korelasi",
            font=(Theme.FONT_HEADING, 15, "bold"), text_color=Theme.TEXT_DARK
        ).pack(anchor="w", padx=14, pady=(12, 4))

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(5.8, 5.4), dpi=100)
        fig.patch.set_facecolor("#FFFFFF")

        top12 = res["results_sorted"][:12]
        x = np.arange(len(top12))
        ax1.plot(x, [r["saw_score"] for r in top12], marker="o", linewidth=2, color=Theme.PRIMARY, label="SAW")
        ax1.plot(x, [r["topsis_score"] for r in top12], marker="s", linewidth=2, color=Theme.SECONDARY, label="TOPSIS")
        ax1.set_title("Skor 12 teratas", fontsize=10.5, fontweight="bold", color=Theme.TEXT_DARK)
        ax1.set_xticks(x)
        ax1.set_xticklabels([r["code"] for r in top12], fontsize=8, rotation=20)
        ax1.set_ylim(0, 1.05)
        ax1.grid(True, linestyle="--", alpha=0.4)
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)
        ax1.legend(frameon=False, fontsize=8.5)

        ranks_s = [r["saw_rank"] for r in res["results"]]
        ranks_t = [r["topsis_rank"] for r in res["results"]]
        max_r = max(ranks_s)
        ax2.scatter(ranks_s, ranks_t, color=Theme.PRIMARY, alpha=0.8, edgecolors="#FFFFFF", s=55)
        ax2.plot([1, max_r], [1, max_r], linestyle="--", color="#94A3B8", linewidth=1.2, label="Garis Konsistensi Ideal")
        rho_plot_label = f"{rho:.3f}" if rho is not None else "tidak terdefinisi"
        ax2.set_title(f"Korelasi peringkat (r = {rho_plot_label})", fontsize=10.5, fontweight="bold", color=Theme.TEXT_DARK)
        ax2.set_xlabel("Peringkat SAW", fontsize=8.5)
        ax2.set_ylabel("Peringkat TOPSIS", fontsize=8.5)
        ax2.grid(True, linestyle="--", alpha=0.4)
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(False)
        ax2.legend(frameon=False, fontsize=8)

        fig.tight_layout(pad=1.6)
        self.current_figures.append(fig)

        canvas = FigureCanvasTkAgg(fig, master=right_card)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=(0, 10))

    # --------------------------------------------------------------------------
    # MODUL 6: LAPORAN & EKSPOR HASIL (EXCEL, CSV, PDF)
    # --------------------------------------------------------------------------
    def _render_reports(self):
        criteria = self.db.get_criteria()
        settings = self.db.get_settings()
        res = self._run_spk()

        if not res["valid"]:
            ctk.CTkLabel(self.content_area, text=res["error"], font=(Theme.FONT_FAMILY, 14, "bold"), text_color=Theme.DANGER).pack(pady=40)
            return

        action_card = ctk.CTkFrame(self.content_area, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        action_card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            action_card, text="Ekspor Laporan",
            font=(Theme.FONT_HEADING, 16, "bold"), text_color=Theme.TEXT_DARK
        ).pack(anchor="w", padx=18, pady=(14, 4))
        ctk.CTkLabel(
            action_card,
            text="Pilih format laporan hasil perhitungan dan rekomendasi penerima.",
            font=(Theme.FONT_BODY, 12), text_color=Theme.TEXT_MUTED
        ).pack(anchor="w", padx=18, pady=(0, 14))

        btn_row = ctk.CTkFrame(action_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=18, pady=(0, 16))

        ctk.CTkButton(
            btn_row, text="PDF siap cetak", height=42, width=190,
            fg_color=Theme.DANGER, hover_color="#991B1B", text_color=Theme.TEXT_WHITE, font=(Theme.FONT_BODY, 12, "bold"),
            command=lambda: self._do_export("pdf", criteria, res, settings)
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row, text="Excel (.xlsx)", height=42, width=190,
            fg_color=Theme.PRIMARY, hover_color=Theme.PRIMARY_HOVER, text_color=Theme.TEXT_WHITE,
            font=(Theme.FONT_FAMILY, 12, "bold"),
            command=lambda: self._do_export("xlsx", criteria, res, settings)
        ).pack(side="left", padx=10)

        ctk.CTkButton(
            btn_row, text="Data ranking (.csv)", height=42, width=190,
            fg_color=Theme.SECONDARY, hover_color="#1D4ED8", text_color=Theme.TEXT_WHITE, font=(Theme.FONT_BODY, 12, "bold"),
            command=lambda: self._do_export("csv", criteria, res, settings)
        ).pack(side="left", padx=10)

        preview_card = ctk.CTkFrame(self.content_area, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        preview_card.pack(fill="both", expand=True)

        ctk.CTkLabel(
            preview_card, text="Pratinjau Ringkasan Laporan Eksekutif SELEKTA",
            font=(Theme.FONT_FAMILY, 13, "bold"), text_color=Theme.TEXT_DARK
        ).pack(anchor="w", padx=18, pady=(12, 6))

        txt = ctk.CTkTextbox(
            preview_card, fg_color=Theme.BG_SUBTLE, border_width=1, border_color=Theme.BORDER,
            text_color=Theme.TEXT_DARK, font=("Consolas", 11)
        )
        txt.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        rho_label = f"{res['spearman_rho']:.4f}" if res["spearman_rho"] is not None else "tidak terdefinisi"
        lines = [
            "APLIKASI        : SELEKTA (Sistem Evaluasi Kelayakan & Transparansi Bantuan Sosial)",
            f"INSTANSI        : {settings.get('institution', '-')}",
            f"NAMA PROGRAM    : {settings.get('program_name', '-')}",
            f"TANGGAL ANALISIS: {datetime.now().strftime('%d %B %Y %H:%M WIB')}",
            f"TOTAL PESERTA   : {len(res['results'])} Kepala Keluarga / Warga",
            f"KUOTA BANTUAN   : {settings.get('quota', '10')} Penerima Prioritas",
            f"KORELASI METODE : Spearman rho = {rho_label} | Kesepakatan Kuota = {res['agreement_pct']:.1f}%",
            "URUTAN GABUNGAN : Jumlah peringkat SAW + TOPSIS; hasil tetap perlu verifikasi data lapangan.",
            "-" * 92,
            f"{'NO':<4} {'KODE':<9} {'NAMA LENGKAP':<26} {'SAW':<9} {'R.SAW':<7} {'TOPSIS':<9} {'R.TOP':<7} {'STATUS'}",
            "-" * 92,
        ]
        for idx, r in enumerate(res["results_sorted"], start=1):
            lines.append(
                f"{idx:<4} {r['code']:<9} {r['name'][:25]:<26} {r['saw_score']:<9.4f} #{r['saw_rank']:<6g} "
                f"{r['topsis_score']:<9.4f} #{r['topsis_rank']:<6g} {r['status']}"
            )
        txt.insert("1.0", "\n".join(lines))
        txt.configure(state="disabled")

    def _do_export(self, fmt: str, criteria: list[dict], res: dict, settings: dict):
        ext_map = {
            "pdf": (".pdf", [("PDF Document", "*.pdf")], "laporan_selekta_bansos.pdf"),
            "xlsx": (".xlsx", [("Excel Workbook", "*.xlsx")], "laporan_selekta_bansos.xlsx"),
            "csv": (".csv", [("CSV File", "*.csv")], "laporan_selekta_bansos.csv"),
        }
        ext, ftypes, default_name = ext_map[fmt]
        path = filedialog.asksaveasfilename(title="Simpan Laporan SELEKTA", defaultextension=ext, filetypes=ftypes, initialfile=default_name)
        if not path:
            return
        include_full_nik = messagebox.askyesnocancel(
            "Perlindungan Data Pribadi",
            "Sertakan NIK lengkap dalam file?\n\nPilih Tidak untuk menyamarkan NIK.",
            default=messagebox.NO,
        )
        if include_full_nik is None:
            return
        try:
            if fmt == "pdf":
                ReportExporter.export_pdf(path, criteria, res, settings, include_full_nik)
            elif fmt == "xlsx":
                ReportExporter.export_excel(path, criteria, res, settings, include_full_nik)
            else:
                ReportExporter.export_csv(path, res, include_full_nik)
            messagebox.showinfo("Ekspor Berhasil", f"Laporan berhasil disimpan ke:\n{path}")
        except Exception as exc:
            messagebox.showerror("Gagal Ekspor", f"Terjadi kesalahan saat membuat file:\n{exc}")

    # --------------------------------------------------------------------------
    # MODUL 7: PENGATURAN APLIKASI & BACKUP DATABASE
    # --------------------------------------------------------------------------
    def _render_settings(self):
        # Reset referensi widget pengaturan (halaman baru, widget lama sudah dihapus)
        self.ent_inst = None
        self.ent_prog = None
        self.ent_quota = None
        self.ent_min_sc = None
        settings = self.db.get_settings()

        card = ctk.CTkFrame(self.content_area, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        card.pack(fill="x", pady=(0, 14))

        ctk.CTkLabel(
            card, text="Program & Kuota",
            font=(Theme.FONT_HEADING, 16, "bold"), text_color=Theme.TEXT_DARK
        ).pack(anchor="w", padx=20, pady=(16, 12))

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkLabel(grid, text="Instansi:", font=(Theme.FONT_BODY, 12), text_color=Theme.TEXT_DARK).grid(
            row=0, column=0, sticky="w", pady=6, padx=(0, 12)
        )
        self.ent_inst = ctk.CTkEntry(grid, width=380, fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK, font=(Theme.FONT_BODY, 12))
        self.ent_inst.grid(row=0, column=1, sticky="w", pady=6)
        self.ent_inst.insert(0, settings.get("institution", ""))

        ctk.CTkLabel(grid, text="Program bantuan:", font=(Theme.FONT_BODY, 12), text_color=Theme.TEXT_DARK).grid(
            row=1, column=0, sticky="w", pady=6, padx=(0, 12)
        )
        self.ent_prog = ctk.CTkEntry(grid, width=380, fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK, font=(Theme.FONT_BODY, 12))
        self.ent_prog.grid(row=1, column=1, sticky="w", pady=6)
        self.ent_prog.insert(0, settings.get("program_name", ""))

        ctk.CTkLabel(grid, text="Kuota penerima:", font=(Theme.FONT_BODY, 12), text_color=Theme.TEXT_DARK).grid(
            row=2, column=0, sticky="w", pady=6, padx=(0, 12)
        )
        self.ent_quota = ctk.CTkEntry(grid, width=160, fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK, font=(Theme.FONT_BODY, 12))
        self.ent_quota.grid(row=2, column=1, sticky="w", pady=6)
        self.ent_quota.insert(0, settings.get("quota", "10"))

        ctk.CTkLabel(grid, text="Skor minimum (0–1):", font=(Theme.FONT_BODY, 12), text_color=Theme.TEXT_DARK).grid(
            row=3, column=0, sticky="w", pady=6, padx=(0, 12)
        )
        self.ent_min_sc = ctk.CTkEntry(grid, width=160, fg_color=Theme.BG_SUBTLE, border_color=Theme.BORDER, text_color=Theme.TEXT_DARK, font=(Theme.FONT_BODY, 12))
        self.ent_min_sc.grid(row=3, column=1, sticky="w", pady=6)
        self.ent_min_sc.insert(0, settings.get("min_score", "0.00"))

        ctk.CTkButton(
            card, text="Simpan Pengaturan", width=180, height=38,
            fg_color=Theme.PRIMARY, hover_color=Theme.PRIMARY_HOVER, text_color=Theme.TEXT_WHITE,
            font=(Theme.FONT_FAMILY, 12, "bold"),
            command=self._save_settings_action
        ).pack(anchor="w", padx=20, pady=(4, 18))

        db_card = ctk.CTkFrame(self.content_area, fg_color=Theme.BG_CARD, corner_radius=12, border_width=1, border_color=Theme.BORDER)
        db_card.pack(fill="x")

        ctk.CTkLabel(
            db_card, text="Database",
            font=(Theme.FONT_HEADING, 16, "bold"), text_color=Theme.TEXT_DARK
        ).pack(anchor="w", padx=20, pady=(16, 4))
        row_b = ctk.CTkFrame(db_card, fg_color="transparent")
        row_b.pack(fill="x", padx=20, pady=(8, 18))

        ctk.CTkButton(
            row_b, text="Backup database (.db)", width=190, height=40,
            fg_color=Theme.SECONDARY, hover_color="#1D4ED8", text_color=Theme.TEXT_WHITE, font=(Theme.FONT_BODY, 12, "bold"),
            command=self._backup_database
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            row_b, text="Kosongkan Seluruh Data Warga", width=220, height=38,
            fg_color=Theme.DANGER_BG, hover_color="#FECACA", text_color=Theme.DANGER,
            font=(Theme.FONT_FAMILY, 12, "bold"),
            command=self._reset_alternatives_action
        ).pack(side="left", padx=10)

    def _save_settings_action(self):
        try:
            q = int(self.ent_quota.get().strip())
            ms = float(self.ent_min_sc.get().strip())
            if q < 1 or not (0.0 <= ms <= 1.0):
                raise ValueError
        except ValueError:
            messagebox.showerror("Input Tidak Valid", "Kuota harus bilangan bulat >= 1 dan ambang batas skor antara 0.00 hingga 1.00.")
            return

        self.db.save_settings({
            "institution": self.ent_inst.get().strip(),
            "program_name": self.ent_prog.get().strip(),
            "quota": str(q),
            "min_score": f"{ms:.2f}",
        })
        self._update_top_badges()
        messagebox.showinfo("Tersimpan", "Pengaturan aplikasi berhasil diperbarui.")

    def _backup_database(self):
        dest = filedialog.asksaveasfilename(
            title="Backup Database SQLite",
            defaultextension=".db",
            filetypes=[("SQLite Database", "*.db")],
            initialfile=f"backup_selekta_bansos_{datetime.now().strftime('%Y%m%d_%H%M')}.db",
        )
        if dest:
            shutil.copy2(self.db.db_path, dest)
            messagebox.showinfo("Backup Berhasil", f"Database berhasil dicadangkan ke:\n{dest}")

    def _reset_alternatives_action(self):
        if messagebox.askyesno("Konfirmasi Reset Data", "Hapus seluruh data warga saat ini dari database?"):
            self.db.clear_alternatives()
            self._update_top_badges()
            messagebox.showinfo("Selesai", "Seluruh data warga telah dikosongkan. Anda dapat menambah baru atau klik 'Tambah 15 Data Simulasi'.")


if __name__ == "__main__":
    app = SPKBansosApp()
    app.mainloop()
