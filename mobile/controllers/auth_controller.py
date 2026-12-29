import sqlite3
from database.db import get_connection
from utils.security import hash_password, is_pbkdf2_hash, verify_password


class AuthController:
    """Controller autentikasi mobile berbasis SQLite dan hash SHA-256."""

    @staticmethod
    def _ensure_admin_exists(cursor: sqlite3.Cursor) -> None:
        """Menjamin ada akun admin default (di-hash SHA-256) jika tabel kosong."""
        cursor.execute("SELECT COUNT(*) FROM login_admin")
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "INSERT INTO login_admin (username, password) VALUES (?, ?)",
                ("admin", hash_password("admin")),
            )

    @staticmethod
    def get_admin_username() -> str:
        """Mengambil username admin aktif."""
        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS login_admin (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    password TEXT NOT NULL
                )
            """)
            AuthController._ensure_admin_exists(cursor)
            conn.commit()
            cursor.execute("SELECT username FROM login_admin LIMIT 1")
            row = cursor.fetchone()
            return str(row[0]).strip() if row and row[0] else "admin"
        except Exception as ex:
            print(f"[Auth] get_admin_username error: {ex}")
            return "admin"
        finally:
            if conn:
                conn.close()

    @staticmethod
    def login(username: str, password: str) -> tuple[bool, str]:
        """Melakukan autentikasi user dan auto-upgrade password plaintext lama ke SHA-256."""
        username = (username or "").strip()
        password = (password or "").strip()
        if not username or not password:
            return False, "Username dan password tidak boleh kosong."

        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS login_admin (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    password TEXT NOT NULL
                )
            """)
            AuthController._ensure_admin_exists(cursor)
            conn.commit()

            cursor.execute(
                "SELECT id, password FROM login_admin WHERE LOWER(username) = LOWER(?) LIMIT 1",
                (username,),
            )
            row = cursor.fetchone()
            if row is None:
                return False, "Username tidak ditemukan."

            user_id, stored_password = row[0], str(row[1] or "")
            if verify_password(stored_password, password) or stored_password == password:
                # Auto-upgrade hash SHA-256 legacy atau plaintext ke PBKDF2-HMAC-SHA256
                if not is_pbkdf2_hash(stored_password):
                    cursor.execute(
                        "UPDATE login_admin SET password = ? WHERE id = ?",
                        (hash_password(password), user_id),
                    )
                    conn.commit()
                return True, "Login berhasil!"

            return False, "Password salah. Coba lagi."
        except sqlite3.Error as db_err:
            return False, f"Kesalahan database: {db_err}"
        except Exception as ex:
            return False, f"Terjadi kesalahan tak terduga: {ex}"
        finally:
            if conn:
                conn.close()

    @staticmethod
    def change_password(old_pw: str, new_pw: str) -> tuple[bool, str]:
        """Mengganti password akun admin setelah memverifikasi password lama."""
        old_pw = (old_pw or "").strip()
        new_pw = (new_pw or "").strip()

        if not old_pw or not new_pw:
            return False, "Password lama dan password baru wajib diisi."
        if len(new_pw) < 4:
            return False, "Password baru minimal 4 karakter."

        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS login_admin (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    password TEXT NOT NULL
                )
            """)
            AuthController._ensure_admin_exists(cursor)
            conn.commit()

            cursor.execute("SELECT id, password FROM login_admin LIMIT 1")
            row = cursor.fetchone()
            user_id, stored_password = row[0], str(row[1] or "")

            if not (verify_password(stored_password, old_pw) or stored_password == old_pw):
                return False, "Password lama salah."

            cursor.execute(
                "UPDATE login_admin SET password = ? WHERE id = ?",
                (hash_password(new_pw), user_id),
            )
            conn.commit()
            return True, "Password berhasil diperbarui."
        except sqlite3.Error as db_err:
            if conn:
                conn.rollback()
            return False, f"Kesalahan database: {db_err}"
        except Exception as ex:
            if conn:
                conn.rollback()
            return False, f"Gagal mengubah password: {ex}"
        finally:
            if conn:
                conn.close()
