# BirdBuddy JSON API

All endpoints return JSON. Successful responses use `{"ok": true, "data": ...}`; failures use `{"ok": false, "error": "...", "errors": {...}}` with an appropriate HTTP status code.

## Health & stats

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | `{"status": "ok"}` |
| `GET` | `/api/stats` | Totals, weekly counts, favorites, top species |
| `GET` | `/api/dashboard` | Personalized dashboard payload: `stats`, `favorite_birds`, `recent_identifications`, `recently_identified`, `recent_sightings`, `statistics` |
| `GET` | `/api/settings` | Current profile name, theme, units |
| `POST` | `/api/settings` | Update any of `profile_name`, `theme`, `units` |

`theme` accepts `light`, `dark`, `system`. `units` accepts `metric`, `imperial`.

## Birds & favorites

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/birds` | List birds; optional `q`, `family`, `favorites=1` |
| `GET` | `/api/birds/<id>` | Single bird profile |
| `POST` | `/api/favorites/<id>` | Toggle favorite; returns `{"bird_id": id, "is_favorite": bool}` |

## Sightings

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/sightings` | Paginated list; filters `q`, `bird_id`, `location`, `from`, `to`, `page` |
| `GET` | `/api/sightings/<id>` | Single sighting |
| `POST` | `/api/sightings` | Create sighting (JSON or multipart form with `photo`) |
| `PUT` / `PATCH` | `/api/sightings/<id>` | Update sighting; partial updates allowed |
| `DELETE` | `/api/sightings/<id>` | Delete sighting and its photo |

Sighting fields: `bird_id` (optional), `common_name` (required), `observed_at` (`YYYY-MM-DDTHH:MM`), `location`, `count` (1–999), `weather`, `notes`, `photo_filename` (read-only; upload via `photo`).

Example create:

```http
POST /api/sightings
Content-Type: application/json

{
  "bird_id": 1,
  "common_name": "American Robin",
  "location": "Front lawn",
  "observed_at": "2026-06-01T08:30",
  "count": 3,
  "weather": "Sunny",
  "notes": "Three pulling worms after rain."
}
```

Response `201`:

```json
{"ok": true, "data": {"id": 9, "bird_id": 1, "common_name": "American Robin", "...": "..."}}
```

Validation error `400`:

```json
{"ok": false, "error": "Please fix the highlighted fields.", "errors": {"common_name": "Tell us which bird you saw."}}
```

## Accounts

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/me` | Returns `{"user": {...} \| null}` for the current session |
| `POST` | `/api/register` | Register with `name`, `email`, `password`, `confirm_password` (`201`); `400` validation errors, `409` duplicate email |
| `POST` | `/api/login` | Sign in with `email`, `password` (`200`); `400` validation errors, `401` invalid credentials, `429` too many attempts |
| `POST` | `/api/logout` | Clear the session (`200`); `403` when CSRF protection is enabled and the token is missing |

Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes; user objects never include `password_hash`. `GET /api/me` also returns `csrf_token` when CSRF protection is enabled (send it as `X-CSRF-Token` on authenticated API mutations). Invalid credentials and rate limits return friendly error messages; see [LOGIN.md](LOGIN.md).

## Personal profile

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/profile` | User details (`null` for guests), summary stats, 7-day chart, discovered species, favourite birds, unified activity timeline, and milestones. See [PROFILE.md](PROFILE.md). |

## Identification

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/identify` | Rank guide species from `color`, `size`, `habitat`, `notes`, and optional multipart `photo`; analyzes photos in memory (never saves them) and records the top match in SQLite for the dashboard and identification history |
| `GET` | `/api/identifications` | Latest 12 saved identifications with species portrait, confidence, clue summary, and timestamp. See [IDENTIFICATION.md](IDENTIFICATION.md). |

## Export

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/export` | Full JSON backup (`settings`, `birds`, `sightings`, `favorites`, `identifications`) |
| `GET` | `/export.json` | Downloadable JSON backup file |
| `GET` | `/export.csv` | Downloadable CSV of sightings |
| `GET` | `/health` | Plain JSON health check |
