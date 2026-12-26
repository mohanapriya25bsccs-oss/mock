# BirdBuddy — Phase 2: Personalized User Dashboard (Prompt 7)

`/dashboard` is a personal, SQLite-backed birding dashboard showing the user's totals, favourite birds, recently identified birds, and birdwatching statistics in real time. A "Full dashboard" link also connects the dashboard summary on the `/` homepage to this screen.

## What is displayed

| Section | Source in SQLite | Details |
|---|---|---|
| Greeting & summary | `app_settings.profile_name`, `sightings`, `birds` | Personalized welcome plus total sightings, unique species, and distinct locations. |
| Key numbers | `get_stats()`, `identifications` | **Total sightings**, **Unique species**, **Favourite birds**, **Identifications** (with guide-explored %). |
| Favourite birds | `favorites` ⋈ `birds` ⋈ `sightings` | Rounded portrait cards with species name, Latin name, sighting count, last-seen date, profile link, and pre-filled "Log sighting" action. |
| Recently identified birds | `identifications` ⋈ `birds`, then `sightings` | Distinct recently matched species (AI match first, logged species as fallback) with portrait, confidence, clue summary, timestamp, profile and quick-log actions. |
| Birdwatching statistics | `sightings`, `birds`, `identifications` | 7-day bar chart, field-guide completion progress bar, sightings in last 30 days, days spent birding, distinct locations, families seen, AI matches saved, busiest weekday, top locations, and most-spotted species. |
| Recent sightings | `sightings` | Five most recent logbook cards with "View all". |

Every link and button on the page resolves to a real route.

## SQLite integration

- New table `identifications` in `database/schema.sql`:
  `id`, `bird_id` (FK → `birds(id)`, `ON DELETE SET NULL`), `common_name`, `confidence`, `clue_summary`, `created_at`, plus `idx_identifications_created_at`.
- `backend/models.py`:
  - `get_favorite_birds()` — favourites joined with species details and sighting counts.
  - `record_identification(bird, confidence, clue_summary)` — inserts a match into `identifications`.
  - `get_recent_identifications(limit)` — recent AI matches joined with guide species.
  - `get_dashboard_data()` — single aggregated payload (`stats`, `favorite_birds`, `recent_identifications`, `recently_identified`, `recent_sightings`, `statistics`).
  - `export_data()` now includes `identifications` in JSON backups.
- `backend/api.py`:
  - `POST /api/identify` records the top match (with the submitted clues) into `identifications` so every identification appears on the dashboard.
  - `GET /api/dashboard` exposes the same aggregated payload as JSON.
- `backend/db.py`: `restore_demo_data()` clears `identifications`; `database/seed.sql` seeds four example matches so a fresh database has immediate dashboard history. Reset with `python scripts/init_db.py --reset`.

## Frontend

- `templates/dashboard.html` + `static/css/dashboard.css` — mobile-first, responsive from 2 KPI columns on phones to 4 on desktop, with dark-theme tokens, progress animations, and `prefers-reduced-motion` support.
- Accessible from the Home page **Full dashboard** link, the Profile **Your Dashboard** shortcut, and the "Your dashboard" link shown after an identification result.
- The same SQLite `identifications` rows power the dedicated **Identification history** list on `/identify` (and `GET /api/identifications`), refreshed automatically after every match; see [IDENTIFICATION.md](IDENTIFICATION.md).

## Offline

Service worker `birdbuddy-v11` precaches `/dashboard` and `static/css/dashboard.css`, so the last-known dashboard HTML and live SQLite-backed data (via `/api/dashboard` when online) work smoothly in the installed Android PWA.
