# Data Model

SQLite database: `database/birdbuddy.db` (override with `BIRDBUDDY_DB`).

## Tables

### `birds` — built-in field guide

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | Autoincrement |
| `common_name` | TEXT NOT NULL UNIQUE | e.g. `American Robin` |
| `scientific_name` | TEXT NOT NULL | Binomial Latin name |
| `family` | TEXT NOT NULL | Filterable grouping |
| `habitat`, `description`, `diet` | TEXT | Species facts |
| `size_cm` | INTEGER | Typical length |
| `conservation_status` | TEXT | Default `Least Concern` |
| `color_hex` | TEXT | Accent color for cards |
| `icon` | TEXT | Emoji fallback illustration |
| `photo_path` | TEXT NOT NULL DEFAULT `''` | Species portrait URL (e.g. `/static/img/birds/american-robin.svg`) |
| `created_at` | TEXT | `datetime('now')` |

### `sightings` — user logbook

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | Autoincrement |
| `bird_id` | INTEGER FK → `birds(id)` | Nullable; `ON DELETE SET NULL` |
| `common_name` | TEXT NOT NULL | Snapshot so custom/deleted species stay readable |
| `location` | TEXT NOT NULL | Default `Backyard` |
| `observed_at` | TEXT NOT NULL | Normalized `YYYY-MM-DDTHH:MM` |
| `count` | INTEGER NOT NULL | `CHECK (count > 0)`, default 1 |
| `weather`, `notes`, `photo_filename` | TEXT | Optional details |
| `created_at`, `updated_at` | TEXT | Timestamps |

### `favorites` — saved species

| Column | Type | Notes |
|---|---|---|
| `bird_id` | INTEGER PK FK → `birds(id)` | `ON DELETE CASCADE` |
| `created_at` | TEXT | Timestamp |

### `app_settings` — key/value preferences

| Column | Type | Notes |
|---|---|---|
| `key` | TEXT PK | `profile_name`, `theme`, `units` |
| `value` | TEXT | User preference |
| `updated_at` | TEXT | Timestamp |

### `identifications` — recent AI matches

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | Autoincrement |
| `bird_id` | INTEGER FK → `birds(id)` | Nullable; `ON DELETE SET NULL` |
| `common_name` | TEXT NOT NULL | Top match name snapshot |
| `confidence` | INTEGER NOT NULL | Match score 0–100 |
| `clue_summary` | TEXT | Clues submitted to `/api/identify` |
| `created_at` | TEXT | Timestamp |

### `users` — registered accounts

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | Autoincrement |
| `name` | TEXT NOT NULL | 2–60 characters |
| `email` | TEXT NOT NULL UNIQUE | Normalized lowercase, `COLLATE NOCASE` |
| `password_hash` | TEXT NOT NULL | `pbkdf2_sha256$<iterations>$<salt>$<digest>` — never plaintext |
| `created_at`, `updated_at` | TEXT | Timestamps |

## Relationships

```text
users are independent of the shared demo logbook; guest browsing needs no account
birds (1) ──< sightings (N)         optional link; sightings keep a name snapshot
birds (1) ──< favorites (N)         effectively 0..1 per bird (PK on bird_id)
birds (1) ──< identifications (N)   history of top identification matches
```

## Indexes

- `idx_users_email` — case-insensitive unique email lookup; user sessions store only `user_id`, `_fingerprint`, `_auth_at`, and `csrf_token` (signed cookie, no server-side session table)
- `idx_identifications_created_at` — recent identification history
- `idx_sightings_observed_at` — chronological listing and date-range filters
- `idx_sightings_bird_id` — species sighting history
- `idx_sightings_location` — location filter
- `idx_birds_family`, `idx_birds_common_name` — guide filtering and sorting

## Schema & seed management

- `database/schema.sql` uses `CREATE TABLE IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS`, so startup initialization is idempotent.
- `database/seed.sql` is applied only when `birds` is empty or when demo data is restored. It seeds 12 species, 3 favorites, 8 recent sample sightings (relative timestamps), 4 sample identifications, and 3 settings.
- `backend/db.py` owns connections: one connection per request for file databases, a shared thread-safe connection for in-memory test databases, with `PRAGMA foreign_keys = ON` on every connection.
- There is no migration framework yet; future schema changes should add versioned `ALTER TABLE` steps in `backend/db.py` alongside updates to `schema.sql`.
