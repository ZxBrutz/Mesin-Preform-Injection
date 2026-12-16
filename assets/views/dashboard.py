"""Dashboard atasan: ringkasan, peringatan, grafik."""
from datetime import timedelta

import altair as alt
import pandas as pd
import streamlit as st

from lib import db, logic, ui

st.title("Dashboard")
ui.flash()
mid = ui.machine_buttons(allow_all=True)
mids = None if mid == "all" else [mid]
t = logic.today()
period = st.segmented_control("Periode", ["7 hari", "30 hari", "Bulan ini", "90 hari"], default="30 hari") or "30 hari"
since = {"7 hari": t - timedelta(days=6), "30 hari": t - timedelta(days=29),
         "Bulan ini": t.replace(day=1), "90 hari": t - timedelta(days=89)}[period]

try:
    allsched = db.schedule()
    wos = db.work_orders(since=min(since, t - timedelta(days=63)), machine_ids=mids)
    all_open = db.work_orders(open_cm_only=True)
except Exception as e:
    st.error(db.err(e))
    st.stop()

sched = [r for r in allsched if mids is None or r["machine_id"] in mids]
open_cm = [w for w in all_open if mids is None or w["machine_id"] in mids]
per = [w for w in wos if logic.to_date(w["work_date"]) >= since]
late = [r for r in sched if r["status"] in ("Terlambat", "Hari ini")]
soon = [r for r in sched if r["status"] == "Segera"]
cm = [w for w in per if w["type"] == "CM"]
cm_done = [w for w in cm if w["status"] == "Selesai"]
pm = [w for w in per if w["type"] == "PM"]
comp = round((len(sched) - len(late)) / len(sched) * 100) if sched else None
mttr = sum(w["downtime_min"] for w in cm_done) / len(cm_done) if cm_done else None

k = st.columns(6)
k[0].metric("Kerusakan terbuka", len(open_cm))
k[1].metric("PM terlambat", len(late))
k[2].metric("PM segera", len(soon))
k[3].metric("Kepatuhan PM", f"{comp}%" if comp is not None else "-", help="Pekerjaan PM aktif yang tidak terlambat")
k[4].metric("Mesin berhenti", f"{sum(w['downtime_min'] for w in per) / 60:.1f} jam", help=period)
k[5].metric("Rata-rata perbaikan", f"{mttr / 60:.1f} jam" if mttr is not None else "-", help="MTTR kerusakan yang selesai")

st.subheader("Status per mesin")
st.dataframe([{
    "Mesin": m["name"], "Cavity": m["cavity"],
    "PM terdaftar": sum(r["machine_id"] == m["id"] for r in allsched),
    "Terlambat": sum(r["machine_id"] == m["id"] and r["status"] in ("Terlambat", "Hari ini") for r in allsched),
    "Segera": sum(r["machine_id"] == m["id"] and r["status"] == "Segera" for r in allsched),
    "Kerusakan terbuka": sum(w["machine_id"] == m["id"] for w in all_open),
} for m in db.load_master()["machines"]], hide_index=True, width="stretch")

st.subheader("Peringatan jatuh tempo")
warn = sorted(late + soon, key=lambda r: r["days_left"])
if warn:
    st.markdown("".join(
        f"<div class='card'>{ui.badge(r['status'], logic.days_left_text(r['days_left']))} "
        f"<b>{ui.esc(r['machine_name'])}</b> · {ui.esc(r['item_name'])} "
        f"<span class='mut'>· {r['zone_no']}. {ui.esc(r['zone_name'])} · jatuh tempo {logic.fmt_date(r['due_date'])}</span></div>"
        for r in warn[:20]), unsafe_allow_html=True)
else:
    st.success("Tidak ada PM yang terlambat atau mendekati jatuh tempo.")

COL = alt.Scale(domain=["Kerusakan", "PM"], range=["#c8371e", "#2f5d75"])
g1, g2 = st.columns(2)
with g1:
    by = "Mesin" if mid == "all" else "Area"
    st.subheader(f"Mesin berhenti per {by.lower()}")
    df = pd.DataFrame([{by: db.machine_name(w["machine_id"]) if by == "Mesin" else db.zone_label(w.get("zone_id")),
                        "Jenis": "PM" if w["type"] == "PM" else "Kerusakan", "Jam": (w["downtime_min"] or 0) / 60} for w in per])
    if df.empty or df["Jam"].sum() == 0:
        st.caption("Belum ada data di periode ini.")
    else:
        st.altair_chart(alt.Chart(df).mark_bar().encode(
            y=alt.Y(f"{by}:N", sort="-x", title=None), x=alt.X("sum(Jam):Q", title="Jam"),
            color=alt.Color("Jenis:N", scale=COL, legend=alt.Legend(orient="bottom", title=None))))
with g2:
    st.subheader("Ketepatan waktu PM")
    vals = [w["variance_days"] for w in pm if w.get("variance_days") is not None]
    if vals:
        order = ["Lebih awal", "Tepat waktu", "Terlambat"]
        cats = pd.DataFrame({"Kategori": [order[0] if v < 0 else order[1] if v == 0 else order[2] for v in vals]})
        st.altair_chart(alt.Chart(cats).mark_bar().encode(
            x=alt.X("count():Q", title="Jumlah PM"), y=alt.Y("Kategori:N", sort=order, title=None),
            color=alt.Color("Kategori:N", legend=None, scale=alt.Scale(domain=order, range=["#2f5d75", "#8a857e", "#c8371e"]))))
        st.caption(f"{sum(v <= 0 for v in vals)} dari {len(vals)} PM dikerjakan tepat waktu atau lebih awal.")
    else:
        st.caption("Belum ada PM di periode ini.")

st.subheader("Pekerjaan per minggu")
df = pd.DataFrame([{"Minggu": pd.Timestamp(logic.to_date(w["work_date"]) - timedelta(days=logic.to_date(w["work_date"]).weekday())),
                    "Jenis": "PM" if w["type"] == "PM" else "Kerusakan"} for w in wos])
if df.empty:
    st.caption("Belum ada pekerjaan tercatat.")
else:
    st.altair_chart(alt.Chart(df).mark_bar().encode(
        x=alt.X("yearmonthdate(Minggu):O", title="Minggu mulai", axis=alt.Axis(format="%d %b", labelAngle=0)),
        xOffset="Jenis:N", y=alt.Y("count():Q", title="Jumlah"),
        color=alt.Color("Jenis:N", scale=COL, legend=alt.Legend(orient="bottom", title=None))))
