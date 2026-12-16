"""Komponen tampilan bersama: badge status, tombol mesin, gambar mesin yang bisa diketuk."""
from __future__ import annotations

import html
import json
from pathlib import Path

import streamlit as st
from PIL import Image, ImageDraw, ImageFont

from lib import db, logic

ASSETS = Path(__file__).resolve().parent.parent / "assets"

CSS = """
<style>
.block-container{padding-top:1.4rem;max-width:1180px}
div.stButton>button{min-height:48px;font-weight:600;font-size:16px}
.bdg{display:inline-block;border-radius:6px;padding:2px 9px;font-size:13px;font-weight:700;color:#fff;white-space:nowrap}
.mut{color:#6b665f;font-size:14px}
.card{border:1px solid #ddd8d0;border-radius:12px;padding:10px 14px;margin-bottom:8px}
.brand{display:flex;align-items:center;gap:14px}
.brand>img,.brand>span{flex:0 0 auto;width:96px}.brand-logo{max-height:70px;object-fit:contain}
.brand-t{flex:1;min-width:0;text-align:center;line-height:1.12}
.brand-h{font-weight:800;font-size:24px}.brand-h.big{font-size:32px}.brand-s{color:#6b665f;font-size:14px;margin-top:3px}
.land-date{text-align:center;color:#6b665f;font-size:14px;margin:12px 0 6px}
.k3{border:2px solid #2e7d32;background:#eef7ee;border-radius:12px;padding:12px 16px;margin:12px 0 8px}
.k3 b{color:#1f5f22}.k3 ul{margin:6px 0 0;padding-left:20px;line-height:1.5}
.ft-m{text-align:center;color:#8a857e;font-size:12px;margin-top:18px}
.ft{text-align:center;color:#6b665f;font-size:13px;font-weight:600;border-top:1px solid #e4e0da;margin-top:14px;padding-top:12px}
.ft-y{font-weight:400;margin-top:2px}
@media(max-width:640px){.brand{gap:8px}.brand>img,.brand>span{width:58px}.brand-logo{max-height:46px}
 .brand-h,.brand-h.big{font-size:18px}.brand-s{font-size:12px}.k3{font-size:14px}}
</style>
"""


APP_TITLE = "Monitoring Mesin Injection Preform"
COMPANY = "Hokkan Deltapack"
LOGO = ASSETS / "logo.png"          # logo perusahaan, tampil di kiri
LOGO_K3 = ASSETS / "logo_k3.png"    # logo K3, tampil di kanan


def brand_logo() -> None:
    """Logo di pojok kiri atas (bila file assets/logo.png ada)."""
    if LOGO.exists():
        try:
            st.logo(str(LOGO), size="large")
        except Exception:
            pass


MACHINE_LIST = "HY300EcoSys · HY400Epioneer · HY400Epioneer New"
# Pengingat K3 di halaman awal. Ubah teksnya di sini bila perlu.
K3_POINTS = [
    "Pakai APD lengkap: sarung tangan tahan panas, kacamata, sepatu safety.",
    "Matikan dan kunci mesin (lock-out tag-out) sebelum membuka panel atau mold.",
    "Tunggu barrel dan nozzle dingin; jangan sentuh area heater.",
    "Laporkan kerusakan atau kondisi tidak aman segera di aplikasi ini.",
]
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]


@st.cache_resource
def _logo_tag(path_str: str) -> str:
    import base64
    p = Path(path_str)
    if not p.exists():
        return ""
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    return f"<img class='brand-logo' src='data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}' alt=''>"


def brand_header(big: bool = False, subtitle: str = "") -> None:
    """Kepala halaman: logo perusahaan (kiri) + judul + logo K3 (kanan). Tetap sejajar di HP."""
    left, right = _logo_tag(str(LOGO)), _logo_tag(str(LOGO_K3))
    sub = subtitle or COMPANY
    st.markdown(
        f"<div class='brand'>{left or '<span></span>'}"
        f"<div class='brand-t'><div class='brand-h{' big' if big else ''}'>{APP_TITLE}</div>"
        f"<div class='brand-s'>{esc(sub)}</div></div>{right or '<span></span>'}</div>",
        unsafe_allow_html=True)
    if not big:
        st.divider()


def today_text() -> str:
    t = logic.today()
    return f"{HARI[t.weekday()]}, {t.day} {BULAN[t.month - 1]} {t.year}"


def landing_intro() -> None:
    """Bagian atas halaman awal: tanggal, gambar mesin, pengingat K3."""
    st.markdown(f"<div class='land-date'>{today_text()}</div>", unsafe_allow_html=True)
    try:
        st.image(str(ASSETS / "machine_base.png"), width="stretch")
    except Exception:
        pass
    items = "".join(f"<li>{esc(p)}</li>" for p in K3_POINTS)
    st.markdown(f"<div class='k3'><b>Utamakan K3 sebelum bekerja</b><ul>{items}</ul></div>", unsafe_allow_html=True)


def footer(show_machines: bool = False) -> None:
    year = logic.today().year
    mach = f"<div class='ft-m'>3 mesin: {MACHINE_LIST}</div>" if show_machines else ""
    st.markdown(f"{mach}<div class='ft'>&copy; PT. HOKKAN DELTAPACK INDUSTRI<div class='ft-y'>{year}</div></div>",
                unsafe_allow_html=True)


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(v) -> str:
    return html.escape(str(v if v is not None else ""))


def badge(status: str, text: str | None = None) -> str:
    c = logic.STATUS_COLOR.get(status, "#8a857e")
    return f'<span class="bdg" style="background:{c}">{esc(text or status)}</span>'


def flash() -> None:
    msg = st.session_state.pop("flash", None)
    if msg:
        st.toast(msg)
        st.success(msg)


# ---------------------------------------------------------------- pilihan mesin (tombol besar)
def machine_buttons(counts: dict[str, tuple[int, int]] | None = None, allow_all: bool = False) -> str:
    """Tiga tombol mesin besar. counts = {mesin: (terlambat, segera)}. Pilihan diingat."""
    m = db.load_master()
    ids = [x["id"] for x in m["machines"]] + (["all"] if allow_all else [])
    cur = st.session_state.get("machine_choice")
    if cur not in ids:
        cur = ids[0]
    cols = st.columns(len(ids))
    for col, mid in zip(cols, ids):
        if mid == "all":
            label = "Semua mesin"
        else:
            mm = m["machine"][mid]
            late, soon = (counts or {}).get(mid, (0, 0))
            extra = f" · {late} terlambat · {soon} segera" if counts is not None else f" · {mm['cavity']} cavity"
            label = f"{mm['name']}{extra}"
        if col.button(label, key=f"mbtn_{mid}", width="stretch",
                      type="primary" if mid == cur else "secondary"):
            st.session_state.machine_choice = mid
            st.session_state.zone_choice = None
            st.rerun()
    st.session_state.machine_choice = cur
    return cur


# ---------------------------------------------------------------- gambar mesin bisa diketuk
@st.cache_resource
def _meta() -> dict:
    return json.loads((ASSETS / "machine.json").read_text())


@st.cache_resource
def _zone_map() -> Image.Image:
    return Image.open(ASSETS / "zone_map.png").convert("L")


@st.cache_resource
def _base(zone: str | None) -> Image.Image:
    return Image.open(ASSETS / f"machine_{zone or 'base'}.png").convert("RGB")


@st.cache_resource
def _font():
    try:
        return ImageFont.truetype(str(ASSETS / "DejaVuSans-Bold.ttf"), 30)
    except Exception:
        return ImageFont.load_default()


def _render(zone_status: dict[str, str], selected: str | None) -> Image.Image:
    img = _base(selected).copy()
    d = ImageDraw.Draw(img)
    for zid, b in _meta()["badges"].items():
        x, y = b["xy"]
        cx, cy, r = x * 2, (y - 8) * 2, 32
        stt = zone_status.get(zid, "Belum diatur")
        col = logic.STATUS_COLOR.get(stt, "#8a857e")
        empty = logic.STATUS_RANK.get(stt, 0) == 0
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill="#ffffff" if empty else col,
                  outline="#c8371e" if zid == selected else col, width=8 if zid == selected else 5)
        d.text((cx, cy), str(b["no"]), fill="#141210" if empty else "#ffffff", font=_font(), anchor="mm")
    return img


def zone_at(x: float, y: float) -> str | None:
    """Koordinat gambar (ukuran asli 1200x440) -> id area, memakai peta warna area."""
    zm = _zone_map()
    xi, yi = int(round(x)), int(round(y))
    if not (0 <= xi < zm.width and 0 <= yi < zm.height):
        return None
    v = zm.getpixel((xi, yi))
    return _meta()["zones"].get(str(v)) if v else None


def machine_image(machine_id: str, zone_status: dict[str, str], selected: str | None) -> str | None:
    """Tampilkan gambar mesin. Bila operator mengetuk sebuah area, kembalikan id area itu."""
    from streamlit_image_coordinates import streamlit_image_coordinates

    try:
        img = _render(zone_status, selected)
    except FileNotFoundError as e:
        st.warning(f"Gambar mesin tidak ditemukan ({Path(str(e.filename or '')).name}). "
                   "Upload ulang isi folder assets ke GitHub. Sementara itu pakai tombol area di bawah.")
        return None
    key = f"mach_img_{machine_id}"
    try:
        v = streamlit_image_coordinates(img, key=key, use_column_width="always")
    except TypeError:  # versi komponen lama
        v = streamlit_image_coordinates(img, key=key, width=900)
    if not v:
        return None
    stamp = (v.get("unix_time"), v.get("x"), v.get("y"))
    if st.session_state.get(f"{key}_last") == stamp:
        return None  # ketukan lama, sudah diproses
    st.session_state[f"{key}_last"] = stamp
    shown_w = v.get("width") or img.width
    scale = _meta()["size"][0] / float(shown_w)
    return zone_at(v["x"] * scale, v["y"] * scale)


def legend() -> None:
    st.markdown(
        " ".join(badge(s) for s in ("Terlambat", "Segera", "Aman"))
        + ' <span class="mut">· nomor area berwarna sesuai PM paling mendesak di area itu</span>',
        unsafe_allow_html=True,
    )
