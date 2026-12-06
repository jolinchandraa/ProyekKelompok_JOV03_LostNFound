"""
app.py
Titik masuk aplikasi. Menjalankan: python app.py
"""
import os
from flask import Flask
from sqlalchemy import inspect, text
from sqlalchemy.exc import OperationalError
from config import Config
from models import (db, Admin, Item, TYPE_FOUND, STORAGE_FINDER, priority_for_category)
from utils import photo_is_blurred


# Kolom lama yang namanya diganti (nama_lama, nama_baru). Data di dalamnya ikut terbawa.
RENAMED_COLUMNS = [
    ("location", "floor_area"),             # lokasi dropdown -> Floor / Area (teks bebas)
    ("location_detail", "room_spot"),       # detail lokasi    -> Room / Spot
    ("reporter_contact", "reporter_email"), # kontak pelapor   -> email pelapor
]


def migrate_items_table():
    """
    Migrasi otomatis bagian 1 (struktur tabel 'items'), supaya lostfound.db lama
    tidak perlu dihapus. db.create_all() hanya membuat tabel BARU, tidak mengubah
    tabel yang sudah ada, jadi kita lakukan ALTER TABLE sendiri:
      1) mengganti nama kolom lama (lihat RENAMED_COLUMNS)
      2) menambahkan kolom baru yang belum ada
    Kolom lama 'reward_note' (fitur apresiasi yang sudah dihapus) sengaja dibiarkan:
    nullable dan tidak dipakai model, jadi tidak menimbulkan error.
    """
    existing = {col["name"] for col in inspect(db.engine).get_columns("items")}
    new_columns = {
        "category": "VARCHAR(30) NOT NULL DEFAULT 'Lainnya'",
        "priority": "VARCHAR(10) NOT NULL DEFAULT 'normal'",
        "room_spot": "VARCHAR(150)",
        "storage_status": "VARCHAR(20)",
    }
    try:
        with db.engine.begin() as conn:
            for old, new in RENAMED_COLUMNS:
                if old in existing and new not in existing:
                    conn.execute(text(f"ALTER TABLE items RENAME COLUMN {old} TO {new}"))
                    existing.discard(old)
                    existing.add(new)
            for name, definition in new_columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE items ADD COLUMN {name} {definition}"))
    except OperationalError as error:
        # RENAME COLUMN butuh SQLite 3.25+ (rilis 2018). Python modern sudah menyertakannya.
        raise RuntimeError("Migrasi database gagal. Cadangkan lostfound.db lalu hapus file itu "
                           "agar dibuat ulang. Detail: " + str(error))


def sync_legacy_data():
    """
    Migrasi otomatis bagian 2 (ISI data lama). Aman dijalankan berulang kali:
      - lokasi lama bernilai 'Lainnya' + detail -> detail menjadi Floor / Area
      - kontak pelapor lama yang BUKAN email (mis. nomor HP) dikosongkan demi privasi
      - laporan Found tanpa posisi penyimpanan -> 'Dipegang Penemu'; laporan Lost -> kosong
      - prioritas dihitung ulang dari kategori (High: Dokumen/ID, Elektronik, Dompet)
    """
    for item in Item.query.all():
        if item.floor_area == "Lainnya" and item.room_spot:
            item.floor_area, item.room_spot = item.room_spot, None

        if item.reporter_email and "@" not in item.reporter_email:
            item.reporter_email = ""

        if item.report_type == TYPE_FOUND:
            if not item.storage_status:
                item.storage_status = STORAGE_FINDER
        else:
            item.storage_status = None

        item.priority = priority_for_category(item.category)
    db.session.commit()


def create_app():
    """Application factory: membuat dan mengatur objek Flask."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # Pastikan folder upload ada
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Hubungkan SQLAlchemy ke aplikasi
    db.init_app(app)

    # Daftarkan fungsi bantu agar bisa dipanggil langsung di template Jinja
    app.jinja_env.globals["photo_is_blurred"] = photo_is_blurred

    # Daftarkan blueprint (kumpulan route)
    from routes.public import public_bp
    from routes.auth import auth_bp
    from routes.admin import admin_bp
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)

    # Buat tabel, migrasi database lama, dan buat akun admin awal
    with app.app_context():
        db.create_all()
        migrate_items_table()
        sync_legacy_data()
        admin_email = app.config["DEFAULT_ADMIN_EMAIL"].strip().lower()
        admin_password = app.config["DEFAULT_ADMIN_PASSWORD"]

        admin = Admin.query.first()

        if admin:
            admin.username = admin_email
            admin.set_password(admin_password)
        else:
            admin = Admin(username=admin_email)
            admin.set_password(admin_password)
            db.session.add(admin)

        db.session.commit()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)  # debug=True hanya untuk pengembangan
