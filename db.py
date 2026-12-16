import os
import shutil
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# Load key-value pairs from the local .env file without extra libraries.
def load_local_env():
    env_path = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


# Return a configuration value from environment variables or a default.
def get_setting(key, default=""):
    load_local_env()
    return os.getenv(key, default)


# Resolve a writable SQLite path (uses /tmp/database.db on read-only Vercel).
def get_db_path():
    load_local_env()
    if os.getenv("DATABASE_PATH"):
        return os.getenv("DATABASE_PATH")
    if os.getenv("VERCEL"):
        tmp_db = "/tmp/database.db"
        bundled_db = os.path.join(BASE_DIR, "database.db")
        if not os.path.exists(tmp_db) and os.path.exists(bundled_db):
            shutil.copyfile(bundled_db, tmp_db)
        return tmp_db
    return os.path.join(BASE_DIR, "database.db")


# Open a SQLite connection to the active database path.
def get_db():
    return sqlite3.connect(get_db_path())
