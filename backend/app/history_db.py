"""Certificate-verified MySQL sessions and explicit schema migrations."""

import os
import ssl
from contextlib import contextmanager
from pathlib import Path

import pymysql
from dotenv import dotenv_values
from pymysql.constants import CLIENT

from app.config import BACKEND_DIR, ENV_FILE


class VerifiedConnection(pymysql.connections.Connection):
    """Require the server to offer TLS before sending authentication data."""

    def _request_authentication(self):
        if not self.server_capabilities & CLIENT.SSL:
            raise pymysql.OperationalError("MySQL server did not offer TLS.")
        super()._request_authentication()


@contextmanager
def connect():
    settings = {**dotenv_values(ENV_FILE, interpolate=False), **os.environ}
    if settings.get("DB_NAME") != "defaultdb":
        raise ValueError("Chat history requires the defaultdb database.")
    ca = Path(settings["DB_CA_CERT_PATH"])
    if not ca.is_absolute():
        ca = BACKEND_DIR / ca
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    tls.load_verify_locations(cafile=str(ca))
    connection = VerifiedConnection(
        host=settings["DB_HOST"], port=int(settings["DB_PORT"]),
        user=settings["DB_USER"], password=settings["DB_PASSWORD"],
        database="defaultdb", ssl=tls, charset="utf8mb4",
        connect_timeout=8, read_timeout=10, write_timeout=10,
        cursorclass=pymysql.cursors.DictCursor,
    )
    try:
        if not isinstance(connection._sock, ssl.SSLSocket) or not connection._sock.getpeercert():
            raise ValueError("MySQL TLS peer verification did not complete.")
        with connection.cursor() as cursor:
            cursor.execute("SET SESSION time_zone = '+00:00'")
            cursor.execute("SELECT DATABASE() AS name")
            if cursor.fetchone()["name"] != "defaultdb":
                raise ValueError("Unexpected chat history schema.")
            yield cursor
        connection.commit()
    finally:
        connection.close()


def migrate():
    with connect() as cursor:
        cursor.execute("SELECT GET_LOCK('niduslab.defaultdb.migrations', 10) AS acquired")
        if cursor.fetchone()["acquired"] != 1:
            raise RuntimeError("Could not lock chat history migrations.")
        for migration in sorted((BACKEND_DIR / "migrations").glob("*.sql")):
            for statement in migration.read_text(encoding="utf-8").split(";"):
                if statement.strip():
                    cursor.execute(statement)
        cursor.execute("SHOW FULL TABLES")
        print("Chat history migration completed.")
        for item in cursor.fetchall():
            print(item["Tables_in_defaultdb"], item["Table_type"])


if __name__ == "__main__":
    try:
        migrate()
    except (pymysql.MySQLError, ValueError, KeyError, OSError, RuntimeError) as exc:
        raise SystemExit(f"Chat history migration failed ({type(exc).__name__}).") from None
