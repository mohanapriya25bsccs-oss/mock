# BirdBuddy — Implementation Plan

## Goal

Deliver a complete, self-contained mobile-first web application for recording backyard bird sightings and browsing a local field guide, using HTML, CSS, vanilla JavaScript, Python Flask, and SQLite. No Flutter, no React, no external CDN dependencies. Existing workspace folders remain untouched.

## Screens & navigation

| Screen | Route | Purpose |
|---|---|---|
| Splash screen | `/splash` (plus first-launch overlay on `/`) | Logo, bird illustration, "Discover. Identify. Explore.", loading animation, redirect home |
| Landing homepage | `/` | Full-bleed hero, bird photography, introduction, feature highlights, AI identification shortcut, section navigation, quick links |
| Home / Dashboard | `/#logbook` (on `/`) | Stats, 7-day chart, recent sightings, bird of the day, top species |
| Identify | `/identify` | Dedicated AI identification studio: camera/gallery capture, preview, Identify button, loading animation, identification history (shared partial with homepage) |
| Logbook / Sightings | `/sightings` | Searchable, filterable, paginated sightings list |
| Life List | `/life-list` | Personal species checklist with seen/to-discover progress |
| Profile | `/profile` | User details, total sightings, species discovered, favourite birds, personal birdwatching activity, milestones, and shortcuts |
| Personalized Dashboard | `/dashboard` | Total sightings, unique species, favourites, recently identified birds, and SQLite birdwatching statistics |
| Register | `/register` | Name, email, password & confirmation with validation and duplicate-email protection |
| Sign in / Sign out | `/login`, `/logout` | Email + password authentication, hashed password verification, session management |
| Add / Edit sighting | `/sightings/new`, `/sightings/<id>/edit` | Form with guide picker, date/time, count, location, weather, notes, photo |
| Sighting detail | `/sightings/<id>` | Full sighting record with edit/delete actions |
| Field Guide | `/guide` | Searchable bird catalog with family and favorites filters |
| Bird detail | `/guide/<id>` | Species profile, quick facts, and personal sighting history |
| Favorites | `/favorites` | Saved species for quick access |
| Settings | `/settings` | Profile name, theme, units, data export, demo reset |

Bottom navigation (mobile): **Home · Identify · Explore · Sightings · Life List · Profile** plus a floating **+** quick-add button. On screens ≥960 px, bottom navigation is replaced by a top navigation bar.

## Data & persistence

- SQLite database (`database/birdbuddy.db`) created automatically from `database/schema.sql` and seeded from `database/seed.sql` when empty.
- Tables: `birds`, `sightings`, `favorites`, `identifications`, `app_settings`, `users` (see [docs/DATA_MODEL.md](docs/DATA_MODEL.md)).
- Foreign keys enforced; sightings keep a `common_name` snapshot so custom species and deleted guide entries remain legible.
- Photo uploads are stored locally in `static/uploads` with randomized filenames and extension whitelisting.
- Progressive enhancement: all primary flows work server-side; JavaScript adds instant favorites, live filtering, photo previews, theme switching, and offline shell caching.

## Theme & responsiveness

- CSS custom properties in `static/css/tokens.css` with light and dark themes plus `prefers-color-scheme: system`.
- Mobile-first breakpoints at 640 px (tablet) and 960 px (desktop); touch targets ≥44 px; safe-area insets for notched phones.
- Inline SVG icon sprite and SVG assets — zero network font or icon dependencies.

## Milestones (completed)

| Milestone | Delivered |
|---|---|
| M1 — Foundation | Config, SQLite schema/seed, app factory, entrypoint, DB init CLI |
| M2 — Backend logic | Validation, CRUD models, stats, settings, export, safe uploads |
| M3 — Views & API | HTML blueprints, JSON API, error handlers, PWA manifest & service worker |
| M4 — Frontend | Base layout, responsive CSS, all 10 Jinja2 templates, 3 vanilla JS modules |
| M5 — Tests & docs | 9 integration tests, README, setup/API/data-model/user-guide documentation |
| M6 — Verification | `unittest` suite green, all routes and static assets returning 200, JS syntax checked |
| M7 — PWA architecture (Prompt 2) | Installable manifest with 192/512 PNG + maskable icons, `beforeinstallprompt` install banner and Settings action, SW v2 with offline fallback page, Android viewport/meta settings, `docs/PWA.md`, 4 PWA tests |
| M8 — UI/UX design (Prompt 3) | Forest green/cream/earthy design tokens, editorial serif + system sans typography, rounded interactive cards, 12 species portraits + garden hero art, photo-first sightings, smooth animations with reduced-motion support, `docs/DESIGN.md` |
| M9 — Splash screen (Prompt 4) | Animated first-launch overlay + `/splash` page with logo, flying-bird SVG, "Discover. Identify. Explore." tagline, loading progress, skip button, reduced-motion support, auto-redirect to `/`, SW v4 precache, `docs/SPLASH.md` |
| M10 — Landing page (Prompt 5) | Professional hero + framed bird photography, introduction, 4 feature cards, functional navigation, interactive AI identification shortcut backed by `backend/identification.py` and `POST /api/identify` (color/size/habitat/field marks/optional in-memory photo color scan), SW v5 precache, `docs/LANDING.md` |
| M11 — Mobile navigation (Prompt 6, Phase 2) | Six-destination bottom button bar (Home, Identify, Explore, Sightings, Life List, Profile) with SVG icons and active pills, floating + quick-add FAB, desktop top nav, dedicated `/identify`, `/life-list`, `/profile` screens, updated Android manifest shortcuts, SW v6 precache, `docs/NAVIGATION.md` |

| M12 — Personalized dashboard (Prompt 7) | `/dashboard` + `/api/dashboard`, `identifications` SQLite table seeded and populated by `POST /api/identify`, KPI cards, favourite birds, recently identified birds, 7-day chart, guide completion and birdwatching statistics, SW v7 precache, `docs/DASHBOARD.md` |

| M13 — User accounts (Prompt 9) | `users` table, `backend/auth.py` (PBKDF2-HMAC-SHA256 hashing, validation, duplicate-email guard), `/register`, `/login`, `/logout`, `/api/me`, `/api/register`, `/api/login`, `/api/logout`, `auth.html` + `auth.css` + `auth.js`, Profile account section, SW v8 precache, `docs/AUTH.md` |
| M14 — Secure login & session protection (Prompt 8) | CSRF tokens in all POST forms and `/api/logout`, User-Agent session fingerprinting, session regeneration on sign-in, `protect_session()` before-request guard, 6-attempt/10-minute throttling, friendly HTML/API error messages, security headers, `docs/LOGIN.md` |
| M15 — User profile (Prompt 10) | `models.get_profile_data()`, expanded `/profile` + `/api/profile` with user details, total sightings, species discovered, favourite birds, 7-day activity chart, unified personal activity timeline, field milestones, `profile.css`, SW v9 precache, `docs/PROFILE.md` |
| M16 — AI identification interface (Prompt 11) | Camera capture + gallery upload, object-URL image preview with remove/validation, Identify button with FormData submit, animated loading scanner/progress bar, `_identify_history.html` + `GET /api/identifications` backed by SQLite `identifications`, `identify.css`, SW precache, `docs/IDENTIFICATION.md` |
| M17 — Mobile camera integration (Prompt 12) | `getUserMedia` rear-camera live viewfinder with permission-on-demand, Capture/Retake/Close controls, canvas JPEG capture with object-URL preview, friendly denials, `capture="environment"` camera-app fallback, stream cleanup, SW v11 precache, `docs/CAMERA.md` |

## Verification performed

- `python -m unittest discover -s tests -v` → 29 tests (23 app + 6 PWA/UI/splash), OK
- `python scripts/generate_bird_art.py` → 13 valid SVG portraits + garden hero scene
- `python scripts/init_db.py` → database ready (12 birds, 8 sightings, 3 favorites, 3 settings)
- `python scripts/generate_icons.py` → 5 valid PNG icons; maskable artwork within central safe zone
- `node --check` on all JS files (including `sw.js`) → OK
- Flask test client check of all routes and every service-worker precache target → all 200

## Risks & notes

- Local-first app: accounts provide personalized sign-in, while sightings and favorites remain a shared local logbook (no per-user data isolation or cloud sync).
- SQLite file writes are suited to a single process; for multi-worker production use a shared database and persistent upload volume.
- Failed-login throttling is in-process; behind multiple workers, add a shared rate-limit store.
- `SECRET_KEY` defaults to a development value; set `BIRDBUDDY_SECRET_KEY` and `BIRDBUDDY_COOKIE_SECURE=1` before exposing the app publicly over HTTPS.
