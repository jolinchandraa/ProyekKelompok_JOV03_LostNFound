"""
models.py
Definisi tabel database memakai SQLAlchemy (ORM).
"""
from datetime import datetime, timedelta
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# ---- Status Laporan ----
STATUS_PENDING = "pending"      # konstanta kompatibilitas lama (laporan baru langsung published)
STATUS_PUBLISHED = "published"  # aktif (0-7 hari) atau terarsip (7-14 hari)
STATUS_CLAIMED = "claimed"      # sudah diklaim & dikembalikan ke pemilik
ALL_STATUSES = [STATUS_PUBLISHED, STATUS_CLAIMED]

# ---- Jenis Laporan ----
TYPE_LOST = "lost"
TYPE_FOUND = "found"

# ---- 7 Kategori Baku (Sesuai Desain Figma) ----
CATEGORY_DOCUMENT = "Keys & Cards"
CATEGORIES = [
    "Electronics",
    "Bags & Wallets",
    "Keys & Cards",
    "Bottles & Tumblers",
    "Books & Stationery",
    "Apparel & Accessories",
    "Others",
]

# ---- Prioritas Kategori ----
# Electronics, Bags & Wallets, dan Keys & Cards mendapat prioritas tinggi
PRIORITY_HIGH = "high"
PRIORITY_NORMAL = "normal"
HIGH_PRIORITY_CATEGORIES = {"Electronics", "Bags & Wallets", "Keys & Cards"}

# ---- Siklus Umur Laporan ----
ACTIVE_DAYS = 7        # < 7 hari: tampil di Browse Items (Active)
ARCHIVE_MAX_DAYS = 14  # 7-14 hari: otomatis pindah ke Archived; > 14 hari: dihapus permanen
NEW_ITEM_DAYS = 3

# ---- Posisi Penyimpanan Barang (Khusus Laporan Found) ----
STORAGE_LOCATION = "location"  # masih di ruang / lokasi kejadian
STORAGE_SATPAM = "satpam"      # sudah dititipkan ke Pos Satpam
STORAGE_OPTIONS = {
    STORAGE_LOCATION: "Left at location",
    STORAGE_SATPAM: "Handed to Pos Satpam",
}

# Alias kompatibilitas sementara untuk routes lama
STORAGE_FINDER = STORAGE_LOCATION
STORAGE_SECURITY = STORAGE_SATPAM


def priority_for_category(category):
    """Prioritas ditentukan otomatis dari kategori."""
    return PRIORITY_HIGH if category in HIGH_PRIORITY_CATEGORIES else PRIORITY_NORMAL


class User(db.Model):
    """Tabel akun pengguna (mahasiswa)."""
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    npm = db.Column(db.String(10), nullable=True)  # 10 digit angka NPM mahasiswa
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    items = db.relationship("Item", backref="reporter", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Item(db.Model):
    """Tabel laporan barang (Lost maupun Found)."""
    __tablename__ = "items"

    id = db.Column(db.Integer, primary_key=True)
    report_type = db.Column(db.String(10), nullable=False)       # 'lost' / 'found'
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    floor_area = db.Column(db.String(150), nullable=False)       # mis. "Gedung Baru Lt. 2"
    room_spot = db.Column(db.String(150), nullable=True)         # mis. "Lab Komputer 2"
    event_date = db.Column(db.Date, nullable=False)
    photo_filename = db.Column(db.String(255), nullable=True)
    category = db.Column(db.String(40), nullable=False, default="Others")
    priority = db.Column(db.String(10), nullable=False, default=PRIORITY_NORMAL)
    # Khusus laporan Found: 'location' atau 'satpam'. Untuk Lost nilainya None.
    storage_status = db.Column(db.String(20), nullable=True)
    reporter_name = db.Column(db.String(120), nullable=False)
    reporter_email = db.Column(db.String(120), nullable=False, default="")
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    status = db.Column(db.String(20), nullable=False, default=STATUS_PUBLISHED)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    claims = db.relationship("Claim", backref="item", cascade="all, delete-orphan")

    # ---- Properti Umur & Status Siklus ----
    @property
    def age_days(self):
        """Usia laporan dalam hari sejak dibuat."""
        if not self.created_at:
            return 0
        return max(0, (datetime.utcnow() - self.created_at).days)

    @property
    def is_active_item(self):
        """True jika masih berstatus published dan berusia < 7 hari."""
        return self.status == STATUS_PUBLISHED and self.age_days < ACTIVE_DAYS

    @property
    def is_archived(self):
        """True jika masih berstatus published dan berusia 7-14 hari."""
        return (self.status == STATUS_PUBLISHED and
                ACTIVE_DAYS <= self.age_days <= ARCHIVE_MAX_DAYS)

    @property
    def is_expired(self):
        """True jika belum diklaim dan sudah melewati batas 14 hari."""
        return self.status == STATUS_PUBLISHED and self.age_days > ARCHIVE_MAX_DAYS

    @property
    def days_until_archive(self):
        """Sisa hari sebelum otomatis masuk ke Archived."""
        return max(0, ACTIVE_DAYS - self.age_days)

    @property
    def days_until_delete(self):
        """Sisa hari sebelum terhapus permanen dari Archived (minimal 1 hari)."""
        return max(1, ARCHIVE_MAX_DAYS - self.age_days)

    # ---- Properti Tampilan ----
    @property
    def is_high_priority(self):
        return self.priority == PRIORITY_HIGH

    @property
    def is_new(self):
        return (self.created_at is not None and
                self.created_at >= datetime.utcnow() - timedelta(days=NEW_ITEM_DAYS))

    @property
    def is_sensitive(self):
        """Foto kategori Keys & Cards (KTM/ID) disamarkan untuk publik."""
        return self.category == CATEGORY_DOCUMENT

    @property
    def location_display(self):
        if self.room_spot:
            return f"{self.floor_area} • {self.room_spot}"
        return self.floor_area

    @property
    def storage_label(self):
        if self.report_type != TYPE_FOUND:
            return None
        return STORAGE_OPTIONS.get(self.storage_status)

    @property
    def is_at_satpam(self):
        return self.report_type == TYPE_FOUND and self.storage_status == STORAGE_SATPAM

    @property
    def has_approved_claim(self):
        return any(c.status == "approved" for c in self.claims)

    def __repr__(self):
        return f"<Item {self.id} {self.report_type} {self.name}>"


class Claim(db.Model):
    """Tabel pengajuan klaim (dipertahankan untuk kompatibilitas database lama)."""
    __tablename__ = "claims"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    claimant_name = db.Column(db.String(120), nullable=False)
    contact = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Admin(db.Model):
    """Tabel akun admin (Pos Satpam Fasilkom UI)."""
    __tablename__ = "admins"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False, default="Pos Satpam Fasilkom UI")
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)