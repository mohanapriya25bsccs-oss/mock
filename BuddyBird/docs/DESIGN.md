# BirdBuddy — UI/UX Design System

BirdBuddy uses a calm, nature-inspired visual language designed **mobile-first** for thumb-friendly one-handed use, scaled gracefully to tablets and desktop.

## Palette

| Token | Light | Dark | Use |
|---|---|---|---|
| `--color-bg` | `#f7f4ec` (warm cream) | `#121c18` | Page canvas, with soft radial sage/honey glows |
| `--color-surface` | `#fffdf8` (soft white) | `#1c2a24` | Rounded cards, sheets, navigation |
| `--color-surface-2` | `#f0ece0` (oatmeal) | `#273831` | Subtle fills, secondary buttons, chart tracks |
| `--color-accent` | `#2f6f5e` (forest green) | `#7bc7a6` | Primary actions, active nav, links, status bar |
| `--color-accent-soft` | `#e0eee5` (pale sage) | `#244237` | Active chips, soft highlights, icon wells |
| `--color-clay` | `#b56545` (terracotta) | `#e09b77` | Earthy accent token |
| `--color-gold` | `#c99a3e` (honey) | `#e7bd6c` | Warm accent token, eyebrow text on hero |
| `--color-text` | `#1c2e26` (deep forest ink) | `#eef3ea` | Headings and body text |
| `--color-muted` | `#63746a` (sage grey) | `#a4b6a9` | Metadata, captions, hints |
| `--color-border` | `#e2dccd` (sandstone) | `#34473e` | Card borders and dividers |

Both themes are defined in `static/css/tokens.css` and applied before first paint by an inline script in `templates/base.html` to avoid a flash of the wrong theme.

## Typography

- **Display:** Georgia / Iowan Old Style / Palatino serif stack (`--font-display`) for `h1`, `h2`, bird card names, stat values, and rank badges — gives an editorial field-guide feel.
- **UI & body:** system sans stack (`--font-sans`) for readable labels, buttons, metadata, and forms.
- **Eyebrows:** uppercase 0.75rem with `0.12em` tracking for section labels.
- **Scientific names:** italic display serif in muted sage.

No external font files or network requests are needed, keeping the PWA fast and offline-ready.

## Rounded cards & mobile layout

- Card radius `--radius-lg: 1.4rem` (buttons/chips pill-shaped), soft two-layer `--color-shadow`, and 1px sandstone borders.
- `card--interactive` adds a subtle 3–4px lift and stronger shadow on hover; cards use `transition` with `--ease-out: cubic-bezier(0.22, 1, 0.36, 1)`.
- Mobile shell: sticky translucent header (`backdrop-filter: blur(14px)`) and fixed **6-slot** bottom button navigation (Home, Identify, Explore, Sightings, Life List, Profile) with safe-area insets, tactile press states, and filled forest-green active icon pills; a floating **+** FAB sits above the bar for quick sighting logging.
- At `≥960px` the bottom nav and FAB give way to top navigation; grids expand from 2 columns (phones) → 3 (≥640px) → 4 (≥960px).
- Touch targets: buttons ≥2.75rem, icon buttons 2.5rem, `touch-action: manipulation` and transparent tap highlights remove double-tap zoom delay on Android.

## Photography & bird portraits

- Real user-uploaded sighting photos (PNG/JPG/WEBP/GIF, ≤5 MB) appear as **4rem cropped thumbnails** in logbook rows and as full-width **hero photos** on sighting detail pages.
- Each of the 12 starter species has an `birds.photo_path` entry pointing to a bespoke, species-accurate illustrated portrait in `static/img/birds/<slug>.svg` (soft bokeh backdrop, earthy perch, characteristic plumage and markings). These appear in guide cards, bird detail heroes, "Bird of the day", and sighting thumbnails when no photo was uploaded.
- The dashboard hero uses `static/img/birds/hero-garden.svg` — a sunlit garden scene with a rustic feeder, a Northern Cardinal, a Black-capped Chickadee, and wildflowers — under a dark-to-transparent gradient for crisp text contrast.
- Regenerate all portraits and the hero scene with:

  ```powershell
  python scripts/generate_bird_art.py
  ```

> **Note on photographs:** The image generation service was unavailable in the build environment (`Invalid credential`) and outbound web access was blocked, so bundled species imagery is vector artwork rather than stock photography. The UI is photo-ready: replace any `static/img/birds/*.svg` with `.jpg`/`.webp` photographs (or update `birds.photo_path` in SQLite) and the same rounded, `object-fit: cover` presentation applies automatically. User-uploaded sighting photographs render as real photos throughout.

## Motion

- `bb-fade` on the garden hero, `bb-rise` (10px upward fade) on sections and cards with 60ms stagger, `bb-wave` on the dashboard greeting, and `bb-pop` on toasts.
- Cards reveal on scroll via `IntersectionObserver` in `static/js/app.js` with a small per-item stagger; unsupported browsers see all content immediately.
- Header gains a soft elevation shadow on scroll.
- All animations and transitions are disabled under `@media (prefers-reduced-motion: reduce)`.

## Accounts

`templates/auth.html`, `static/css/auth.css`, and `static/js/auth.js` deliver a mobile-first registration and sign-in experience: an illustrated nature panel beside a rounded form card on desktop, inline validation feedback, show/hide password controls, a password-strength meter, and a guest escape hatch. See [AUTH.md](AUTH.md) and [LOGIN.md](LOGIN.md).

## User profile

`templates/profile.html` and `static/css/profile.css` present user details, key counters, a 7-day bar chart, a unified activity timeline, favourite/discovered bird portrait grids, and field milestones in a mobile-first layout that scales to multi-column desktop grids. See [PROFILE.md](PROFILE.md).

## AI identification studio

`templates/_identify.html`, `templates/_identify_history.html`, `static/css/identify.css`, and `static/js/identify.js` provide a dashed photo-preview frame, a live `getUserMedia` viewfinder with a pulsing "Camera live" badge, Capture/Retake/Close controls, camera-app and gallery fallbacks, a pulsing scanner with a sweeping progress bar during analysis, ranked match cards, and a SQLite-backed history list. The studio adapts to a two-column layout on wider screens and respects `prefers-reduced-motion`. See [IDENTIFICATION.md](IDENTIFICATION.md) and [CAMERA.md](CAMERA.md).

## Personalized dashboard

`templates/dashboard.html` + `static/css/dashboard.css` (documented in [DASHBOARD.md](DASHBOARD.md)) present SQLite-backed metrics in a warm hero summary, four rounded KPI cards, favourite-bird portrait cards, recently identified bird rows, a completion bar, a 7-day bar chart, and location/species breakdown cards. The layout moves from two columns on phones to four on desktop and honours dark-theme tokens and `prefers-reduced-motion`.

## Landing homepage

The homepage (`templates/index.html` + `static/css/landing.css` + `static/js/identify.js`, documented in [LANDING.md](LANDING.md)) opens with a full-bleed garden hero and framed, rounded bird photography/portraits, a warm introduction with a portrait gallery, an interactive identification card, four tactile feature cards, and pill quick-navigation — followed by the personal dashboard below a subtle divider. Section anchors use `scroll-margin-top` to clear the sticky header, and smooth scrolling is disabled under `prefers-reduced-motion: reduce`.

## Splash screen

The splash (`templates/_splash.html`, `static/css/splash.css`, `static/js/splash.js`, documented in [SPLASH.md](SPLASH.md)) pairs the rounded BirdBuddy logo mark with an animated flying-bird SVG, the display-serif tagline *"Discover. Identify. Explore."*, drifting bokeh/leaf accents, and a gradient loading bar. It plays on first launch as a pre-paint overlay on `/` and as a standalone `/splash` page that redirects home, with skip and reduced-motion support. Its cream background matches the PWA manifest's `background_color` for a seamless OS-to-web handoff.

## Accessibility & Android specifics

- Semantic landmarks (`header`, `main`, `nav`, `footer`), skip link, `aria-current="page"` on active nav items, `aria-pressed` on favorite buttons, and `role="img"`/`aria-label` on artwork.
- `viewport-fit=cover` + `env(safe-area-inset-bottom)` padding keep content clear of Android gesture bars.
- `interactive-widget=resizes-content` keeps inputs visible when the on-screen keyboard opens.
- `theme-color` is updated by `app.js` when switching light/dark mode to tint the Android status bar.
