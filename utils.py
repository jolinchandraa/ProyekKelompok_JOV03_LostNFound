"""
utils.py
Fungsi bantu yang dipakai di beberapa route: upload foto & proteksi halaman admin.
"""
import os
import re
import uuid
from functools import wraps
from io import BytesIO
from flask import current_app, session, redirect, url_for, flash, send_file, request, g
from PIL import Image, ImageFilter
from models import db, User


def allowed_file(filename):
    """True jika ekstensi file termasuk yang diperbolehkan (png/jpg/dll)."""
    return ("." in filename and
            filename.rsplit(".", 1)[1].lower() in current_app.config["ALLOWED_EXTENSIONS"])


def save_photo(file):
    """
    Menyimpan foto yang diunggah ke static/uploads.
    Mengembalikan nama file baru, atau None jika tidak ada file / format salah.
    Nama file diganti UUID supaya tidak bentrok dan tidak berbahaya.
    """
    if not file or file.filename == "":
        return None
    if not allowed_file(file.filename):
        return None
    ext = file.filename.rsplit(".", 1)[1].lower()
    new_name = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], new_name))
    return new_name


def delete_photo(filename):
    """Menghapus file foto dari disk (dipakai saat barang dihapus / foto diganti)."""
    if not filename:
        return
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
    if os.path.exists(path):
        os.remove(path)


def admin_required(view):
    """
    Decorator untuk melindungi route admin.
    Jika belum login (tidak ada 'admin_id' di session), pengguna dialihkan ke halaman login.
    """
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "admin_id" not in session:
            flash("Silakan login sebagai admin terlebih dahulu.", "warning")
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)
    return wrapped


# ------------------------------------------------------------ PRIVACY BLUR
def photo_is_blurred(item):
    """
    Menentukan apakah foto sebuah barang harus disamarkan untuk pengunjung saat ini.
    Foto kategori Dokumen/ID disamarkan, KECUALI:
      - pengunjung adalah admin (sudah login), atau
      - klaim atas barang tersebut sudah disetujui.
    Fungsi ini juga didaftarkan sebagai fungsi global Jinja (lihat app.py)
    agar template bisa menampilkan keterangan "foto disamarkan".
    """
    if not item.is_sensitive:
        return False
    if "admin_id" in session:
        return False
    if item.has_approved_claim:
        return False
    return True


def blurred_photo_response(path):
    """
    Membuat versi BURAM dari foto di server (bukan hanya CSS), sehingga pengunjung
    tidak bisa membuka foto asli lewat 'Inspect Element' atau URL langsung.
    Foto diperkecil dulu (maks 400px) lalu diburamkan dengan Gaussian blur.
    """
    img = Image.open(path).convert("RGB")
    img.thumbnail((400, 400))
    img = img.filter(ImageFilter.GaussianBlur(radius=14))

    buffer = BytesIO()
    img.save(buffer, "JPEG", quality=70)
    buffer.seek(0)

    response = send_file(buffer, mimetype="image/jpeg")
    response.headers["Cache-Control"] = "no-store"  # jangan di-cache, status bisa berubah
    return response


# ------------------------------------------------------------ AKUN PENGGUNA
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valid_email(email):
    """True jika email berformat wajar (ada @ dan domain bertitik) dan tidak terlalu panjang."""
    return bool(email) and len(email) <= 120 and EMAIL_PATTERN.match(email) is not None


def is_safe_next(target):
    """
    Memastikan alamat tujuan setelah login ('?next=...') adalah alamat DI DALAM situs ini
    (diawali satu '/'), supaya tidak bisa dipakai untuk mengalihkan pengguna ke situs lain.
    """
    return bool(target) and target.startswith("/") and not target.startswith("//") and "\\" not in target


def current_user():
    """Mengembalikan objek User yang sedang login, atau None jika guest."""
    user_id = session.get("user_id")
    return db.session.get(User, user_id) if user_id else None


def login_required(view):
    """
    Decorator untuk route yang hanya boleh dipakai pengguna yang sudah login
    (contoh: membuat laporan). Guest dialihkan ke halaman login dengan flash message,
    dan setelah login dikembalikan ke halaman yang tadi dituju (parameter next).
    Admin yang sudah login juga dianggap boleh, karena bukan guest.
    Pengguna yang login tersedia di view sebagai g.user (None jika yang login admin).
    """
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None and "admin_id" not in session:
            session.pop("user_id", None)    # bersihkan sisa session yang sudah tidak valid
            session.pop("user_name", None)
            flash("Silakan login terlebih dahulu untuk membuat laporan.", "warning")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        g.user = user
        return view(*args, **kwargs)
    return wrapped
