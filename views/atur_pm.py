"""Khusus admin: isi manual daftar part dan daftar PM (pekerjaan + standar hari) per mesin & area."""
import math

import pandas as pd
import streamlit as st

from lib import db, logic, ui

if not db.is_admin():
    st.error("Halaman ini khusus admin.")
    st.stop()

st.title("Atur PM & Part")
ui.flash()
st.caption("Semua daftar diisi manual di sini. Operator hanya mengisi tanggal aktual; "
           "PM berikutnya = tanggal aktual + standar hari.")

master = db.load_master()
mid = ui.machine_buttons()
zid = st.pills("Area", [z["id"] for z in master["zones"]], format_func=db.zone_label,
               default=st.session_state.get("atur_zone", "inj"), key="atur_zone_pick") or "inj"
st.session_state.atur_zone = zid
t = logic.today()


def blank(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or (isinstance(v, str) and not v.strip())


tab_pm, tab_part, tab_copy = st.tabs(["Daftar PM", "Daftar part", "Salin ke mesin lain"])

# ================================================================ daftar part
with tab_part:
    st.markdown(f"Part/komponen di **{ui.esc(db.machine_name(mid))} · {ui.esc(db.zone_label(zid))}**. "
                "Tambah baris di bagian bawah tabel; hapus dengan mencentang baris lalu ikon tempat sampah.")
    comps = db.components(mid, zid)
    df = pd.DataFrame([{"id": c["id"], "Nama part": c["name"], "Aktif": c["active"]} for c in comps],
                      columns=["id", "Nama part", "Aktif"])
    ed = st.data_editor(df, num_rows="dynamic", hide_index=True, key=f"comp_ed_{mid}_{zid}", width="stretch",
                        column_config={"id": None,
                                       "Nama part": st.column_config.TextColumn(required=True, max_chars=80),
                                       "Aktif": st.column_config.CheckboxColumn(default=True)})
    if st.button("Simpan daftar part", type="primary", key="save_comp"):
        old = {c["id"]: c for c in comps}
        ins, upd, keep = [], [], set()
        names = [str(r["Nama part"]).strip().lower() for _, r in ed.iterrows() if not blank(r["Nama part"])]
        if len(names) != len(set(names)):
            st.error("Ada nama part yang sama dua kali.")
            st.stop()
        for _, r in ed.iterrows():
            if blank(r["Nama part"]):
                continue
            row = {"name": str(r["Nama part"]).strip(), "active": bool(r["Aktif"]) if not blank(r["Aktif"]) else True}
            if blank(r["id"]):
                ins.append(row)
            else:
                keep.add(r["id"])
                if row["name"] != old[r["id"]]["name"] or row["active"] != old[r["id"]]["active"]:
                    upd.append({"id": r["id"], **row})
        dels = [i for i in old if i not in keep]
        try:
            db.save_components(mid, zid, ins, upd, dels)
            st.session_state.flash = f"Daftar part tersimpan: {len(ins)} baru, {len(upd)} diubah, {len(dels)} dihapus."
            st.rerun()
        except Exception as e:
            st.error(db.err(e))

# ================================================================ daftar PM
with tab_pm:
    st.markdown(f"Pekerjaan PM di **{ui.esc(db.machine_name(mid))} · {ui.esc(db.zone_label(zid))}**")
    st.caption("Standar hari = jarak antar PM. Peringatan = berapa hari sebelum jatuh tempo muncul tanda kuning "
               "(kosongkan untuk otomatis). Tanggal acuan = tanggal terakhir pekerjaan itu benar-benar dilakukan. "
               "Checklist dipisah titik koma ( ; ).")
    comps = db.components(mid, zid)
    comp_name = {c["id"]: c["name"] for c in comps}
    comp_id = {c["name"]: c["id"] for c in comps}
    items = db.pm_items(mid, zid)
    sched = {r["item_id"]: r for r in db.schedule(mid, include_inactive=True)}
    df = pd.DataFrame([{
        "id": i["id"], "Pekerjaan PM": i["name"], "Part": comp_name.get(i["component_id"], ""),
        "Checklist": logic.checklist_text(i["checklist"]), "Standar (hari)": i["interval_days"],
        "Peringatan (hari)": i["warn_days"], "Tanggal acuan": logic.to_date(i["base_date"]), "Aktif": i["active"],
        "Jatuh tempo": logic.to_date(sched.get(i["id"], {}).get("due_date")),
    } for i in items], columns=["id", "Pekerjaan PM", "Part", "Checklist", "Standar (hari)", "Peringatan (hari)",
                                "Tanggal acuan", "Aktif", "Jatuh tempo"])
    ed = st.data_editor(
        df, num_rows="dynamic", hide_index=True, key=f"pm_ed_{mid}_{zid}", width="stretch",
        disabled=["Jatuh tempo"],
        column_config={
            "id": None,
            "Pekerjaan PM": st.column_config.TextColumn(required=True, max_chars=120, width="medium"),
            "Part": st.column_config.SelectboxColumn(options=[""] + list(comp_id), help="Isi daftar part dulu di tab Daftar part"),
            "Checklist": st.column_config.TextColumn(width="large", help="Contoh: Cek kebocoran; Bersihkan filter; Ganti seal"),
            "Standar (hari)": st.column_config.NumberColumn(min_value=1, max_value=1095, step=1, required=True),
            "Peringatan (hari)": st.column_config.NumberColumn(min_value=0, max_value=1094, step=1),
            "Tanggal acuan": st.column_config.DateColumn(format="DD/MM/YYYY", max_value=t, default=t),
            "Aktif": st.column_config.CheckboxColumn(default=True),
            "Jatuh tempo": st.column_config.DateColumn(format="DD/MM/YYYY", help="Dihitung ulang setelah disimpan"),
        })
    if st.button("Simpan daftar PM", type="primary", key="save_pm"):
        old = {i["id"]: i for i in items}
        ins, upd, keep, errors = [], [], set(), []
        for n, (_, r) in enumerate(ed.iterrows()):
            if all(blank(r[c]) for c in ("Pekerjaan PM", "Standar (hari)")):
                continue
            base = r["Tanggal acuan"] if not blank(r["Tanggal acuan"]) else t
            er = logic.validate_item(r["Pekerjaan PM"], r["Standar (hari)"], None if blank(r["Peringatan (hari)"]) else r["Peringatan (hari)"], base)
            if er:
                errors.append(er)
                continue
            interval = int(r["Standar (hari)"])
            row = {"name": str(r["Pekerjaan PM"]).strip(),
                   "component_id": comp_id.get(r["Part"]) if not blank(r["Part"]) else None,
                   "checklist": logic.parse_checklist(r["Checklist"]),
                   "interval_days": interval,
                   "warn_days": logic.default_warn(interval) if blank(r["Peringatan (hari)"]) else int(r["Peringatan (hari)"]),
                   "base_date": logic.to_date(base),
                   "active": bool(r["Aktif"]) if not blank(r["Aktif"]) else True,
                   "sort": n}
            if blank(r["id"]):
                ins.append(row)
            else:
                keep.add(r["id"])
                upd.append({"id": r["id"], **row})
        if errors:
            st.error(errors[0])
        else:
            dels = [i for i in old if i not in keep]
            try:
                db.save_pm_items(mid, zid, ins, upd, dels)
                st.session_state.flash = (f"Daftar PM tersimpan: {len(ins)} baru, {len(upd)} diperbarui, {len(dels)} dihapus. "
                                          "Jatuh tempo dihitung ulang.")
                st.rerun()
            except Exception as e:
                st.error(db.err(e))
    st.caption("Menghapus pekerjaan tidak menghapus riwayatnya. Untuk berhenti menjadwalkan sementara, hilangkan centang Aktif.")

# ================================================================ salin
with tab_copy:
    st.markdown(f"Salin daftar part dan daftar PM dari **{ui.esc(db.machine_name(mid))}** ke mesin lain. "
                "Pekerjaan dengan nama sama di mesin tujuan akan diperbarui; yang belum ada ditambahkan. "
                "Tanggal acuan mesin tujuan tidak diubah (pekerjaan baru memakai hari ini).")
    others = [m["id"] for m in master["machines"] if m["id"] != mid]
    to = st.multiselect("Salin ke", others, format_func=db.machine_name)
    scope = st.radio("Area yang disalin", ["Hanya area ini", "Semua area"], horizontal=True)
    sure = st.checkbox("Saya mengerti daftar di mesin tujuan akan diperbarui")
    if st.button("Salin sekarang", disabled=not (to and sure)):
        zones = [zid] if scope == "Hanya area ini" else [z["id"] for z in master["zones"]]
        try:
            with st.spinner("Menyalin…"):
                total = [db.copy_setup(mid, d, zones) for d in to]
            st.session_state.flash = (f"Disalin ke {', '.join(db.machine_name(d) for d in to)}: "
                                      f"{sum(x[0] for x in total)} part, {sum(x[1] for x in total)} pekerjaan PM.")
            st.rerun()
        except Exception as e:
            st.error(db.err(e))
