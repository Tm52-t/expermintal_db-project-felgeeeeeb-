import os
from contextlib import contextmanager
import pymysql
from pymysql.cursors import DictCursor
from flask import g


def get_db():
    if "db" not in g:
        g.db = pymysql.connect(
            host=os.environ.get("DB_HOST", "127.0.0.1"),
            port=int(os.environ.get("DB_PORT", "3306")),
            user=os.environ.get("DB_USER", "root"),
            password=os.environ.get("DB_PASSWORD", ""),
            database=os.environ.get("DB_NAME", "zanussi_lite"),
            charset="utf8mb4",
            cursorclass=DictCursor,
            autocommit=False,
        )
    return g.db


def close_db(_err=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


@contextmanager
def transaction():
    """Explicit ACID transaction block with automatic commit/rollback."""
    conn = get_db()
    conn.begin()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def db_error_msg(exc: Exception) -> str:
    if isinstance(exc, pymysql.MySQLError) and len(exc.args) >= 2:
        code, msg = exc.args[0], str(exc.args[1])
        if code == 1644:
            return msg
        if code in (3819, 4025):
            return f"Validation error: {msg}"
        if code == 1062:
            return "Duplicate entry: email or promo code already exists."
        return msg
    return str(exc)
