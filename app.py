"""PM Mesin Injection v2 — login dengan nama + password.

Jalankan:  streamlit run app.py
"""
import streamlit as st

from lib import db, ui

st.set_page_config(page_title="PM Mesin Injection", page_icon=":material/build:", layout="wide")
ui.inject_css()

try:
    has_secrets = "supabase" in st.secrets
except Exception:
    has_secrets = False
if not has_secrets:
    st.error("Kunci Supabase belum diisi di Secrets. Lihat panduan langkah 5.")
    st.stop()


def operator_login() -> None:
    try:
        db.operator_signin()
        names = db.operator_names()
    except Exception as e:
        st.error(db.err(e))
        return
    if not names:
        st.info("Daftar nama operator masih kosong. Admin mengisinya di menu Pengguna.")
        return
    st.markdown("**Ketuk nama Anda**")
    cols = st.columns(2)
    for i, n in enumerate(names):
        if cols[i % 2].button(n["name"], key=f"op_{n['id']}", width="stretch", type="primary"):
            db.start_operator(n["name"])
            st.rerun()


def admin_login() -> None:
    try:
        names = db.login_names()
    except Exception as e:
        st.error(db.err(e))
        return
    if not names:
        st.warning("Belum ada admin aktif. Jalankan 02_jadikan_admin.sql dulu.")
        return
    with st.form("login"):
        name = st.selectbox("Nama admin", names, index=None, placeholder="Pilih nama")
        pw = st.text_input("Password", type="password")
        ok = st.form_submit_button("Masuk", type="primary", width="stretch")
    if ok:
        if not name:
            st.error("Pilih nama dulu.")
        else:
            try:
                db.login(name, pw)
                st.rerun()
            except Exception as e:
                st.error(db.err(e))
    st.caption("Lupa password? Minta admin lain mengatur ulang di menu Pengguna.")


def login_page() -> None:
    st.title("PM Mesin Injection")
    mode = st.segmented_control("Masuk sebagai", ["Operator", "Admin"], default="Operator", key="login_mode") or "Operator"
    if mode == "Operator":
        operator_login()
    else:
        admin_login()


if not db.profile():
    login_page()
    st.stop()

role = db.role()
if role != "admin":
    # sembunyikan tombol unduh/salin bawaan tabel untuk selain admin
    st.markdown("<style>[data-testid='stElementToolbar']{display:none!important}</style>", unsafe_allow_html=True)
P = {
    "mesin": st.Page("views/mesin.py", title="Mesin", icon=":material/precision_manufacturing:", default=True),
    "rusak": st.Page("views/kerusakan.py", title="Kerusakan", icon=":material/build:"),
    "riwayat": st.Page("views/riwayat.py", title="Riwayat", icon=":material/history:"),
    "dash": st.Page("views/dashboard.py", title="Dashboard", icon=":material/monitoring:"),
    "atur": st.Page("views/atur_pm.py", title="Atur PM & Part", icon=":material/tune:"),
    "user": st.Page("views/pengguna.py", title="Pengguna", icon=":material/group:"),
    "akun": st.Page("views/akun.py", title="Akun saya", icon=":material/person:"),
}
if role == "admin":
    nav = {"Lapangan": [P["mesin"], P["rusak"], P["riwayat"]],
           "Atasan": [P["dash"], P["atur"], P["user"]], "": [P["akun"]]}
elif role == "operator":
    nav = [P["mesin"], P["rusak"], P["riwayat"]]
else:
    nav = [P["mesin"], P["dash"], P["riwayat"], P["akun"]]

with st.sidebar:
    st.markdown(f"Masuk sebagai **{ui.esc(db.my_name())}** ({role})")
    if st.button("Ganti nama / keluar" if db.is_shared_operator() else "Keluar", width="stretch"):
        db.logout()
        st.rerun()

st.navigation(nav, position="top").run()
