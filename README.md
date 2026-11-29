# Lost & Found Fasilkom UI (Backend Flask)

## Cara menjalankan
1. Pastikan Python 3.9+ terpasang.
2. Buka terminal di folder proyek ini, lalu (disarankan) buat virtual environment:
   - Windows : `python -m venv venv` lalu `venv\Scripts\activate`
   - Mac/Linux: `python3 -m venv venv` lalu `source venv/bin/activate`
3. Pasang dependensi: `pip install -r requirements.txt`
4. Jalankan: `python app.py`
5. Buka http://127.0.0.1:5000

Database `lostfound.db` dan akun admin dibuat otomatis saat pertama dijalankan.
Login admin awal: username `admin`, password `admin123` (ubah di config.py / environment variable).
Pengguna biasa mendaftar sendiri lewat menu "Daftar" (email + password).

## Struktur
- app.py          : membuat aplikasi, migrasi database otomatis, akun admin awal
- config.py       : pengaturan (secret key, database, upload, admin awal)
- models.py       : tabel Item, Claim, User, Admin + konstanta (kategori, posisi barang, prioritas)
- matching.py     : smart auto-matching Lost -> Found (termasuk skor lokasi)
- utils.py        : upload foto, privacy blur, validasi email, login_required, admin_required
- routes/public.py: Create (wajib login), Read, Claim, Photo
- routes/auth.py  : daftar / login / logout pengguna
- routes/admin.py : login admin, dashboard, Update, Delete, review klaim
- templates/      : HTML (Jinja2); _macros.html = badge & kartu barang; auth/ = login & daftar pengguna
- uploads/        : foto yang diunggah (disajikan lewat /photo/<id>)

## Aturan akses
- Guest boleh melihat beranda, daftar, dan detail barang.
- Membuka /report (membuat laporan) wajib login. Guest dialihkan ke /auth/login dengan pesan, lalu dikembalikan ke /report setelah login.
- Email pelapor di halaman detail hanya terlihat oleh pengguna yang sudah login (atau admin).
- Form klaim (/claim) tetap terbuka untuk guest. Untuk mewajibkan login, tambahkan `@login_required` di bawah `@public_bp.route("/claim", ...)`.

## Aturan penting lainnya
- Lokasi: dua kolom teks, Floor / Area (wajib) dan Room / Spot (opsional).
- Kontak pelapor berupa email (otomatis dari akun, boleh diubah), bukan nomor HP.
- Prioritas High otomatis untuk kategori Dokumen/ID, Elektronik, Dompet (HIGH_PRIORITY_CATEGORIES di models.py).
- Foto Dokumen/ID diburamkan di server untuk publik (jelas untuk admin / klaim disetujui).
- Posisi barang (Dipegang Penemu / Dititipkan di Pos Satpam) hanya untuk laporan Found.

## Upgrade dari versi sebelumnya (tanpa menghapus lostfound.db)
SARAN: salin dulu `lostfound.db` sebagai cadangan. Saat `python app.py` dijalankan, otomatis:
- kolom `location` diganti nama menjadi `floor_area`, `location_detail` menjadi `room_spot`, `reporter_contact` menjadi `reporter_email` (isinya ikut terbawa);
- tabel `users` dibuat;
- kontak pelapor lama yang bukan email (mis. nomor HP) DIKOSONGKAN demi privasi; di halaman detail muncul "Email pelapor tidak tersedia (laporan lama)";
- lokasi lama "Lainnya" + detail: detail menjadi Floor / Area;
- kolom lama `reward_note` dibiarkan di database (tidak dipakai, tidak menimbulkan error).
Migrasi butuh SQLite 3.25+ (sudah termasuk di Python modern).
