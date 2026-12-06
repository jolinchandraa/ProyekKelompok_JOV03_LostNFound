"""
routes/admin.py
Semua route Admin Portal (Pos Satpam Fasilkom UI, prefix URL: /admin):
  - Auth           : sign in (email + password) & sign out
  - Manage Reports : dashboard laporan aktif (< 7 hari) + 4 metrik ringkasan
  - Archived       : daftar laporan arsip (7-14 hari sebelum terhapus permanen)
  - Item Detail    : detail barang + Reporter Information (Full Name, Email, NPM)
  - Report Found   : input cepat barang temuan yang dititipkan ke Pos Satpam
  - Actions        : Mark as Claimed, Edit Report, dan Delete Report
  - Admin Profile  : informasi akun Pos Satpam (provisioned by developer)
"""
from datetime import datetime
from flask import (Blueprint, render_template, request, redirect,
                   url_for, flash, session)
from sqlalchemy import or_
from models import (db, Item, Admin, ALL_STATUSES, STATUS_PUBLISHED, STATUS_CLAIMED,
                    TYPE_LOST, TYPE_FOUND, CATEGORIES, STORAGE_OPTIONS,
                    STORAGE_LOCATION, STORAGE_SATPAM, priority_for_category)
from utils import admin_required, save_photo, delete_photo, allowed_file, valid_email
from routes.public import parse_date, priority_order_clauses

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def current_admin():
    """Mengembalikan objek Admin yang sedang login, atau None."""
    admin_id = session.get("admin_id")
    return db.session.get(Admin, admin_id) if admin_id else None


def compute_admin_stats():
    """Menghitung 4 metrik ringkasan pada header Admin Dashboard."""
    all_items = Item.query.all()
    return {
        "active": sum(1 for it in all_items if it.is_active_item),
        "at_satpam": sum(
            1 for it in all_items
            if it.status == STATUS_PUBLISHED and not it.is_expired and it.is_at_satpam
        ),
        "archived": sum(1 for it in all_items if it.is_archived),
        "claimed": sum(1 for it in all_items if it.status == STATUS_CLAIMED),
    }


# ---------------------------------------------------------------- AUTH
@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    """Login Admin Portal menggunakan Email + Password yang dibuatkan developer."""
    if "admin_id" in session:
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        admin = Admin.query.filter_by(username=email).first()

        if admin and admin.check_password(password):
            session.clear()
            session["admin_id"] = admin.id
            session["admin_name"] = admin.name
            flash("Berhasil masuk ke Admin Portal.", "success")
            return redirect(url_for("admin.dashboard"))

        flash("Email atau password admin salah.", "danger")
        return render_template("admin/login.html", form=request.form), 401

    return render_template("admin/login.html", form={})


@admin_bp.route("/logout", methods=["GET", "POST"])
def logout():
    """Sign Out Admin Portal dan kembali ke halaman utama publik."""
    session.clear()
    flash("Kamu telah keluar dari sesi Admin Portal.", "info")
    return redirect(url_for("public.index"))


# ---------------------------------------------------------------- MANAGE REPORTS (DASHBOARD)
@admin_bp.route("/")
@admin_required
def dashboard():
    """
    Halaman utama Admin (Manage Reports):
    Menampilkan 4 kartu metrik + daftar laporan AKTIF (< 7 hari) dan Claimed
    dengan urutan kategori prioritas utama terlebih dahulu.
    """
    q = request.args.get("q", "").strip()
    active_filter = request.args.get("filter", "all").strip().lower()
    category = request.args.get("category", "").strip()

    query = Item.query.filter(Item.status.in_([STATUS_PUBLISHED, STATUS_CLAIMED]))

    for word in q.split():
        like = f"%{word}%"
        query = query.filter(or_(
            Item.name.ilike(like),
            Item.description.ilike(like),
            Item.floor_area.ilike(like),
            Item.room_spot.ilike(like),
            Item.reporter_name.ilike(like),
        ))

    if category in CATEGORIES:
        query = query.filter(Item.category == category)

    raw_items = query.order_by(*priority_order_clauses()).all()

    if active_filter == "satpam":
        filtered_items = [it for it in raw_items if it.is_active_item and it.is_at_satpam]
    elif active_filter == "lost":
        filtered_items = [it for it in raw_items if it.is_active_item and it.report_type == TYPE_LOST]
    elif active_filter == "found":
        filtered_items = [it for it in raw_items if it.is_active_item and it.report_type == TYPE_FOUND]
    elif active_filter == "claimed":
        filtered_items = [it for it in raw_items if it.status == STATUS_CLAIMED]
    else:
        active_filter = "all"
        filtered_items = [it for it in raw_items if it.is_active_item]

    filters = {"q": q, "filter": active_filter, "category": category}
    return render_template(
        "admin/dashboard.html",
        admin=current_admin(),
        stats=compute_admin_stats(),
        items=filtered_items,
        filters=filters,
        categories=CATEGORIES,
        filters_active=bool(q or category or active_filter != "all"),
    )


@admin_bp.route("/items")
@admin_required
def items():
    """Alias route /admin/items yang diarahkan ke halaman Manage Reports."""
    return redirect(url_for("admin.dashboard", **request.args))


# ---------------------------------------------------------------- ARCHIVED REPORTS (7-14 HARI)
@admin_bp.route("/archived")
@admin_required
def archived():
    """
    Halaman Admin Archived:
    Khusus mengelola laporan berusia 7-14 hari sebelum terhapus otomatis.
    """
    q = request.args.get("q", "").strip()
    active_filter = request.args.get("filter", "all").strip().lower()
    category = request.args.get("category", "").strip()

    query = Item.query.filter(Item.status == STATUS_PUBLISHED)

    for word in q.split():
        like = f"%{word}%"
        query = query.filter(or_(
            Item.name.ilike(like),
            Item.description.ilike(like),
            Item.floor_area.ilike(like),
            Item.room_spot.ilike(like),
            Item.reporter_name.ilike(like),
        ))

    if category in CATEGORIES:
        query = query.filter(Item.category == category)

    raw_items = query.order_by(*priority_order_clauses()).all()
    archived_items = [it for it in raw_items if it.is_archived]

    if active_filter == "satpam":
        archived_items = [it for it in archived_items if it.is_at_satpam]
    elif active_filter == "lost":
        archived_items = [it for it in archived_items if it.report_type == TYPE_LOST]
    elif active_filter == "found":
        archived_items = [it for it in archived_items if it.report_type == TYPE_FOUND]
    else:
        active_filter = "all"

    filters = {"q": q, "filter": active_filter, "category": category}
    return render_template(
        "admin/archived.html",
        admin=current_admin(),
        stats=compute_admin_stats(),
        items=archived_items,
        filters=filters,
        categories=CATEGORIES,
        filters_active=bool(q or category or active_filter != "all"),
    )


# ---------------------------------------------------------------- ITEM DETAIL (ADMIN)
@admin_bp.route("/items/<int:item_id>")
@admin_required
def item_detail(item_id):
    """Detail barang khusus Admin beserta informasi lengkap pelapor (Full Name, Email, NPM)."""
    item = db.get_or_404(Item, item_id)
    reporter_npm = item.reporter.npm if (item.reporter and item.reporter.npm) else "-"
    return render_template(
        "admin/item_detail.html",
        admin=current_admin(),
        item=item,
        reporter_npm=reporter_npm,
    )


# ---------------------------------------------------------------- REPORT FOUND ITEM (POS SATPAM)
@admin_bp.route("/report-found", methods=["GET", "POST"])
@admin_required
def report_found():
    """Form input cepat oleh petugas Pos Satpam untuk barang temuan yang dititipkan langsung."""
    admin = current_admin()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()

        # Mendukung input tunggal 'location' maupun split 'floor_area' + 'room_spot'
        single_location = request.form.get("location", "").strip()[:150]
        floor_area = (single_location or request.form.get("floor_area", "").strip())[:150]
        room_spot = "" if single_location else request.form.get("room_spot", "").strip()[:150]

        event_date = parse_date(request.form.get("event_date", ""))
        storage_status = request.form.get("storage_status", STORAGE_SATPAM).strip().lower()
        description = request.form.get("description", "").strip()
        photo = request.files.get("photo")

        errors = []
        if not name:
            errors.append("Nama barang wajib diisi.")
        if category not in CATEGORIES:
            errors.append("Pilih kategori barang yang valid.")
        if not floor_area:
            errors.append("Lokasi penemuan wajib diisi.")
        if event_date is None:
            errors.append("Tanggal penemuan wajib diisi dengan format yang benar.")
        elif event_date > datetime.now().date():
            errors.append("Tanggal tidak boleh di masa depan.")
        if storage_status not in STORAGE_OPTIONS:
            storage_status = STORAGE_SATPAM
        if photo and photo.filename and not allowed_file(photo.filename):
            errors.append("Format foto harus png, jpg, jpeg, gif, atau webp.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "admin/report_found.html",
                admin=admin,
                form=request.form,
                categories=CATEGORIES,
                storage_options=STORAGE_OPTIONS,
            ), 400

        item = Item(
            report_type=TYPE_FOUND,
            name=name[:120],
            description=description or "Diserahkan dan disimpan di Pos Satpam Fasilkom UI.",
            floor_area=floor_area,
            room_spot=room_spot or None,
            event_date=event_date,
            category=category,
            priority=priority_for_category(category),
            storage_status=storage_status,
            photo_filename=save_photo(photo),
            reporter_name=admin.name if admin else "Pos Satpam Fasilkom UI",
            reporter_email=admin.username if admin else "admin@gmail.com",
            status=STATUS_PUBLISHED,
        )
        db.session.add(item)
        db.session.commit()

        flash(f"Barang temuan '{item.name}' berhasil dipublikasikan.", "success")
        return redirect(url_for("admin.dashboard"))

    prefill = {
        "event_date": datetime.now().strftime("%Y-%m-%d"),
        "storage_status": STORAGE_SATPAM,
    }
    return render_template(
        "admin/report_found.html",
        admin=admin,
        form=prefill,
        categories=CATEGORIES,
        storage_options=STORAGE_OPTIONS,
    )


# ---------------------------------------------------------------- UPDATE / EDIT
@admin_bp.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_item(item_id):
    """Edit informasi laporan oleh Admin."""
    item = db.get_or_404(Item, item_id)

    def show_form(code=200):
        return render_template(
            "admin/edit_item.html",
            admin=current_admin(),
            item=item,
            statuses=ALL_STATUSES,
            categories=CATEGORIES,
            storage_options=STORAGE_OPTIONS,
        ), code

    if request.method == "POST":
        event_date = parse_date(request.form.get("event_date", ""))
        report_type = request.form.get("report_type", "").strip().lower()
        category = request.form.get("category", "").strip()
        status = request.form.get("status", "").strip().lower()
        storage_status = request.form.get("storage_status", "").strip().lower()
        photo = request.files.get("photo")

        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        single_location = request.form.get("location", "").strip()[:150]
        floor_area = (single_location or request.form.get("floor_area", "").strip())[:150]
        room_spot = "" if single_location else request.form.get("room_spot", "").strip()[:150]
        reporter_email = request.form.get("reporter_email", "").strip().lower()

        if (not name or not floor_area or event_date is None
                or report_type not in (TYPE_LOST, TYPE_FOUND)
                or status not in ALL_STATUSES
                or category not in CATEGORIES):
            flash("Data tidak valid. Periksa kembali isian wajib.", "danger")
            return show_form(400)
        if photo and photo.filename and not allowed_file(photo.filename):
            flash("Format foto tidak diperbolehkan.", "danger")
            return show_form(400)
        if reporter_email and not valid_email(reporter_email):
            flash("Format email pelapor tidak valid.", "danger")
            return show_form(400)

        item.name = name[:120]
        item.description = description or item.description
        item.floor_area = floor_area
        item.room_spot = room_spot or None
        item.event_date = event_date
        item.report_type = report_type
        item.status = status
        item.category = category
        item.priority = priority_for_category(category)

        if report_type == TYPE_FOUND:
            if storage_status in STORAGE_OPTIONS:
                item.storage_status = storage_status
            elif item.storage_status not in STORAGE_OPTIONS:
                item.storage_status = STORAGE_LOCATION
        else:
            item.storage_status = None

        item.reporter_name = request.form.get("reporter_name", "").strip() or item.reporter_name
        item.reporter_email = reporter_email or item.reporter_email

        if photo and photo.filename:
            delete_photo(item.photo_filename)
            item.photo_filename = save_photo(photo)
        elif request.form.get("remove_photo"):
            delete_photo(item.photo_filename)
            item.photo_filename = None

        db.session.commit()
        flash("Laporan berhasil diperbarui.", "success")
        return redirect(url_for("admin.item_detail", item_id=item.id))

    return show_form()


# ---------------------------------------------------------------- MARK AS CLAIMED & STATUS
@admin_bp.route("/items/<int:item_id>/claim", methods=["POST"])
@admin_required
def mark_claimed(item_id):
    """Menandai laporan sebagai Claimed setelah verifikasi kepemilikan di Pos Satpam."""
    item = db.get_or_404(Item, item_id)
    item.status = STATUS_CLAIMED
    db.session.commit()
    flash(f"'{item.name}' berhasil ditandai sebagai Claimed.", "success")
    return redirect(request.referrer or url_for("admin.dashboard"))


@admin_bp.route("/items/<int:item_id>/status", methods=["POST"])
@admin_required
def change_status(item_id):
    """Mengubah status laporan secara cepat."""
    item = db.get_or_404(Item, item_id)
    new_status = request.form.get("status", "").strip().lower()
    if new_status not in ALL_STATUSES:
        flash("Status tidak valid.", "danger")
    else:
        item.status = new_status
        db.session.commit()
        flash(f"Status '{item.name}' diubah menjadi {new_status}.", "success")
    return redirect(request.referrer or url_for("admin.dashboard"))


# ---------------------------------------------------------------- DELETE
@admin_bp.route("/items/<int:item_id>/delete", methods=["POST"])
@admin_required
def delete_item(item_id):
    """Menghapus laporan beserta file fotonya secara permanen."""
    item = db.get_or_404(Item, item_id)
    delete_photo(item.photo_filename)
    db.session.delete(item)
    db.session.commit()
    flash("Laporan berhasil dihapus.", "info")
    return redirect(request.referrer or url_for("admin.dashboard"))


# ---------------------------------------------------------------- ADMIN PROFILE
@admin_bp.route("/profile")
@admin_required
def profile():
    """Halaman profil akun resmi Pos Satpam Fasilkom UI."""
    return render_template(
        "admin/profile.html",
        admin=current_admin(),
        stats=compute_admin_stats(),
    )