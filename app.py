"""
app.py
Titik masuk aplikasi. Menjalankan: python app.py
"""
import os
from datetime import datetime, timedelta
from flask import Flask
from sqlalchemy import inspect, text
from sqlalchemy.exc import OperationalError
from config import Config
from models import (db, Admin, User, Item, TYPE_FOUND, STORAGE_LOCATION,
                    STORAGE_SATPAM, STATUS_PENDING, STATUS_PUBLISHED,
                    ARCHIVE_MAX_DAYS, CATEGORIES, priority_for_category)
from utils import photo_is_blurred, delete_photo, current_user

RENAMED_COLUMNS = [
    ("location", "floor_area"),
    ("location_detail", "room_spot"),
    ("reporter_contact", "reporter_email"),
]

LEGACY_CATEGORY_MAP = {
    "Elektronik": "Electronics",
    "Dokumen/ID": "Keys & Cards",
    "Dompet": "Bags & Wallets",
    "Pakaian": "Apparel & Accessories",
    "Makanan": "Others",
    "Lainnya": "Others",
}

LEGACY_STORAGE_MAP = {
    "finder": STORAGE_LOCATION,
    "security": STORAGE_SATPAM,
}


def migrate_database():
    """Menambahkan kolom baru ke database SQLite lama tanpa perlu menghapus lostfound.db."""
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()

    try:
        with db.engine.begin() as conn:
            if "items" in tables:
                existing_items = {col["name"] for col in inspector.get_columns("items")}
                for old, new in RENAMED_COLUMNS:
                    if old in existing_items and new not in existing_items:
                        conn.execute(text(f"ALTER TABLE items RENAME COLUMN {old} TO {new}"))
                        existing_items.discard(old)
                        existing_items.add(new)

                item_new_cols = {
                    "category": "VARCHAR(40) NOT NULL DEFAULT 'Others'",
                    "priority": "VARCHAR(10) NOT NULL DEFAULT 'normal'",
                    "room_spot": "VARCHAR(150)",
                    "storage_status": "VARCHAR(20)",
                    "user_id": "INTEGER",
                }
                for name, definition in item_new_cols.items():
                    if name not in existing_items:
                        conn.execute(text(f"ALTER TABLE items ADD COLUMN {name} {definition}"))

            if "users" in tables:
                existing_users = {col["name"] for col in inspector.get_columns("users")}
                if "npm" not in existing_users:
                    conn.execute(text("ALTER TABLE users ADD COLUMN npm VARCHAR(10)"))

            if "admins" in tables:
                existing_admins = {col["name"] for col in inspector.get_columns("admins")}
                if "name" not in existing_admins:
                    conn.execute(text(
                        "ALTER TABLE admins ADD COLUMN name VARCHAR(120) "
                        "NOT NULL DEFAULT 'Pos Satpam Fasilkom UI'"
                    ))
    except OperationalError as error:
        raise RuntimeError(
            "Migrasi database gagal. Cadangkan lostfound.db lalu hapus file itu "
            "agar dibuat ulang. Detail: " + str(error)
        )


def sync_legacy_data():
    """Menyelaraskan data lama dengan skema 7 kategori dan alur tayang langsung."""
    for item in Item.query.all():
        if item.floor_area == "Lainnya" and item.room_spot:
            item.floor_area, item.room_spot = item.room_spot, None

        if item.reporter_email and "@" not in item.reporter_email:
            item.reporter_email = ""

        # Konversi kategori lama ke 7 kategori baku
        if item.category in LEGACY_CATEGORY_MAP:
            item.category = LEGACY_CATEGORY_MAP[item.category]
        elif item.category not in CATEGORIES:
            item.category = "Others"

        # Konversi storage_status lama ke 'location' / 'satpam'
        if item.report_type == TYPE_FOUND:
            if item.storage_status in LEGACY_STORAGE_MAP:
                item.storage_status = LEGACY_STORAGE_MAP[item.storage_status]
            elif item.storage_status not in (STORAGE_LOCATION, STORAGE_SATPAM):
                item.storage_status = STORAGE_LOCATION
        else:
            item.storage_status = None

        # Laporan pending lama langsung dipublikasikan sesuai alur baru
        if item.status == STATUS_PENDING:
            item.status = STATUS_PUBLISHED

        # Hubungkan item lama ke akun user berdasarkan email jika belum tertaut
        if item.user_id is None and item.reporter_email:
            owner = User.query.filter_by(email=item.reporter_email.lower()).first()
            if owner:
                item.user_id = owner.id

        item.priority = priority_for_category(item.category)

    db.session.commit()


def cleanup_expired_items():
    """Menghapus permanen laporan yang belum diklaim dan usianya sudah > 14 hari."""
    cutoff = datetime.utcnow() - timedelta(days=ARCHIVE_MAX_DAYS)
    expired_items = Item.query.filter(
        Item.status == STATUS_PUBLISHED,
        Item.created_at < cutoff,
    ).all()

    if expired_items:
        for item in expired_items:
            delete_photo(item.photo_filename)
            db.session.delete(item)
        db.session.commit()


def create_app():
    """Application factory: membuat dan mengatur objek Flask."""
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(app)

    app.jinja_env.globals["photo_is_blurred"] = photo_is_blurred

    @app.context_processor
    def inject_global_context():
        """Menyediakan data global di semua template HTML."""
        return {
            "logged_in_user": current_user(),
            "satpam_phone": app.config["SATPAM_PHONE"],
            "satpam_wa_link": f"https://wa.me/{app.config['SATPAM_WA_NUMBER']}",
            "all_categories": CATEGORIES,
        }

    @app.before_request
    def auto_purge_expired():
        """Pastikan laporan > 14 hari otomatis terhapus sebelum request diproses."""
        cleanup_expired_items()

    from routes.public import public_bp
    from routes.auth import auth_bp
    from routes.admin import admin_bp
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        db.create_all()
        migrate_database()
        sync_legacy_data()
        cleanup_expired_items()

        # 1. Buat / perbarui akun Admin default
        admin_email = app.config["DEFAULT_ADMIN_EMAIL"].strip().lower()
        admin_name = app.config["DEFAULT_ADMIN_NAME"].strip()
        admin_password = app.config["DEFAULT_ADMIN_PASSWORD"]

        admin = Admin.query.first()
        if admin:
            admin.username = admin_email
            admin.name = admin_name
            admin.set_password(admin_password)
        else:
            admin = Admin(username=admin_email, name=admin_name)
            admin.set_password(admin_password)
            db.session.add(admin)

        # 2. Buat akun Mahasiswa (User) default untuk testing localhost
        test_email = app.config["DEFAULT_USER_EMAIL"].strip().lower()
        test_user = User.query.filter_by(email=test_email).first()
        if not test_user:
            test_user = User(
                name=app.config["DEFAULT_USER_NAME"].strip(),
                email=test_email,
                npm=app.config["DEFAULT_USER_NPM"].strip(),
            )
            test_user.set_password(app.config["DEFAULT_USER_PASSWORD"])
            db.session.add(test_user)

        db.session.commit()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)