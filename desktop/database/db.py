import json
import os
import re
import sqlite3


def get_db_path() -> str:
    """Mengembalikan path absolut ke file database SQLite aktif."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "database.db")


def resolve_asset_path(raw_path: str) -> str:
    """Mengubah path aset relatif (mis. 'assets/barang/x.jpg') menjadi path absolut yang valid."""
    p = (raw_path or "").strip()
    if not p:
        return ""
    if os.path.isabs(p):
        return p
    desktop_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.normpath(os.path.join(desktop_dir, p))


def get_connection() -> sqlite3.Connection:
    """Membuka koneksi SQLite dengan foreign keys diaktifkan."""
    db_path = get_db_path()
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _parse_int_harga(raw_value) -> int:
    """Konversi aman nilai harga (string/float/int/None) ke integer."""
    if raw_value is None:
        return 0
    if isinstance(raw_value, bool):
        return 0
    if isinstance(raw_value, int):
        return raw_value
    if isinstance(raw_value, float):
        return int(raw_value)
    text = str(raw_value).strip()
    if not text:
        return 0
    # Jika string desimal murni seperti "120000.0"
    if re.fullmatch(r"\d+[.,]\d+", text):
        try:
            val_float = float(text.replace(",", "."))
            if val_float.is_integer() or val_float >= 1000:
                return int(val_float)
        except ValueError:
            pass
    digits = "".join(ch for ch in text if ch.isdigit())
    return int(digits) if digits else 0


def _migrate_barang_table(cursor: sqlite3.Cursor) -> None:
    """Migrasi tabel barang lama (harga TEXT atau kolom harga_per_meter) ke skema bersih."""
    cursor.execute("PRAGMA table_info(barang)")
    info = cursor.fetchall()
    if not info:
        return

    col_types = {row[1]: str(row[2]).upper() for row in info}
    needs_migration = (
        "harga_per_meter" in col_types
        or "harga" not in col_types
        or col_types.get("harga") != "INTEGER"
    )
    if not needs_migration:
        return

    has_harga = "harga" in col_types
    has_hpm = "harga_per_meter" in col_types
    has_foto = "foto_path" in col_types

    select_cols = ["id", "nama_barang", "kategori"]
    if has_harga:
        select_cols.append("harga")
    if has_hpm:
        select_cols.append("harga_per_meter")
    if has_foto:
        select_cols.append("foto_path")

    cursor.execute(f"SELECT {', '.join(select_cols)} FROM barang ORDER BY id ASC")
    rows = cursor.fetchall()

    migrated = []
    for row in rows:
        idx = 3
        raw_harga = row[idx] if has_harga else None
        if has_harga:
            idx += 1
        raw_hpm = row[idx] if has_hpm else None
        if has_hpm:
            idx += 1
        raw_foto = row[idx] if has_foto else ""

        harga_val = _parse_int_harga(raw_harga)
        if harga_val == 0 and raw_hpm is not None:
            harga_val = _parse_int_harga(raw_hpm)

        migrated.append((row[0], str(row[1]).strip(), str(row[2]).strip(), harga_val, str(raw_foto or "").strip()))

    cursor.execute("DROP TABLE IF EXISTS barang_new")
    cursor.execute("""
        CREATE TABLE barang_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama_barang TEXT NOT NULL,
            kategori TEXT NOT NULL,
            harga INTEGER NOT NULL DEFAULT 0,
            foto_path TEXT DEFAULT ''
        )
    """)
    if migrated:
        cursor.executemany(
            "INSERT INTO barang_new (id, nama_barang, kategori, harga, foto_path) VALUES (?, ?, ?, ?, ?)",
            migrated,
        )
    cursor.execute("DROP TABLE barang")
    cursor.execute("ALTER TABLE barang_new RENAME TO barang")


def init_database() -> None:
    """Memastikan seluruh tabel database tersedia dengan skema seragam."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # 1. Tabel Pesanan
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pesanan (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama_pembeli TEXT NOT NULL,
                no_hp TEXT DEFAULT '',
                alamat TEXT DEFAULT '',
                total_bayar INTEGER DEFAULT 0,
                tanggal TIMESTAMP DEFAULT (datetime('now', 'localtime'))
            )
        """)
        cursor.execute("PRAGMA table_info(pesanan)")
        pesanan_cols = {row[1] for row in cursor.fetchall()}
        if "total_bayar" not in pesanan_cols:
            cursor.execute("ALTER TABLE pesanan ADD COLUMN total_bayar INTEGER DEFAULT 0")
        if "tanggal" not in pesanan_cols:
            cursor.execute("ALTER TABLE pesanan ADD COLUMN tanggal TIMESTAMP DEFAULT (datetime('now', 'localtime'))")

        # 2. Tabel Detail Ruangan Pesanan
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pesanan_detail (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pesanan INTEGER NOT NULL,
                nama_ruangan TEXT NOT NULL,
                gorden_lebar REAL DEFAULT 0.0,
                gorden_tinggi REAL DEFAULT 0.0,
                gorden_tipe TEXT DEFAULT '',
                vitrase_lebar REAL DEFAULT 0.0,
                vitrase_tinggi REAL DEFAULT 0.0,
                vitrase_tipe TEXT DEFAULT '',
                aksesoris_batangan TEXT DEFAULT '',
                aksesoris_renda TEXT DEFAULT '',
                aksesoris_ring TEXT DEFAULT '',
                aksesoris_tali_hook TEXT DEFAULT '',
                FOREIGN KEY (id_pesanan) REFERENCES pesanan(id) ON DELETE CASCADE
            )
        """)

        # 3. Tabel Master Barang
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS barang (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama_barang TEXT NOT NULL,
                kategori TEXT NOT NULL,
                harga INTEGER NOT NULL DEFAULT 0,
                foto_path TEXT DEFAULT ''
            )
        """)
        _migrate_barang_table(cursor)
        cursor.execute("PRAGMA table_info(barang)")
        barang_cols = {row[1] for row in cursor.fetchall()}
        if "foto_path" not in barang_cols:
            cursor.execute("ALTER TABLE barang ADD COLUMN foto_path TEXT DEFAULT ''")

        # 4. Tabel Login Admin
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS login_admin (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                password TEXT NOT NULL
            )
        """)
        # Auto-hash password plaintext lama ke PBKDF2-HMAC-SHA256
        from utils.security import hash_password, is_hashed_password
        cursor.execute("SELECT id, password FROM login_admin")
        for uid, raw_pw in cursor.fetchall():
            pw_text = str(raw_pw or "").strip()
            if pw_text and not is_hashed_password(pw_text):
                cursor.execute(
                    "UPDATE login_admin SET password = ? WHERE id = ?",
                    (hash_password(pw_text), uid),
                )

        # 5. Tabel Pengaturan Toko (baris tunggal id=1)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS toko_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                nama_toko TEXT DEFAULT '',
                alamat TEXT DEFAULT '',
                kontak TEXT DEFAULT '',
                logo_path TEXT DEFAULT '',
                footer_nota TEXT DEFAULT '',
                theme_mode TEXT DEFAULT 'light',
                gemini_api_key TEXT DEFAULT '',
                gemini_model TEXT DEFAULT 'gemini-2.5-flash-image'
            )
        """)
        cursor.execute("PRAGMA table_info(toko_settings)")
        settings_cols = {row[1] for row in cursor.fetchall()}
        if "theme_mode" not in settings_cols:
            cursor.execute("ALTER TABLE toko_settings ADD COLUMN theme_mode TEXT DEFAULT 'light'")
        if "gemini_api_key" not in settings_cols:
            cursor.execute("ALTER TABLE toko_settings ADD COLUMN gemini_api_key TEXT DEFAULT ''")
        if "gemini_model" not in settings_cols:
            cursor.execute(
                "ALTER TABLE toko_settings ADD COLUMN gemini_model TEXT DEFAULT 'gemini-2.5-flash-image'"
            )

        # 5b. Tabel Lampiran Foto Simulasi Pesanan
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pesanan_foto (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pesanan INTEGER NOT NULL,
                judul TEXT DEFAULT '',
                file_path TEXT NOT NULL,
                mode TEXT DEFAULT 'manual',
                tanggal TIMESTAMP DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (id_pesanan) REFERENCES pesanan(id) ON DELETE CASCADE
            )
        """)

        # 6. Bersihkan tabel legacy detail_ruangan jika kosong
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='detail_ruangan'"
        )
        if cursor.fetchone():
            cursor.execute("SELECT COUNT(*) FROM detail_ruangan")
            if cursor.fetchone()[0] == 0:
                cursor.execute("DROP TABLE detail_ruangan")

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ambil_semua_pesanan(search: str = "") -> list[tuple]:
    """Mengambil daftar pesanan terbaru, opsional filter berdasarkan nama pembeli."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        term = (search or "").strip()
        if term:
            cursor.execute(
                """
                SELECT id, tanggal, nama_pembeli, no_hp, alamat, total_bayar
                FROM pesanan
                WHERE LOWER(nama_pembeli) LIKE ?
                ORDER BY id DESC
                """,
                (f"%{term.lower()}%",),
            )
        else:
            cursor.execute(
                """
                SELECT id, tanggal, nama_pembeli, no_hp, alamat, total_bayar
                FROM pesanan
                ORDER BY id DESC
                """
            )
        return cursor.fetchall()
    finally:
        conn.close()


def ambil_detail_ruangan(id_pesanan: int) -> list[tuple]:
    """Mengambil detail spesifikasi ruangan berdasarkan id_pesanan."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT nama_ruangan, gorden_lebar, gorden_tinggi, gorden_tipe,
                   vitrase_lebar, vitrase_tinggi, vitrase_tipe,
                   aksesoris_batangan, aksesoris_renda, aksesoris_ring, aksesoris_tali_hook
            FROM pesanan_detail
            WHERE id_pesanan = ?
            ORDER BY id ASC
            """,
            (id_pesanan,),
        )
        return cursor.fetchall()
    finally:
        conn.close()


def hapus_pesanan_by_id(id_pesanan: int) -> bool:
    """Menghapus pesanan beserta detail ruangannya berdasarkan ID."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM pesanan_detail WHERE id_pesanan = ?", (id_pesanan,))
        cursor.execute("DELETE FROM pesanan WHERE id = ?", (id_pesanan,))
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        print(f"[DB] Error menghapus pesanan #{id_pesanan}: {e}")
        return False
    finally:
        conn.close()


def ambil_semua_barang(kategori: str = "Semua") -> list[tuple]:
    """Mengambil daftar master barang, opsional filter berdasarkan kategori."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if not kategori or kategori == "Semua":
            cursor.execute(
                "SELECT id, nama_barang, kategori, harga FROM barang ORDER BY kategori, nama_barang"
            )
        else:
            cursor.execute(
                "SELECT id, nama_barang, kategori, harga FROM barang WHERE kategori = ? ORDER BY nama_barang",
                (kategori,),
            )
        return cursor.fetchall()
    finally:
        conn.close()


def ambil_toko_settings() -> dict:
    """Mengambil profil toko dari tabel toko_settings."""
    default = {
        "nama_toko": "",
        "alamat": "",
        "kontak": "",
        "logo_path": "",
        "footer_nota": "",
        "theme_mode": "light",
    }
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT nama_toko, alamat, kontak, logo_path, footer_nota, theme_mode FROM toko_settings WHERE id = 1"
        )
        row = cursor.fetchone()
        if not row:
            return default
        raw_mode = str(row[5] or "light").strip().lower()
        return {
            "nama_toko": row[0] or "",
            "alamat": row[1] or "",
            "kontak": row[2] or "",
            "logo_path": row[3] or "",
            "footer_nota": row[4] or "",
            "theme_mode": "dark" if raw_mode == "dark" else "light",
        }
    finally:
        conn.close()


def ambil_theme_mode() -> str:
    """Mengambil preferensi tema UI desktop ('light' atau 'dark')."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("PRAGMA table_info(toko_settings)")
        cols = {row[1] for row in cursor.fetchall()}
        if "theme_mode" not in cols:
            return "light"
        cursor.execute("SELECT theme_mode FROM toko_settings WHERE id = 1")
        row = cursor.fetchone()
        if not row or not row[0]:
            return "light"
        return "dark" if str(row[0]).strip().lower() == "dark" else "light"
    finally:
        conn.close()


def simpan_theme_mode(mode: str) -> None:
    """Menyimpan preferensi tema tanpa menimpa data profil toko lain."""
    normalized = "dark" if str(mode).strip().lower() == "dark" else "light"
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO toko_settings (id, theme_mode)
            VALUES (1, ?)
            ON CONFLICT(id) DO UPDATE SET
                theme_mode = excluded.theme_mode
            """,
            (normalized,),
        )
        conn.commit()
    finally:
        conn.close()


def ambil_semua_barang_lengkap(kategori: str = "Semua") -> list[tuple]:
    """Mengambil master barang beserta foto_path: (id, nama_barang, kategori, harga, foto_path)."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if not kategori or kategori == "Semua":
            cursor.execute(
                "SELECT id, nama_barang, kategori, harga, COALESCE(foto_path, '') "
                "FROM barang ORDER BY kategori, nama_barang"
            )
        else:
            cursor.execute(
                "SELECT id, nama_barang, kategori, harga, COALESCE(foto_path, '') "
                "FROM barang WHERE kategori = ? ORDER BY nama_barang",
                (kategori,),
            )
        rows = cursor.fetchall()
        return [
            (r[0], r[1], r[2], r[3], resolve_asset_path(r[4]))
            for r in rows
        ]
    finally:
        conn.close()


def _ai_config_path() -> str:
    """Path file konfigurasi API key AI lokal (diabaikan oleh Git)."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "ai_config.json")


def ambil_ai_settings() -> dict:
    """Mengambil konfigurasi Gemini AI opsional (utamakan file lokal ai_config.json)."""
    default = {"api_key": "", "model": "gemini-2.5-flash-image"}
    cfg_path = _ai_config_path()
    if os.path.exists(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            key = str(data.get("api_key", "") or "").strip()
            model = str(data.get("model", "") or "gemini-2.5-flash-image").strip() or "gemini-2.5-flash-image"
            if key:
                return {"api_key": key, "model": model}
            default["model"] = model
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("PRAGMA table_info(toko_settings)")
        cols = {row[1] for row in cursor.fetchall()}
        if "gemini_api_key" not in cols:
            return default
        cursor.execute("SELECT gemini_api_key, gemini_model FROM toko_settings WHERE id = 1")
        row = cursor.fetchone()
        if not row:
            return default
        return {
            "api_key": (row[0] or "").strip(),
            "model": (row[1] or default["model"]).strip() or "gemini-2.5-flash-image",
        }
    finally:
        conn.close()


def simpan_ai_settings(api_key: str, model: str) -> None:
    """Menyimpan konfigurasi Gemini AI ke ai_config.json (dan mengosongkan secret di DB)."""
    key_clean = (api_key or "").strip()
    model_clean = (model or "").strip() or "gemini-2.5-flash-image"

    cfg_path = _ai_config_path()
    os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
    with open(cfg_path, "w", encoding="utf-8") as fh:
        json.dump({"api_key": key_clean, "model": model_clean}, fh, indent=2)

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO toko_settings (id, gemini_api_key, gemini_model)
            VALUES (1, '', ?)
            ON CONFLICT(id) DO UPDATE SET
                gemini_api_key = '',
                gemini_model = excluded.gemini_model
            """,
            (model_clean,),
        )
        conn.commit()
    finally:
        conn.close()


def simpan_foto_pesanan(id_pesanan: int, judul: str, file_path: str, mode: str = "manual") -> int:
    """Menyimpan lampiran foto simulasi yang ditautkan ke pesanan."""
    from datetime import datetime
    waktu_lokal = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO pesanan_foto (id_pesanan, judul, file_path, mode, tanggal)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                int(id_pesanan),
                (judul or "").strip() or "Simulasi Pemasangan",
                (file_path or "").strip(),
                "ai" if mode == "ai" else "manual",
                waktu_lokal,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        conn.close()


def ambil_foto_pesanan(id_pesanan: int) -> list[tuple]:
    """Mengambil lampiran foto simulasi untuk pesanan tertentu."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT id, judul, file_path, mode, tanggal
            FROM pesanan_foto
            WHERE id_pesanan = ?
            ORDER BY id DESC
            """,
            (int(id_pesanan),),
        )
        return cursor.fetchall()
    finally:
        conn.close()


def hapus_foto_pesanan(foto_id: int) -> bool:
    """Menghapus catatan lampiran foto simulasi berdasarkan ID."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM pesanan_foto WHERE id = ?", (int(foto_id),))
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        print(f"[DB] Error menghapus foto simulasi #{foto_id}: {e}")
        return False
    finally:
        conn.close()


def simpan_toko_settings(
    nama_toko: str,
    alamat: str,
    kontak: str,
    logo_path: str,
    footer_nota: str,
) -> None:
    """Menyimpan atau memperbarui profil toko (baris tunggal id=1)."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO toko_settings (id, nama_toko, alamat, kontak, logo_path, footer_nota)
            VALUES (1, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                nama_toko = excluded.nama_toko,
                alamat = excluded.alamat,
                kontak = excluded.kontak,
                logo_path = excluded.logo_path,
                footer_nota = excluded.footer_nota
            """,
            (
                (nama_toko or "").strip(),
                (alamat or "").strip(),
                (kontak or "").strip(),
                (logo_path or "").strip(),
                (footer_nota or "").strip(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
