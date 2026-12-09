# LostNFound — Fasilkom UI
Platform web **Lost & Found** terpusat untuk civitas akademika Fakultas Ilmu Komputer Universitas Indonesia (Fasilkom UI). Dibangun menggunakan **Python (Flask)**, **SQLite (SQLAlchemy ORM)**, **Pillow**, serta antarmuka **HTML5, CSS3, dan Jinja2** untuk memudahkan pelaporan, pencarian, dan pengelolaan barang hilang maupun ditemukan secara aman.

## Kelompok JOV03
- **Zaidan** — **UI/UX Design & Arsitektur Inti (`Figma`, `app.py`, `config.py`, `models.py`):** Merancang *design system* dan *prototype* alur (*Guest*, *User*, *Admin*) di Figma; membangun skema ORM (`User`, `Item`, `Admin`), migrasi database otomatis, aturan prioritas kategori tinggi, serta siklus hidup laporan otomatis (7 hari aktif, 7–14 hari *Archived*, dan *auto-delete* >14 hari).
- **Jolin** — **Backend Routes, Autentikasi & Keamanan (`routes/auth.py`, `routes/public.py`, `routes/admin.py`, `utils.py`):** Mengembangkan autentikasi berbasis sesi dengan validasi 10-digit NPM dan email, *decorator* hak akses (`@login_required`, `@admin_required`), fitur *auto privacy blur* (Pillow *Gaussian Blur*) untuk kategori *Keys & Cards*, serta seluruh *endpoint* pelaporan, *My Activity*, klaim, dan moderasi Admin Pos Satpam.
- **Nindya** — **Frontend Interface & Styling (`templates/`, `static/css/style.css`):** Menerjemahkan desain Figma ke antarmuka web responsif menggunakan HTML5, CSS3, dan *Jinja2 Template Inheritance* (`base.html`); membangun halaman *Browse Items*, *Archived*, *How It Works*, *Item Detail* (integrasi WhatsApp Pos Satpam), formulir laporan, *My Profile*, *Admin Portal*, serta interaktivitas modal konfirmasi.
```[cite: 8, 9, 10]

---

## Teknologi yang Digunakan (Tech Stack)
- **Backend:** Python 3.9+, Flask, Flask-SQLAlchemy
- **Database:** SQLite (`lostfound.db` — dibuat otomatis saat aplikasi dijalankan)
- **Image Processing:** Pillow (`PIL`) untuk *server-side Gaussian Blur* pada dokumen sensitif
- **Frontend:** HTML5, CSS3, Jinja2 Templating
- **UI/UX Design:** Figma

---

## Cara Menjalankan Aplikasi
1. Pastikan **Python 3.9+** sudah terpasang di perangkat.
2. Buka terminal di folder utama proyek ini, lalu buat dan aktifkan *virtual environment*:
   - **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
     *(Jika skrip aktivasi diblokir Windows, perintah dapat langsung dijalankan menggunakan `.\venv\Scripts\pip.exe` dan `.\venv\Scripts\python.exe`)*
   - **Mac / Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```
3. Pasang seluruh dependensi proyek:
   ```bash
   pip install -r requirements.txt
   ```
4. Jalankan server lokal Flask:
   ```bash
   python app.py
   ```
5. Buka peramban (*browser*) dan akses **`http://127.0.0.1:5000`**.

### Akun Default untuk Pengujian
Database `lostfound.db` serta akun bawaan akan otomatis dibuat saat `app.py` pertama kali dijalankan:
- **Admin Portal (Pos Satpam Fasilkom UI):** `/admin/login`
  - Email: `admin@gmail.com`
  - Password: `admin123`
- **Akun Mahasiswa (User):** `/auth/login` (atau daftar akun baru melalui `/auth/register`)
  - Email: `mahasiswa@gmail.com`
  - Password: `password123`

---

## Struktur Proyek
```text
ProyekKelompok_JOV03_LostNFound/
├── app.py                 # Entry point aplikasi, migrasi otomatis, auto-cleanup >14 hari, & inisialisasi akun
├── config.py              # Konfigurasi aplikasi, batas upload 5MB, kredensial admin, & kontak Pos Satpam
├── models.py              # Skema ORM (User, Item, Admin), 7 kategori baku, & properti siklus umur laporan
├── utils.py               # Validasi NPM & email, decorator autentikasi, upload foto, & Pillow privacy blur
├── requirements.txt       # Daftar pustaka Python yang dibutuhkan
├── routes/
│   ├── public.py          # Rute Browse Items, Archived, Item Detail, Report, My Activity, Profile, & How It Works
│   ├── auth.py            # Rute Register (dengan 10 digit NPM), Sign In, dan Sign Out mahasiswa
│   └── admin.py           # Rute Admin Portal (Manage Reports, Archived, Detail + NPM, Report Found, Claim/Delete)
├── templates/             # Template halaman HTML berbasis Jinja2 (layout utama pada base.html)
├── static/css/            # Stylesheet antarmuka aplikasi (style.css)
└── uploads/               # Penyimpanan file foto barang (disajikan terlindungi melalui endpoint /photo/<id>)
```

---

## Fitur Utama & Aturan Sistem
1. **7 Kategori Baku & Prioritas Otomatis:**
   - Menggunakan 7 kategori standar: `Electronics`, `Bags & Wallets`, `Keys & Cards`, `Bottles & Tumblers`, `Books & Stationery`, `Apparel & Accessories`, dan `Others`.
   - Kategori krusial (**Electronics**, **Bags & Wallets**, dan **Keys & Cards**) otomatis diprioritaskan tampil di urutan paling atas pada katalog.
2. **Siklus Hidup Laporan Otomatis (7–14 Hari):**
   - **0 – 7 Hari (`Active`):** Laporan baru langsung tayang di halaman utama **Browse Items**.
   - **7 – 14 Hari (`Archived`):** Laporan yang belum diklaim otomatis berpindah ke halaman **Archived**.
   - **> 14 Hari (`Auto-Deleted`):** Laporan melewati masa arsip otomatis dihapus permanen beserta file fotonya dari server.
3. **Perlindungan Privasi (*Auto Privacy Blur*):**
   - Unggahan foto pada kategori sensitif **Keys & Cards** (seperti KTM, KTP, atau kartu identitas) otomatis disamarkan di sisi server menggunakan *Gaussian Blur* (Pillow) untuk pengunjung publik, dan hanya tampil jelas bagi Admin Satpam atau setelah barang berstatus *Claimed*.
4. **Hak Akses & Alur Klaim Pos Satpam:**
   - **Guest** bebas menelusuri katalog **Browse Items**, **Archived**, **How It Works**, serta melihat detail barang dan kontak WhatsApp **Pos Satpam Fasilkom UI (`+62 123 456 789`)**.
   - **Mahasiswa (Signed-In)** wajib mendaftar dengan **10 digit NPM** untuk mengakses **Report Lost / Found**, **My Activity**, dan **My Profile**.
   - Tombol **Mark as Claimed** hanya dapat diakses oleh **pembuat laporan asli** atau **Admin Pos Satpam** setelah verifikasi kepemilikan.