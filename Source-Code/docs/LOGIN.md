# BirdBuddy — Phase 2: Secure Login & Session Protection (Prompt 8)

BirdBuddy uses Flask's signed-cookie sessions with layered protection on every sign-in, sign-out, and authenticated request.

## Authentication flow

1. **Password verification** — `backend/auth.py` verifies submitted passwords with PBKDF2-HMAC-SHA256 (200,000 iterations, per-user salt) and `hmac.compare_digest`. Unknown emails still run a dummy comparison so response timing does not reveal whether an email is registered.
2. **Session regeneration** — `sign_in()` calls `session.clear()` before storing `user_id`, `_fingerprint`, and `_auth_at`, preventing session fixation. A login or registration while already signed in redirects to `/profile`.
3. **Session protection (`before_request`)** — `auth.protect_session()` validates the user still exists, clears sessions whose `User-Agent` fingerprint no longer matches, refreshes permanence, and shows a friendly warning: *"Your session was closed for safety. Please sign in again."*
4. **Sign-out** — `/logout` (POST via Profile, or GET) and `POST /api/logout` call `session.clear()` and show *"You have been signed out. See you on the next walk!"*

## CSRF & cookie hardening

- Per-session CSRF tokens (`auth.csrf_token()`) are embedded in every HTML form and exposed as `<meta name="csrf-token">`; `GET /api/me` also returns `csrf_token` for JSON clients.
- All state-changing requests to HTML routes require a valid `csrf_token` form field or `X-CSRF-Token` header (`WTF_CSRF_ENABLED`, on by default; disabled only in `TestConfig`). Missing/expired tokens produce *"Your security token expired or is missing. Please try again."* `POST /api/logout` responds `403` without a valid token when signed in.
- Cookie flags: `HttpOnly`, `SameSite=Lax`, 30-day lifetime; `BIRDBUDDY_COOKIE_SECURE=1` enables `Secure` behind HTTPS. Set a strong `BIRDBUDDY_SECRET_KEY` in production.
- Security headers on all responses: `Cache-Control: no-store, max-age=0` on HTML/API, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `X-Frame-Options: DENY`.
- Post-login `?next=` redirects are restricted to local relative paths.

## Friendly error messages

| Situation | Message | Status |
|---|---|---|
| Wrong email or password (HTML & API) | "We couldn't match that email and password. Check your details, or create an account." | `401` |
| Too many failed attempts (6 in 10 min per IP + email) | "Too many sign-in attempts. Please wait a few minutes and try again." | `429` |
| Missing/invalid email or empty password | Field-specific inline guidance | `400` |
| Invalid or expired CSRF token | "Your security token expired or is missing. Please try again." | `302` + flash / `403` (API) |
| Stale or hijacked session | "Your session was closed for safety. Please sign in again." | flash on next page |
| Successful sign-out | "You have been signed out. See you on the next walk!" | `302` + flash |
