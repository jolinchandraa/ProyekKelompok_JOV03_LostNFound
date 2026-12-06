"""
config.py
Berisi semua pengaturan aplikasi di satu tempat supaya mudah diubah.
"""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Kunci rahasia untuk menandatangani session dan flash message
    SECRET_KEY = os.environ.get("SECRET_KEY", "ganti-dengan-kunci-rahasia-kelompok-jov03")

    # Lokasi file database SQLite (otomatis dibuat: lostfound.db)
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "lostfound.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Pengaturan upload foto (di luar folder static agar hak akses dicek lewat /photo/<id>)
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # batas ukuran upload: 5 MB

    # Akun admin awal (Pos Satpam Fasilkom UI)
    DEFAULT_ADMIN_NAME = "Pos Satpam Fasilkom UI"
    DEFAULT_ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@gmail.com")
    DEFAULT_ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

    # Akun mahasiswa (User) khusus testing localhost
    DEFAULT_USER_NAME = "Raka Pratama"
    DEFAULT_USER_EMAIL = "mahasiswa@gmail.com"
    DEFAULT_USER_NPM = "2306241890"
    DEFAULT_USER_PASSWORD = "password123"

    # Kontak resmi Pos Satpam Fasilkom UI
    SATPAM_PHONE = "+62 123 456 789"
    SATPAM_WA_NUMBER = "62123456789"