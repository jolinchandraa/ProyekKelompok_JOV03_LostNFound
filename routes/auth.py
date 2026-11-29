"""
routes/auth.py
Akun pengguna (mahasiswa): daftar, login, logout.
Dipisah dari login admin (routes/admin.py): admin memakai username, pengguna memakai email.
"""
from flask import (Blueprint, render_template, request, redirect,
                   url_for, flash, session)
from models import db, User
from utils import valid_email, is_safe_next

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

MIN_PASSWORD_LENGTH = 6


def start_session(user):
    """Menandai pengguna sebagai sudah login. session.clear() dulu agar hanya satu identitas aktif."""
    session.clear()
    session["user_id"] = user.id
    session["user_name"] = user.name  # dipakai untuk sapaan di navigasi


def redirect_after_login():
    """Kembali ke halaman tujuan semula (?next=...) jika aman, selain itu ke beranda."""
    target = request.values.get("next", "")
    return redirect(target if is_safe_next(target) else url_for("public.index"))


# ---------------------------------------------------------------- REGISTER
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Membuat akun baru lalu langsung login."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()  # huruf kecil agar tidak ganda
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        errors = []
        if not name:
            errors.append("Nama wajib diisi.")
        if not valid_email(email):
            errors.append("Format email tidak valid.")
        elif User.query.filter_by(email=email).first():
            errors.append("Email ini sudah terdaftar. Silakan login.")
        if len(password) < MIN_PASSWORD_LENGTH:
            errors.append(f"Password minimal {MIN_PASSWORD_LENGTH} karakter.")
        if password != confirm:
            errors.append("Konfirmasi password tidak sama.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("auth/register.html", form=request.form), 400

        user = User(name=name[:120], email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        start_session(user)
        flash("Akun berhasil dibuat. Kamu sudah login.", "success")
        return redirect_after_login()

    return render_template("auth/register.html", form={})


# ---------------------------------------------------------------- LOGIN
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Login pengguna dengan email + password."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            start_session(user)
            flash("Login berhasil.", "success")
            return redirect_after_login()
        # Pesan sengaja tidak membedakan "email salah" dan "password salah" (lebih aman)
        flash("Email atau password salah.", "danger")
        return render_template("auth/login.html", form=request.form), 401

    return render_template("auth/login.html", form={})


# ---------------------------------------------------------------- LOGOUT
@auth_bp.route("/logout")
def logout():
    """Logout: hapus session."""
    session.clear()
    flash("Kamu sudah logout.", "info")
    return redirect(url_for("public.index"))
