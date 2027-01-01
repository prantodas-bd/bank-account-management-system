"""One place for all database connections."""
import os
from contextlib import contextmanager, suppress
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

# Read settings from the .env file next to this script.
load_dotenv(Path(__file__).with_name(".env"))

REQUIRED = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")


def load_config():
    """Return connection settings, or stop with a clear message."""
    missing = [name for name in REQUIRED if not os.getenv(name)]
    if missing:
        raise RuntimeError("Missing settings in .env: " + ", ".join(missing))
    return {
        "host": os.getenv("DB_HOST"),
        "port": int(os.getenv("DB_PORT")),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "database": os.getenv("DB_NAME"),
    }


@contextmanager
def get_connection():
    """Open a connection; roll back on errors and always close it.

    Changes are saved only if the caller calls conn.commit().
    """
    conn = mysql.connector.connect(**load_config())
    try:
        yield conn
    except Exception:
        # A dropped connection must not hide the original error.
        with suppress(mysql.connector.Error):
            conn.rollback()
        raise
    finally:
        with suppress(mysql.connector.Error):
            conn.close()
