# Monitoring Mesin Injection Preform — Hokkan Deltapack

Aplikasi preventive maintenance (PM) dan laporan kerusakan untuk 3 mesin injection:
**HY300EcoSys (72 cavity), HY400Epioneer (128 cavity), HY400Epioneer New (128 cavity).**

**Yang baru di versi 2**
- **Operator tanpa password**: buka aplikasi → **Operator** → ketuk nama. Semua pekerjaan tercatat atas nama itu.
- **Admin login dengan nama + password**. Hanya admin yang bisa **unduh Excel**.
- **Admin mengisi sendiri** daftar part dan daftar PM per mesin per area: nama pekerjaan, checklist, dan standar berapa hari. Bisa disalin ke mesin lain.
- **Gambar mesin bisa diketuk.** Ketuk bagian mesin, dan langsung muncul PM serta part di area itu.
- Operator cukup: pilih mesin → ketuk gambar → **Kerjakan** → isi tanggal + foto sebelum/sesudah → Simpan.
  Nama teknisi terisi otomatis. Jadwal berikutnya dihitung otomatis = tanggal dikerjakan + standar hari.

---

## Logo perusahaan

Simpan file logo resmi Hokkan Deltapack (PNG, latar transparan lebih bagus) dengan nama **`logo.png`** di folder **`assets`**, lalu upload ke GitHub di folder `assets`. Logo tampil di halaman masuk dan di pojok atas setiap halaman. Logo K3: simpan sebagai **`logo_k3.png`** di folder yang sama; tampil di sisi kanan, berseberangan dengan logo perusahaan. Selama file belum ada, yang tampil hanya tulisan nama perusahaan.

Isi kotak **pengingat K3** di halaman awal bisa diubah di `lib/ui.py`, bagian `K3_POINTS` (satu baris = satu poin, tetap di dalam tanda kutip).

## Langkah singkat

| No | Di mana | Yang dilakukan |
| --- | --- | --- |
| 1 | Supabase | Ubah 2 pengaturan login |
| 2 | Supabase | Jalankan `01_setup.sql`, `02_jadikan_admin.sql`, `06_operator_tanpa_password.sql` |
| 3 | GitHub | Buat repo baru, upload isi folder ini |
| 4 | Streamlit | Deploy dari repo baru, isi Secrets |
| 5 | Aplikasi | Admin isi daftar part & PM, tambah operator |
| 6 | Aplikasi | Simulasi |

> Project Supabase versi 1 tetap dipakai. Tidak perlu membuat project baru.

---

## 1. Supabase: ubah pengaturan login

Aplikasi membuat akun operator dengan nama saja. Supaya bisa, ubah dua hal:

1. **Authentication → Sign In / Providers** (atau **Providers**):
   - **Allow new users to sign up**: **ON** (nyalakan).
   - Buka bagian **Email**, matikan **Confirm email** → **Save**.

> Ini hanya perlu untuk menambah **admin** dari dalam aplikasi. Akun yang dibuat di luar aplikasi berstatus *belum aktif* dan tidak bisa melihat apa pun.
>
> Catatan keamanan: operator tidak memakai password, jadi siapa pun yang punya link bisa memilih nama operator. Bagikan link hanya ke tim lapangan.

---

## 2. Supabase: jalankan SQL versi 2

Di **SQL Editor** (ikon `>_`), jalankan satu per satu. Kosongkan editor sebelum menempel file berikutnya.

| File | Wajib? | Keterangan |
| --- | --- | --- |
| `01_setup.sql` | Wajib | **Menghapus tabel versi 1 beserta data uji coba**, lalu membuat ulang semuanya. Akun login tetap ada. Bila muncul peringatan *destructive operation*, klik **Run this query**. |
| `02_jadikan_admin.sql` | Wajib | Sebelum Run, ganti `EMAIL-AKUN-ADMIN-ANDA` dengan email akun admin Anda yang sudah ada, dan `Nama Anda` dengan nama login Anda (misalnya `Patrick`). Hasilnya: nama Anda berperan **admin**. |
| `05_tambah_pengguna.sql` | Opsional | Menambah akun **admin** lain sekaligus (nama + password). |
| `07_nama_mesin.sql` | Wajib bila 01 sudah dijalankan sebelumnya | Mengganti nama mesin ketiga menjadi **HY400Epioneer New**. |
| `08_sekali_sehari.sql` | Wajib | Satu pekerjaan PM hanya boleh tercatat sekali per hari; tombol Kerjakan muncul lagi besok. |
| `06_operator_tanpa_password.sql` | Wajib | Membuat daftar nama operator dan **satu akun operator bersama**. Sebelum Run, ganti `GANTI-PASSWORD-LAPANGAN` dengan password rahasia minimal 8 karakter. Password yang sama nanti ditulis di Secrets Streamlit. Akun operator dari 05 (bila ada) otomatis dipindah menjadi nama di daftar. |
| `03_data_contoh.sql` | Opsional | Contoh daftar part, daftar PM, dan riwayat untuk simulasi. |
| `04_hapus_data_contoh.sql` | Nanti | Menghapus semua data contoh sebelum dipakai sungguhan. Data yang Anda isi sendiri tidak ikut terhapus. |

Akun uji coba lama (email `+` dan `++`) ikut menjadi *belum aktif*. Hapus lewat menu **Pengguna** di aplikasi, atau lewat baris opsional di `02_jadikan_admin.sql`.

---

## 3. GitHub: repo baru

Versi 2 berisi file yang berbeda. Supaya tidak tercampur dengan versi 1, **buat repo baru**:

1. github.com → **+ → New repository** → nama `pm-injection-v2` → **Create repository**.
2. Klik **uploading an existing file**.
3. Buka folder hasil ekstrak, masuk **ke dalam** folder `pm-injection-v2`, pilih semua isinya (`app.py`, `requirements.txt`, `README.md`, folder `assets`, `lib`, `views`, `supabase`, `tests`) lalu seret ke GitHub → **Commit changes**.
4. Folder `assets` **wajib** ikut. Isinya gambar mesin dan peta ketukan.
5. (Opsional, untuk warna tema) **Add file → Create new file**, nama `.streamlit/config.toml`, lalu tempel isi file `.streamlit/config.toml` dari folder ini → **Commit changes**.

Repo lama `Mesin-Preform-Injection` boleh dihapus setelah versi 2 jalan (**Settings → Delete this repository**).

---

## 4. Streamlit: deploy versi 2

1. **share.streamlit.io → Create app → Deploy a public app from GitHub**.
2. **Repository:** `ZxBrutz/pm-injection-v2` · **Branch:** `main` · **Main file path:** `app.py`.
3. **Advanced settings → Python version:** `3.12`. **Secrets:**
   ```toml
   [supabase]
   url = "https://xxxxxxxx.supabase.co"
   key = "sb_publishable_xxxxxxxx"

   [operator]
   email = "lapangan@pm.example.com"
   password = "password yang sama dengan di 06_operator_tanpa_password.sql"
   ```
4. **Deploy** dan tunggu 2–5 menit.
5. Bila aplikasi versi 1 sudah sempat di-deploy, hapus di daftar app Streamlit (**⋮ → Delete**).

---

## 5. Admin menyiapkan isi

Login: pilih **nama Anda** → password akun admin Anda (sama dengan password Supabase akun tersebut).

**a. Daftar part** — menu **Atur PM & Part** → pilih mesin → pilih area → tab **Daftar part**
Ketik nama part di baris kosong paling bawah tabel → **Simpan daftar part**.

**b. Daftar PM** — tab **Daftar PM**, satu baris = satu pekerjaan:

| Kolom | Isi | Contoh |
| --- | --- | --- |
| Pekerjaan PM | Nama pekerjaan | Ganti filter hidrolik |
| Part | Pilih dari daftar part (boleh kosong) | Filter hidrolik |
| Checklist | Langkah kerja, pisahkan dengan `;` | Matikan pompa; Ganti filter; Cek bocor |
| Standar (hari) | Jarak antar PM | 90 |
| Peringatan (hari) | Mulai muncul kuning berapa hari sebelumnya. Kosong = otomatis | 7 |
| Tanggal acuan | Tanggal terakhir pekerjaan itu benar-benar dilakukan | 01/12/2026 |
| Aktif | Hilangkan centang untuk berhenti menjadwalkan | ✓ |

Klik **Simpan daftar PM**. Kolom *Jatuh tempo* langsung terisi.

**c. Salin ke mesin lain** — tab **Salin ke mesin lain**: pilih mesin tujuan (misalnya HY400Epioneer New yang sejenis dengan HY400Epioneer), pilih *Hanya area ini* atau *Semua area* → **Salin sekarang**.

**d. Nama operator** — menu **Pengguna → Nama operator**: ketik nama di baris kosong → **Simpan nama operator**. Tidak perlu password.
Admin lain (dengan password) ditambah di tab **Akun admin**.

### Aturan jadwal (otomatis)

| Hal | Aturan |
| --- | --- |
| Jatuh tempo | (tanggal PM terakhir, atau tanggal acuan bila belum pernah) + standar hari |
| PM berikutnya | **tanggal dikerjakan + standar hari**, baik dikerjakan lebih awal maupun terlambat |
| Warna | Merah = terlambat / hari ini · Kuning = masuk masa peringatan · Biru = aman |
| Wajib saat PM | Foto sebelum dan sesudah; sparepart bila hasil *Diganti*; catatan bila *Perlu tindak lanjut* |
| Perlu tindak lanjut | Otomatis membuat laporan kerusakan |
| Tanggal dikerjakan | Tidak boleh setelah hari ini atau sebelum PM terakhir pekerjaan yang sama |
| Sekali per hari | Pekerjaan yang sudah dikerjakan hari ini tampil *Selesai hari ini · oleh (nama)* dan tidak bisa dikerjakan lagi sampai besok |

---

## 6. Simulasi

Pakai dua perangkat: laptop untuk admin, HP untuk operator.

| No | Siapa | Lakukan | Hasil yang benar |
| --- | --- | --- | --- |
| 1 | Admin | **Pengguna → Nama operator** → tambah `Budi` → Simpan | Budi muncul di daftar. |
| 2 | Admin | **Atur PM & Part** → HY300EcoSys → area *Hydraulic & Servo* → tab Daftar part: tambah `Filter hidrolik`. Simpan. | Tersimpan. |
| 3 | Admin | Tab Daftar PM: `Ganti filter hidrolik`, part Filter hidrolik, checklist `Matikan pompa; Ganti filter; Cek bocor`, standar **30**, peringatan **7**, acuan **25 hari lalu**. Simpan. | Jatuh tempo = 5 hari lagi. |
| 4 | Operator (HP) | Buka link aplikasi → **Operator** → ketuk **Budi**. | Tanpa password. Menu hanya Mesin, Kerusakan, Riwayat. Tidak ada tombol Unduh Excel. |
| 5 | Operator | Tombol **HY300EcoSys** → nomor **5** kuning. Ketuk bagian pompa/tangki oli di gambar. | Area Hydraulic & Servo tersorot merah, pekerjaan tadi muncul berlabel *5 hari lagi*. |
| 6 | Operator | **Kerjakan** → Simpan tanpa foto. | Ditolak: *Tambahkan foto before sebagai bukti.* |
| 7 | Operator | Ambil foto sebelum & sesudah dari kamera → **Simpan PM**. | *Lebih awal 5 hari. PM berikutnya: (hari ini + 30)*. Nomor 5 berubah biru. |
| 8 | Operator | Ketuk area lain → **Lapor rusak** pada sebuah part (atau *Lapor kerusakan lain di area ini*) → isi gejala → Kirim. | Muncul di menu **Kerusakan**. |
| 9 | Operator | **Kerusakan → Perbarui** → status *Selesai* tanpa tindakan. | Ditolak. Isi tindakan → tersimpan. |
| 10 | Admin | **Riwayat** → Foto sebelum dan sesudah. | Foto dari langkah 7 tampil berdampingan. |
| 11 | Admin | **Dashboard**. | Angka dan grafik ikut berubah. |
| 12 | Admin | **Riwayat** → **Unduh Excel**. Kolom *Teknisi* berisi Budi. | File Excel terunduh. |

---

## Masalah yang sering muncul

| Gejala | Solusi |
| --- | --- |
| Layar login Admin: *Belum ada admin aktif* | Jalankan `02_jadikan_admin.sql` dengan email dan nama yang benar. |
| Layar Operator: *Password akun lapangan belum diisi* | Tambahkan bagian `[operator]` di Secrets Streamlit. |
| Layar Operator: *Nama atau password salah* | Password di Secrets berbeda dengan di `06_...sql`. Samakan, atau jalankan ulang 06 dengan password baru. |
| Layar Operator: daftar nama kosong | Admin mengisi **Pengguna → Nama operator**. |
| *Nama atau password salah* (admin) | Password admin = password akun Supabase Anda. Lupa? Supabase → Authentication → Users → ⋮ → *Send password recovery*, atau minta admin lain mengatur ulang. |
| Tambah pengguna: *Pembuatan akun ditolak* | Langkah 1: nyalakan **Allow new users to sign up**. |
| Tambah pengguna: *membatasi pembuatan akun* / *rate limit* | Langkah 1: matikan **Confirm email**. |
| Ada akun *belum aktif* yang tidak dikenal | Menu **Pengguna** → pilih → *Hapus pengguna*. |
| Ketukan gambar tidak berpindah area | Pakai tombol **Atau pilih area** di bawah gambar. Beri tahu admin. |
| *permission denied* / tabel tidak terbaca | Jalankan ulang `01_setup.sql`. |
| Harus login ulang setelah refresh | Sifat Streamlit. Pakai menu di atas, jangan refresh. |
| Foto iPhone tidak tampil pratinjau | Tetap tersimpan (otomatis jadi JPEG). |

---

## Isi folder

```
pm-injection-v2/
├── app.py                 login (pilih nama + password) dan menu sesuai peran
├── requirements.txt
├── assets/                gambar mesin, versi tersorot per area, peta ketukan, font angka
├── lib/
│   ├── db.py              semua akses Supabase
│   ├── logic.py           aturan jadwal, validasi, kompres foto
│   ├── forms.py           form Kerjakan PM dan Kerusakan
│   └── ui.py              tombol mesin, gambar mesin yang bisa diketuk
├── views/
│   ├── mesin.py           halaman utama operator
│   ├── kerusakan.py
│   ├── riwayat.py
│   ├── dashboard.py
│   ├── atur_pm.py         admin: daftar part, daftar PM, salin ke mesin lain
│   ├── pengguna.py        admin: nama operator, akun admin & password
│   └── akun.py            ganti password sendiri
├── supabase/              01–06 (lihat langkah 2)
└── tests/test_logic.py
```
Aturan hitung dijaga di database (`01_setup.sql`: trigger `work_orders_rules` dan view `pm_schedule`), jadi tetap berlaku walaupun aplikasi diubah.
