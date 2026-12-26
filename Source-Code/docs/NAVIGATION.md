# BirdBuddy — Phase 2: Mobile Navigation

BirdBuddy's mobile shell uses a fixed, six-destination bottom button bar designed for thumb reach on Android phones, with an expanded top navigation on wider screens.

## The six destinations

| Tab | Route | Icon symbol | Screen |
|---|---|---|---|
| **Home** | `/` | `#i-home` | Landing hero, bird photography, AI identification shortcut, and dashboard |
| **Identify** | `/identify` | `#i-sparkle` | Dedicated guide-powered bird matcher (shared `_identify.html` + `identify.js`) |
| **Explore** | `/guide` | `#i-compass` | Searchable 12-species field guide |
| **Sightings** | `/sightings` | `#i-binoculars` | Searchable, filterable, paginated logbook |
| **Life List** | `/life-list` | `#i-feather` | Personal species checklist with progress bar and Seen / To discover filters |
| **Profile** | `/profile` | `#i-user` | Bird watcher profile, stats, milestones, and shortcuts |

Navigation items are defined once in `app.py` (`NAV_ITEMS`) and injected into every template via `app.context_processor`. Active state is derived from the Flask endpoint (`active_nav`) and rendered with `aria-current="page"` plus a filled forest-green icon pill.

## Mobile button bar & quick add

- `static/css/layout.css` lays out `.bottom-nav` as `repeat(6, minmax(0, 1fr))` with pill-shaped icon wells, tactile `:active` press scaling, small nowrap labels, translucent blurred background, and safe-area padding (`env(safe-area-inset-bottom)`).
- A floating **+** action button (`.mobile-fab`) sits above the bottom-right corner for one-tap sighting logging, mirrored by a **+** icon button in the header. Both link to `/sightings/new`.
- At `≥960px`, the bottom bar and FAB are hidden and `.desktop-nav` shows the same six destinations across the header.
- Manifest shortcuts (`static/manifest.json`) expose **Log a sighting**, **Identify a bird**, **Life List**, and **Field Guide** on Android long-press.

## Supporting screens

- **Life List (`templates/life_list.html`):** progress bar showing `${seen}/${total}` starter species, three filter tabs (`All`, `Seen`, `To discover`), and rounded species cards with a check/question status badge, sighting count, last-seen date, and a direct "Log first sighting" / "Log another" action. Unseen portraits are softly desaturated until hovered.
- **Profile (`templates/profile.html`):** avatar monogram, display name, four stat cards, four earned/locked field milestones, shortcuts to Life List, Favorites, JSON export, and splash replay, plus the three most recent sightings. Settings remains reachable from the header gear, the Profile header, and the footer.

## Offline & PWA

Service worker `birdbuddy-v11` precaches `/identify`, `/life-list`, `/profile`, `/dashboard`, `/register`, `/login`, `static/css/mobile-pages.css`, `static/css/dashboard.css`, `static/css/auth.css`, `static/css/profile.css`, and `static/css/identify.css` alongside the app shell, so all six tab screens, the personalized dashboard, and auth pages open offline from the installed Android PWA. The header shows a sign-in button in guest mode or a signed-in initials avatar linking to Profile.
