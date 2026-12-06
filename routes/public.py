"""
routes/public.py
Semua route untuk pengunjung (Guest) dan pengguna login (Mahasiswa):
  - Browse Items     : katalog laporan aktif (< 7 hari) dengan prioritas kategori
  - Archived         : katalog laporan arsip (7-14 hari sebelum terhapus permanen)
  - Item Detail      : detail barang + info Pos Satpam + tombol Mark as Claimed (owner/admin)
  - Report           : buat laporan Lost / Found (langsung tayang tanpa pending)
  - Report Published : halaman konfirmasi setelah laporan berhasil diterbitkan
  - My Activity      : riwayat laporan milik user yang sedang login
  - My Profile       : profil mahasiswa (Full Name, Email, NPM) + statistik laporan
  - How It Works     : panduan alur sistem & kontak Pos Satpam
"""
import os
from datetime import datetime
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, abort, session, current_app, send_from_directory, g)
from sqlalchemy import or_, case
from models import (db, Item, STATUS_PENDING, STATUS_PUBLISHED, STATUS_CLAIMED,
                    TYPE_LOST, TYPE_FOUND, CATEGORIES, STORAGE_OPTIONS,
                    HIGH_PRIORITY_CATEGORIES, PRIORITY_HIGH,
                    priority_for_category)
from utils import (save_photo, delete_photo, allowed_file, photo_is_blurred,
                   blurred_photo_response, login_required, valid_email, current_user)
from matching import find_matches

public_bp = Blueprint("public", __name__)


def parse_date(text):
    """Mengubah teks 'YYYY-MM-DD' menjadi objek date. Mengembalikan None jika tidak valid."""
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def report_form_context():
    """Data konstanta pilihan yang dibutuhkan form laporan."""
    return dict(
        categories=CATEGORIES,
        storage_options=STORAGE_OPTIONS,
        high_categories=sorted(HIGH_PRIORITY_CATEGORIES),
    )


def priority_order_clauses():
    """
    Aturan urutan default sesuai revisi desain:
      1. Electronics
      2. Bags & Wallets
      3. Keys & Cards
      4. Sisa kategori lainnya
      5. Diurutkan berdasarkan waktu terbaru (created_at desc, id desc)
    """
    category_rank = case(
        (Item.category == "Electronics", 1),
        (Item.category == "Bags & Wallets", 2),
        (Item.category == "Keys & Cards", 3),
        else_=4,
    )
    return (category_rank, Item.created_at.desc(), Item.id.desc())


def user_owns_item(item, user):
    """True jika user yang login adalah pembuat laporan tersebut."""
    if not user:
        return False
    if item.user_id and item.user_id == user.id:
        return True
    return bool(item.reporter_email and item.reporter_email.lower() == user.email.lower())


# ---------------------------------------------------------------- BROWSE ITEMS (HOMEPAGE)
@public_bp.route("/")
def index():
    """
    Halaman utama (Browse Items): menampilkan laporan AKTIF (< 7 hari)
    serta barang yang baru berstatus Claimed jika difilter.
    """
    q = request.args.get("q", "").strip()
    report_type = request.args.get("type", "").strip().lower()
    category = request.args.get("category", "").strip()
    location = request.args.get("location", "").strip()
    date_str = request.args.get("date", "").strip()
    status_filter = request.args.get("status", "").strip().lower()

    query = Item.query.filter(Item.status.in_([STATUS_PUBLISHED, STATUS_CLAIMED]))

    for word in q.split():
        like = f"%{word}%"
        query = query.filter(or_(
            Item.name.ilike(like),
            Item.description.ilike(like),
            Item.floor_area.ilike(like),
            Item.room_spot.ilike(like),
        ))

    if report_type in (TYPE_LOST, TYPE_FOUND):
        query = query.filter(Item.report_type == report_type)
    if category in CATEGORIES:
        query = query.filter(Item.category == category)
    if location:
        like = f"%{location}%"
        query = query.filter(or_(Item.floor_area.ilike(like), Item.room_spot.ilike(like)))
    event_date = parse_date(date_str)
    if event_date:
        query = query.filter(Item.event_date == event_date)

    # Urutkan sesuai aturan prioritas kategori + terbaru
    raw_items = query.order_by(*priority_order_clauses()).all()

    # Pisahkan yang masih aktif (< 7 hari) dan yang sudah claimed
    if status_filter == STATUS_CLAIMED:
        items = [it for it in raw_items if it.status == STATUS_CLAIMED]
    else:
        items = [it for it in raw_items if it.is_active_item]

    filters = {
        "q": q,
        "type": report_type,
        "category": category,
        "location": location,
        "date": date_str,
        "status": status_filter,
    }
    return render_template(
        "index.html",
        items=items,
        filters=filters,
        categories=CATEGORIES,
        filters_active=any(filters.values()),
    )


# ---------------------------------------------------------------- ARCHIVED (7-14 HARI)
@public_bp.route("/archived")
def archived():
    """
    Halaman Archived: menampilkan laporan berusia 7-14 hari sebelum terhapus permanen.
    Dapat diakses oleh Guest maupun Signed-in user.
    """
    q = request.args.get("q", "").strip()
    report_type = request.args.get("type", "").strip().lower()
    category = request.args.get("category", "").strip()

    query = Item.query.filter(Item.status == STATUS_PUBLISHED)

    for word in q.split():
        like = f"%{word}%"
        query = query.filter(or_(
            Item.name.ilike(like),
            Item.description.ilike(like),
            Item.floor_area.ilike(like),
            Item.room_spot.ilike(like),
        ))

    if report_type in (TYPE_LOST, TYPE_FOUND):
        query = query.filter(Item.report_type == report_type)
    if category in CATEGORIES:
        query = query.filter(Item.category == category)

    raw_items = query.order_by(*priority_order_clauses()).all()
    items = [it for it in raw_items if it.is_archived]

    filters = {"q": q, "type": report_type, "category": category}
    return render_template(
        "archived.html",
        items=items,
        filters=filters,
        categories=CATEGORIES,
        filters_active=any(filters.values()),
    )


# ---------------------------------------------------------------- ITEM DETAIL
@public_bp.route("/items/<int:item_id>")
def detail(item_id):
    """
    Detail satu barang (terbuka untuk Guest dan Signed-in user).
    Tombol Mark as Claimed hanya diizinkan untuk pembuat laporan atau Admin Satpam.
    """
    item = db.get_or_404(Item, item_id)
    if item.status == STATUS_PENDING and "admin_id" not in session:
        abort(404)

    user = current_user()
    is_admin = "admin_id" in session
    can_mark_claimed = (
        item.status != STATUS_CLAIMED and (is_admin or user_owns_item(item, user))
    )

    matches = []
    if item.report_type == TYPE_LOST and item.status != STATUS_CLAIMED:
        matches = find_matches(item)

    return render_template(
        "item_detail.html",
        item=item,
        matches=matches,
        can_mark_claimed=can_mark_claimed,
        is_owner=user_owns_item(item, user),
    )


# ---------------------------------------------------------------- PHOTO
@public_bp.route("/photo/<int:item_id>")
def photo(item_id):
    """Menyajikan foto barang dengan privacy blur otomatis untuk kategori Keys & Cards."""
    item = db.get_or_404(Item, item_id)
    if not item.photo_filename:
        abort(404)
    if item.status == STATUS_PENDING and "admin_id" not in session:
        abort(404)

    folder = current_app.config["UPLOAD_FOLDER"]
    path = os.path.join(folder, item.photo_filename)
    if not os.path.exists(path):
        abort(404)

    if photo_is_blurred(item):
        return blurred_photo_response(path)
    return send_from_directory(folder, item.photo_filename)


# ---------------------------------------------------------------- CREATE REPORT
@public_bp.route("/report", methods=["GET", "POST"])
@login_required
def report():
    """
    Form laporan baru (Lost / Found). Wajib login.
    Laporan langsung dipublikasikan (STATUS_PUBLISHED) selama 7 hari tanpa antrean pending.
    """
    if request.method == "POST":
        report_type = request.form.get("report_type", "").strip().lower()
        category = request.form.get("category", "").strip()
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()

        # Mendukung input tunggal 'location' (desain baru) maupun 'floor_area' + 'room_spot'
        single_location = request.form.get("location", "").strip()[:150]
        floor_area = (single_location or request.form.get("floor_area", "").strip())[:150]
        room_spot = "" if single_location else request.form.get("room_spot", "").strip()[:150]

        storage_status = request.form.get("storage_status", "").strip().lower()
        event_date = parse_date(request.form.get("event_date", ""))

        default_name = g.user.name if g.user else ""
        default_email = g.user.email if g.user else ""
        reporter_name = request.form.get("reporter_name", "").strip() or default_name
        reporter_email = (request.form.get("reporter_email", "").strip().lower() or default_email)
        photo_file = request.files.get("photo")

        errors = []
        if report_type not in (TYPE_LOST, TYPE_FOUND):
            errors.append("Pilih jenis laporan (Lost atau Found).")
        if category not in CATEGORIES:
            errors.append("Pilih kategori barang yang valid.")
        if not name:
            errors.append("Nama barang wajib diisi.")
        if not floor_area:
            errors.append("Lokasi kejadian wajib diisi.")
        if report_type == TYPE_FOUND and storage_status not in STORAGE_OPTIONS:
            errors.append("Pilih posisi barang saat ini (Left at location atau Handed to Pos Satpam).")
        if not reporter_name or not valid_email(reporter_email):
            errors.append("Data pelapor tidak valid.")
        if event_date is None:
            errors.append("Tanggal kejadian wajib diisi dengan format yang benar.")
        elif event_date > datetime.now().date():
            errors.append("Tanggal tidak boleh di masa depan.")
        if photo_file and photo_file.filename and not allowed_file(photo_file.filename):
            errors.append("Format foto harus png, jpg, jpeg, gif, atau webp.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "report_form.html",
                form=request.form,
                **report_form_context(),
            ), 400

        item = Item(
            report_type=report_type,
            name=name[:120],
            description=description or "Tidak ada deskripsi tambahan.",
            floor_area=floor_area,
            room_spot=room_spot or None,
            event_date=event_date,
            category=category,
            priority=priority_for_category(category),
            storage_status=storage_status if report_type == TYPE_FOUND else None,
            photo_filename=save_photo(photo_file),
            reporter_name=reporter_name[:120],
            reporter_email=reporter_email,
            user_id=g.user.id if g.user else None,
            status=STATUS_PUBLISHED,
        )
        db.session.add(item)
        db.session.commit()

        flash("Laporan berhasil dipublikasikan!", "success")
        return redirect(url_for("public.report_published", item_id=item.id))

    prefill = {
        "report_type": request.args.get("type", TYPE_LOST),
        "reporter_name": g.user.name if g.user else "",
        "reporter_email": g.user.email if g.user else "",
    }
    return render_template("report_form.html", form=prefill, **report_form_context())


# ---------------------------------------------------------------- REPORT PUBLISHED
@public_bp.route("/report/published/<int:item_id>")
@login_required
def report_published(item_id):
    """Halaman konfirmasi setelah user berhasil menerbitkan laporan Lost / Found."""
    item = db.get_or_404(Item, item_id)
    return render_template("report_published.html", item=item)


# ---------------------------------------------------------------- MY ACTIVITY
@public_bp.route("/my-activity")
@login_required
def my_activity():
    """Daftar seluruh laporan milik user yang sedang login (Active, Archived, Claimed)."""
    if not g.user:
        return redirect(url_for("admin.dashboard"))

    tab = request.args.get("tab", "all").strip().lower()
    user_items = Item.query.filter(
        or_(
            Item.user_id == g.user.id,
            Item.reporter_email == g.user.email.lower(),
        )
    ).order_by(Item.created_at.desc(), Item.id.desc()).all()

    counts = {
        "all": len(user_items),
        "active": sum(1 for it in user_items if it.is_active_item),
        "archived": sum(1 for it in user_items if it.is_archived),
        "claimed": sum(1 for it in user_items if it.status == STATUS_CLAIMED),
    }

    if tab == "active":
        filtered_items = [it for it in user_items if it.is_active_item]
    elif tab == "archived":
        filtered_items = [it for it in user_items if it.is_archived]
    elif tab == "claimed":
        filtered_items = [it for it in user_items if it.status == STATUS_CLAIMED]
    else:
        tab = "all"
        filtered_items = user_items

    return render_template(
        "my_activity.html",
        items=filtered_items,
        active_tab=tab,
        counts=counts,
    )


# ---------------------------------------------------------------- MARK AS CLAIMED & DELETE (USER)
@public_bp.route("/items/<int:item_id>/claim", methods=["POST"])
@login_required
def mark_claimed(item_id):
    """Menandai barang sebagai Claimed (hanya oleh pembuat laporan atau Admin)."""
    item = db.get_or_404(Item, item_id)
    is_admin = "admin_id" in session

    if not is_admin and not user_owns_item(item, g.user):
        abort(403)

    item.status = STATUS_CLAIMED
    db.session.commit()
    flash(f"'{item.name}' berhasil ditandai sebagai Claimed.", "success")
    return redirect(request.referrer or url_for("public.detail", item_id=item.id))


@public_bp.route("/items/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_my_item(item_id):
    """Menghapus laporan milik sendiri (atau oleh Admin)."""
    item = db.get_or_404(Item, item_id)
    is_admin = "admin_id" in session

    if not is_admin and not user_owns_item(item, g.user):
        abort(403)

    delete_photo(item.photo_filename)
    db.session.delete(item)
    db.session.commit()
    flash("Laporan berhasil dihapus.", "info")
    return redirect(request.referrer or url_for("public.my_activity"))


# ---------------------------------------------------------------- MY PROFILE
@public_bp.route("/profile")
@login_required
def profile():
    """Halaman profil pengguna (Full Name, Email, NPM) + ringkasan laporan."""
    if not g.user:
        return redirect(url_for("admin.profile"))

    user_items = Item.query.filter(
        or_(
            Item.user_id == g.user.id,
            Item.reporter_email == g.user.email.lower(),
        )
    ).all()

    stats = {
        "total": len(user_items),
        "active": sum(1 for it in user_items if it.is_active_item),
        "archived": sum(1 for it in user_items if it.is_archived),
        "claimed": sum(1 for it in user_items if it.status == STATUS_CLAIMED),
    }
    return render_template("profile.html", user=g.user, stats=stats)


# ---------------------------------------------------------------- HOW IT WORKS
@public_bp.route("/how-it-works")
def how_it_works():
    """Halaman panduan penggunaan LostnFound, siklus 7-14 hari, dan kontak Pos Satpam."""
    return render_template("how_it_works.html")