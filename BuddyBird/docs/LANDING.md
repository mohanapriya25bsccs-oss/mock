# BirdBuddy — Landing Page & AI Identification Shortcut

The BirdBuddy homepage (`/`) is now a professional, mobile-first landing page with a personal logbook directly below the fold. It keeps the splash redirect (`/splash` → `/`) and PWA `start_url: "/"` intact.

## Page sections

| Section | Anchor | Contents & working actions |
|---|---|---|
| Hero | top | Full-bleed garden scene, "Discover · Identify · Explore" eyebrow, editorial heading, framed bird imagery, and CTAs: **Identify a bird** (`#identify`), **Explore field guide** (`/guide`), **Log a sighting** (`/sightings/new`), plus a section nav bar. |
| Introduction | `#introduction` | "Slow down and notice the wild things right outside." with three benefits and a portrait gallery linking into species profiles and sighting photos. |
| AI identification shortcut | `#identify` | Interactive color/size/habitat/field-mark/photo form, four one-tap example clues, ranked matches with confidence + reasons, and per-match **View profile** / **Log sighting** buttons. |
| Feature highlights | `#features` | Four rounded cards linking to the field guide, photo logbook, identifier, and Android install instructions. |
| Quick navigation | — | Pill links to **Log a sighting**, **Browse logbook**, **My favorites**, and **Settings & install**. |
| Your logbook | `#logbook` | The existing dashboard: stats, 7-day chart, recent sightings, bird of the day, and most-spotted species. |

Every `<a>` on the page points to a real route or section anchor; every form control, preset button, and result action is wired up.

## Bird photography

- The hero gallery (`landing-hero__gallery`) and introduction portraits show **real user-uploaded sighting photos first** (when any sightings have attached photos), followed by illustrated portraits of guide favorites (Northern Cardinal, Ruby-throated Hummingbird, American Goldfinch, Blue Jay).
- Each framed image is a rounded, hover-zooming card with a tag, common name, and scientific name/location caption; tapping it opens the corresponding sighting or species page.
- Source images resolve from `birds.photo_path` (see [DESIGN.md](DESIGN.md) for swapping in photographs).

## AI identification shortcut

- **Frontend:** shared `templates/_identify.html` partial (rendered on `/` and `/identify`) + `static/js/identify.js` (fetch + `FormData`, accessible live status, error handling, HTML-escaped rendering, reduced-motion aware scroll).
- **Backend:** `POST /api/identify` in `backend/api.py` delegates to `backend/identification.py`.
- **How it works:** transparent, on-device guide matcher — no external AI service, no account, no cloud upload. It scores the 12 field-guide species using:
  - plumage color family (converted from `birds.color_hex` to HSV plus plumage keywords in species descriptions),
  - size bucket derived from `size_cm`,
  - habitat tags derived from `habitat`, `diet`, and `description`,
  - free-text field marks with simple synonym expansion (`drumming`→`drums`, `trunk`→`branch/tree`, `hovering`→`hovers`, `singing`→`sing`, etc.),
  - optional photo color analysis: when Pillow is available, the central crop of an uploaded PNG/JPG/WEBP/GIF is scanned for dominant saturated plumage hues. Photos are processed **in memory and discarded**, never saved by the identifier.
- Results are ranked with a confidence score, match reasons, species portrait, and direct links to the species profile, a prefilled sighting form, and the personalized [dashboard](DASHBOARD.md). The top match (with the submitted clues) is saved to the SQLite `identifications` table.
- Invalid image types (>5 MB or non-image extensions) and empty submissions return `400` with actionable error messages.

## Offline readiness

`/static/css/landing.css`, `/static/css/identify.css`, and `/static/js/identify.js` are precached by service worker `birdbuddy-v11`. Cached `/` loads the full landing page offline; the identification shortcut gracefully reports a connection error if `/api/identify` is unavailable.
