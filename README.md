# SELEKTA

**SELEKTA** adalah aplikasi desktop Sistem Pendukung Keputusan (SPK) untuk membantu menganalisis dan membandingkan prioritas calon penerima bantuan sosial menggunakan metode **SAW** dan **TOPSIS**. Aplikasi dibuat dengan Python, CustomTkinter, SQLite, dan Matplotlib.

> Aplikasi ini ditujukan untuk pembelajaran dan demonstrasi. Kriteria, bobot, data, dan hasilnya perlu divalidasi sebelum digunakan dalam proses resmi.

## Fitur

- Mengelola data warga, termasuk tambah, ubah, hapus, cari, impor, dan ekspor.
- Mengonversi data mentah kriteria ke skor 1-5.
- Mengatur bobot dan jenis kriteria Benefit atau Cost; total bobot harus tepat 100%.
- Menghitung hasil SAW dan TOPSIS serta menampilkan matriks perhitungan.
- Membandingkan peringkat, skor, korelasi Spearman, dan kesepakatan kuota kedua metode.
- Mengatur kuota penerima dan skor minimum.
- Mengekspor laporan ke PDF, Excel, dan CSV.
- Membuat 15 data simulasi setelah pengguna mengonfirmasi tindakan.
- Membuat cadangan database SQLite.

## Kriteria bawaan

Aplikasi menyediakan sepuluh kriteria contoh:

1. Umur
2. Pekerjaan
3. Status perkawinan
4. Pendapatan
5. Desil kesejahteraan
6. Kondisi rumah
7. Jumlah tanggungan
8. Pendidikan
9. Aset
10. Disabilitas

Jenis Benefit/Cost, bobot, keterangan, serta aturan konversi dapat ditinjau dan diubah melalui halaman **Kriteria & Bobot**. Pastikan total bobot berjumlah 100% sebelum melakukan perhitungan.

## Teknologi dan kebutuhan

- Windows dengan Python **3.10 atau lebih baru**
- Tkinter (umumnya disertakan pada instalasi Python Windows)
- Paket Python:
  - `customtkinter`
  - `matplotlib`
  - `numpy`
  - `pandas`
  - `openpyxl`
  - `fpdf2`

## Instalasi dan menjalankan aplikasi

Buka PowerShell di folder proyek, lalu jalankan:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install customtkinter matplotlib pandas openpyxl fpdf2 numpy
.\.venv\Scripts\python.exe .\spk-bansos.py
```

Jalankan perintah dari folder proyek agar aplikasi menggunakan file database yang diharapkan.

## Login awal

Pada database baru, aplikasi membuat akun awal berikut:

| Username | Password |
|---|---|
| `admin` | `admin123` |

Database yang sudah berisi akun tetap menggunakan kredensial yang tersimpan di database tersebut. Jangan gunakan password demo untuk akun atau sistem lain.

## Database dan privasi

Database lokal bernama `spk_bansos.db`. Aplikasi membuat tabel dan pengaturan bawaan bila diperlukan, lalu menyimpan data warga, kriteria, akun, dan pengaturan secara lokal.

Data warga dapat mencakup nama, alamat, dan NIK. NIK disamarkan pada tabel aplikasi dan secara default pada berkas ekspor; aplikasi meminta konfirmasi sebelum menyertakan NIK lengkap. Lindungi file database dan cadangannya, dan gunakan data simulasi untuk demonstrasi kelas.

## Alur penggunaan

1. Masuk ke aplikasi.
2. Tambahkan data warga atau impor data dari Excel/CSV.
3. Tinjau aturan konversi skor serta sesuaikan bobot dan tipe kriteria.
4. Atur kuota dan skor minimum pada halaman Pengaturan.
5. Tinjau hasil, matriks, dan perbandingan SAW-TOPSIS.
6. Ekspor laporan atau buat cadangan database sesuai kebutuhan.

Peringkat gabungan mengurutkan jumlah peringkat SAW dan TOPSIS; skor rata-rata kedua metode digunakan sebagai pemecah seri, kemudian kode alternatif. Hasil tetap merupakan rekomendasi sistem dan perlu diperiksa terhadap data lapangan.

## Struktur proyek

```text
spk-bansos-saw-topsis/
├── spk-bansos.py   # Aplikasi desktop
├── spk_bansos.db   # Database lokal (dibuat/digunakan saat aplikasi berjalan)
└── README.md
```
