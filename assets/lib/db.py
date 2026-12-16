"""Semua akses ke Supabase ada di sini. Halaman tidak memanggil Supabase langsung."""
from __future__ import annotations

import uuid
from datetime import date

import streamlit as st
from supabase import Client, create_client

BUCKET = "pm-photos"
LOGIN_DOMAIN = "pm.example.com"   # email tersembunyi untuk akun baru; tidak pernah dikirimi email


# ================================================================ koneksi
def _cfg():
    c = st.secrets["supabase"]
    return c["url"], c["key"]


def client() -> Client:
    """Satu client per sesi browser, supaya login tiap orang terpisah."""
    if "sb" not in st.session_state:
        st.session_state.sb = create_client(*_cfg())
    return st.session_state.sb


def err(e: Exception) -> str:
    """Pesan error Supabase yang bisa dibaca operator."""
    msg = getattr(e, "message", None) or (e.args[0] if e.args else str(e))
    if isinstance(msg, dict):
        msg = msg.get("message") or str(msg)
    msg = str(msg)
    if "row-level security" in msg:
        return "Akun Anda tidak punya izin untuk tindakan ini."
    if "Invalid login credentials" in msg:
        return "Nama atau password salah."
    if "JWT expired" in msg:
        return "Sesi berakhir. Silakan keluar lalu masuk lagi."
    if "Signups not allowed" in msg or "signup" in msg.lower() and "disabled" in msg.lower():
        return "Pembuatan akun ditolak Supabase. Aktifkan 'Allow new users to sign up' (lihat panduan langkah 3)."
    if "rate limit" in msg.lower():
        return "Supabase membatasi pembuatan akun. Matikan 'Confirm email' (panduan langkah 3), lalu coba lagi."
    return msg


def _iso(row: dict) -> dict:
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in row.items()}


# ================================================================ login (nama + password)
def login_names() -> list[str]:
    """Nama yang bisa dipilih di layar login."""
    rows = client().rpc("login_names").execute().data or []
    return [r["username"] for r in rows]


def login(username: str, password: str) -> None:
    sb = client()
    email = sb.rpc("login_email", {"p_username": username}).execute().data
    if not email:
        raise RuntimeError("Nama tidak terdaftar atau belum diaktifkan admin.")
    res = sb.auth.sign_in_with_password({"email": email, "password": password})
    prof = sb.table("profiles").select("*").eq("id", res.user.id).single().execute().data
    if not prof or not prof["active"] or prof["role"] == "pending":
        sb.auth.sign_out()
        raise RuntimeError("Akun belum diaktifkan admin.")
    st.session_state.profile = prof
    load_master(force=True)


def logout() -> None:
    try:
        client().auth.sign_out()
    except Exception:
        pass
    for k in list(st.session_state.keys()):
        del st.session_state[k]


# ================================================================ operator tanpa password
def operator_signin() -> None:
    """Masuk diam-diam dengan akun operator bersama (dari Secrets) supaya bisa membaca daftar nama."""
    if st.session_state.get("shared_signed"):
        return
    op = st.secrets.get("operator", {})
    if not op.get("password"):
        raise RuntimeError("Password akun lapangan belum diisi di Secrets Streamlit (bagian [operator]).")
    res = client().auth.sign_in_with_password(
        {"email": op.get("email", "lapangan@pm.example.com"), "password": op["password"]})
    st.session_state.shared_signed = True
    st.session_state.shared_id = res.user.id


def operator_names(active_only: bool = True) -> list[dict]:
    q = client().table("operator_names").select("*")
    if active_only:
        q = q.eq("active", True)
    return sorted(q.execute().data or [], key=lambda r: r["name"].lower())


def start_operator(name: str) -> None:
    st.session_state.profile = {"id": st.session_state.get("shared_id"), "username": name,
                                "role": "operator", "active": True, "shared": True}
    load_master(force=True)


def is_shared_operator() -> bool:
    return bool((profile() or {}).get("shared"))


def save_operator_names(inserts: list[str], updates: list[dict], deletes: list[str]) -> None:
    t = client().table("operator_names")
    for d in deletes:
        t.delete().eq("id", d).execute()
    for u in updates:
        t.update({"name": u["name"], "active": u["active"]}).eq("id", u["id"]).execute()
    if inserts:
        t.insert([{"name": n["name"], "active": n["active"]} for n in inserts]).execute()


def profile() -> dict | None:
    return st.session_state.get("profile")


def role() -> str:
    p = profile()
    return p["role"] if p else ""


def my_name() -> str:
    p = profile()
    return p["username"] if p else ""


def is_admin() -> bool:
    return role() == "admin"


def can_write() -> bool:
    return role() in ("admin", "operator")


def change_my_password(new_password: str) -> None:
    client().auth.update_user({"password": new_password})


# ================================================================ pengguna (admin)
def users() -> list[dict]:
    """Akun dengan password (admin & viewer). Akun operator bersama disembunyikan."""
    rows = [r for r in (client().table("profiles").select("*").execute().data or [])
            if r["login_email"] != "lapangan@pm.example.com"]
    order = {"admin": 0, "operator": 1, "viewer": 2, "pending": 3}
    return sorted(rows, key=lambda r: (order.get(r["role"], 9), r["username"].lower()))


def create_user(username: str, password: str, role_: str) -> None:
    """Buat akun dengan nama saja. Email dibuat otomatis dan tidak dipakai pengguna."""
    sb = client()
    if sb.rpc("username_taken", {"p_username": username}).execute().data:
        raise RuntimeError(f'Nama "{username}" sudah dipakai.')
    temp = create_client(*_cfg())  # client terpisah supaya sesi admin tidak tertukar
    email = f"u{uuid.uuid4().hex[:10]}@{LOGIN_DOMAIN}"
    res = temp.auth.sign_up({"email": email, "password": password, "options": {"data": {"username": username}}})
    try:
        temp.auth.sign_out()
    except Exception:
        pass
    if not res.user:
        raise RuntimeError("Akun gagal dibuat.")
    sb.rpc("admin_set_user", {"p_id": res.user.id, "p_username": username, "p_role": role_, "p_active": True}).execute()


def set_user(user_id: str, username: str, role_: str, active: bool) -> None:
    client().rpc("admin_set_user", {"p_id": user_id, "p_username": username, "p_role": role_, "p_active": active}).execute()


def set_password(user_id: str, password: str) -> None:
    client().rpc("admin_set_password", {"p_id": user_id, "p_password": password}).execute()


def delete_user(user_id: str) -> None:
    client().rpc("admin_delete_user", {"p_id": user_id}).execute()


# ================================================================ master: mesin & area
def load_master(force: bool = False) -> dict:
    if force or "master" not in st.session_state:
        sb = client()
        machines = sb.table("machines").select("*").order("sort").execute().data
        zones = sb.table("zones").select("*").order("no").execute().data
        st.session_state.master = {
            "machines": machines, "zones": zones,
            "machine": {m["id"]: m for m in machines}, "zone": {z["id"]: z for z in zones},
        }
    return st.session_state.master


def machine_name(mid: str | None) -> str:
    m = load_master()["machine"].get(mid or "")
    return m["name"] if m else (mid or "-")


def zone_label(zid: str | None) -> str:
    z = load_master()["zone"].get(zid or "")
    return f"{z['no']}. {z['name']}" if z else "-"


# ================================================================ daftar part (admin isi manual)
def components(machine_id: str, zone_id: str | None = None, active_only: bool = False) -> list[dict]:
    q = client().table("components").select("*").eq("machine_id", machine_id)
    if zone_id:
        q = q.eq("zone_id", zone_id)
    if active_only:
        q = q.eq("active", True)
    return sorted(q.execute().data or [], key=lambda r: (r["zone_id"], r["name"].lower()))


def save_components(machine_id: str, zone_id: str, inserts: list[dict], updates: list[dict], deletes: list[str]) -> None:
    t = client().table("components")
    for d in deletes:
        t.delete().eq("id", d).execute()
    for u in updates:
        t.update({"name": u["name"], "active": u["active"]}).eq("id", u["id"]).execute()
    if inserts:
        t.insert([{"machine_id": machine_id, "zone_id": zone_id, "name": i["name"], "active": i["active"]} for i in inserts]).execute()


# ================================================================ daftar PM (admin isi manual)
def pm_items(machine_id: str, zone_id: str | None = None) -> list[dict]:
    q = client().table("pm_items").select("*").eq("machine_id", machine_id)
    if zone_id:
        q = q.eq("zone_id", zone_id)
    return sorted(q.execute().data or [], key=lambda r: (r["zone_id"], r["sort"], r["name"].lower()))


def save_pm_items(machine_id: str, zone_id: str, inserts: list[dict], updates: list[dict], deletes: list[str]) -> None:
    t = client().table("pm_items")
    for d in deletes:
        t.delete().eq("id", d).execute()
    for u in updates:
        uid_ = u.pop("id")
        t.update(_iso(u)).eq("id", uid_).execute()
    if inserts:
        t.insert([_iso({**i, "machine_id": machine_id, "zone_id": zone_id}) for i in inserts]).execute()


def copy_setup(src: str, dst: str, zone_ids: list[str]) -> tuple[int, int]:
    """Salin daftar part dan daftar PM dari mesin src ke dst (per area). Nama sama = diperbarui."""
    sb = client()
    n_comp = n_pm = 0
    for zid in zone_ids:
        src_c = components(src, zid)
        dst_c = {c["name"].lower(): c for c in components(dst, zid)}
        for c in src_c:
            if c["name"].lower() in dst_c:
                sb.table("components").update({"active": c["active"]}).eq("id", dst_c[c["name"].lower()]["id"]).execute()
            else:
                sb.table("components").insert({"machine_id": dst, "zone_id": zid, "name": c["name"], "active": c["active"]}).execute()
            n_comp += 1
        name_by_src = {c["id"]: c["name"].lower() for c in src_c}
        dst_c = {c["name"].lower(): c["id"] for c in components(dst, zid)}
        dst_i = {i["name"].lower(): i for i in pm_items(dst, zid)}
        for i in pm_items(src, zid):
            data = {"name": i["name"], "checklist": i["checklist"], "interval_days": i["interval_days"],
                    "warn_days": i["warn_days"], "active": i["active"], "sort": i["sort"],
                    "component_id": dst_c.get(name_by_src.get(i["component_id"], ""), None)}
            if i["name"].lower() in dst_i:
                sb.table("pm_items").update(data).eq("id", dst_i[i["name"].lower()]["id"]).execute()
            else:
                sb.table("pm_items").insert({**data, "machine_id": dst, "zone_id": zid}).execute()
            n_pm += 1
    return n_comp, n_pm


# ================================================================ jadwal
def schedule(machine_id: str | None = None, include_inactive: bool = False) -> list[dict]:
    q = client().table("pm_schedule").select("*")
    if machine_id:
        q = q.eq("machine_id", machine_id)
    if not include_inactive:
        q = q.eq("active", True)
    rows = q.execute().data or []
    rows.sort(key=lambda r: (r["machine_sort"], r["zone_no"], r["sort"], r["item_name"].lower()))
    return rows


# ================================================================ work order
def work_orders(since: date | None = None, until: date | None = None, machine_ids=None,
                type_: str | None = None, open_cm_only: bool = False, limit: int = 3000) -> list[dict]:
    q = client().table("work_orders").select("*")
    if since:
        q = q.gte("work_date", since.isoformat())
    if until:
        q = q.lte("work_date", until.isoformat())
    if machine_ids:
        q = q.in_("machine_id", list(machine_ids))
    if type_:
        q = q.eq("type", type_)
    if open_cm_only:
        q = q.eq("type", "CM").neq("status", "Selesai")
    return q.order("work_date", desc=True).order("created_at", desc=True).limit(limit).execute().data or []


def insert_wo(row: dict) -> dict:
    res = client().table("work_orders").insert(_iso(row)).execute()
    return res.data[0] if res.data else {}


def update_wo(wo_id: str, row: dict) -> dict:
    res = client().table("work_orders").update(_iso(row)).eq("id", wo_id).execute()
    if not res.data:
        raise RuntimeError("Akun Anda tidak punya izin untuk mengubah catatan ini.")
    return res.data[0]


def delete_wo(wo_id: str) -> None:
    res = client().table("work_orders").delete().eq("id", wo_id).execute()
    if not res.data:
        raise RuntimeError("Hanya admin yang bisa menghapus catatan.")


# ================================================================ foto
def upload_photo(data: bytes, machine_id: str, kind: str) -> str:
    path = f"{machine_id}/{date.today():%Y%m}/{uuid.uuid4().hex}_{kind}.jpg"
    client().storage.from_(BUCKET).upload(path, data, {"content-type": "image/jpeg", "upsert": "false"})
    return path


def photo_url(path: str | None) -> str | None:
    """Link sementara (1 jam) karena tempat foto bersifat privat."""
    if not path or path.startswith("contoh/"):
        return None
    cache = st.session_state.setdefault("photo_urls", {})
    if path not in cache:
        res = client().storage.from_(BUCKET).create_signed_url(path, 3600)
        cache[path] = res.get("signedURL") or res.get("signedUrl")
    return cache[path]
