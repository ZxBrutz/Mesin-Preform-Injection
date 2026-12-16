"""Kerusakan mesin: lapor baru dan perbarui sampai Selesai."""
from datetime import timedelta

import streamlit as st

from lib import db, forms, logic, ui

st.title("Kerusakan mesin")
ui.flash()

if db.can_write() and st.button("Lapor kerusakan baru", type="primary", width="stretch"):
    forms.cm_dialog({"machine_id": st.session_state.get("machine_choice")})

mid = ui.machine_buttons(allow_all=True)
mids = None if mid == "all" else [mid]
try:
    open_cm = db.work_orders(machine_ids=mids, open_cm_only=True)
    done = [w for w in db.work_orders(since=logic.today() - timedelta(days=30), machine_ids=mids, type_="CM")
            if w["status"] == "Selesai"]
except Exception as e:
    st.error(db.err(e))
    st.stop()

prio = {"Tinggi": 0, "Sedang": 1, "Rendah": 2}
open_cm.sort(key=lambda w: (prio.get(w.get("priority"), 1), w["work_date"]))
st.subheader(f"Belum selesai ({len(open_cm)})")
if not open_cm:
    st.success("Tidak ada kerusakan yang terbuka.")
for w in open_cm:
    age = (logic.today() - logic.to_date(w["work_date"])).days
    color = {"Tinggi": "Terlambat", "Sedang": "Segera"}.get(w.get("priority"), "Aman")
    with st.container(border=True):
        a, b = st.columns([3, 1.2], vertical_alignment="center")
        a.markdown(
            f"**{ui.esc(db.machine_name(w['machine_id']))}** · {ui.esc(db.zone_label(w.get('zone_id')))}"
            f"{' · ' + ui.esc(w['component_name']) if w.get('component_name') else ''}  \n"
            f"{ui.esc(w.get('symptom'))}  \n"
            f"{ui.badge(color, w.get('priority') or '-')} <span class='mut'>{ui.esc(w['status'])} · "
            f"{logic.fmt_date(w['work_date'])} ({age} hari) · {ui.esc(w.get('technician'))}</span>",
            unsafe_allow_html=True)
        if db.can_write() and b.button("Perbarui", key=f"upd_{w['id']}", width="stretch"):
            forms.cm_dialog(w)

st.subheader("Selesai 30 hari terakhir")
if done:
    st.dataframe([{"Tanggal": logic.fmt_date(w["work_date"]), "Selesai": logic.fmt_date(w.get("closed_date")),
                   "Mesin": db.machine_name(w["machine_id"]), "Area": db.zone_label(w.get("zone_id")),
                   "Part": w.get("component_name") or "-", "Kerusakan": w.get("symptom"), "Tindakan": w.get("action"),
                   "Sparepart": w.get("spare_part"), "Berhenti (menit)": w.get("downtime_min"),
                   "Teknisi": w.get("technician")} for w in done], hide_index=True, width="stretch")
else:
    st.caption("Belum ada kerusakan yang diselesaikan dalam 30 hari terakhir.")
