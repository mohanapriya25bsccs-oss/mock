# BirdBuddy 🐦

A **mobile-first backyard bird logbook, field guide, and AI-ready identification PWA** built with HTML5, CSS3, vanilla JavaScript, Python Flask, and SQLite. No Flutter, no React, and no build step required.

BirdBuddy lives in `BirdBuddy/` at the workspace root. Pre-existing workspace folders (`BuddyBird/`) are preserved untouched.

---

## Project Objectives

1. Provide a fast, accessible, nature-inspired **mobile-first Progressive Web App** installable on Android browsers.
2. Enable personal birdwatching workflows: sighting journal, photo uploads, sorting/filtering, favorites, and a deduplicated Life List.
3. Integrate **genuine, backend-secured AI vision** (Gemini or OpenAI) and **BirdNET-based bird-call audio recognition** using environment variables—never exposing API keys to clients and never fabricating predictions when unconfigured.
4. Provide educational bird discovery with search suggestions, multi-criteria filters, rich 10-field species profiles, an AI Bird Information Assistant grounded in bird records, seasonal migration notes, and an approximate public birdwatching map.
5. Enforce practical web security: password hashing, session fingerprinting, CSRF tokens across HTML forms and API mutations, real file header (magic-byte + Pillow) upload validation, login throttling, and environment-based secrets.

---

## Technologies

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3 custom properties (light/dark/system themes), vanilla ES6 JavaScript |
| PWA | Web App Manifest (`manifest.json`), Service Worker (`sw.js`, cache `birdbuddy-v12`), offline fallback |
| Mapping | Leaflet 1.9.4 + OpenStreetMap tiles (with offline-friendly location directory fallback) |
| Backend | Python 3 + Flask 3 (Jinja2 templates + JSON REST API) |
| Database | SQLite 3 (`database/birdbuddy.db`) with automatic idempotent schema migration & sample seeding |
| Image / Audio | Pillow validation, optional Gemini/OpenAI Vision APIs, optional BirdNET HTTP API or `birdnetlib` |
| Security | PBKDF2-HMAC-SHA256 hashing, per-session CSRF tokens, User-Agent session fingerprinting, magic-byte validation |
| Testing | Python `unittest` (38 automated tests), Node syntax check (`node --check`) |

---

## Features (Prompts 1–30)

- **Foundation & PWA (1–5)**: Installable manifest with 192/512 px standard & maskable icons, Android install banner, service worker offline shell, forest-green/cream/earthy UI, animated splash screen (`/splash` + first-launch overlay with *"Discover. Identify. Explore."*), and landing homepage (`/`).
- **Navigation, Dashboard & Accounts (6–10)**: 6-tab mobile bottom nav (`Home`, `Identify`, `Explore`, `Sightings`, `Life List`, `Profile`) plus quick-add FAB; SQLite-backed personalized dashboard (`/dashboard`); registration (`/register`), secure login/logout (`/login`, `/logout`), and personal profile (`/profile`).
- **AI Bird Identification & Audio (11–17)**:
  - Camera capture (`getUserMedia` rear viewfinder with permission-on-demand, capture/retake/close, `capture="environment"` fallback) and gallery upload with live preview.
  - Genuine **backend AI vision** (`backend/ai_service.py`) supporting **Google Gemini** (`GEMINI_API_KEY`) and **OpenAI** (`OPENAI_API_KEY`).
  - Dedicated strict endpoint `POST /api/identify/vision` that returns HTTP `503` when no AI key is configured (never fabricates results).
  - Transparent local field-guide matcher labeled clearly as *On-device guide matcher* when using clues without an AI API key.
  - Full **10-field result cards**: common name, scientific name, family, confidence, habitat, diet, physical characteristics, geographic distribution, conservation status, and interesting facts, plus **multiple candidates and uncertainty warnings**.
  - **Non-bird & quality validation**: rejects spoofed/corrupted images via magic-byte + Pillow decoding; reports *"No confident bird identification found."* with a retry button when non-bird, blurry, or low confidence.
  - **AI Bird Information Assistant** (`POST /api/assistant`) on both identification results and `/guide/<id>` pages, grounded in bird record fields with explicit uncertainty notes.
  - **Audio Bird Identification** (`POST /api/identify/audio`) with browser `MediaRecorder` recording, file upload (`WAV/MP3/OGG/FLAC/M4A/WEBM`, max 10 MB), metadata inspection, and genuine BirdNET integration (`BIRDBUDDY_BIRDNET_URL` or local `birdnetlib`). Honestly reports `not_configured` when unavailable.
- **Bird Discovery (18–22)**: Expanded SQLite bird database labeled as **sample data**; Explore Birds (`/guide`) with short descriptions; **instant search suggestions** (`/api/birds/suggest`); filters for **habitat, family, size, region, conservation status, and favorites**; rich individual bird profile pages (`/guide/<id>`).
- **Personal Birdwatching (23–26)**: Sighting journal associated with logged-in users (`user_id` isolation while keeping shared sample records visible); sighting history with **search, sorting (`newest`, `oldest`, `name_asc`, `name_desc`, `count_desc`), inline edit & delete**; deduplicated **Life List** (`/life-list`) combining guide species, custom sightings, and identified species; favorite birds (`/favorites`).
- **Migration & Maps (27–28)**:
  - **Bird Migration** (`/migration`): seasonal routes clearly tagged as **Verified general pattern** vs **Illustrative sample** with an explicit non-realtime disclaimer.
  - **Birdwatching Map** (`/map`): Leaflet + OpenStreetMap showing approximate public wetlands, lakes, forests, and nature reserves, permission-gated *Use my location* button (kept private on-device), and offline-friendly directory list.
- **Security & Testing (29–30)**: CSRF enforcement on forms and state-changing API routes, real image/audio header validation, `Permissions-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `.env.example`, default secret key warning, and 38 automated tests.

---

## Folder Structure

```text
BirdBuddy/
├── app.py                     # Flask app factory, security headers, error handlers, PWA routes
├── run.py                     # Dev server entrypoint
├── config.py                  # Environment config (.env support), upload limits, AI/BirdNET settings
├── .env.example               # Template for environment variables (never commit .env)
├── requirements.txt           # Python dependencies
├── backend/
│   ├── ai_service.py          # Gemini/OpenAI vision + grounded Bird Information Assistant
│   ├── audio_service.py       # BirdNET HTTP / local birdnetlib integration & audio metadata
│   ├── auth.py                # Validation, PBKDF2 hashing, CSRF, session fingerprinting, throttling
│   ├── db.py                  # SQLite connection, idempotent v1→v2 migration, seeding
│   ├── identification.py      # Transparent local clue/color field-guide matcher
│   ├── models.py              # Validation & queries (birds, sightings, life list, migration, map)
│   ├── routes.py              # HTML views blueprint
│   ├── api.py                 # JSON REST API blueprint
│   └── uploads.py             # Magic-byte + Pillow image/audio validation & safe storage
├── database/
│   ├── schema.sql             # SQLite schema (v2)
│   ├── seed.sql               # 12 sample birds, 8 sightings, 7 migration routes, 8 public map sites
│   └── birdbuddy.db           # Auto-created / migrated SQLite database
├── templates/                 # Jinja2 templates (incl. _identify.html, guide.html, migration.html, map.html)
├── static/
│   ├── css/                   # Design tokens, base, layout, components, pages, features.css, etc.
│   ├── js/                    # app.js, identify.js, guide.js, map.js, auth.js, sightings.js, splash.js, form.js
│   ├── img/                   # PWA PNG icons (192/512 + maskable), SVG portraits & hero art
│   ├── uploads/               # User sighting photos (gitignored)
│   ├── manifest.json          # PWA manifest
│   └── sw.js                  # Service worker (cache birdbuddy-v12)
├── scripts/                   # init_db.py, generate_icons.py, generate_bird_art.py
├── tests/test_app.py          # 38 automated unit & integration tests
└── docs/                      # Feature-specific docs
```

---

## Installation & Execution

```powershell
cd BirdBuddy
python -m pip install -r requirements.txt
Copy-Item .env.example .env   # optional: add secret key, Gemini/OpenAI key, or BirdNET URL
python run.py
```

Open <http://127.0.0.1:5000>.

Reset database to fresh sample seed data:

```powershell
python scripts/init_db.py --reset
```

Run tests:

```powershell
python -m unittest tests/test_app.py -v
```

---

## Database Information

SQLite database at `database/birdbuddy.db` (auto-migrated on startup by `backend/db.py`):

- **`birds`** — 12 starter sample species (`is_sample_data = 1`) with `size_category`, `region`, `characteristics`, `distribution`, `interesting_facts`, `migration_note`, and `conservation_status`.
- **`users`** — registered accounts with PBKDF2-HMAC-SHA256 password hashes.
- **`sightings`** — user-associated (`user_id`) sightings with photo filename, date/time, location, count, weather, and notes.
- **`favorites`** — saved favorite bird IDs.
- **`identifications`** — identification history with `source` (`ai_vision` / `field_guide`) and `uncertain` flag.
- **`migration_routes`** — seasonal educational routes tagged `verified_general` or `illustrative_sample`.
- **`birding_locations`** — approximate public wetlands, lakes, forests, and nature reserves (`is_approximate = 1`).
- **`app_settings`** — profile name, theme, and units.

---

## AI API & BirdNET Configuration

Copy `.env.example` to `.env` and configure whichever backend services you want to enable. Keys stay **strictly on the Flask backend** and are never sent to HTML or JavaScript.

| Variable | Default | Purpose |
|---|---|---|
| `BIRDBUDDY_SECRET_KEY` | dev placeholder | Set to a long random secret in production |
| `BIRDBUDDY_COOKIE_SECURE` | `0` | Set `1` when serving over HTTPS |
| `BIRDBUDDY_AI_PROVIDER` | `auto` | `auto`, `gemini`, `openai`, or `none` |
| `GEMINI_API_KEY` | unset | Enables Google Gemini Vision & Assistant |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model override |
| `OPENAI_API_KEY` | unset | Enables OpenAI Vision & Assistant |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model override |
| `BIRDBUDDY_BIRDNET_URL` | unset | External BirdNET HTTP analysis endpoint |
| `BIRDBUDDY_BIRDNET_API_KEY` | unset | Optional Bearer token for BirdNET endpoint |

Without `GEMINI_API_KEY` / `OPENAI_API_KEY`:
- `POST /api/identify/vision` returns HTTP `503` (`not_configured`).
- `POST /api/identify` with clues transparently uses the local field-guide matcher and clearly labels uncertain results.
- `POST /api/assistant` answers strictly from verified local SQLite bird-record fields and notes the limitation.

Without `BIRDBUDDY_BIRDNET_URL` or local `birdnetlib`:
- `POST /api/identify/audio` validates the audio file, extracts metadata (including WAV duration/sample rate), and returns HTTP `503` (`not_configured`) with zero fabricated results.

---

## Verification & Testing Status

- **Automated tests**: `python -m unittest tests/test_app.py -v` → **38 tests run, OK**.
- **JavaScript syntax**: `node --check` passed on all 9 JS files (`app.js`, `auth.js`, `form.js`, `guide.js`, `identify.js`, `map.js`, `sightings.js`, `splash.js`, `sw.js`).
- **Database migration**: `scripts/init_db.py` migrated existing `database/birdbuddy.db` cleanly (`12` birds, `7` migration routes, `8` public locations, new `birds` and `sightings.user_id` columns present).
- **Not live-tested in this environment**:
  - Live cloud Gemini/OpenAI API calls (tested via mocked responses; real API keys not present).
  - Live BirdNET inference (tested honest `503 not_configured` and mocked HTTP response; no BirdNET server or `birdnetlib` installed).
  - Physical Android camera/microphone/geolocation hardware prompts and interactive Leaflet tile rendering over the internet.

---

## Remaining Optional Work

- Supply real `GEMINI_API_KEY` or `OPENAI_API_KEY` in `.env` for live AI vision & assistant calls.
- Connect a BirdNET HTTP service (`BIRDBUDDY_BIRDNET_URL`) or install `birdnetlib` for live audio species recognition.
- Replace the 12 SVG starter portraits with licensed real bird photographs if desired.
- Set up HTTPS, a strong `BIRDBUDDY_SECRET_KEY`, and a shared rate-limit store if deploying publicly across multiple workers.
