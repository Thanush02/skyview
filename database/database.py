"""SQLite persistence layer.

Every public function opens its own short-lived connection, so it is safe to call
from any thread. Read functions degrade to empty results on database errors and
write functions return False, so a damaged database never crashes the UI.
"""
from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from config import settings as S

logger = logging.getLogger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS favorite_cities (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    country   TEXT NOT NULL DEFAULT '',
    admin1    TEXT NOT NULL DEFAULT '',
    latitude  REAL NOT NULL,
    longitude REAL NOT NULL,
    added_at  TEXT NOT NULL,
    UNIQUE (latitude, longitude)
);
CREATE TABLE IF NOT EXISTS search_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    city_name   TEXT NOT NULL,
    country     TEXT NOT NULL DEFAULT '',
    admin1      TEXT NOT NULL DEFAULT '',
    latitude    REAL NOT NULL,
    longitude   REAL NOT NULL,
    searched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS weather_history (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    city_name         TEXT NOT NULL,
    country           TEXT NOT NULL DEFAULT '',
    temperature       REAL, feels_like REAL, humidity REAL,
    wind_speed        REAL, pressure   REAL,
    weather_condition TEXT,
    recorded_at       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS user_settings (
    id                   INTEGER PRIMARY KEY CHECK (id = 1),
    theme                TEXT NOT NULL DEFAULT 'system',
    temperature_unit     TEXT NOT NULL DEFAULT 'Celsius',
    wind_unit            TEXT NOT NULL DEFAULT 'km/h',
    pressure_unit        TEXT NOT NULL DEFAULT 'hPa',
    default_city         TEXT NOT NULL DEFAULT '',
    auto_refresh_minutes INTEGER NOT NULL DEFAULT 10
);
CREATE TABLE IF NOT EXISTS weather_cache (
    cache_key  TEXT PRIMARY KEY,
    payload    TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_search_time  ON search_history (searched_at);
CREATE INDEX IF NOT EXISTS idx_history_city ON weather_history (city_name, recorded_at);
"""

# Columns added in later versions (migration for databases created by older builds)
_MIGRATIONS = {
    "user_settings": [("pressure_unit", "TEXT NOT NULL DEFAULT 'hPa'"),
                      ("auto_refresh_minutes", "INTEGER NOT NULL DEFAULT 10"),
                      ("theme", "TEXT NOT NULL DEFAULT 'system'")],
    "favorite_cities": [("admin1", "TEXT NOT NULL DEFAULT ''")],
    "search_history": [("admin1", "TEXT NOT NULL DEFAULT ''")],
    "weather_history": [("country", "TEXT NOT NULL DEFAULT ''")],
}


@contextmanager
def _connect():
    S.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(S.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def initialize_database() -> bool:
    try:
        with _connect() as conn:
            conn.executescript(_SCHEMA)
            for table, cols in _MIGRATIONS.items():
                existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
                for name, ddl in cols:
                    if name not in existing:
                        conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
            conn.execute("INSERT OR IGNORE INTO user_settings (id) VALUES (1)")
        logger.info("Database initialised at %s", S.DB_PATH)
        return True
    except sqlite3.Error:
        logger.exception("Could not initialise database")
        return False


# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------
def get_settings() -> Dict:
    try:
        with _connect() as conn:
            row = conn.execute("SELECT * FROM user_settings WHERE id = 1").fetchone()
        if row:
            merged = dict(S.DEFAULT_SETTINGS)
            merged.update({k: row[k] for k in row.keys() if k != "id"})
            return merged
    except sqlite3.Error:
        logger.exception("get_settings failed")
    return dict(S.DEFAULT_SETTINGS)


def save_settings(**values) -> bool:
    allowed = set(S.DEFAULT_SETTINGS)
    values = {k: v for k, v in values.items() if k in allowed}
    if not values:
        return True
    try:
        with _connect() as conn:
            sets = ", ".join(f"{k} = ?" for k in values)
            conn.execute(f"UPDATE user_settings SET {sets} WHERE id = 1", list(values.values()))
        return True
    except sqlite3.Error:
        logger.exception("save_settings failed")
        return False


# --------------------------------------------------------------------------
# Favourites
# --------------------------------------------------------------------------
def insert_favorite_city(name: str, country: str, latitude: float, longitude: float,
                         admin1: str = "") -> bool:
    """True if inserted, False if it already existed (or on error)."""
    try:
        with _connect() as conn:
            cur = conn.execute(
                "INSERT OR IGNORE INTO favorite_cities (name, country, admin1, latitude, longitude, added_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (name, country, admin1, round(latitude, 4), round(longitude, 4), _now()))
            return cur.rowcount > 0
    except sqlite3.Error:
        logger.exception("insert_favorite_city failed")
        return False


def remove_favorite_city(latitude: float, longitude: float) -> bool:
    try:
        with _connect() as conn:
            cur = conn.execute("DELETE FROM favorite_cities WHERE latitude = ? AND longitude = ?",
                               (round(latitude, 4), round(longitude, 4)))
            return cur.rowcount > 0
    except sqlite3.Error:
        logger.exception("remove_favorite_city failed")
        return False


def is_favorite(latitude: float, longitude: float) -> bool:
    try:
        with _connect() as conn:
            row = conn.execute("SELECT 1 FROM favorite_cities WHERE latitude = ? AND longitude = ?",
                               (round(latitude, 4), round(longitude, 4))).fetchone()
        return row is not None
    except sqlite3.Error:
        return False


def get_favorites() -> List[dict]:
    try:
        with _connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM favorite_cities ORDER BY added_at DESC")]
    except sqlite3.Error:
        logger.exception("get_favorites failed")
        return []


# --------------------------------------------------------------------------
# Search history
# --------------------------------------------------------------------------
def insert_search_history(city: str, country: str, latitude: float, longitude: float,
                          admin1: str = "", keep: int = 300) -> bool:
    try:
        with _connect() as conn:
            conn.execute(
                "INSERT INTO search_history (city_name, country, admin1, latitude, longitude, searched_at) "
                "VALUES (?, ?, ?, ?, ?, ?)", (city, country, admin1, latitude, longitude, _now()))
            conn.execute("DELETE FROM search_history WHERE id NOT IN "
                         "(SELECT id FROM search_history ORDER BY id DESC LIMIT ?)", (keep,))
        return True
    except sqlite3.Error:
        logger.exception("insert_search_history failed")
        return False


def get_search_history(limit: int = 100) -> List[dict]:
    try:
        with _connect() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM search_history ORDER BY id DESC LIMIT ?", (limit,))]
    except sqlite3.Error:
        logger.exception("get_search_history failed")
        return []


def delete_search_entry(entry_id: int) -> bool:
    try:
        with _connect() as conn:
            conn.execute("DELETE FROM search_history WHERE id = ?", (entry_id,))
        return True
    except sqlite3.Error:
        return False


def clear_search_history() -> bool:
    try:
        with _connect() as conn:
            conn.execute("DELETE FROM search_history")
        return True
    except sqlite3.Error:
        return False


def find_known_location(name: str) -> Optional[dict]:
    """Look a city name up in favourites / search history (resolves names while offline)."""
    n = name.strip().lower()
    queries = (
        "SELECT name AS city_name, country, admin1, latitude, longitude FROM favorite_cities WHERE lower(name) = ? LIMIT 1",
        "SELECT city_name, country, admin1, latitude, longitude FROM search_history WHERE lower(city_name) = ? "
        "ORDER BY id DESC LIMIT 1",
    )
    try:
        with _connect() as conn:
            for q in queries:
                row = conn.execute(q, (n,)).fetchone()
                if row:
                    return dict(row)
    except sqlite3.Error:
        logger.exception("find_known_location failed")
    return None


# --------------------------------------------------------------------------
# Weather history (snapshots)
# --------------------------------------------------------------------------
def insert_weather_history(city_name: str, temperature: float, feels_like: float, humidity: float,
                           wind_speed: float, pressure: float, weather_condition: str,
                           country: str = "", min_gap_minutes: int = 20, keep: int = 5000) -> bool:
    """Store a snapshot, skipping it if the same city was recorded very recently."""
    try:
        with _connect() as conn:
            last = conn.execute(
                "SELECT recorded_at FROM weather_history WHERE city_name = ? AND country = ? "
                "ORDER BY id DESC LIMIT 1", (city_name, country)).fetchone()
            if last:
                try:
                    age = datetime.now() - datetime.fromisoformat(last["recorded_at"])
                    if age < timedelta(minutes=min_gap_minutes):
                        return False
                except ValueError:
                    pass
            conn.execute(
                "INSERT INTO weather_history (city_name, country, temperature, feels_like, humidity, "
                "wind_speed, pressure, weather_condition, recorded_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (city_name, country, temperature, feels_like, humidity, wind_speed, pressure,
                 weather_condition, _now()))
            conn.execute("DELETE FROM weather_history WHERE id NOT IN "
                         "(SELECT id FROM weather_history ORDER BY id DESC LIMIT ?)", (keep,))
        return True
    except sqlite3.Error:
        logger.exception("insert_weather_history failed")
        return False


def get_weather_history(city: Optional[str] = None, limit: int = 500) -> List[dict]:
    """Oldest-first list (ready for charting)."""
    try:
        with _connect() as conn:
            if city:
                rows = conn.execute(
                    "SELECT * FROM (SELECT * FROM weather_history WHERE city_name = ? "
                    "ORDER BY id DESC LIMIT ?) ORDER BY id ASC", (city, limit))
            else:
                rows = conn.execute(
                    "SELECT * FROM (SELECT * FROM weather_history ORDER BY id DESC LIMIT ?) "
                    "ORDER BY id ASC", (limit,))
            return [dict(r) for r in rows]
    except sqlite3.Error:
        logger.exception("get_weather_history failed")
        return []


def get_history_cities() -> List[str]:
    try:
        with _connect() as conn:
            return [r[0] for r in conn.execute(
                "SELECT DISTINCT city_name FROM weather_history ORDER BY city_name COLLATE NOCASE")]
    except sqlite3.Error:
        return []


def clear_weather_history() -> bool:
    try:
        with _connect() as conn:
            conn.execute("DELETE FROM weather_history")
        return True
    except sqlite3.Error:
        return False


# --------------------------------------------------------------------------
# Raw payload cache (enables offline start-up)
# --------------------------------------------------------------------------
def save_cache(key: str, payload: str) -> bool:
    try:
        with _connect() as conn:
            conn.execute("INSERT OR REPLACE INTO weather_cache (cache_key, payload, fetched_at) VALUES (?,?,?)",
                         (key, payload, _now()))
            conn.execute("DELETE FROM weather_cache WHERE cache_key NOT IN "
                         "(SELECT cache_key FROM weather_cache ORDER BY fetched_at DESC LIMIT 40)")
        return True
    except sqlite3.Error:
        logger.exception("save_cache failed")
        return False


def load_cache(key: str) -> Optional[str]:
    try:
        with _connect() as conn:
            row = conn.execute("SELECT payload FROM weather_cache WHERE cache_key = ?", (key,)).fetchone()
        return row["payload"] if row else None
    except sqlite3.Error:
        return None


def clear_cache() -> bool:
    try:
        with _connect() as conn:
            conn.execute("DELETE FROM weather_cache")
        return True
    except sqlite3.Error:
        return False
