# KasirGordenApp

Workspace ini berisi versi **Desktop** dan **Mobile** yang sudah dipisahkan secara mandiri, beserta arsip versi eksperimental lama.

## Struktur Folder

```text
KasirGordenApp/
├── desktop/                # Aplikasi Desktop (PyQt6 + SQLite)
│   ├── main.py
│   ├── requirements.txt
│   ├── controllers/
│   ├── database/           # db.py & database.db
│   ├── utils/
│   └── views/
├── mobile/                 # Aplikasi Mobile (Flet >= 0.80 + SQLite)
│   ├── main.py
│   ├── requirements.txt
│   ├── controllers/
│   ├── database/           # db.py & database.db
│   ├── utils/
│   └── views/
├── archive/
│   └── KasirGordenApp_V2.zip   # Arsip versi V2 (CustomTkinter)
└── README.md
```

## Menjalankan Versi Desktop (PyQt6)

```powershell
cd desktop
py -m pip install -r requirements.txt
py main.py
```

- Login dikelola dari menu **Pengaturan** (centang *Aktifkan Login saat Aplikasi Dibuka*).
- Password otomatis di-hash dengan **PBKDF2-HMAC-SHA256** (salt acak; akun plaintext/SHA-256 lama otomatis dimigrasi).
- Dropdown **Batangan/Rel** dan **Aksesoris** dipisahkan berdasarkan kategori masing-masing.
- Mendukung input desimal koma atau titik pada ukuran lebar/tinggi gorden & vitrase, serta validasi harga > 0 dan konfirmasi jika total pesanan masih Rp 0.
- Waktu transaksi disimpan mengikuti zona waktu lokal perangkat.
- Mendukung import Excel (`.xlsx`/`.xls`) dengan kolom `Nama Barang`, `Kategori`, dan `Harga`.

## Menjalankan Versi Mobile (Flet)

```powershell
cd mobile
py -m pip install -r requirements.txt
py main.py
```

*(Opsional: jika CLI `flet` terpasang di PATH, dapat juga dijalankan dengan `flet run main.py`.)*

- Kredensial default jika tabel `login_admin` kosong: `admin` / `admin` (disimpan dengan hash PBKDF2-HMAC-SHA256 dan dapat diubah di menu **Pengaturan → Ubah Password**).
- Mendukung tombol Back perangkat (navigation stack `/dashboard` → halaman menu).
- Backup database tersedia di menu **Pengaturan → Backup Database** (disimpan ke `mobile/backups/`).

## Skema Database Seragam (`database/database.db`)

| Tabel | Kolom Utama |
| --- | --- |
| `pesanan` | `id`, `nama_pembeli`, `no_hp`, `alamat`, `total_bayar`, `tanggal` (waktu lokal) |
| `pesanan_detail` | `id`, `id_pesanan`, `nama_ruangan`, ukuran/tipe gorden & vitrase, aksesoris |
| `barang` | `id`, `nama_barang`, `kategori`, `harga` (`INTEGER`) |
| `login_admin` | `id`, `username`, `password` (PBKDF2-HMAC-SHA256) |
| `toko_settings` | `id=1`, `nama_toko`, `alamat`, `kontak`, `logo_path`, `footer_nota` |
