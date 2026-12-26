/* BirdBuddy core interactions — vanilla JS, no framework. */
(function () {
  "use strict";

  const THEME_KEY = "birdbuddy-theme";
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";

  function csrfHeaders(extra) {
    return { ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}), ...(extra || {}) };
  }
  window.BirdBuddyCsrfHeaders = csrfHeaders;

  function storedTheme() {
    try { return localStorage.getItem(THEME_KEY); } catch (_) { return null; }
  }

  function saveTheme(value) {
    try {
      if (value === "system") localStorage.removeItem(THEME_KEY);
      else localStorage.setItem(THEME_KEY, value);
    } catch (_) { /* storage blocked; theme still applies for this session */ }
  }

  function applyTheme(pref) {
    const resolved = pref === "system" ? (media.matches ? "dark" : "light") : pref;
    document.documentElement.dataset.theme = resolved;
    document.querySelector('meta[name="theme-color"]')?.setAttribute(
      "content", resolved === "dark" ? "#101916" : "#2f6f5e"
    );
  }

  const initialPref = storedTheme() || document.body.dataset.themePref || "system";
  applyTheme(initialPref);
  media.addEventListener?.("change", () => {
    if ((storedTheme() || document.body.dataset.themePref || "system") === "system") applyTheme("system");
  });

  document.getElementById("theme-toggle")?.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    saveTheme(next);
    applyTheme(next);
    fetch("/api/settings", {
      method: "POST",
      headers: csrfHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ theme: next }),
    }).catch(() => {});
  });

  document.querySelector('#theme-select')?.closest("form")?.addEventListener("submit", (event) => {
    const chosen = new FormData(event.target).get("theme") || "system";
    saveTheme(String(chosen));
    applyTheme(String(chosen));
  });

  const greeting = document.getElementById("greeting");
  if (greeting) {
    const hour = new Date().getHours();
    greeting.textContent = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  }

  let toastTimer;
  function toast(message) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = message;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 2800);
  }
  window.BirdBuddyToast = toast;

  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (form instanceof HTMLFormElement && form.dataset.confirm) {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    }
  });

  document.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-favorite-id]");
    if (!btn) return;
    const id = btn.dataset.favoriteId;
    btn.disabled = true;
    try {
      const response = await fetch(`/api/favorites/${encodeURIComponent(id)}`, {
        method: "POST",
        headers: csrfHeaders(),
      });
      const body = await response.json();
      if (!response.ok || !body.ok) throw new Error(body.error || "Could not update favorite.");
      const isFavorite = body.data.is_favorite;
      btn.classList.toggle("is-favorite", isFavorite);
      btn.setAttribute("aria-pressed", String(isFavorite));
      if (btn.classList.contains("fav-btn")) {
        const label = btn.getAttribute("aria-label") || "";
        const name = label.replace(/^(Add|Remove)\s+/, "").replace(/\s+(to|from) favorites$/, "");
        btn.setAttribute("aria-label", `${isFavorite ? "Remove" : "Add"} ${name} ${isFavorite ? "from" : "to"} favorites`);
        btn.classList.add("is-pulsing");
        setTimeout(() => btn.classList.remove("is-pulsing"), 200);
      } else {
        const text = btn.querySelector("span");
        if (text) text.textContent = isFavorite ? "Favorited" : "Favorite";
      }
      toast(isFavorite ? "Added to favorites" : "Removed from favorites");
      if (!isFavorite && document.body.dataset.page === "favorites") {
        btn.closest(".bird-card")?.remove();
      }
    } catch (err) {
      toast(err.message || "Could not update favorite.");
    } finally {
      btn.disabled = false;
    }
  });

  const banner = document.getElementById("offline-banner");
  function updateConnection() {
    if (banner) banner.hidden = navigator.onLine;
  }
  window.addEventListener("online", updateConnection);
  window.addEventListener("offline", updateConnection);
  updateConnection();

  const INSTALL_DISMISS_KEY = "birdbuddy-install-dismissed";
  const isStandalone = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  const installBanner = document.getElementById("install-banner");
  const installAction = document.getElementById("install-action");
  const installHelp = document.getElementById("install-help");
  const installStatus = document.getElementById("install-status");
  let deferredPrompt = null;

  function isDismissed() {
    try { return localStorage.getItem(INSTALL_DISMISS_KEY) === "1"; } catch (_) { return false; }
  }
  function markDismissed() {
    try { localStorage.setItem(INSTALL_DISMISS_KEY, "1"); } catch (_) { /* ignore */ }
  }
  function hideInstallUi() {
    installBanner?.setAttribute("hidden", "");
    document.body.classList.remove("has-install-banner");
    installAction?.setAttribute("hidden", "");
  }
  function showInstallUi() {
    if (isStandalone || isDismissed() || !deferredPrompt) return;
    if (installBanner) {
      installBanner.removeAttribute("hidden");
      document.body.classList.add("has-install-banner");
    }
    installAction?.removeAttribute("hidden");
    if (installHelp) installHelp.textContent = "Tap Install to add BirdBuddy to your Home screen.";
  }
  function markInstalled() {
    hideInstallUi();
    if (installHelp) installHelp.textContent = "BirdBuddy is installed on this device.";
    installStatus?.removeAttribute("hidden");
  }
  async function runInstall() {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    const choice = await deferredPrompt.userChoice;
    deferredPrompt = null;
    if (choice.outcome === "accepted") markInstalled();
    else { markDismissed(); hideInstallUi(); }
  }

  if (isStandalone) {
    hideInstallUi();
    if (installHelp) installHelp.textContent = "You are running the installed BirdBuddy app.";
    installStatus?.removeAttribute("hidden");
  } else {
    window.addEventListener("beforeinstallprompt", (event) => {
      event.preventDefault();
      deferredPrompt = event;
      showInstallUi();
    });
    window.addEventListener("appinstalled", () => {
      deferredPrompt = null;
      markInstalled();
      toast("BirdBuddy installed!");
    });
    document.getElementById("install-accept")?.addEventListener("click", runInstall);
    installAction?.addEventListener("click", runInstall);
    document.getElementById("install-dismiss")?.addEventListener("click", () => {
      markDismissed();
      hideInstallUi();
    });
  }

  const header = document.querySelector(".app-header");
  if (header) {
    const syncHeader = () => header.classList.toggle("is-scrolled", window.scrollY > 8);
    window.addEventListener("scroll", syncHeader, { passive: true });
    syncHeader();
  }
  if ("IntersectionObserver" in window && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const revealItems = document.querySelectorAll(".bird-card, .sighting-card, .stat-card");
    revealItems.forEach((el) => {
      el.style.animation = "none";
      el.dataset.bbReveal = "1";
    });
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const el = entry.target;
        const delay = (Number(el.dataset.bbIndex || 0) % 4) * 55;
        el.style.animation = `bb-rise 440ms cubic-bezier(0.22, 1, 0.36, 1) ${delay}ms both`;
        observer.unobserve(el);
      });
    }, { rootMargin: "0px 0px -30px 0px", threshold: 0.08 });
    revealItems.forEach((el, index) => {
      el.dataset.bbIndex = String(index);
      observer.observe(el);
    });
  }

  if ("serviceWorker" in navigator && window.isSecureContext) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js", { scope: "/" })
        .then((registration) => {
          registration.addEventListener("updatefound", () => {
            const worker = registration.installing;
            worker?.addEventListener("statechange", () => {
              if (worker.state === "installed" && navigator.serviceWorker.controller) {
                toast("BirdBuddy updated. Refresh to load the new version.");
              }
            });
          });
        })
        .catch(() => { /* offline shell is best-effort */ });
    });
  }
})();
