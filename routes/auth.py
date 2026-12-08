"""
routes/auth.py
Autentikasi pengguna (mahasiswa): Register (Full Name, Email, NPM, Password), Sign In, dan Sign Out.
"""
from flask import (Blueprint, render_template, request, redirect,
                   url_for, flash, session)
from models import db, User
from utils import valid_email, valid_npm, is_safe_next

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

MIN_PASSWORD_LENGTH = 6


def start_session(user):
    """Menandai pengguna sebagai sudah login dengan membersihkan session lama terlebih dahulu."""
    session.clear()
    session["user_id"] = user.id
    session["user_name"] = user.name


def redirect_after_login():
    target = request.values.get("next") or request.args.get("next", "")
    return redirect(target if is_safe_next(target) else url_for("public.index"))

# ---------------------------------------------------------------- REGISTER
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Membuat akun mahasiswa baru (Full Name, Email, NPM, Password) lalu langsung login."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        npm = request.form.get("npm", "").strip()
        password = request.form.get("password", "")
        has_confirm = "confirm" in request.form
        confirm = request.form.get("confirm", "")

        errors = []
        if not name:
            errors.append("Full Name wajib diisi.")
        if not valid_email(email):
            errors.append("Format email tidak valid.")
        elif User.query.filter_by(email=email).first():
            errors.append("Email ini sudah terdaftar. Silakan Sign In.")
        if not valid_npm(npm):
            errors.append("NPM wajib terdiri dari 10 digit angka.")
        elif User.query.filter_by(npm=npm).first():
            errors.append("NPM ini sudah terdaftar pada akun lain.")
        if len(password) < MIN_PASSWORD_LENGTH:
            errors.append(f"Password minimal {MIN_PASSWORD_LENGTH} karakter.")
        if has_confirm and password != confirm:
            errors.append("Konfirmasi password tidak sama.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("auth/register.html", form=request.form), 400

        user = User(name=name[:120], email=email, npm=npm)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        start_session(user)
        flash("Akun berhasil dibuat. Selamat datang di LostnFound!", "success")
        return redirect_after_login()

    return render_template("auth/register.html", form={})


# ---------------------------------------------------------------- LOGIN
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Login mahasiswa menggunakan Email + Password."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            start_session(user)
            flash("Berhasil masuk ke akun.", "success")
            return redirect_after_login()

            flash("Email atau password salah.", "danger")
        return render_template(
            "auth/login.html",
            form=request.form,
            next=request.values.get("next", "")
        ), 401

    return render_template("auth/login.html", form={})


# ---------------------------------------------------------------- LOGOUT
@auth_bp.route("/logout", methods=["GET", "POST"])
def logout():
    """Logout: menghapus seluruh data session."""
    session.clear()
    flash("Kamu telah keluar dari akun.", "info")
    return redirect(url_for("public.index"))