# BirdBuddy — Phase 3: Mobile Camera Integration (Prompt 12)

BirdBuddy uses browser-supported camera APIs on `/identify` (and the homepage's `#identify` studio) to capture wild bird photographs, preview them, retake them, and submit them for identification.

## Capture flow

1. **Permission on demand** — camera access is never requested on page load. Tapping **Take photo** triggers `navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" }, width: { ideal: 1600 }, height: { ideal: 1200 } }, audio: false })` from a direct user gesture. The hint reads *"Camera access is requested only when you tap Take photo."*
2. **Live viewfinder** — the rear camera stream feeds `<video id="identify-video" autoplay playsinline muted>` with a "Camera live" badge. **Capture**, **Close camera**, and **Remove** buttons replace **Take photo** and **Gallery** while live.
3. **Capture & preview** — **Capture** draws the current video frame to an offscreen `<canvas>` and exports a JPEG via `canvas.toBlob()` (quality 0.92) into a `File`, then stops all camera tracks and shows the image in the preview frame with file size.
4. **Retake** — **Retake** reopens the live camera (using the browser's remembered permission) to replace the captured image; **Remove** discards it; **Close camera** returns to the existing captured preview if any.
5. **Submit for identification** — tapping **Identify bird** strips empty `photo` parts from `FormData`, appends the single selected/captured `File`, and POSTs to `/api/identify`. The loading animation plays while the photo's dominant plumage colors are analyzed in memory (never saved), matches are displayed, and SQLite identification history refreshes.

## Permissions, fallbacks & privacy

- **Denied permission** (`NotAllowedError` / `SecurityError`) shows a friendly message explaining how to enable camera access in browser settings, while **Gallery** remains available.
- **No live camera API / unavailable device** falls back to `<input type="file" accept="image/*" capture="environment">`, which invokes the Android camera app and returns the photo for the same preview/retake/submit flow. This also covers plain-HTTP LAN-IP testing where `getUserMedia` is blocked; use HTTPS or `localhost` for live in-page camera access.
- Camera tracks are stopped on capture, close, clear, form reset, and `pagehide`; object URLs are revoked when replaced.
- No photo is stored by the identifier. Only the top match's species, confidence, and clue summary are saved to the `identifications` table.

`static/css/identify.css` styles the live viewfinder and pulsing "Camera live" indicator; it is precached by service worker `birdbuddy-v11`.
