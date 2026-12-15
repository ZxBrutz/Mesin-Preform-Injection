"""Aturan PRD dalam bentuk fungsi murni (tanpa Streamlit/Supabase) supaya mudah diuji.

Database (trigger + view pm_schedule) adalah sumber kebenaran. Fungsi di sini dipakai
untuk pratinjau di layar sebelum operator menekan Simpan, dan hasilnya harus sama.
"""
from __future__ import annotations

import io
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

WIB = ZoneInfo("Asia/Jakarta")

STATUSES = ["Terlambat", "Hari ini", "Segera", "Aman", "Belum diatur", "Nonaktif"]
STATUS_RANK = {"Terlambat": 4, "Hari ini": 3, "Segera": 2, "Aman": 1, "Belum diatur": 0, "Nonaktif": 0}
STATUS_COLOR = {
    "Terlambat": "#c8371e", "Hari ini": "#c8371e", "Segera": "#b86e00",
    "Aman": "#2f5d75", "Belum diatur": "#8a857e", "Nonaktif": "#8a857e",
}
NEEDS_WORK = ("Terlambat", "Hari ini", "Segera")
PM_RESULTS = ["OK", "Diganti", "Perlu tindak lanjut"]
CM_STATUSES = ["Open", "Dikerjakan", "Tunggu sparepart", "Selesai"]
PRIORITIES = ["Rendah", "Sedang", "Tinggi"]
CATEGORIES = ["Mekanikal", "Elektrikal", "Pneumatik", "Hidrolik", "Pelumasan", "Kontrol / PLC", "Lainnya"]


def today() -> date:
    """Hari ini menurut WIB."""
    return datetime.now(WIB).date()


def to_date(v) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return date.fromisoformat(str(v)[:10])


def default_warn(interval_days: int) -> int:
    """Peringatan bawaan: >=180 hari -> 14, >=60 -> 7, >=14 -> 3, selain itu 1."""
    if interval_days >= 180:
        return 14
    if interval_days >= 60:
        return 7
    if interval_days >= 14:
        return 3
    return 1


def due_date(last_done, base_date, interval_days) -> date | None:
    """Jatuh tempo = (PM aktual terakhir, atau tanggal acuan) + interval."""
    ref = to_date(last_done) or to_date(base_date)
    return ref + timedelta(days=int(interval_days)) if ref and interval_days else None


def status(due, warn_days: int, active: bool = True, on: date | None = None) -> str:
    on = on or today()
    due = to_date(due)
    if not active:
        return "Nonaktif"
    if due is None:
        return "Belum diatur"
    left = (due - on).days
    if left < 0:
        return "Terlambat"
    if left == 0:
        return "Hari ini"
    if left <= int(warn_days):
        return "Segera"
    return "Aman"


def worst(statuses) -> str:
    """Status terburuk sebuah area/mesin: Terlambat > Hari ini > Segera > Aman."""
    s = [x for x in statuses if x != "Nonaktif"]
    if not s:
        return "Belum diatur"
    return max(s, key=lambda x: STATUS_RANK.get(x, 0))


def variance(actual, planned) -> int | None:
    """Selisih hari: negatif = lebih awal, positif = terlambat."""
    a, p = to_date(actual), to_date(planned)
    return (a - p).days if a and p else None


def variance_text(v) -> str:
    if v is None:
        return "-"
    v = int(v)
    if v < 0:
        return f"Lebih awal {-v} hari"
    if v > 0:
        return f"Terlambat {v} hari"
    return "Tepat waktu"


def next_due(actual, interval_days) -> date | None:
    """PM berikutnya = tanggal AKTUAL + interval (berapa pun selisihnya dari jadwal)."""
    a = to_date(actual)
    return a + timedelta(days=int(interval_days)) if a and interval_days else None


def days_left_text(left) -> str:
    if left is None:
        return "-"
    left = int(left)
    if left < 0:
        return f"Terlambat {-left} hari"
    if left == 0:
        return "Jatuh tempo hari ini"
    return f"{left} hari lagi"


def fmt_date(v) -> str:
    d = to_date(v)
    if not d:
        return "-"
    bulan = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
    return f"{d.day} {bulan[d.month - 1]} {d.year}"


def validate_pm(*, actual, prev_last, photo_before, photo_after, result, spare_part,
                note, downtime_min, on: date | None = None) -> str | None:
    on = on or today()
    a = to_date(actual)
    if not a:
        return "Isi tanggal aktual."
    if a > on:
        return "Tanggal aktual tidak boleh setelah hari ini."
    p = to_date(prev_last)
    if p and a < p:
        return f"Tanggal aktual tidak boleh sebelum PM terakhir part ini ({fmt_date(p)})."
    if not photo_before:
        return "Tambahkan foto before sebagai bukti."
    if not photo_after:
        return "Tambahkan foto after sebagai bukti."
    if result == "Diganti" and not (spare_part or "").strip():
        return "Hasil Diganti wajib mengisi sparepart."
    if result == "Perlu tindak lanjut" and not (note or "").strip():
        return "Tulis temuan yang perlu ditindaklanjuti di catatan."
    if not 0 <= int(downtime_min or 0) <= 1440:
        return "Downtime harus 0 sampai 1.440 menit."
    return None


def validate_cm(*, work_date, symptom, status_, action, downtime_min,
                on: date | None = None) -> str | None:
    on = on or today()
    d = to_date(work_date)
    if not d:
        return "Isi tanggal."
    if d > on:
        return "Tanggal tidak boleh setelah hari ini."
    if not (symptom or "").strip():
        return "Isi kerusakan atau gejalanya."
    if status_ == "Selesai" and not (action or "").strip():
        return "Isi tindakan perbaikan sebelum menutup kerusakan."
    if not 0 <= int(downtime_min or 0) <= 1440:
        return "Downtime harus 0 sampai 1.440 menit."
    return None


def shrink_image(data: bytes, max_side: int = 1600, quality: int = 82) -> bytes:
    """Perkecil foto HP (bisa 5-10 MB) menjadi JPEG maks 1.600 px, arah foto dibetulkan."""
    from PIL import Image, ImageOps
    try:  # foto iPhone (HEIC), bila pustakanya terpasang
        from pillow_heif import register_heif_opener
        register_heif_opener()
    except Exception:
        pass
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    img.thumbnail((max_side, max_side))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=quality, optimize=True)
    return out.getvalue()


def parse_checklist(text) -> list[str]:
    """Checklist diketik admin dipisah titik koma atau baris baru."""
    if text is None:
        return []
    if isinstance(text, (list, tuple)):
        return [str(x).strip() for x in text if str(x).strip()]
    parts = str(text).replace("\n", ";").split(";")
    return [p.strip() for p in parts if p.strip()]


def checklist_text(items) -> str:
    return "; ".join(items or [])


def validate_item(name, interval_days, warn_days, base_date, on: date | None = None) -> str | None:
    """Aturan isian daftar PM oleh admin."""
    on = on or today()
    label = (name or "").strip() or "(tanpa nama)"
    if not (name or "").strip():
        return "Ada baris PM tanpa nama pekerjaan."
    try:
        i = int(interval_days)
    except (TypeError, ValueError):
        return f"{label}: isi standar hari (interval)."
    if not 1 <= i <= 1095:
        return f"{label}: standar hari harus 1 sampai 1.095."
    if warn_days not in (None, "") and not (isinstance(warn_days, float) and warn_days != warn_days):
        w = int(warn_days)
        if not 0 <= w < i:
            return f"{label}: peringatan harus 0 sampai {i - 1} hari."
    b = to_date(base_date)
    if b and b > on:
        return f"{label}: tanggal acuan tidak boleh setelah hari ini."
    return None
