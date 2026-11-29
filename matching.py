"""
matching.py
Smart auto-matching: mencari laporan FOUND yang kemungkinan cocok dengan sebuah laporan LOST.

Karena lokasi sekarang berupa teks bebas (Floor / Area dan Room / Spot), teks dinormalisasi dulu
supaya variasi penulisan tetap dianggap sama, mis. "Gedung Baru Lt.1" = "gedung baru lantai 1".

Sistem poin (sederhana, mudah dijelaskan):
  +3  kategori sama (+1 saja jika kategorinya "Lainnya", karena terlalu umum)
  +2  untuk tiap kata kunci yang sama di nama/deskripsi (maksimal 4 kata)
  +2  bonus jika ada kata yang sama di NAMA barang
 Floor / Area:
  +3  penulisannya sama setelah dinormalisasi
  +2  tidak sama persis tetapi ada nama area yang sama (mis. "Kantin Fasilkom" vs "Kantin")
  +1  tambahan jika area mirip DAN lantainya sama
  +2  jika keduanya hanya berisi lantai dan lantainya sama ("Lt.1" vs "Lantai 1")
 Room / Spot:
  +3  penulisannya sama setelah dinormalisasi
  +1  untuk tiap kata/kode yang sama, maksimal 2 (mis. "A1.01" di kedua laporan)
  +1  barang ditemukan 0-14 hari setelah tanggal kehilangan
Laporan Found dengan total poin >= MIN_SCORE dianggap kandidat, diurutkan dari poin tertinggi.
"""
import re
from models import Item, TYPE_FOUND, STATUS_PUBLISHED

MIN_SCORE = 3

# Kata umum yang tidak berguna untuk mencocokkan barang
STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "ada", "itu", "ini", "untuk", "dengan", "pada",
    "atau", "saya", "aku", "kami", "milik", "punya", "warna", "barang", "hilang",
    "ditemukan", "ketemu", "terakhir", "dekat", "sekitar", "lantai", "ruang", "the", "and",
}

# Kata umum pada penulisan lokasi (hampir semua lokasi mengandungnya, jadi tidak membedakan)
AREA_GENERIC = {"gedung", "area", "di", "dekat", "ke", "dan", "the", "fasilkom", "ui"}
SPOT_GENERIC = {"ruang", "ruangan", "room", "meja", "dekat", "di", "ke", "dan", "the", "spot", "depan", "samping"}


def tokenize(text, min_len=3):
    """Memecah teks menjadi himpunan kata kunci: huruf kecil, minimal min_len huruf, bukan stopword."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) >= min_len and w not in STOPWORDS}


def place_tokens(text):
    """
    Menormalisasi teks lokasi menjadi daftar token berurutan.
    Penulisan lantai diseragamkan jadi 'lt<angka>':
      "Lt.1", "lantai 1", "Floor 1", "lt 1" -> "lt1"
    """
    lowered = (text or "").lower()
    lowered = re.sub(r"\b(?:lantai|lt|floor|fl)\.?\s*(\d+)", r" lt\1 ", lowered)
    return re.findall(r"[a-z0-9]+", lowered)


def place_key(text):
    """Kunci perbandingan 'sama persis' setelah normalisasi (huruf kecil, tanda baca/spasi seragam)."""
    return " ".join(place_tokens(text))


def area_parts(text):
    """Memecah Floor / Area menjadi (kata_pembeda, nomor_lantai). Contoh: 'Gedung Baru Lt.1' -> ({'baru'}, 1)."""
    words, floor = set(), None
    for token in place_tokens(text):
        floor_match = re.fullmatch(r"lt(\d+)", token)
        if floor_match:
            floor = int(floor_match.group(1))
        elif token not in AREA_GENERIC:
            words.add(token)
    return words, floor


def spot_words(text):
    """Kata/kode pembeda pada Room / Spot. Contoh: 'Ruang A1.01' -> {'a1', '01'}."""
    return {t for t in place_tokens(text) if t not in SPOT_GENERIC}


def location_score(lost, found):
    """Menghitung poin lokasi (Floor / Area + Room / Spot). Mengembalikan (poin, [alasan])."""
    score, reasons = 0, []

    # --- Floor / Area ---
    lost_key, found_key = place_key(lost.floor_area), place_key(found.floor_area)
    if lost_key and lost_key == found_key:
        score += 3
        reasons.append(f"area sama ({found.floor_area})")
    else:
        lost_words, lost_floor = area_parts(lost.floor_area)
        found_words, found_floor = area_parts(found.floor_area)
        shared = sorted(lost_words & found_words)
        same_floor = lost_floor is not None and lost_floor == found_floor
        if shared:
            score += 2
            reasons.append("area mirip: " + ", ".join(shared))
            if same_floor:
                score += 1
                reasons.append(f"lantai sama (Lt.{lost_floor})")
        elif same_floor and not lost_words and not found_words:
            # Keduanya hanya menulis lantai, mis. "Lt.1" dan "Lantai 1"
            score += 2
            reasons.append(f"lantai sama (Lt.{lost_floor})")

    # --- Room / Spot (opsional) ---
    lost_spot_key, found_spot_key = place_key(lost.room_spot), place_key(found.room_spot)
    if lost_spot_key and lost_spot_key == found_spot_key:
        score += 3
        reasons.append(f"ruangan/spot sama ({found.room_spot})")
    else:
        shared_spot = sorted(spot_words(lost.room_spot) & spot_words(found.room_spot))
        if shared_spot:
            score += min(len(shared_spot), 2)
            reasons.append("ruangan/spot mirip: " + ", ".join(shared_spot))

    return score, reasons


def _label(score):
    """Mengubah poin menjadi label yang mudah dibaca pengguna."""
    if score >= 10:
        return "Sangat mirip"
    if score >= 6:
        return "Mirip"
    return "Mungkin cocok"


def find_matches(lost_item, limit=5):
    """
    Mengembalikan daftar kandidat (maksimal `limit`) berupa dict:
      {"item": <Item Found>, "score": int, "label": str, "reasons": [str, ...]}
    Hanya laporan Found yang sudah Published (belum diklaim) yang dipertimbangkan.
    """
    candidates = Item.query.filter_by(report_type=TYPE_FOUND, status=STATUS_PUBLISHED).all()

    lost_name = tokenize(lost_item.name)
    lost_all = lost_name | tokenize(lost_item.description)

    results = []
    for found in candidates:
        score, reasons = 0, []

        # 1) Kategori
        if found.category == lost_item.category:
            score += 1 if found.category == "Lainnya" else 3
            reasons.append(f"kategori sama ({found.category})")

        # 2) Kata kunci di nama + deskripsi
        found_name = tokenize(found.name)
        found_all = found_name | tokenize(found.description)
        shared = sorted(lost_all & found_all)
        if shared:
            score += 2 * min(len(shared), 4)
            reasons.append("kata kunci mirip: " + ", ".join(shared[:4]))
        if lost_name & found_name:
            score += 2  # bonus: namanya saling mirip

        # 3) Lokasi (Floor / Area + Room / Spot)
        loc_score, loc_reasons = location_score(lost_item, found)
        score += loc_score
        reasons.extend(loc_reasons)

        # 4) Tanggal: barang ditemukan setelah (atau pas) hari kehilangan
        days = (found.event_date - lost_item.event_date).days
        if 0 <= days <= 14:
            score += 1
            reasons.append("ditemukan tidak lama setelah kehilangan")

        if score >= MIN_SCORE:
            results.append({"item": found, "score": score,
                            "label": _label(score), "reasons": reasons})

    # Poin tertinggi dulu; kalau seri, yang tanggalnya lebih baru dulu
    results.sort(key=lambda r: (-r["score"], -r["item"].event_date.toordinal()))
    return results[:limit]
