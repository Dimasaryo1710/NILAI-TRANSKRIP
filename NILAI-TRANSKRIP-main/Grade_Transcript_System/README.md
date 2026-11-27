# Modul Nilai & Transkrip — Minggu 9–10

Aplikasi Flask + SQLite untuk input/edit nilai, IPS/IPK, transkrip PDF dan riwayat perubahan.

## Jalankan

Gunakan Python 3.10 atau lebih baru. Dari folder `Grade_Transcript_System`:

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Buka http://127.0.0.1:5000. Database dibuat otomatis jika belum ada. Data contoh sudah tersedia (NIM 21001, 21002, 21003).

## Alur demonstrasi

1. Buka **Grade Management** (`/grades`), pilih mahasiswa, MK, semester, nilai, presensi, dan isi nama dosen.
2. Simpan nilai dengan presensi 75% atau lebih. IPK terbaru langsung muncul setelah penyimpanan.
3. Untuk mengedit, isi mahasiswa/MK/semester yang sama; masukkan nama dosen dan alasan perubahan. Simpan.
4. Buka **Audit Trail**, masukkan NIM: nilai lama/baru, identitas pengubah, waktu UTC, dan alasan terlihat.
5. Buka **Transcript**, masukkan NIM. Klik tautan template resmi untuk tampilan HTML/cetak; gunakan tombol unduh untuk PDF ReportLab.
6. Coba MK sama pada semester berbeda: semua percobaan muncul di transkrip, tetapi IPK dan total SKS lulus hanya menghitung satu MK dengan nilai tertinggi.

## Aturan nilai dan keputusan atas soal ambigu

- A=4, B=3, C=2, D=1, E=0.
- PDF soal menyebut “≥ D (2.0)”, yang bertentangan dengan konversi A=4, B=3, dst. Implementasi memilih **minimal D (1.0) lulus** agar konsisten dengan urutan huruf. Jika dosen menghendaki minimal angka 2.0, batasnya adalah C, dan aturan harus dikonfirmasi kembali.
- IPS: Σ(SKS × bobot) / Σ(SKS) untuk MK lulus pada semester terpilih.
- IPK: rumus yang sama lintas semester, hanya MK lulus, ambil nilai tertinggi untuk MK ulang.
- Belum ada nilai atau semua MK gagal: 0.0. Hasil dibulatkan dua desimal.
- Total SKS kumulatif adalah SKS MK lulus unik. Total semester menunjukkan SKS lulus di semester tersebut sehingga penjumlahan total semester dapat berbeda dari total kumulatif ketika ada pengulangan.
- Mutu di tabel = SKS × bobot nilai.
- Predikat: ≥3.50 Cum Laude; ≥3.00 Sangat Memuaskan; ≥2.75 Memuaskan; ≥2.00 Cukup; selebihnya Kurang.

## Audit trail

`grade_history` menyimpan grade_id, nilai huruf/angka lama dan baru, changed_by, changed_at, reason. View `grade_changes_summary` menambahkan NIM, mahasiswa, MK, semester serta alias id, old_value, new_value.

Trigger SQLite `audit_grade_update` mencatat **setiap UPDATE** pada tabel grades, termasuk SQL langsung. Aplikasi memasang identitas dan alasan di audit_context dalam transaksi yang sama, lalu mereset konteks sebelum commit. Karena transaksi tulis SQLite diserialkan, konteks perubahan tidak bercampur. SQL langsung dicatat sebagai `SQL/manual (identitas tidak tersedia)` dan tidak mengaku berasal dari dosen tertentu.

Nama dosen pada demo diisi manual; aplikasi ini belum mempunyai login dosen. Audit menyimpan identitas yang dimasukkan, bukan identitas terautentikasi. Riwayat UPDATE dimulai setelah trigger dipasang; input awal adalah data sumber, tidak dianggap perubahan.

## Template transkrip

- PDF: ReportLab; logo vektor, header, biodata, tabel per semester, SKS, nilai, mutu, ringkasan, tempat TTD Dekan, footer tanggal dan nomor halaman.
- HTML dinamis: `templates/transcript_official.html`, tampilan cetak A4 dan CSS.
- Kedua format memakai data dan aturan yang sama. PDF dibuat langsung dengan ReportLab; template HTML dipakai untuk pratinjau/cetak browser.
- Logo akademik, nama kampus dan dekan adalah contoh. Atur `CAMPUS_NAME`, `FACULTY_NAME`, `DEAN_NAME` dan ganti logo di `static/logo.svg` serta metode `_logo()` untuk identitas kampus sebenarnya. Kolom TTD adalah tempat tanda tangan, bukan tanda tangan yang telah disahkan.
- Opsional: `TRANSCRIPT_DATABASE` mengatur lokasi SQLite dan `FLASK_DEBUG=1` menyalakan debug lokal.

## Pengujian

```sh
python -m unittest -v
```

49 tes dengan database sementara terpisah; **18 kasus khusus IPK** memakai data nyata dan hasil yang diharapkan secara tepat: tanpa nilai, semua A/B/C/D/E, bobot SKS, lintas semester, pengulangan membaik/menurun/sama, gagal→lulus/lulus→gagal, tiga percobaan, dua MK berulang, dan pembulatan. Tes lain meliputi IPS, total SKS unik, batas predikat, presensi, nilai ilegal, foreign key, audit aplikasi/SQL, migrasi, API, HTML dan unduh PDF.

Lihat `VERIFICATION_REPORT.md` untuk hasil pemeriksaan. Tes tidak mengubah database contoh.

## Struktur inti

- `database.py`: tabel, view, trigger, data contoh, dan koneksi.
- `grade_manager.py`: input/edit dan validasi.
- `grade_calculator.py`: calculate_ips, calculate_ipk, get_transcript.
- `transcript_generator.py`: PDF dan render HTML.
- `app.py`: halaman web dan API.
- `test_system.py`: 49 tes terisolasi.

## Contoh API

POST `/api/grade` dengan JSON:

```json
{"nim":"21001","course_code":"PBO101","semester":1,"letter_grade":"A","presence_percentage":90,"changed_by":"Bu Ina","reason":"Koreksi nilai UAS"}
```

Nama pengubah wajib; alasan wajib untuk edit. Respons berhasil memuat success, message, ipk. Input ditolak dengan HTTP 400. Endpoint lain: `/api/calculator/ips/<nim>/<semester>`, `/api/calculator/ipk/<nim>`, `/api/transcript/<nim>`, `/api/audit-trail/<nim>`, `/download-transcript/<nim>`, `/transcript/official/<nim>`.
