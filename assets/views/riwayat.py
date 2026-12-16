"""Riwayat pekerjaan: filter, unduh Excel, foto sebelum-sesudah."""
import io
from datetime import timedelta

import pandas as pd
import streamlit as st

from lib import db, logic, ui

st.title("Riwayat")
ui.flash()
t = logic.today()
mid = ui.machine_buttons(allow_all=True)
c1, c2 = st.columns([2, 1])
rng = c1.date_input("Tanggal", value=(t - timedelta(days=29), t), max_value=t, format="DD/MM/YYYY")
jenis = c2.selectbox("Jenis", ["Semua", "PM", "Kerusakan"])
if isinstance(rng, (list, tuple)):
    since, until = rng[0], (rng[1] if len(rng) > 1 else rng[0])
else:
    since = until = rng

try:
    rows = db.work_orders(since=since, until=until, machine_ids=None if mid == "all" else [mid],
                          type_={"PM": "PM", "Kerusakan": "CM"}.get(jenis))
except Exception as e:
    st.error(db.err(e))
    st.stop()

table = [{
    "Tanggal": logic.to_date(w["work_date"]),
    "Mesin": db.machine_name(w["machine_id"]),
    "Jenis": "PM" if w["type"] == "PM" else "Kerusakan",
    "Area": db.zone_label(w.get("zone_id")),
    "Pekerjaan / kerusakan": w.get("item_name") if w["type"] == "PM" else w.get("symptom"),
    "Part": w.get("component_name"),
    "Hasil / tindakan": w.get("result") if w["type"] == "PM" else w.get("action"),
    "Sparepart": w.get("spare_part"),
    "Teknisi": w.get("technician"),
    "Status": w["status"],
    "Ketepatan": logic.variance_text(w.get("variance_days")) if w["type"] == "PM" else "",
    "PM berikutnya": logic.to_date(w.get("next_due")),
    "Berhenti (menit)": w.get("downtime_min"),
    "Catatan": w.get("note"),
} for w in rows]
df = pd.DataFrame(table)
if df.empty:
    st.info("Tidak ada catatan pada filter ini.")
    st.stop()

st.caption(f"{len(df)} catatan")
st.dataframe(df, hide_index=True, width="stretch", column_config={
    "Tanggal": st.column_config.DateColumn(format="DD/MM/YYYY"),
    "PM berikutnya": st.column_config.DateColumn(format="DD/MM/YYYY")})
if db.is_admin():  # hanya admin yang boleh mengunduh
    xls = io.BytesIO()
    with pd.ExcelWriter(xls, engine="openpyxl") as x:
        df.to_excel(x, index=False, sheet_name="Riwayat")
    st.download_button("Unduh Excel", xls.getvalue(), f"riwayat_maintenance_{since}_{until}.xlsx", width="stretch")

st.subheader("Foto sebelum dan sesudah")
pms = [w for w in rows if w["type"] == "PM" and w.get("photo_before")]
if not pms:
    st.caption("Tidak ada PM dengan foto pada filter ini.")
else:
    k = st.selectbox("Pilih pekerjaan PM", range(len(pms)), format_func=lambda i: (
        f"{logic.fmt_date(pms[i]['work_date'])} · {db.machine_name(pms[i]['machine_id'])} · "
        f"{pms[i].get('item_name')} · {pms[i].get('technician')}"))
    w = pms[k]
    st.markdown(f"{logic.variance_text(w.get('variance_days'))} · hasil **{ui.esc(w.get('result'))}** · "
                f"PM berikutnya {logic.fmt_date(w.get('next_due'))}")
    a, b = st.columns(2)
    for col, key, label in ((a, "photo_before", "Sebelum"), (b, "photo_after", "Sesudah")):
        try:
            url = db.photo_url(w.get(key))
        except Exception as e:
            url = None
            col.warning(db.err(e))
        if url:
            col.image(url, caption=label, width="stretch")
        else:
            col.info(f"{label}: data contoh, tidak ada file foto.")
    if db.is_admin():
        with st.expander("Hapus catatan PM ini"):
            st.caption("Jadwal pekerjaan ini akan dihitung ulang dari PM sebelumnya atau tanggal acuan.")
            if st.checkbox("Saya yakin") and st.button("Hapus"):
                try:
                    db.delete_wo(w["id"])
                    st.session_state.flash = "Catatan PM dihapus."
                    st.rerun()
                except Exception as e:
                    st.error(db.err(e))
