# BirdBuddy User Guide

## Getting around

On a phone, use the **six-button bottom navigation bar**:

- **Home** — the landing hero, bird photography, AI identification shortcut, and your dashboard (totals, last 7 days, recent sightings, bird of the day, most-spotted species).
- **Identify** — dedicated AI identification studio: open your phone camera, capture and retake bird photos, pick from your gallery, preview, and review your identification history.
- **Explore** — the field guide: browse 12 backyard birds and learn their calls, habitat, and diet.
- **Sightings** — your logbook, newest first. Tap any card for full details.
- **Life List** — your personal species checklist with progress and Seen / To discover filters.
- **Profile** — display name, stats, field milestones, favorites, and data shortcuts.

The floating **+** button above the bottom-right corner (and the **+** in the header) logs a new sighting in seconds. On wider screens, the same six links appear across the top. The gear icon in the top-right opens **Settings**.

The first time you open BirdBuddy in a browser tab, a short animated splash screen with the BirdBuddy logo and the tagline *"Discover. Identify. Explore."* appears before your dashboard; tap **Skip intro** to go straight in. You can replay it anytime from **Settings → Replay splash screen**.

## Homepage & AI identification studio

The home page opens with a garden hero and framed bird imagery, a short introduction, feature highlights, and quick links — your personal stats and recent sightings are just below under **Your logbook at a glance**. The same identification studio is available on the dedicated **Identify** tab and as `#identify` on the homepage.

To identify a bird:

1. Tap **Identify a bird** in the hero, or open the **Identify** tab.
2. Tap **Take photo** to grant camera permission when prompted, frame the bird in the live viewfinder, and tap **Capture**. Check the preview; tap **Retake** to shoot again, **Close camera** to cancel, or **Remove** to clear. If live camera access is unavailable, BirdBuddy opens your device camera app instead. You can also tap **Gallery** to choose an existing PNG, JPG, WEBP, or GIF under 5 MB.
3. Pick a plumage color, and optionally size, where you saw it, and field marks such as *crest* or *drumming trunk*. Your photo's dominant plumage colors are analyzed locally in memory and never stored by the identifier.
4. Tap **Identify bird** (or use one of the one-tap example clues). A scanning animation plays while BirdBuddy ranks species with match confidence and reasons.
5. Tap **View profile** to read the species guide, or **Log sighting** to open a prefilled sighting form. Your top match is saved to **Identification history** on the Identify page (and your dashboard).

This is an on-device guide matcher: it uses your local field guide and does not require an AI account, network service, or cloud upload. Camera permission is requested only when you tap **Take photo**, and camera access stops immediately after capture. See [IDENTIFICATION.md](IDENTIFICATION.md) and [CAMERA.md](CAMERA.md).

## Account & sign in

Tap the person icon in the top-right header (or open **Profile → Create account / Sign in**) to register with your name, email, and a password of at least 8 characters containing a letter and a number. You can also continue as a guest — the app works without an account.

Passwords are stored as salted hashes, and each email can only be registered once. Once signed in, your name appears in the header and on your dashboard; **Profile → Sign out** ends the session. Sessions are protected with CSRF tokens and browser fingerprint checks, and repeated wrong passwords temporarily pause sign-in attempts.

## Your profile

Open the **Profile** tab to see your user details, total sightings, species discovered, favourite birds, a 7-day activity chart, a personal activity timeline (sightings, identifications, and favourites), field milestones, and shortcuts to your Life List and data export. See [PROFILE.md](PROFILE.md).

## Personalized dashboard

Open **Your Dashboard** from the "Full dashboard" link on the Home page or from **Profile → Your Dashboard**. It reads directly from your SQLite logbook and shows:

- your **total sightings**, **unique species**, **favourite birds**, and saved **identifications**,
- a card gallery of favourited birds with sighting counts and last-seen dates,
- **recently identified birds** with match confidence and the clues you entered,
- **birdwatching statistics** — a 7-day chart, field-guide completion, 30-day sightings, days birding, locations, families, busiest weekday, top locations, and most-spotted species.

Favourite a bird by tapping the heart in the field guide, and it appears here immediately; every identification you run is also recorded here.

## Logging a sighting

1. Tap **Add** (or "Log a sighting" on the dashboard / a bird profile).
2. Pick a species from the guide dropdown — this fills in the bird name automatically — or leave it as "Other / not in guide" and type any name.
3. Set the date and time, how many birds you saw, and the location (common places appear as suggestions).
4. Optionally add weather, field notes, and a photo (PNG, JPG, WEBP, or GIF, up to 5 MB).
5. Tap **Save sighting**.

Any photo you attach appears as a cropped thumbnail in the logbook and as a full-width photo on the sighting's detail page. When you don't attach a photo, BirdBuddy shows an illustration of the species so your logbook still feels alive.

From a sighting's detail page you can **Edit** or **Delete** it (deletion asks for confirmation).

## Finding sightings

On the **Logbook** page:

- Type in the search box to match bird names, locations, notes, or scientific names.
- Use the species dropdown to narrow to one bird.
- Tap **Filters** to reveal location and date-range fields.
- Filters apply automatically as you type or change a dropdown; **Reset** clears everything.

## Using the field guide

Search by common name, scientific name, or family; filter by family; or tick **Favorites**. Tap a bird card to open its profile with quick facts and every sighting you've logged of that species. The heart button saves it to **Favorites** instantly.

## Settings & data

- Change your display name, color theme (system/light/dark), and units.
- The sun/moon button in the header quickly flips between light and dark.
- **Export as JSON** downloads a full backup; **Export as CSV** downloads your sightings for spreadsheets.
- **Restore demo data** replaces your data with the starter birds and sample sightings — use with care.

## Installing on your phone (PWA)

Serve BirdBuddy over HTTPS (or `localhost`), then:

- **Android / Chrome:** tap the **Install BirdBuddy** banner that appears after your first visit, tap **Install** in **Settings**, or use the browser menu ⋮ → "Install app" / "Add to Home screen". You can dismiss the banner; it won't nag you again.
- **iPhone / Safari:** Share → "Add to Home Screen".

The installed app launches full-screen under its own icon with no browser address bar. Long-press the icon on Android for quick shortcuts to **Log a sighting**, **Field Guide**, and **Favorites**.

Pages you've visited are cached for offline reading; if you open an uncached page without a connection, you'll see a friendly offline screen. Creating, editing, or deleting sightings requires a connection to the Flask server. See [docs/PWA.md](PWA.md) for technical details and Android testing instructions.
