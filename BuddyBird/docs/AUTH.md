# BirdBuddy — Phase 2: User Registration & Login (Prompt 9)

BirdBuddy now supports personal accounts with name, email, and password while keeping guest browsing (and all existing demo data) fully functional.

## Pages & navigation

| Route | Purpose |
|---|---|
| `/register` | Create an account (name, email, password, confirm password). Signs the user in automatically on success. |
| `/login` | Sign in with email and password. |
| `/logout` (GET or POST) | Clear the session and return to the homepage. |
| `/profile` | Account section: shows email and member date with **Sign out** when signed in, or **Create account** / **Sign in** in guest mode. |

The header shows a **Sign in** icon when in guest mode and an initials avatar linking to Profile when signed in. Both auth pages also offer a "Continue as a guest" link and preserve a safe local `?next=` redirect target.

## Validation (frontend + backend)

`templates/auth.html` + `static/js/auth.js` validate as the user types and on submit; `backend/auth.py` enforces the same rules on every HTML form and JSON API request (`novalidate` is used only to show consistent inline messages).

| Field | Rules |
|---|---|
| Name | Required, 2–60 characters, letters (Unicode), spaces, hyphens, apostrophes, periods; extra whitespace collapsed |
| Email | Required, max 254 characters, standard `name@domain.tld` shape, normalized to lowercase and trimmed |
| Password | Required, 8–128 characters, at least one letter and one number |
| Confirm password | Required, must match password |

Errors appear inline beneath each field (`aria-describedby`, `aria-invalid`), with a general alert for invalid credentials. The registration form also includes a show/hide password toggle and a live password-strength meter.

## Password hashing & duplicate-email protection

- Passwords are hashed with **PBKDF2-HMAC-SHA256**, 200,000 iterations, and a fresh 16-byte random salt per user: `pbkdf2_sha256$<iterations>$<salt>$<digest>` (`backend/auth.py`).
- Verification uses `hmac.compare_digest`; failed unknown-email logins still run a dummy hash comparison to avoid timing-based email enumeration.
- Plaintext passwords are never stored or returned in HTML, JSON, or data exports.
- `users.email` is `UNIQUE COLLATE NOCASE` with `idx_users_email`, and `create_user()` checks for an existing normalized email before inserting (catching `IntegrityError` for races). Duplicate registration returns `409` on the API and an inline email error on the HTML form.
- Sessions use Flask's signed cookie (`SESSION_COOKIE_HTTPONLY`, `SESSION_COOKIE_SAMESITE=Lax`, 30-day lifetime). Set `BIRDBUDDY_COOKIE_SECURE=1` behind HTTPS and a strong `BIRDBUDDY_SECRET_KEY` in production.
- Prompt 8 adds CSRF tokens on all POST forms and `POST /api/logout`, User-Agent fingerprint binding, session regeneration on sign-in, failed-attempt throttling, and friendly error messages — see [LOGIN.md](LOGIN.md).

## JSON API

| Method | Path | Success | Failure |
|---|---|---|---|
| `GET` | `/api/me` | `200` `{"user": {...} \| null}` | — |
| `POST` | `/api/register` | `201` public user (signed in) | `400` validation errors, `409` duplicate email |
| `POST` | `/api/login` | `200` public user (signed in) | `400` validation errors, `401` invalid credentials |
| `POST` | `/api/logout` | `200` `{"signed_out": true}` | — |

`public_user` contains only `id`, `name`, `email`, and `created_at`.

## Offline & data reset

Service worker `birdbuddy-v11` precaches `/register`, `/login`, `static/css/auth.css`, `static/css/profile.css`, `static/css/identify.css`, and `static/js/auth.js`. `restore_demo_data()` and `init_db(--reset)` intentionally preserve user accounts while resetting demo sightings, favorites, identifications, and settings.
