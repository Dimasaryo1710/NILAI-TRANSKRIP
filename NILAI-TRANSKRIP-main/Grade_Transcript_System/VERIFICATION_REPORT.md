# Hasil verifikasi

- 49 tes lulus (`python -m unittest discover -s Grade_Transcript_System -v`).
- 18 tes khusus IPK, dengan fixture terpisah dan nilai harapan tepat.
- Audit aplikasi: identitas pengubah, alasan, nilai lama/baru, dan waktu tersimpan satu kali per UPDATE.
- SQL UPDATE langsung: trigger aktif dan identitas ditandai SQL/manual.
- Konteks audit direset setelah transaksi aplikasi.
- Total SKS MK ulang dihitung satu kali; seluruh percobaan tetap tampil di transkrip.
- Input presensi kurang dari 75%, identitas kosong, alasan edit kosong, dan referensi MK tidak valid ditolak.
- Endpoint halaman, input/edit, kalkulator, audit, template HTML dan unduh PDF diuji.
- PDF contoh telah diperiksa secara visual: satu halaman A4, logo contoh, identitas, tabel, mutu SKS × bobot, IPK, predikat, tempat TTD dan footer.
- Uji tambahan 80 MK dalam 8 semester menghasilkan PDF 5 halaman, seluruh halaman mempunyai footer.
- Database bawaan dipertahankan. Mahasiswa contoh 21003 yang sebelumnya tidak mempunyai baris biodata ditambahkan. Fixture presensi 74% dikoreksi menjadi 75% dengan catatan audit eksplisit.
- Nama pengubah diisi manual pada aplikasi demo; belum memakai autentikasi dosen.
- Logo/nama kampus/dekan adalah contoh yang harus disesuaikan.
- Aturan ambigu pada PDF (D disebut 2.0) dijelaskan di README. Implementasi konsisten memakai D=1.0 dan minimal D lulus.
