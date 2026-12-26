"""SQLite connection management, schema creation, safe migrations, and demo seeding."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from flask import current_app, g

from config import DATABASE_PATH, DEFAULT_SETTINGS, SCHEMA_PATH, SEED_PATH, UPLOAD_FOLDER

_memory_lock = threading.Lock()
_memory_conn: sqlite3.Connection | None = None

_BIRD_MIGRATION_COLUMNS = (
    ("size_category", "TEXT NOT NULL DEFAULT 'medium'"),
    ("region", "TEXT NOT NULL DEFAULT 'North America'"),
    ("characteristics", "TEXT NOT NULL DEFAULT ''"),
    ("distribution", "TEXT NOT NULL DEFAULT ''"),
    ("interesting_facts", "TEXT NOT NULL DEFAULT ''"),
    ("migration_note", "TEXT NOT NULL DEFAULT ''"),
    ("is_sample_data", "INTEGER NOT NULL DEFAULT 1"),
)

_SIGHTING_MIGRATION_COLUMNS = (
    ("user_id", "INTEGER REFERENCES users(id) ON DELETE SET NULL"),
)

_IDENTIFICATION_MIGRATION_COLUMNS = (
    ("source", "TEXT NOT NULL DEFAULT 'field_guide'"),
    ("uncertain", "INTEGER NOT NULL DEFAULT 0"),
)


def connect(db_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection configured for rows-as-dicts and foreign keys."""
    path = str(db_path)
    conn = sqlite3.connect(
        path,
        detect_types=sqlite3.PARSE_DECLTYPES,
        check_same_thread=path == ":memory:",
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _ensure_columns(conn: sqlite3.Connection, table: str, columns: tuple[tuple[str, str], ...]) -> None:
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for name, definition in columns:
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


def _migrate_existing_tables(conn: sqlite3.Connection) -> None:
    """Add newer v2 columns safely to pre-existing SQLite databases."""
    tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    if "birds" in tables:
        _ensure_columns(conn, "birds", _BIRD_MIGRATION_COLUMNS)
    if "sightings" in tables:
        _ensure_columns(conn, "sightings", _SIGHTING_MIGRATION_COLUMNS)
    if "identifications" in tables:
        _ensure_columns(conn, "identifications", _IDENTIFICATION_MIGRATION_COLUMNS)


def _apply_schema_and_seed(conn: sqlite3.Connection, seed: bool = True) -> None:
    # Migrate existing v1 tables before running schema.sql indexes that reference new columns.
    _migrate_existing_tables(conn)
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    if seed:
        count = conn.execute("SELECT COUNT(*) FROM birds").fetchone()[0]
        mig_count = conn.execute("SELECT COUNT(*) FROM migration_routes").fetchone()[0]
        loc_count = conn.execute("SELECT COUNT(*) FROM birding_locations").fetchone()[0]
        if count == 0:
            conn.executescript(SEED_PATH.read_text(encoding="utf-8"))
        elif mig_count == 0 or loc_count == 0:
            conn.executescript(SEED_PATH.read_text(encoding="utf-8"))
        # Backfill rich fields on upgraded v1 bird rows if still blank.
        blank_chars = conn.execute(
            "SELECT COUNT(*) FROM birds WHERE characteristics = ''"
        ).fetchone()[0]
        if blank_chars > 0:
            _backfill_bird_details(conn)
    for key, value in DEFAULT_SETTINGS.items():
        conn.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
            (key, value),
        )
    conn.commit()


def _backfill_bird_details(conn: sqlite3.Connection) -> None:
    """Populate v2 descriptive fields on existing starter bird records without overwriting custom data."""
    temp = connect(":memory:")
    try:
        temp.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        temp.executescript(SEED_PATH.read_text(encoding="utf-8"))
        rows = temp.execute(
            """
            SELECT common_name, size_category, region, characteristics,
                   distribution, interesting_facts, migration_note
            FROM birds
            """
        ).fetchall()
        for row in rows:
            conn.execute(
                """
                UPDATE birds
                SET size_category = CASE WHEN size_category = '' OR size_category = 'medium' THEN ? ELSE size_category END,
                    region = CASE WHEN region = '' THEN ? ELSE region END,
                    characteristics = CASE WHEN characteristics = '' THEN ? ELSE characteristics END,
                    distribution = CASE WHEN distribution = '' THEN ? ELSE distribution END,
                    interesting_facts = CASE WHEN interesting_facts = '' THEN ? ELSE interesting_facts END,
                    migration_note = CASE WHEN migration_note = '' THEN ? ELSE migration_note END
                WHERE common_name = ? AND characteristics = ''
                """,
                (
                    row["size_category"],
                    row["region"],
                    row["characteristics"],
                    row["distribution"],
                    row["interesting_facts"],
                    row["migration_note"],
                    row["common_name"],
                ),
            )
    finally:
        temp.close()


def _memory_connection(seed: bool = True) -> sqlite3.Connection:
    global _memory_conn
    with _memory_lock:
        if _memory_conn is None:
            _memory_conn = connect(":memory:")
            _apply_schema_and_seed(_memory_conn, seed=seed)
        return _memory_conn


def init_db(db_path: str | Path | None = None, *, seed: bool = True, reset: bool = False) -> Path | str:
    """Create the database file, tables, and (optionally) starter data."""
    if db_path is not None:
        path = db_path
    elif current_app:
        path = current_app.config["DATABASE"]
    else:
        path = DATABASE_PATH
    if str(path) == ":memory:":
        if reset:
            global _memory_conn
            with _memory_lock:
                if _memory_conn is not None:
                    _memory_conn.close()
                _memory_conn = None
        return _memory_connection(seed=seed)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

    conn = connect(path)
    try:
        if reset:
            conn.executescript(
                """
                PRAGMA foreign_keys = OFF;
                DROP TABLE IF EXISTS migration_routes;
                DROP TABLE IF EXISTS birding_locations;
                DROP TABLE IF EXISTS app_settings;
                DROP TABLE IF EXISTS favorites;
                DROP TABLE IF EXISTS sightings;
                DROP TABLE IF EXISTS identifications;
                DROP TABLE IF EXISTS birds;
                DROP TABLE IF EXISTS users;
                PRAGMA foreign_keys = ON;
                """
            )
        _apply_schema_and_seed(conn, seed=seed)
    finally:
        conn.close()
    return path


def get_db() -> sqlite3.Connection:
    """Return the request-scoped connection (shared for in-memory test DBs)."""
    db_path = current_app.config["DATABASE"]
    if str(db_path) == ":memory:":
        return _memory_connection(
            seed=not current_app.config.get("BIRDBUDDY_SKIP_SEED", False)
        )
    if "db" not in g:
        g.db = connect(db_path)
        _apply_schema_and_seed(
            g.db, seed=not current_app.config.get("BIRDBUDDY_SKIP_SEED", False)
        )
    return g.db


def close_db(_exception: BaseException | None = None) -> None:
    """Close the per-request connection when the request ends."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def reset_demo_data() -> None:
    """Clear user data and restore the starter guide, sightings, routes, locations, and settings."""
    db = get_db()
    db.execute("DELETE FROM sightings")
    db.execute("DELETE FROM identifications")
    db.execute("DELETE FROM favorites")
    db.execute("DELETE FROM migration_routes")
    db.execute("DELETE FROM birding_locations")
    db.execute("DELETE FROM birds")
    db.execute("DELETE FROM app_settings")
    db.executescript(SEED_PATH.read_text(encoding="utf-8"))
    for key, value in DEFAULT_SETTINGS.items():
        db.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
            (key, value),
        )
    db.commit()
