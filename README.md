# Kasir Gorden App

Aplikasi kasir dan simulasi pemasangan gorden yang dipisahkan secara mandiri untuk **Desktop (PyQt6)** dan **Mobile (Flet >= 0.80)** dengan database SQLite seragam.

## Struktur Folder

```text
KasirGordenApp/
├── desktop/                    # Aplikasi Desktop (PyQt6 + SQLite)
│   ├── main.py
│   ├── requirements.txt
│   ├── assets/                 # Logo vektor/PNG/ICO & 36 foto produk
│   ├── controllers/
│   ├── database/               # db.py & database.db
│   ├── utils/                  # theme, curtain_renderer, ai_photo_service, security
│   └── views/
├── mobile/                     # Aplikasi Mobile (Flet >= 0.80 + SQLite)
│   ├── main.py
│   ├── requirements.txt
│   ├── assets/                 # Logo vektor/PNG/ICO & 36 foto produk
│   ├── controllers/
│   ├── database/               # db.py & database.db
│   ├── utils/                  # theme, curtain_renderer, ai_photo_service, security
│   └── views/
├── archive/
│   └── KasirGordenApp_V2.zip   # Arsip versi V2 (CustomTkinter)
└── README.md
```

## Fitur Utama (Desktop & Mobile)

- **Identitas Visual Pine & Stone**: mendukung **Mode Terang & Mode Gelap** yang tersimpan otomatis di SQLite, lengkap dengan logo vektor khusus (`app_logo.svg`, `app_logo.png`, `app_logo.ico`).
- **Master Data Barang + 36 Foto Produk**: manajemen CRUD barang dengan pencarian, filter kategori (`Gorden`, `Vitrase`, `Batangan`, `Aksesoris`), thumbnail foto produk studio, upload foto baru dengan path relatif portabel, serta import Excel (Desktop).
- **Pesanan Multi-Ruangan**: pemisahan dropdown Batangan/Rel & Aksesoris, dukungan desimal koma/titik, validasi harga > 0, konfirmasi total Rp 0, dan penyimpanan waktu lokal.
- **Simulasi Foto & Animasi**:
  - Katalog visual grid 2-kolom dengan tab kategori, pencarian, filter *"Hanya yang punya foto"*, dan pengurutan.
  - Pratinjau pemasangan offline (Gorden, Vitrase, Batangan, Aksesoris, termasuk Roller/Zebra/Vertical Blind dan auto-remove background putih pada aksesoris).
  - Animasi buka-tutup gorden real-time serta ekspor **GIF**.
  - **Prompt & Paket Gemini Web** (gratis): menyusun prompt detail, menyalin ke clipboard, menyiapkan folder berisi foto ruangan + panduan posisi + referensi produk, lalu membuka Gemini Web.
  - **Impor Hasil AI** & opsi **Render API** (menggunakan `ai_config.json` lokal yang diabaikan Git).
  - Lampiran simulasi dapat ditautkan ke pesanan dan ditampilkan di **Riwayat Transaksi**.
- **Keamanan & Utilitas**: password di-hash dengan **PBKDF2-HMAC-SHA256** (auto-migrasi dari plaintext/SHA-256 lama) serta fitur backup database.

## Menjalankan Versi Desktop (PyQt6)

```powershell
cd desktop
py -m pip install -r requirements.txt
py main.py
```

## Menjalankan Versi Mobile (Flet)

```powershell
cd mobile
py -m pip install -r requirements.txt
py main.py
```

*(Opsional: jika CLI `flet` terpasang di PATH, dapat juga dijalankan dengan `flet run main.py`.)*

- Kredensial default jika tabel `login_admin` kosong: `admin` / `admin`.
- Backup database tersedia di menu **Pengaturan → Backup Database** (disimpan ke `mobile/backups/`).

## Skema Database Seragam (`database/database.db`)

| Tabel | Kolom Utama |
| --- | --- |
| `pesanan` | `id`, `nama_pembeli`, `no_hp`, `alamat`, `total_bayar`, `tanggal` (waktu lokal) |
| `pesanan_detail` | `id`, `id_pesanan`, `nama_ruangan`, ukuran/tipe gorden & vitrase, aksesoris |
| `pesanan_foto` | `id`, `id_pesanan`, `judul`, `file_path`, `mode` (`manual`/`ai`), `tanggal` |
| `barang` | `id`, `nama_barang`, `kategori`, `harga` (`INTEGER`), `foto_path` |
| `login_admin` | `id`, `username`, `password` (PBKDF2-HMAC-SHA256) |
| `toko_settings` | `id=1`, `nama_toko`, `alamat`, `kontak`, `logo_path`, `footer_nota`, `theme_mode`, `gemini_api_key`, `gemini_model` |
