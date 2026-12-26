-- BirdBuddy SQLite schema (v2)
-- Idempotent: safe to run on every startup.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS birds (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    common_name         TEXT NOT NULL UNIQUE,
    scientific_name     TEXT NOT NULL,
    family              TEXT NOT NULL,
    habitat             TEXT NOT NULL DEFAULT '',
    description         TEXT NOT NULL DEFAULT '',
    diet                TEXT NOT NULL DEFAULT '',
    size_cm             INTEGER,
    size_category       TEXT NOT NULL DEFAULT 'medium',
    region              TEXT NOT NULL DEFAULT 'North America',
    characteristics     TEXT NOT NULL DEFAULT '',
    distribution        TEXT NOT NULL DEFAULT '',
    interesting_facts   TEXT NOT NULL DEFAULT '',
    migration_note      TEXT NOT NULL DEFAULT '',
    conservation_status TEXT NOT NULL DEFAULT 'Least Concern',
    is_sample_data      INTEGER NOT NULL DEFAULT 1,
    color_hex           TEXT NOT NULL DEFAULT '#4F8A6B',
    icon                TEXT NOT NULL DEFAULT '🐦',
    photo_path          TEXT NOT NULL DEFAULT '',
    created_at          TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT NOT NULL,
    email          TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash  TEXT NOT NULL,
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sightings (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER REFERENCES users(id) ON DELETE SET NULL,
    bird_id        INTEGER REFERENCES birds(id) ON DELETE SET NULL,
    common_name    TEXT NOT NULL,
    location       TEXT NOT NULL DEFAULT 'Backyard',
    observed_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M', 'now')),
    count          INTEGER NOT NULL DEFAULT 1 CHECK (count > 0),
    weather        TEXT NOT NULL DEFAULT '',
    notes          TEXT NOT NULL DEFAULT '',
    photo_filename TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS favorites (
    bird_id    INTEGER PRIMARY KEY REFERENCES birds(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS app_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS identifications (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    bird_id      INTEGER REFERENCES birds(id) ON DELETE SET NULL,
    common_name  TEXT NOT NULL,
    confidence   INTEGER NOT NULL DEFAULT 0,
    clue_summary TEXT NOT NULL DEFAULT '',
    source       TEXT NOT NULL DEFAULT 'field_guide',
    uncertain    INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS migration_routes (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bird_id          INTEGER REFERENCES birds(id) ON DELETE SET NULL,
    species_name     TEXT NOT NULL,
    scientific_name  TEXT NOT NULL DEFAULT '',
    season           TEXT NOT NULL,
    flyway           TEXT NOT NULL,
    origin_region    TEXT NOT NULL,
    destination      TEXT NOT NULL,
    timing_window    TEXT NOT NULL,
    distance_note    TEXT NOT NULL DEFAULT '',
    education_note   TEXT NOT NULL DEFAULT '',
    data_status      TEXT NOT NULL DEFAULT 'verified_general'
);

CREATE TABLE IF NOT EXISTS birding_locations (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL UNIQUE,
    category         TEXT NOT NULL,
    region           TEXT NOT NULL,
    latitude         REAL NOT NULL,
    longitude        REAL NOT NULL,
    description      TEXT NOT NULL DEFAULT '',
    notable_species  TEXT NOT NULL DEFAULT '',
    best_season      TEXT NOT NULL DEFAULT 'Year-round',
    is_approximate   INTEGER NOT NULL DEFAULT 1
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_identifications_created_at ON identifications(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_sightings_observed_at ON sightings(observed_at DESC);
CREATE INDEX IF NOT EXISTS idx_sightings_bird_id ON sightings(bird_id);
CREATE INDEX IF NOT EXISTS idx_sightings_user_id ON sightings(user_id);
CREATE INDEX IF NOT EXISTS idx_sightings_location ON sightings(location);
CREATE INDEX IF NOT EXISTS idx_birds_family ON birds(family);
CREATE INDEX IF NOT EXISTS idx_birds_common_name ON birds(common_name);
CREATE INDEX IF NOT EXISTS idx_birds_region ON birds(region);
CREATE INDEX IF NOT EXISTS idx_birds_size ON birds(size_category);
CREATE INDEX IF NOT EXISTS idx_migration_season ON migration_routes(season);
CREATE INDEX IF NOT EXISTS idx_locations_category ON birding_locations(category);
