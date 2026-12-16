"""Uji aturan PRD. Jalankan: python -m pytest  (atau python tests/test_logic.py)"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import logic as L  # noqa: E402

T = date(2026, 12, 20)


def test_next_due_dari_tanggal_aktual():
    # interval 30, jadwal 20 Des
    assert L.next_due(date(2026, 12, 15), 30) == date(2027, 1, 14)   # lebih awal
    assert L.next_due(date(2026, 12, 20), 30) == date(2027, 1, 19)   # tepat
    assert L.next_due(date(2026, 12, 26), 30) == date(2027, 1, 25)   # terlambat


def test_selisih():
    assert L.variance(date(2026, 12, 15), date(2026, 12, 20)) == -5
    assert L.variance_text(-5) == "Lebih awal 5 hari"
    assert L.variance_text(0) == "Tepat waktu"
    assert L.variance_text(6) == "Terlambat 6 hari"


def test_status():
    assert L.status(date(2026, 12, 19), 3, on=T) == "Terlambat"
    assert L.status(date(2026, 12, 20), 3, on=T) == "Hari ini"
    assert L.status(date(2026, 12, 23), 3, on=T) == "Segera"
    assert L.status(date(2026, 12, 24), 3, on=T) == "Aman"
    assert L.status(None, 3, on=T) == "Belum diatur"
    assert L.status(date(2026, 12, 1), 3, active=False, on=T) == "Nonaktif"


def test_due_date_pakai_acuan_bila_belum_pernah():
    assert L.due_date(None, date(2026, 12, 1), 30) == date(2026, 12, 31)
    assert L.due_date(date(2026, 12, 10), date(2026, 12, 1), 30) == date(2027, 1, 9)


def test_default_warn_dan_worst():
    assert [L.default_warn(x) for x in (30, 90, 180, 7)] == [3, 7, 14, 1]
    assert L.worst(["Aman", "Segera", "Nonaktif"]) == "Segera"
    assert L.worst(["Nonaktif"]) == "Belum diatur"


def test_validasi_pm():
    ok = dict(actual=T, prev_last=date(2026, 12, 1), photo_before=b"x",
              photo_after=b"y", result="OK", spare_part="", note="", downtime_min=30, on=T)
    assert L.validate_pm(**ok) is None
    assert "foto before" in L.validate_pm(**{**ok, "photo_before": None})
    assert "setelah hari ini" in L.validate_pm(**{**ok, "actual": date(2026, 12, 21)})
    assert "sebelum PM terakhir" in L.validate_pm(**{**ok, "actual": date(2026, 11, 30)})
    assert "sparepart" in L.validate_pm(**{**ok, "result": "Diganti"})
    assert "ditindaklanjuti" in L.validate_pm(**{**ok, "result": "Perlu tindak lanjut"})


def test_daftar_pm_manual():
    assert L.parse_checklist("Cek bocor; Bersihkan filter;\nGanti seal") == ["Cek bocor", "Bersihkan filter", "Ganti seal"]
    assert L.checklist_text(["a", "b"]) == "a; b"
    assert L.validate_item("Ganti oli", 180, None, T, on=T) is None
    assert L.validate_item("Ganti oli", 180, 14, T, on=T) is None
    assert "nama" in L.validate_item("", 30, 3, T, on=T)
    assert "1 sampai" in L.validate_item("X", 0, None, T, on=T)
    assert "peringatan" in L.validate_item("X", 30, 30, T, on=T)
    assert "acuan" in L.validate_item("X", 30, 3, date(2026, 12, 21), on=T)


def test_validasi_kerusakan():
    assert L.validate_cm(work_date=T, symptom="Heater mati", status_="Open", action="", downtime_min=0, on=T) is None
    assert "gejala" in L.validate_cm(work_date=T, symptom="", status_="Open", action="", downtime_min=0, on=T)
    assert "tindakan" in L.validate_cm(work_date=T, symptom="x", status_="Selesai", action="", downtime_min=0, on=T)


def test_shrink_image():
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (4000, 3000), (10, 20, 30)).save(b, "PNG")
    out = L.shrink_image(b.getvalue())
    img = Image.open(io.BytesIO(out))
    assert img.format == "JPEG" and max(img.size) == 1600


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("OK ", k)
