"""
utils.py
Fungsi bantu yang dipakai di beberapa route: upload foto, privacy blur, validasi, & proteksi halaman.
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
    """True jika ekstensi file termasuk yang diperbolehkan (png/jpg/jpeg/gif/webp)."""
    return ("." in filename and
            filename.rsplit(".", 1)[1].lower() in current_app.config["ALLOWED_EXTENSIONS"])


def save_photo(file):
    """
    Menyimpan foto yang diunggah ke folder uploads.
    Mengembalikan nama file UUID baru, atau None jika tidak ada file / format salah.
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
    """Melindungi route admin agar hanya bisa diakses jika sudah login sebagai admin."""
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
    Foto kategori Keys & Cards (KTM/ID) disamarkan untuk publik,
    kecuali pengunjung adalah admin atau barang sudah berstatus claimed.
    """
    if not item.is_sensitive:
        return False
    if "admin_id" in session:
        return False
    if item.status == "claimed" or item.has_approved_claim:
        return False
    return True


def blurred_photo_response(path):
    """Membuat versi buram dari foto di server menggunakan Gaussian blur."""
    img = Image.open(path).convert("RGB")
    img.thumbnail((400, 400))
    img = img.filter(ImageFilter.GaussianBlur(radius=14))

    buffer = BytesIO()
    img.save(buffer, "JPEG", quality=70)
    buffer.seek(0)

    response = send_file(buffer, mimetype="image/jpeg")
    response.headers["Cache-Control"] = "no-store"
    return response


# ------------------------------------------------------------ AKUN & VALIDASI
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valid_email(email):
    """True jika email berformat valid dan panjangnya <= 120 karakter."""
    return bool(email) and len(email) <= 120 and EMAIL_PATTERN.match(email) is not None


def valid_npm(npm):
    """True jika NPM terdiri dari tepat 10 digit angka."""
    return bool(npm) and npm.isdigit() and len(npm) == 10


def is_safe_next(target):
    """Memastikan URL redirect setelah login aman (relatif di dalam situs ini)."""
    return bool(target) and target.startswith("/") and not target.startswith("//") and "\\" not in target


def current_user():
    """Mengembalikan objek User yang sedang login, atau None jika guest."""
    user_id = session.get("user_id")
    return db.session.get(User, user_id) if user_id else None


def login_required(view):
    """
    Decorator untuk halaman khusus pengguna yang sudah login (seperti Report, My Activity, My Profile).
    Guest dialihkan ke halaman Sign In dan otomatis kembali setelah login.
    """
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None and "admin_id" not in session:
            session.pop("user_id", None)
            session.pop("user_name", None)
            flash("Silakan login terlebih dahulu untuk melanjutkan.", "warning")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        g.user = user
        return view(*args, **kwargs)
    return wrapped