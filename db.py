"""
Database configuration and connection helper for the Student Management System.

Keeps MySQL credentials out of app.py by loading them from a local .env file
or system environment variables.
"""

import os
from pathlib import Path
import mysql.connector


BASE_DIR = Path(__file__).resolve().parent


def load_env_file(env_path=None):
    """Load key=value pairs from a .env file into os.environ if not already set."""
    target = Path(env_path) if env_path else BASE_DIR / ".env"
    if not target.is_file():
        return

    with target.open("r", encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                os.environ.setdefault(key, value)

load_env_file()

def get_db_config():
    """Return MySQL connection settings from environment variables."""
    config = {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": int(os.environ.get("DB_PORT", "3306")),
        "user": os.environ.get("DB_USER", "root"),
        "password": os.environ.get("DB_PASSWORD", ""),
        "database": os.environ.get("DB_NAME", "student_management"),
    }

    ssl_ca = os.environ.get("DB_SSL_CA", "").strip()
    ssl_verify = os.environ.get("DB_SSL_VERIFY", "").strip().lower() in ("1", "true", "yes")

    if ssl_ca or ssl_verify:
        # Pure-Python mode avoids OpenSSL handshake mismatches on Linux cloud hosts.
        config["use_pure"] = True
        config["ssl_verify_cert"] = True
        if ssl_ca:
            ca_path = Path(ssl_ca)
            if not ca_path.is_absolute():
                ca_path = BASE_DIR / ca_path
            config["ssl_ca"] = str(ca_path)
            config["ssl_verify_identity"] = True

    return config


def get_db_connection():
    """Create and return a fresh MySQL database connection."""
    return mysql.connector.connect(**get_db_config())
