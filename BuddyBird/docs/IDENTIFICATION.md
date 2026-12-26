# BirdBuddy — Phase 3: AI Identification Interface (Prompt 11)

`/identify` is a dedicated, mobile-first identification studio shared with the homepage's `#identify` section via `templates/_identify.html`. Identification history is rendered by `templates/_identify_history.html`.

## Features

| Feature | Implementation |
|---|---|
| **Camera capture** | `navigator.mediaDevices.getUserMedia` rear-camera live viewfinder with Capture / Retake / Close, plus an `<input type="file" accept="image/*" capture="environment">` fallback. See [CAMERA.md](CAMERA.md). |
| **Gallery upload** | Both inputs share `[data-identify-source]`; selecting one clears the other and shows the chosen file's name and size |
| **Image preview** | `URL.createObjectURL()` displays the photo in a framed preview with a **Remove** button; object URLs are revoked on replacement/clear; invalid types (>5 MB / non-image) show friendly inline guidance |
| **Identify button** | Posts `FormData` (photo + optional color, size, habitat, field marks) to `POST /api/identify`; shows ranked species cards with confidence, reasons, **View profile**, and **Log sighting** actions; one-tap preset clues are also supported |
| **Loading animation** | `#identify-loading` shows a pulsing scanner badge and animated progress bar while matching, disables the submit button, and respects `prefers-reduced-motion` |
| **Identification history** | SQLite `identifications` table; server-rendered on `/identify` via `models.get_recent_identifications(12)` and refreshed after each match from `GET /api/identifications`; each row links to the species guide and a prefilled sighting form |

## Privacy & matching model

This is an honest on-device guide matcher, not a cloud AI model. `backend/identification.py` scores the 12 local field-guide species using selected visual clues, field-mark keywords, and (when a photo is supplied) dominant plumage colors sampled in memory. Uploaded identification photos are analyzed and discarded — they are never written to `static/uploads/`. Only the top match's species, confidence, and clue summary are persisted to SQLite.

`static/css/identify.css` styles the studio, live camera viewfinder, loading animation, and history list; it is precached alongside `/identify` by service worker `birdbuddy-v11`.
