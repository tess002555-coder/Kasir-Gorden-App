import sqlite3
from database.db import get_connection
from utils.security import hash_password, is_pbkdf2_hash, verify_password


class AuthController:
    """Controller autentikasi desktop berbasis SQLite dan hash SHA-256."""

    @staticmethod
    def is_login_required() -> bool:
        """Mengembalikan True jika login_admin memiliki username & password aktif."""
        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='login_admin'"
            )
            if not cursor.fetchone():
                return False
            cursor.execute("SELECT username, password FROM login_admin LIMIT 1")
            row = cursor.fetchone()
            return bool(row and str(row[0]).strip() and str(row[1]).strip())
        except Exception as e:
            print(f"[Auth] Error mengecek status login: {e}")
            return False
        finally:
            if conn:
                conn.close()

    @staticmethod
    def get_admin_username() -> str:
        """Mengambil username admin yang tersimpan (kosong jika login nonaktif)."""
        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='login_admin'"
            )
            if not cursor.fetchone():
                return ""
            cursor.execute("SELECT username FROM login_admin LIMIT 1")
            row = cursor.fetchone()
            return str(row[0]).strip() if row and row[0] else ""
        except Exception as e:
            print(f"[Auth] Error mengambil username admin: {e}")
            return ""
        finally:
            if conn:
                conn.close()

    @staticmethod
    def login(username: str, password: str) -> tuple[bool, str]:
        """Memverifikasi kredensial dan otomatis meng-hash password plaintext lama."""
        username = (username or "").strip()
        password = (password or "").strip()
        if not username or not password:
            return False, "Username dan Password tidak boleh kosong!"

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
            cursor.execute(
                "SELECT id, password FROM login_admin WHERE LOWER(username) = LOWER(?) LIMIT 1",
                (username,),
            )
            row = cursor.fetchone()
            if row is None:
                return False, "Username atau Password salah!"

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

            return False, "Username atau Password salah!"
        except sqlite3.Error as e:
            return False, f"Kesalahan database: {e}"
        except Exception as e:
            return False, f"Gagal memproses login: {e}"
        finally:
            if conn:
                conn.close()

    @staticmethod
    def update_credentials(
        username: str,
        password: str,
        enable_login: bool,
    ) -> tuple[bool, str]:
        """Memperbarui atau menonaktifkan kredensial login admin."""
        username = (username or "").strip()
        password = (password or "").strip()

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

            if not enable_login:
                cursor.execute("DELETE FROM login_admin")
                conn.commit()
                return True, "Fitur login dinonaktifkan."

            if not username:
                return False, "Username wajib diisi untuk mengaktifkan login."

            if password:
                hashed = hash_password(password)
                cursor.execute("DELETE FROM login_admin")
                cursor.execute(
                    "INSERT INTO login_admin (username, password) VALUES (?, ?)",
                    (username, hashed),
                )
                conn.commit()
                return True, "Username & Password login berhasil diperbarui."

            # Jika password dikosongkan, pertahankan hash password lama
            cursor.execute("SELECT password FROM login_admin LIMIT 1")
            row = cursor.fetchone()
            if not row or not str(row[0] or "").strip():
                return False, "Password wajib diisi untuk mengaktifkan login."

            existing_password = str(row[0])
            cursor.execute("DELETE FROM login_admin")
            cursor.execute(
                "INSERT INTO login_admin (username, password) VALUES (?, ?)",
                (username, existing_password),
            )
            conn.commit()
            return True, "Username login berhasil diperbarui (password tetap)."
        except Exception as e:
            if conn:
                conn.rollback()
            return False, f"Gagal menyimpan kredensial login: {e}"
        finally:
            if conn:
                conn.close()
