# BirdBuddy — Installable PWA Architecture

BirdBuddy is designed as an installable Progressive Web App for Android Chrome (and other modern mobile browsers) using only standard web APIs — no native wrapper, Flutter, or React.

## Installability checklist

| Requirement | Implementation |
|---|---|
| Secure context | HTTPS or `localhost` (Chrome will not register a service worker or fire `beforeinstallprompt` over plain LAN HTTP) |
| Web app manifest | `/manifest.json`, served as `application/manifest+json`, linked from every page |
| App name & launch | `name`, `short_name`, `id: "/"`, `start_url: "/"`, `scope: "/"`, `display: "standalone"` |
| Icons | 192×192 and 512×512 PNGs for both `any` and `maskable`, plus `icon.svg` |
| Service worker | `/sw.js`, served as `application/javascript` with `Service-Worker-Allowed: /`, registered with scope `/` |
| Mobile viewport | `width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content` |
| Android meta | `mobile-web-app-capable`, `theme-color`, `color-scheme`, `apple-touch-icon` for iOS parity |

## Manifest (`static/manifest.json`)

- `display: "standalone"` with `display_override: ["standalone", "minimal-ui"]` launches without browser chrome.
- `theme_color: "#2f6f5e"` tints the Android status bar; `static/js/app.js` updates `<meta name="theme-color">` when the user switches to dark mode.
- `prefer_related_applications: false` ensures Chrome offers its native WebAPK install flow rather than redirecting to a store.
- `shortcuts` expose long-press launcher actions: **Log a sighting** (`/sightings/new`), **Field Guide** (`/guide`), and **Favorites** (`/favorites`).
- Maskable icons keep all artwork inside the central safe zone so Android adaptive icon masks (circle, squircle, rounded square) never clip the bird.

## Icons (`static/img/`)

| File | Size | Purpose |
|---|---|---|
| `icon-192.png` | 192×192 | Launcher / install prompt (`any`) |
| `icon-512.png` | 512×512 | Splash screen / install prompt (`any`) |
| `icon-maskable-192.png` | 192×192 | Android adaptive icon (`maskable`) |
| `icon-maskable-512.png` | 512×512 | Android adaptive icon (`maskable`) |
| `icon.svg` | vector | Browser tab favicon and mask-icon |
| `apple-touch-icon.png` | 180×180 | iOS Home screen icon |
| `bird-placeholder.svg` | vector | Illustration fallback |

Regenerate all PNGs after editing the design:

```powershell
python -m pip install Pillow
python scripts/generate_icons.py
```

## Service worker (`static/sw.js`)

Cache name: `birdbuddy-v11` (bump when changing precached assets).

- **Install:** precaches `/` (landing page + dashboard), all six mobile tab screens (`/`, `/identify`, `/guide`, `/sightings`, `/life-list`, `/profile`), `/dashboard`, `/register`, `/login`, `/splash`, `/offline`, `/manifest.json`, all CSS/JS bundles (including `splash.css`, `landing.css`, `mobile-pages.css`, `dashboard.css`, `auth.css`, `profile.css`, `identify.css`, `splash.js`, `identify.js`, and `auth.js`), app icons, and all 12 species portraits + garden hero art, then calls `skipWaiting()`.
- **Activate:** removes older `birdbuddy-*` caches and calls `clients.claim()` so the new worker controls open tabs immediately.
- **HTML navigations:** network-first (always fresh when online); on failure falls back to the cached page, then `/`, then `/offline` (a friendly offline page rendered by Flask), then a plain-text fallback.
- **Static assets:** cache-first, fetching and caching on miss. Only `response.ok` same-origin responses are cached.
- **Dynamic data:** `/api/*` and `/export*` are never intercepted or cached — sightings, stats, and favorites always come from the server.
- **Updates:** `/sw.js` is served with `Cache-Control: no-cache`; `app.js` listens for `updatefound` and shows a toast when a new version is installed.

Offline reading works for pages already visited; creating, editing, or deleting sightings requires a connection.

## Installation flow on Android

1. On first visit over HTTPS/`localhost`, the service worker installs and the manifest becomes eligible.
2. Chrome fires `beforeinstallprompt`; `static/js/app.js` prevents the default mini-infobar and reveals:
   - a dismissible **Install BirdBuddy** banner above the bottom navigation, and
   - an **Install** button in Settings.
3. Tapping either button calls `prompt()` and awaits `userChoice`. Acceptance hides the install UI and marks the app installed; dismissal stores `birdbuddy-install-dismissed` in `localStorage` so the banner does not reappear.
4. `appinstalled` and `matchMedia("(display-mode: standalone)")` / `navigator.standalone` detection hide install prompts when already installed.
5. When no install prompt is available (e.g., iOS Safari or an unsupported browser), Settings shows manual “Add to Home screen” guidance.

## Testing on Android

**Fastest local method (no HTTPS certificate needed):**

```powershell
# On the computer:
cd C:\Bird\mock\BirdBuddy
python run.py

# Phone connected via USB with USB debugging enabled:
adb reverse tcp:5000 tcp:5000
```

Then open `http://localhost:5000` in Chrome on the phone. `adb reverse` makes the phone's `localhost:5000` point to the computer, so the browser treats it as a secure context — service worker registration, manifest, and `beforeinstallprompt` all work.

**Chrome DevTools (desktop):**
- `F12` → **Application → Manifest** — verify name, icons, shortcuts, and "Installability" checks.
- **Application → Service Workers** — verify `/sw.js` is activated and running; toggle **Offline** to test the fallback page.
- **Lighthouse → Progressive Web App** — audit installability and offline behavior.

**Over Wi-Fi / public testing:** serve behind an HTTPS reverse proxy (Caddy, nginx, or a tunnel). On a plain `http://<lan-ip>:5000` URL the app still functions online, but Android Chrome will not offer installation or register the service worker.

## Troubleshooting

- **No install banner:** verify HTTPS or `localhost`, check DevTools → Application → Manifest for icon errors, and confirm the service worker is activated. Clear site data if `birdbuddy-install-dismissed` was set.
- **Icon looks clipped on Android:** use the `icon-maskable-*.png` entries; artwork is inset to the central safe zone.
- **Stale offline content:** unregister the service worker or bump `CACHE_NAME` in `static/sw.js`.
- **Status bar color wrong in dark mode:** `app.js` updates `<meta name="theme-color">`; ensure the current theme is applied on load.
