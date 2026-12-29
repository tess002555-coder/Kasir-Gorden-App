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
- Password otomatis di-hash dengan SHA-256 (akun plaintext lama otomatis di-upgrade saat login pertama).
- Mendukung input desimal koma atau titik pada ukuran lebar/tinggi gorden & vitrase.
- Mendukung import Excel (`.xlsx`/`.xls`) dengan kolom `Nama Barang`, `Kategori`, dan `Harga`.

## Menjalankan Versi Mobile (Flet)

```powershell
cd mobile
py -m pip install -r requirements.txt
py main.py
```

Atau dengan hot-reload Flet:

```powershell
cd mobile
flet run main.py
```

- Kredensial default jika tabel `login_admin` kosong: `admin` / `admin` (dapat diubah di menu **Pengaturan → Ubah Password**).
- Backup database tersedia di menu **Pengaturan → Backup Database** (disimpan ke `mobile/backups/`).

## Skema Database Seragam (`database/database.db`)

| Tabel | Kolom Utama |
| --- | --- |
| `pesanan` | `id`, `nama_pembeli`, `no_hp`, `alamat`, `total_bayar`, `tanggal` |
| `pesanan_detail` | `id`, `id_pesanan`, `nama_ruangan`, ukuran/tipe gorden & vitrase, aksesoris |
| `barang` | `id`, `nama_barang`, `kategori`, `harga` (`INTEGER`) |
| `login_admin` | `id`, `username`, `password` (SHA-256) |
| `toko_settings` | `id=1`, `nama_toko`, `alamat`, `kontak`, `logo_path`, `footer_nota` |
