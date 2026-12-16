"""Halaman utama operator: pilih mesin -> ketuk gambar -> kerjakan PM / lapor kerusakan."""
import streamlit as st

from lib import db, forms, logic, ui

ui.flash()
if db.is_shared_operator():
    a, b = st.columns([3, 1], vertical_alignment="center")
    a.markdown(f"Operator: **{ui.esc(db.my_name())}**")
    if b.button("Bukan saya", width="stretch"):
        db.logout()
        st.session_state.login_mode = "op"   # langsung ke daftar nama operator
        st.rerun()

try:
    all_rows = db.schedule()
except Exception as e:
    st.error(db.err(e))
    st.stop()

counts = {}
for r in all_rows:
    late, soon = counts.get(r["machine_id"], (0, 0))
    counts[r["machine_id"]] = (late + (r["status"] in ("Terlambat", "Hari ini")), soon + (r["status"] == "Segera"))

st.markdown("##### 1. Pilih mesin")
mid = ui.machine_buttons(counts)
rows = [r for r in all_rows if r["machine_id"] == mid]
master = db.load_master()

late = [r for r in rows if r["status"] in ("Terlambat", "Hari ini")]
soon = [r for r in rows if r["status"] == "Segera"]
if late:
    st.error(f"**{len(late)} PM terlambat / hari ini** di {db.machine_name(mid)}")
if soon:
    st.warning(f"**{len(soon)} PM mendekati jatuh tempo** di {db.machine_name(mid)}")
if not rows:
    st.info("Daftar PM mesin ini belum diisi admin." + (" Isi lewat menu **Atur PM & Part**." if db.is_admin() else ""))

# ---------------- gambar mesin yang bisa diketuk
st.markdown("##### 2. Ketuk bagian mesin")
zone_status = {z["id"]: logic.worst([r["status"] for r in rows if r["zone_id"] == z["id"]]) for z in master["zones"]}
sel = st.session_state.get("zone_choice")
clicked = ui.machine_image(mid, zone_status, sel)
if clicked and clicked != sel:
    st.session_state.zone_choice = clicked
    st.rerun()
ui.legend()

# cadangan bila gambar sulit diketuk: tombol area
zids = ["all"] + [z["id"] for z in master["zones"]]
pick = st.pills("Atau pilih area", zids, format_func=lambda z: "Yang perlu dikerjakan" if z == "all" else db.zone_label(z),
                default=sel or "all", key=f"zone_pills_{mid}_{sel}") or "all"
if (None if pick == "all" else pick) != sel:
    st.session_state.zone_choice = None if pick == "all" else pick
    st.rerun()


def pm_card(r: dict, key: str) -> None:
    with st.container(border=True):
        a, b = st.columns([3, 1.2], vertical_alignment="center")
        sub = f"{r['zone_no']}. {ui.esc(r['zone_name'])}" if sel is None else ""
        if r.get("component_name"):
            sub += (" · " if sub else "") + f"part: {ui.esc(r['component_name'])}"
        a.markdown(f"**{ui.esc(r['item_name'])}**  \n"
                   f"{ui.badge(r['status'], logic.days_left_text(r['days_left']))} "
                   f"<span class='mut'>jatuh tempo {logic.fmt_date(r['due_date'])} · tiap {r['interval_days']} hari"
                   f"{' · ' + sub if sub else ''}</span>", unsafe_allow_html=True)
        if r.get("checklist"):
            with a.expander("Checklist"):
                for c in r["checklist"]:
                    st.markdown(f"- {ui.esc(c)}")
        if r.get("done_today"):
            # sudah dikerjakan hari ini: tombol baru muncul lagi besok
            b.markdown(f"<div style='text-align:center'>{ui.badge('Aman', 'Selesai hari ini')}"
                       f"<div class='mut'>oleh {ui.esc(r.get('last_tech'))}</div></div>", unsafe_allow_html=True)
        elif db.can_write() and b.button("Kerjakan", key=key, width="stretch",
                                         type="primary" if r["status"] in logic.NEEDS_WORK else "secondary"):
            forms.pm_dialog(r)


# ---------------- isi area yang dipilih
st.markdown("##### 3. Kerjakan")
if sel is None:
    todo = sorted([r for r in rows if r["status"] in logic.NEEDS_WORK], key=lambda r: r["days_left"])
    st.markdown(f"**PM yang perlu dikerjakan di {ui.esc(db.machine_name(mid))}**")
    if not todo and rows:
        st.success("Tidak ada PM yang terlambat atau mendekati jatuh tempo. Ketuk gambar untuk melihat semua PM per area.")
    for r in todo:
        pm_card(r, f"do_all_{r['item_id']}")
else:
    z = master["zone"][sel]
    st.markdown(f"**{z['no']}. {ui.esc(z['name'])}**  \n<span class='mut'>{ui.esc(z.get('description'))}</span>",
                unsafe_allow_html=True)
    zrows = sorted([r for r in rows if r["zone_id"] == sel], key=lambda r: r["days_left"])
    if not zrows:
        st.caption("Belum ada daftar PM di area ini.")
    for r in zrows:
        pm_card(r, f"do_zone_{r['item_id']}")

    st.markdown("**Part di area ini**")
    comps = db.components(mid, sel, active_only=True)
    if not comps:
        st.caption("Belum ada daftar part di area ini.")
    for c in comps:
        a, b = st.columns([3, 1.2], vertical_alignment="center")
        a.markdown(ui.esc(c["name"]))
        if db.can_write() and b.button("Lapor rusak", key=f"rep_{c['id']}", width="stretch"):
            forms.cm_dialog({"machine_id": mid, "zone_id": sel, "component_id": c["id"]})
    if db.can_write() and st.button("Lapor kerusakan lain di area ini", width="stretch"):
        forms.cm_dialog({"machine_id": mid, "zone_id": sel})
