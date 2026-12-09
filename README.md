# Lost & Found Fasilkom UI

Aplikasi web **Lost & Found** untuk lingkungan Fakultas Ilmu Komputer Universitas Indonesia (Fasilkom UI) berbasis **Python**, **Flask**, dan **SQLite** dengan antarmuka pengguna (UI/UX), autentikasi pengguna & admin, *lifecycle* laporan (7–14 hari), *smart auto-matching*, dan perlindungan privasi.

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
Jalankan aplikasi:
Bash
python app.py
Buka http://127.0.0.1:5000 di peramban.
Database lostfound.db dan akun admin dibuat otomatis saat pertama kali dijalankan.
Login admin awal: username admin, password admin123 (segera ubah di config.py atau melalui environment variable).
Pengguna biasa: mendaftar sendiri lewat menu Daftar (menggunakan email + password).
Struktur Proyek
app.py : inisialisasi aplikasi, migrasi database otomatis, dan pembuatan akun admin awal
config.py : pengaturan aplikasi (secret key, database, folder upload, dan kredensial admin awal)
models.py : definisi tabel Item, Claim, User, Admin serta konstanta (kategori, posisi barang, prioritas)
matching.py : logika smart auto-matching dari laporan Lost ke Found (termasuk perhitungan skor lokasi)
utils.py : utilitas upload foto, privacy blur, validasi email, serta dekorator login_required dan admin_required
routes/public.py : rute publik — pembuatan laporan (wajib login), pembacaan daftar/detail, pengajuan klaim, dan penyajian foto
routes/auth.py : rute pendaftaran, login, dan logout pengguna
routes/admin.py : rute login admin, dashboard, pembaruan/penghapusan data, dan peninjauan klaim
templates/ : berkas HTML (Jinja2) & UI/UX; _macros.html memuat komponen badge dan kartu barang; folder auth/ memuat halaman login dan daftar pengguna
uploads/ : penyimpanan foto yang diunggah (disajikan melalui rute /photo/)
Aturan Akses & Fitur Utama
Guest (belum login) dapat melihat beranda, daftar barang, dan halaman detail barang.
Membuka /report (membuat laporan) wajib login. Guest akan dialihkan ke /auth/login beserta pesan pemberitahuan, lalu dikembalikan ke /report setelah berhasil login.
Email pelapor pada halaman detail hanya dapat dilihat oleh pengguna yang sudah login atau admin.
Form klaim (/claim) tetap terbuka untuk guest. Jika ingin mewajibkan login untuk klaim, tambahkan dekorator @login_required di bawah @public_bp.route("/claim", ...).
Lokasi: menggunakan dua kolom teks, yaitu Floor / Area (wajib) dan Room / Spot (opsional).
Kontak pelapor: menggunakan email (terisi otomatis dari akun pengguna dan boleh diubah), bukan nomor HP.
Prioritas otomatis High: berlaku untuk kategori Dokumen/ID, Elektronik, dan Dompet (diatur melalui HIGH_PRIORITY_CATEGORIES di models.py).
Privacy blur: foto untuk kategori Dokumen/ID diburamkan di sisi server bagi publik, dan tampil jelas untuk admin atau setelah klaim disetujui.
Posisi barang: pilihan Dipegang Penemu atau Dititipkan di Pos Satpam hanya berlaku untuk laporan Found.
Lifecycle laporan: mendukung siklus masa aktif laporan (7–14 hari) beserta pengelolaan di sisi backend dan admin.
Upgrade dari Versi Sebelumnya (Tanpa Menghapus lostfound.db)
Saran: Salin (backup) berkas lostfound.db terlebih dahulu sebelum menjalankan aplikasi versi terbaru.

Saat python app.py dijalankan, migrasi otomatis akan melakukan penyesuaian berikut:
Mengganti nama kolom location menjadi floor_area, location_detail menjadi room_spot, dan reporter_contact menjadi reporter_email dengan tetap membawa data yang ada.
Membuat tabel users.
Mengosongkan data kontak pelapor lama yang bukan berupa email (misalnya nomor HP) demi menjaga privasi; pada halaman detail akan muncul keterangan "Email pelapor tidak tersedia (laporan lama)".
Menyesuaikan lokasi lama berlabel "Lainnya" beserta detailnya sehingga nilai detail menjadi Floor / Area.
Membiarkan kolom lama reward_note tetap ada di database (tidak digunakan dan tidak menimbulkan error).
Migrasi ini membutuhkan SQLite 3.25+ (sudah tersedia pada versi Python modern).
