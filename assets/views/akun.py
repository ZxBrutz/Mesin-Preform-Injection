"""Akun sendiri: ganti password."""
import streamlit as st

from lib import db, ui

st.title("Akun saya")
ui.flash()
p = db.profile()
st.markdown(f"Nama: **{ui.esc(p['username'])}** · peran **{ui.esc(p['role'])}**")

with st.form("pw", clear_on_submit=True):
    a = st.text_input("Password baru (min. 6 karakter)", type="password")
    b = st.text_input("Ulangi password baru", type="password")
    if st.form_submit_button("Ganti password", type="primary"):
        if len(a) < 6:
            st.error("Password minimal 6 karakter.")
        elif a != b:
            st.error("Kedua password tidak sama.")
        else:
            try:
                db.change_my_password(a)
                st.session_state.flash = "Password Anda sudah diganti."
                st.rerun()
            except Exception as e:
                st.error(db.err(e))

if st.button("Keluar"):
    db.logout()
    st.rerun()
