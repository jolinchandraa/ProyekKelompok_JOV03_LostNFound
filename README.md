# Lost & Found Fasilkom UI

Aplikasi web **Lost & Found** untuk lingkungan Fakultas Ilmu Komputer Universitas Indonesia (Fasilkom UI) berbasis **Flask** dan **SQLite**, lengkap dengan antarmuka pengguna (UI/UX), autentikasi pengguna & admin, *lifecycle* laporan (7–14 hari), *smart auto-matching*, dan perlindungan privasi.

## Cara Menjalankan

1. Pastikan **Python 3.9+** terpasang.
2. Buka terminal di folder proyek ini, lalu (disarankan) buat *virtual environment*:
   - **Windows:**
     ```bash
     python -m venv venv
     venv\Scripts\activate
     ```
   - **Mac/Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```
3. Pasang dependensi:
   ```bash
   pip install -r requirements.txt
   ```
4. Jalankan aplikasi:
   ```bash
   python app.py
   ```
5. Buka `[http://127.0.0.1:5000](http://127.0.0.1:5000)` di peramban.

Database `lostfound.db` dan akun admin dibuat otomatis saat pertama kali dijalankan.
- **Login admin awal:** username `admin`, password `admin123` *(segera ubah di `config.py` atau melalui environment variable)*.
- **Pengguna biasa:** mendaftar sendiri lewat menu **Daftar** (menggunakan email + password).

## Struktur Proyek

- `app.py` : membuat aplikasi, migrasi database otomatis, akun admin awal
- `config.py` : pengaturan (secret key, database, upload, admin awal)
- `models.py` : tabel `Item`, `Claim`, `User`, `Admin` + konstanta (kategori, posisi barang, prioritas)
- `matching.py` : *smart auto-matching* `Lost` -> `Found` (termasuk skor lokasi)
- `utils.py` : upload foto, *privacy blur*, validasi email, `login_required`, `admin_required`
- `routes/public.py` : Create (wajib login), Read, Claim, Photo
- `routes/auth.py` : daftar / login / logout pengguna
- `routes/admin.py` : login admin, dashboard, Update, Delete, review klaim
- `templates/` : HTML (Jinja2) & UI/UX; `_macros.html` = *badge* & kartu barang; `auth/` = login & daftar pengguna
- `uploads/` : foto yang diunggah (disajikan lewat `/photo/`)

## Aturan Akses

- **Guest** boleh melihat beranda, daftar, dan detail barang.
- Membuka `/report` (membuat laporan) wajib login. **Guest** dialihkan ke `/auth/login` dengan pesan, lalu dikembalikan ke `/report` setelah login.
- **Email pelapor** di halaman detail hanya terlihat oleh pengguna yang sudah login (atau admin).
- Form klaim (`/claim`) tetap terbuka untuk **guest**. Untuk mewajibkan login, tambahkan `@login_required` di bawah `@public_bp.route("/claim", ...)`.

## Aturan Penting Lainnya

- **Lokasi:** dua kolom teks, **Floor / Area** (wajib) dan **Room / Spot** (opsional).
- **Kontak pelapor:** berupa **email** (otomatis dari akun, boleh diubah), bukan nomor HP.
- **Prioritas High** otomatis untuk kategori **Dokumen/ID**, **Elektronik**, **Dompet** (`HIGH_PRIORITY_CATEGORIES` di `models.py`).
- **Foto Dokumen/ID** diburamkan di server untuk publik (jelas untuk admin / klaim disetujui).
- **Posisi barang** (Dipegang Penemu / Dititipkan di Pos Satpam) hanya untuk laporan **Found**.
- **Lifecycle laporan:** mendukung siklus masa aktif laporan (7–14 hari) beserta pengelolaan di sisi *backend* dan *admin*.

## Upgrade dari Versi Sebelumnya (Tanpa Menghapus `lostfound.db`)

> **SARAN:** Salin dulu `lostfound.db` sebagai cadangan.

Saat `python app.py` dijalankan, otomatis:
- kolom `location` diganti nama menjadi `floor_area`, `location_detail` menjadi `room_spot`, `reporter_contact` menjadi `reporter_email` (isinya ikut terbawa);
- tabel `users` dibuat;
- kontak pelapor lama yang bukan email (mis. nomor HP) **DIKOSONGKAN** demi privasi; di halaman detail muncul `"Email pelapor tidak tersedia (laporan lama)"`;
- lokasi lama `"Lainnya"` + detail: detail menjadi **Floor / Area**;
- kolom lama `reward_note` dibiarkan di database (tidak dipakai, tidak menimbulkan error).

Migrasi butuh **SQLite 3.25+** (sudah termasuk di Python modern).
