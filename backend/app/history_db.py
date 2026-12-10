"""Pooled MySQL session management (cPanel/standard and CA-verified TLS) and explicit schema migrations."""

import os
import re
import ssl
from contextlib import contextmanager
from pathlib import Path
from queue import Empty, Full, LifoQueue
from threading import Lock
from time import monotonic

import pymysql
from dotenv import dotenv_values
from pymysql.constants import CLIENT

from app.config import BACKEND_DIR, ENV_FILE

DB_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{1,64}$")
POOL_MAXSIZE = 6
POOL_PING_IDLE_SECONDS = 20.0

_ENV_LOCK = Lock()
_ENV_CACHE: tuple[int | None, dict] = (None, {})
_POOL_LOCK = Lock()
_POOL_KEY: tuple | None = None
_POOL: LifoQueue = LifoQueue(maxsize=POOL_MAXSIZE)


class VerifiedConnection(pymysql.connections.Connection):
    """Require the server to offer TLS before sending authentication data."""

    def _request_authentication(self):
        if not self.server_capabilities & CLIENT.SSL:
            raise pymysql.OperationalError("MySQL server did not offer TLS.")
        super()._request_authentication()


def db_settings():
    try:
        mtime = ENV_FILE.stat().st_mtime_ns
    except OSError:
        mtime = None
    with _ENV_LOCK:
        cached_mtime, cached_values = _ENV_CACHE
        if cached_mtime != mtime:
            cached_values = dotenv_values(ENV_FILE, interpolate=False) if mtime is not None else {}
            globals()["_ENV_CACHE"] = (mtime, cached_values)
    return {**cached_values, **os.environ}


def configured_db_name(settings=None):
    settings = settings if settings is not None else db_settings()
    name = (settings.get("DB_NAME") or "").strip()
    if not DB_NAME_PATTERN.fullmatch(name):
        raise ValueError("DB_NAME must be a valid MySQL database name.")
    return name


def reset_pool():
    """Close and discard all idle pooled MySQL connections."""
    global _POOL_KEY
    with _POOL_LOCK:
        _POOL_KEY = None
        while True:
            try:
                conn, _ = _POOL.get_nowait()
            except Empty:
                break
            try:
                conn.close()
            except Exception:
                pass


def _open_connection(host, port, user, password, db_name, ca_setting):
    common = dict(
        host=host,
        port=port,
        user=user,
        password=password,
        database=db_name,
        charset="utf8mb4",
        connect_timeout=8,
        read_timeout=10,
        write_timeout=10,
        cursorclass=pymysql.cursors.DictCursor,
    )
    if ca_setting:
        ca = Path(ca_setting)
        if not ca.is_absolute():
            ca = BACKEND_DIR / ca
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        tls.load_verify_locations(cafile=str(ca))
        connection = VerifiedConnection(**common, ssl=tls)
        if not isinstance(connection._sock, ssl.SSLSocket) or not connection._sock.getpeercert():
            connection.close()
            raise ValueError("MySQL TLS peer verification did not complete.")
    else:
        connection = pymysql.connect(**common)
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET SESSION time_zone = '+00:00'")
            cursor.execute("SELECT DATABASE() AS name")
            if cursor.fetchone()["name"] != db_name:
                raise ValueError("Unexpected chat history schema.")
    except Exception:
        connection.close()
        raise
    return connection


def _acquire(key, host, port, user, password, db_name, ca_setting, *, fresh=False):
    global _POOL_KEY
    if fresh:
        return _open_connection(host, port, user, password, db_name, ca_setting)
    with _POOL_LOCK:
        if _POOL_KEY != key:
            while True:
                try:
                    stale, _ = _POOL.get_nowait()
                except Empty:
                    break
                try:
                    stale.close()
                except Exception:
                    pass
            _POOL_KEY = key
    while True:
        try:
            conn, last_used = _POOL.get_nowait()
        except Empty:
            return _open_connection(host, port, user, password, db_name, ca_setting)
        if not getattr(conn, "open", True):
            continue
        if monotonic() - last_used > POOL_PING_IDLE_SECONDS:
            try:
                conn.ping(reconnect=False)
            except Exception:
                try:
                    conn.close()
                except Exception:
                    pass
                continue
        return conn


def _release(key, connection, *, broken=False, fresh=False):
    if broken or fresh or not getattr(connection, "open", True):
        try:
            connection.close()
        except Exception:
            pass
        return
    with _POOL_LOCK:
        if _POOL_KEY != key:
            try:
                connection.close()
            except Exception:
                pass
            return
    try:
        _POOL.put_nowait((connection, monotonic()))
    except Full:
        try:
            connection.close()
        except Exception:
            pass


@contextmanager
def connect(*, fresh=False, readonly=False):
    settings = db_settings()
    db_name = configured_db_name(settings)
    host = (settings.get("DB_HOST") or "").strip()
    user = (settings.get("DB_USER") or "").strip()
    password = settings.get("DB_PASSWORD") or ""
    port = int(settings.get("DB_PORT") or 3306)
    if not host or not user:
        raise ValueError("DB_HOST and DB_USER must be configured.")

    ca_setting = (settings.get("DB_CA_CERT_PATH") or "").strip()
    key = (host, port, user, db_name, ca_setting)
    connection = _acquire(key, host, port, user, password, db_name, ca_setting, fresh=fresh)
    broken = False
    try:
        with connection.cursor() as cursor:
            yield cursor
        if not readonly:
            connection.commit()
    except Exception:
        broken = True
        try:
            connection.rollback()
        except Exception:
            pass
        raise
    finally:
        _release(key, connection, broken=broken, fresh=fresh)


def migrate():
    db_name = configured_db_name()
    with connect(fresh=True) as cursor:
        cursor.execute("SELECT GET_LOCK(%s, 10) AS acquired", (f"niduslab.{db_name}.migrations",))
        if cursor.fetchone()["acquired"] != 1:
            raise RuntimeError("Could not lock chat history migrations.")
        try:
            for migration in sorted((BACKEND_DIR / "migrations").glob("*.sql")):
                for statement in migration.read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        cursor.execute(statement)
            cursor.execute("SHOW FULL TABLES")
            print(f"Chat history migration completed on {db_name}.")
            for item in cursor.fetchall():
                values = list(item.values())
                print(values[0], values[1] if len(values) > 1 else "")
        finally:
            cursor.execute("SELECT RELEASE_LOCK(%s)", (f"niduslab.{db_name}.migrations",))


if __name__ == "__main__":
    try:
        migrate()
    except (pymysql.MySQLError, ValueError, KeyError, OSError, RuntimeError) as exc:
        raise SystemExit(f"Chat history migration failed ({type(exc).__name__}).") from None
