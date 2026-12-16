"""Khusus admin: daftar nama operator (tanpa password) dan akun admin/viewer (dengan password)."""
import math

import pandas as pd
import streamlit as st

from lib import db, ui

if not db.is_admin():
    st.error("Halaman ini khusus admin.")
    st.stop()

st.title("Pengguna")
ui.flash()

tab_op, tab_acc = st.tabs(["Nama operator", "Akun admin"])

# ================================================================ nama operator (tanpa password)
with tab_op:
    st.markdown("Operator **tidak perlu password**. Saat membuka aplikasi mereka cukup mengetuk namanya. "
                "Setiap PM dan laporan kerusakan tercatat atas nama yang dipilih.")
    st.caption("Tambah nama di baris kosong paling bawah. Hilangkan centang Aktif untuk operator yang sudah tidak bekerja "
               "(riwayatnya tetap ada).")
    try:
        ops = db.operator_names(active_only=False)
    except Exception as e:
        st.error(db.err(e))
        st.stop()
    df = pd.DataFrame([{"id": o["id"], "Nama operator": o["name"], "Aktif": o["active"]} for o in ops],
                      columns=["id", "Nama operator", "Aktif"])
    ed = st.data_editor(df, num_rows="dynamic", hide_index=True, key="op_editor", width="stretch",
                        column_config={"id": None,
                                       "Nama operator": st.column_config.TextColumn(required=True, max_chars=40),
                                       "Aktif": st.column_config.CheckboxColumn(default=True)})
    if st.button("Simpan nama operator", type="primary"):
        blank = lambda v: v is None or (isinstance(v, float) and math.isnan(v)) or (isinstance(v, str) and not v.strip())
        old = {o["id"]: o for o in ops}
        ins, upd, keep = [], [], set()
        names = [str(r["Nama operator"]).strip().lower() for _, r in ed.iterrows() if not blank(r["Nama operator"])]
        if len(names) != len(set(names)):
            st.error("Ada nama operator yang sama dua kali.")
        else:
            for _, r in ed.iterrows():
                if blank(r["Nama operator"]):
                    continue
                row = {"name": str(r["Nama operator"]).strip(), "active": True if blank(r["Aktif"]) else bool(r["Aktif"])}
                if blank(r["id"]):
                    ins.append(row)
                else:
                    keep.add(r["id"])
                    if row["name"] != old[r["id"]]["name"] or row["active"] != old[r["id"]]["active"]:
                        upd.append({"id": r["id"], **row})
            dels = [i for i in old if i not in keep]
            try:
                db.save_operator_names(ins, upd, dels)
                st.session_state.flash = f"Nama operator tersimpan: {len(ins)} baru, {len(upd)} diubah, {len(dels)} dihapus."
                st.rerun()
            except Exception as e:
                st.error(db.err(e))

# ================================================================ akun admin / viewer (dengan password)
with tab_acc:
    ROLES = ["admin", "viewer"]
    ROLE_TXT = {"admin": "Admin: atur PM, part, pengguna, unduh Excel", "viewer": "Viewer: hanya melihat"}
    with st.form("add_user", clear_on_submit=True):
        st.markdown("**Tambah akun admin / viewer** (login dengan password)")
        c1, c2 = st.columns(2)
        name = c1.text_input("Nama", max_chars=40)
        pw = c2.text_input("Password (min. 6 karakter)", type="password")
        role = st.radio("Peran", ROLES, format_func=lambda r: ROLE_TXT[r], horizontal=True)
        if st.form_submit_button("Tambah", type="primary"):
            if not name.strip():
                st.error("Isi nama.")
            elif len(pw) < 6:
                st.error("Password minimal 6 karakter.")
            else:
                try:
                    with st.spinner("Membuat akun…"):
                        db.create_user(name.strip(), pw, role)
                    st.session_state.flash = f"{name.strip()} ditambahkan sebagai {role}."
                    st.rerun()
                except Exception as e:
                    st.error(db.err(e))

    try:
        users = db.users()
    except Exception as e:
        st.error(db.err(e))
        st.stop()
    st.dataframe([{"Nama": u["username"], "Peran": "belum aktif" if u["role"] == "pending" else u["role"],
                   "Status": "Aktif" if u["active"] else "Nonaktif"} for u in users], hide_index=True, width="stretch")
    if any(u["role"] in ("pending", "operator") for u in users):
        st.warning("Ada akun lama/belum aktif. Ubah perannya menjadi admin atau viewer, atau hapus bila tidak dipakai.")

    i = st.selectbox("Pilih akun", range(len(users)), format_func=lambda i: users[i]["username"])
    u = users[i]
    me = u["id"] == (db.profile() or {}).get("id")
    c1, c2 = st.columns(2)
    new_name = c1.text_input("Nama", value=u["username"], key=f"nm_{u['id']}")
    new_role = c2.selectbox("Peran", ROLES, index=ROLES.index(u["role"]) if u["role"] in ROLES else 0,
                            format_func=lambda r: ROLE_TXT[r], key=f"rl_{u['id']}")
    active = st.toggle("Aktif (boleh login)", value=bool(u["active"]), key=f"ac_{u['id']}", disabled=me)
    if st.button("Simpan perubahan akun", type="primary"):
        try:
            db.set_user(u["id"], new_name.strip(), new_role, active)
            if me:
                st.session_state.profile.update({"username": new_name.strip(), "role": new_role})
            st.session_state.flash = f"{new_name.strip()} diperbarui."
            st.rerun()
        except Exception as e:
            st.error(db.err(e))
    with st.expander("Atur ulang password"):
        npw = st.text_input("Password baru", type="password", key=f"pw_{u['id']}")
        if st.button("Ganti password"):
            if len(npw) < 6:
                st.error("Password minimal 6 karakter.")
            else:
                try:
                    db.set_password(u["id"], npw)
                    st.success(f"Password {u['username']} sudah diganti.")
                except Exception as e:
                    st.error(db.err(e))
    if not me:
        with st.expander("Hapus akun"):
            if st.checkbox(f"Saya yakin menghapus {u['username']}", key=f"del_{u['id']}") and st.button("Hapus"):
                try:
                    db.delete_user(u["id"])
                    st.session_state.flash = f"{u['username']} dihapus."
                    st.rerun()
                except Exception as e:
                    st.error(db.err(e))
