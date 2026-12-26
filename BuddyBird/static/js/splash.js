/* BirdBuddy splash screen — animated intro, first-launch overlay, and home redirect. */
(function () {
  "use strict";

  const SEEN_KEY = "birdbuddy-splash-seen";
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const DURATION = reducedMotion ? 450 : 2450;
  const EXIT_MS = reducedMotion ? 0 : 440;
  const STATUS_MESSAGES = reducedMotion
    ? ["Ready to explore"]
    : ["Loading your logbook…", "Spreading your wings…", "Ready to explore"];

  function markSeen() {
    try { sessionStorage.setItem(SEEN_KEY, "1"); } catch (_) { /* storage blocked */ }
  }

  const screens = document.querySelectorAll("[data-splash-target]");
  screens.forEach((screen) => {
    const isRedirect = screen.dataset.splashRedirect === "true";
    const target = screen.dataset.splashTarget || "/";
    const statusEl = screen.querySelector("[data-splash-status]");
    const skipBtn = screen.querySelector("[data-splash-skip]");
    const timers = [];
    let finished = false;

    function addTimer(fn, delay) {
      timers.push(window.setTimeout(fn, delay));
    }

    function clearTimers() {
      timers.forEach(window.clearTimeout);
      timers.length = 0;
    }

    function finish() {
      if (finished) return;
      finished = true;
      clearTimers();
      markSeen();
      if (statusEl) statusEl.textContent = "Ready to explore";
      screen.classList.add("is-leaving");

      addTimer(() => {
        if (isRedirect) {
          window.location.replace(target);
        } else {
          document.documentElement.classList.remove("bb-first-launch");
          screen.setAttribute("hidden", "");
        }
      }, EXIT_MS);
    }

    // For the first-launch overlay on /, only animate if the head script enabled it.
    if (!isRedirect && !document.documentElement.classList.contains("bb-first-launch")) {
      return;
    }

    STATUS_MESSAGES.forEach((message, index) => {
      addTimer(() => {
        if (statusEl) statusEl.textContent = message;
      }, Math.round((DURATION / STATUS_MESSAGES.length) * index));
    });
    addTimer(finish, DURATION);

    skipBtn?.addEventListener("click", finish);
    // Tapping anywhere on the standalone splash also lets eager users continue.
    if (isRedirect) {
      screen.addEventListener("click", (event) => {
        if (event.target !== skipBtn) finish();
      });
    }

    // Safety net: never leave the app locked behind an overlay if a timer stalls.
    if (!isRedirect) {
      addTimer(() => {
        document.documentElement.classList.remove("bb-first-launch");
      }, DURATION + EXIT_MS + 1200);
    }
  });
})();
