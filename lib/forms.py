"""Form operator: Kerjakan PM dan Laporan kerusakan. Nama teknisi otomatis dari akun yang login."""
from __future__ import annotations

import streamlit as st

from lib import db, logic, ui

PHOTO_TYPES = ["jpg", "jpeg", "png", "webp", "heic", "heif"]
OTHER = "__lain__"


def _preview(col, f) -> None:
    if f:
        try:
            col.image(f, width="stretch")
        except Exception:
            col.caption(f"Terpilih: {f.name}")


@st.dialog("Kerjakan PM", width="large")
def pm_dialog(row: dict) -> None:
    """row = satu baris dari view pm_schedule."""
    if row.get("done_today"):
        st.info(f"Pekerjaan ini sudah dikerjakan hari ini oleh {row.get('last_tech') or '-'}. Bisa dikerjakan lagi besok.")
        return
    st.markdown(
        f"**{ui.esc(row['item_name'])}**  \n"
        f"{ui.esc(row['machine_name'])} · {row['zone_no']}. {ui.esc(row['zone_name'])}"
        f"{' · part: ' + ui.esc(row['component_name']) if row.get('component_name') else ''} · "
        f"standar tiap **{row['interval_days']} hari**  \nTeknisi: **{ui.esc(db.my_name())}**"
    )
    today = logic.today()
    actual = st.date_input("Tanggal dikerjakan", value=today, max_value=today, format="DD/MM/YYYY")
    planned = row.get("due_date")
    v = logic.variance(actual, planned)
    nxt = logic.next_due(actual, row["interval_days"])
    st.info(f"Jadwal {logic.fmt_date(planned)} → **{logic.variance_text(v)}**  \n"
            f"PM berikutnya otomatis: **{logic.fmt_date(nxt)}**")

    checks = []
    if row.get("checklist"):
        st.markdown("**Checklist**")
        checks = [st.checkbox(c, key=f"ck_{row['item_id']}_{i}") for i, c in enumerate(row["checklist"])]

    p1, p2 = st.columns(2)
    fb = p1.file_uploader("Foto SEBELUM (wajib)", type=PHOTO_TYPES, key=f"fb_{row['item_id']}")
    fa = p2.file_uploader("Foto SESUDAH (wajib)", type=PHOTO_TYPES, key=f"fa_{row['item_id']}")
    _preview(p1, fb)
    _preview(p2, fa)

    result = st.radio("Hasil", logic.PM_RESULTS, horizontal=True)
    spare = st.text_input("Sparepart yang diganti", placeholder="wajib bila hasil Diganti") if result == "Diganti" else ""
    note = st.text_area("Catatan", placeholder="wajib bila Perlu tindak lanjut" if result == "Perlu tindak lanjut" else "opsional")
    down = st.number_input("Mesin berhenti (menit)", min_value=0, max_value=1440, step=5, value=0)

    if st.button("Simpan PM", type="primary", width="stretch"):
        er = logic.validate_pm(actual=actual, prev_last=row.get("last_done"), photo_before=fb, photo_after=fa,
                               result=result, spare_part=spare, note=note, downtime_min=down)
        if er:
            st.error(er)
            return
        try:
            with st.spinner("Mengunggah foto dan menyimpan…"):
                pb = db.upload_photo(logic.shrink_image(fb.getvalue()), row["machine_id"], "before")
                pa = db.upload_photo(logic.shrink_image(fa.getvalue()), row["machine_id"], "after")
                saved = db.insert_wo({
                    "type": "PM", "machine_id": row["machine_id"], "pm_item_id": row["item_id"],
                    "work_date": actual, "technician": db.my_name(), "result": result,
                    "checklist_done": checks, "spare_part": (spare or "").strip() or None,
                    "downtime_min": int(down), "note": note.strip() or None,
                    "photo_before": pb, "photo_after": pa,
                })
        except Exception as e:
            st.error(db.err(e))
            return
        extra = " Laporan kerusakan tindak lanjut otomatis dibuat." if result == "Perlu tindak lanjut" else ""
        st.session_state.flash = (f"PM {row['item_name']} tersimpan ({logic.variance_text(saved.get('variance_days'))}). "
                                  f"PM berikutnya: {logic.fmt_date(saved.get('next_due'))}.{extra}")
        st.rerun()


@st.dialog("Kerusakan mesin", width="large")
def cm_dialog(prefill: dict | None = None) -> None:
    """Lapor baru (prefill: machine_id, zone_id, component_id) atau perbarui (prefill berisi id)."""
    w = dict(prefill or {})
    is_new = not w.get("id")
    m = db.load_master()
    today = logic.today()

    if is_new:
        mids = [x["id"] for x in m["machines"]]
        mid = w.get("machine_id") if w.get("machine_id") in mids else mids[0]
        mid = st.selectbox("Mesin", mids, index=mids.index(mid), format_func=db.machine_name)
        zids = [z["id"] for z in m["zones"]]
        zid = st.selectbox("Area", zids, index=zids.index(w["zone_id"]) if w.get("zone_id") in zids else 0,
                           format_func=db.zone_label)
        comps = db.components(mid, zid, active_only=True)
        opts = [c["id"] for c in comps] + [OTHER]
        names = {c["id"]: c["name"] for c in comps} | {OTHER: "Lainnya / tidak ada di daftar"}
        cid = st.selectbox("Part / komponen", opts, index=opts.index(w["component_id"]) if w.get("component_id") in opts else 0,
                           format_func=lambda x: names[x])
        symptom = st.text_area("Apa yang rusak / gejalanya?")
        prio = st.radio("Prioritas", logic.PRIORITIES, index=1, horizontal=True)
        photo = st.file_uploader("Foto kerusakan (opsional)", type=PHOTO_TYPES)
        _preview(st, photo)
        if st.button("Kirim laporan", type="primary", width="stretch"):
            er = logic.validate_cm(work_date=today, symptom=symptom, status_="Open", action="", downtime_min=0)
            if er:
                st.error(er)
                return
            try:
                with st.spinner("Menyimpan…"):
                    row = {"type": "CM", "machine_id": mid, "zone_id": zid, "work_date": today,
                           "technician": db.my_name(), "component_id": None if cid == OTHER else cid,
                           "symptom": symptom.strip(), "priority": prio, "status": "Open"}
                    if photo:
                        row["photo_before"] = db.upload_photo(logic.shrink_image(photo.getvalue()), mid, "kerusakan")
                    db.insert_wo(row)
            except Exception as e:
                st.error(db.err(e))
                return
            st.session_state.flash = "Laporan kerusakan terkirim."
            st.rerun()
        return

    # ---- perbarui kerusakan yang sudah dilaporkan
    st.markdown(f"**{ui.esc(db.machine_name(w['machine_id']))}** · {ui.esc(db.zone_label(w.get('zone_id')))}"
                f"{' · ' + ui.esc(w['component_name']) if w.get('component_name') else ''}  \n"
                f"{ui.esc(w.get('symptom'))}  \n"
                f"<span class='mut'>Dilaporkan {logic.fmt_date(w['work_date'])} oleh {ui.esc(w.get('technician'))}</span>",
                unsafe_allow_html=True)
    stt = st.radio("Status", logic.CM_STATUSES, index=logic.CM_STATUSES.index(w.get("status") or "Open"), horizontal=True)
    action = st.text_area("Tindakan perbaikan", value=w.get("action") or "", placeholder="wajib saat Selesai")
    spare = st.text_input("Sparepart yang dipakai", value=w.get("spare_part") or "")
    down = st.number_input("Mesin berhenti (menit)", min_value=0, max_value=1440, step=5, value=int(w.get("downtime_min") or 0))
    if st.button("Simpan", type="primary", width="stretch"):
        er = logic.validate_cm(work_date=w["work_date"], symptom=w.get("symptom"), status_=stt, action=action, downtime_min=down)
        if er:
            st.error(er)
            return
        try:
            db.update_wo(w["id"], {"status": stt, "action": action.strip() or None,
                                   "spare_part": spare.strip() or None, "downtime_min": int(down)})
        except Exception as e:
            st.error(db.err(e))
            return
        st.session_state.flash = f"Kerusakan diperbarui: {stt}."
        st.rerun()
    if db.is_admin():
        with st.expander("Hapus laporan ini"):
            if st.checkbox("Saya yakin") and st.button("Hapus"):
                try:
                    db.delete_wo(w["id"])
                except Exception as e:
                    st.error(db.err(e))
                    return
                st.session_state.flash = "Laporan dihapus."
                st.rerun()
