# BirdBuddy — Splash Screen

BirdBuddy greets users with an animated, nature-inspired splash screen featuring the BirdBuddy logo, a bird-in-flight illustration, the tagline **"Discover. Identify. Explore."**, and a smooth loading animation that transitions into the home page.

## Two entry points, one shared design

Both use the same reusable partial `templates/_splash.html`, stylesheet `static/css/splash.css`, and controller `static/js/splash.js`:

| Mode | Where | Behavior |
|---|---|---|
| First-launch overlay | `/` (and any page on the first visit in a browser tab) | Inline script in `templates/base.html` adds `bb-first-launch` to `<html>` before first paint if `sessionStorage['birdbuddy-splash-seen']` is unset. The full-screen overlay appears immediately, animates for 2.45 s, then fades away to reveal the page already loaded — no extra HTTP round trip. |
| Standalone splash page | `/splash` | Dedicated page (`templates/splash.html`) that plays the same intro, then calls `window.location.replace('/')` to redirect to the home page. Also reachable from **Settings → Replay splash screen**. |

`sessionStorage` is marked when either mode finishes, so returning to the app or navigating between pages in the same session never replays the intro unnecessarily.

## Visual design

- **Backdrop:** warm cream-to-sage gradient with drifting blurred bokeh orbs and subtle botanical leaf silhouettes; dark theme uses a deep forest gradient. Colors align with the manifest `background_color` (`#f7f4ec`) so the OS-installed PWA splash transitions seamlessly into the web splash.
- **Bird illustration:** bespoke inline SVG (`viewBox="0 0 320 210"`) of a forest-green and cream songbird gliding upward with animated near/far wings, a honey beak, tail feathers, a small leaf sprig, and pulsing flight trail dots.
- **Logo lockup:** rounded forest-green square bearing the BirdBuddy bird mark next to the display-serif wordmark.
- **Tagline:** "Discover. Identify. Explore." with staggered word entrances and terracotta/honey/forest punctuation dots.
- **Loading indicator:** slim gradient progress bar plus live status text cycling through *Loading your logbook…* → *Spreading your wings…* → *Ready to explore*.

## Animation & timing

- Keyframes in `splash.css`: `splash-fade-in`, `splash-rise`, `splash-pop`, `splash-word`, `splash-glide`, `splash-wing-front`, `splash-wing-back`, `splash-float`, `splash-sway`, `splash-pulse`, and `splash-progress`.
- `splash.js` runs a 2.45 s sequence (450 ms when `prefers-reduced-motion: reduce` is set), adds `is-leaving` for a 440 ms fade/scale-out, then dismisses the overlay or redirects to `/`.
- A **Skip intro** / **Enter BirdBuddy** button lets users continue immediately; tapping anywhere on the standalone splash also continues.
- Under `prefers-reduced-motion: reduce`, all keyframes and transitions are disabled, the progress bar is full, and the intro completes in under half a second.
- A safety timer in `splash.js` ensures the overlay never leaves the page scroll-locked if a timer stalls.

## Offline readiness

`/splash`, `static/css/splash.css`, and `static/js/splash.js` are precached by the service worker (`birdbuddy-v11`), so the splash works on the first offline launch of an installed PWA.
