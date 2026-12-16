import os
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


# Open a SQLite connection to the active database path.
def get_db():
    load_local_env()
    db_path = os.getenv("DATABASE_PATH", os.path.join(BASE_DIR, "database.db"))
    return sqlite3.connect(db_path)
