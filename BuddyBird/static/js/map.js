/* BirdBuddy Leaflet + OpenStreetMap viewer with permission-gated geolocation. */
(function () {
  "use strict";

  const mapEl = document.getElementById("birding-map");
  const dataEl = document.getElementById("birding-locations-data");
  const locateBtn = document.getElementById("map-locate-btn");
  const statusEl = document.getElementById("map-status");
  if (!mapEl || !dataEl) return;

  let locations = [];
  try { locations = JSON.parse(dataEl.textContent || "[]"); } catch (_) { locations = []; }

  function setStatus(msg, isError) {
    if (!statusEl) return;
    statusEl.textContent = msg || "";
    statusEl.hidden = !msg;
    statusEl.classList.toggle("is-error", Boolean(isError));
  }

  function esc(v) {
    return String(v ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function initMap() {
    if (typeof window.L === "undefined") {
      mapEl.innerHTML = `<div class="birding-map-fallback"><strong>Map tiles unavailable offline or blocked.</strong><p>All approximate public birding sites remain listed below.</p></div>`;
      return;
    }

    mapEl.innerHTML = "";
    const map = window.L.map(mapEl, { scrollWheelZoom: false }).setView([20, 10], 2);

    window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 18,
    }).addTo(map);

    const bounds = [];
    locations.forEach((loc) => {
      const marker = window.L.marker([loc.latitude, loc.longitude]).addTo(map);
      marker.bindPopup(
        `<strong>${esc(loc.name)}</strong><br>` +
        `<em>${esc(loc.category)} · ${esc(loc.region)}</em><br>` +
        `${esc(loc.notable_species)}<br>` +
        `<small>Best: ${esc(loc.best_season)} (approx. public coords)</small>`
      );
      bounds.push([loc.latitude, loc.longitude]);
    });

    if (bounds.length === 1) {
      map.setView(bounds[0], 11);
    } else if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [32, 32], maxZoom: 10 });
    }

    let userMarker = null;
    locateBtn?.addEventListener("click", () => {
      if (!navigator.geolocation) {
        setStatus("Geolocation is not supported in this browser.", true);
        return;
      }
      setStatus("Requesting location permission (used only locally on your device)…", false);
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const { latitude, longitude } = pos.coords;
          if (userMarker) userMarker.remove();
          userMarker = window.L.circleMarker([latitude, longitude], {
            radius: 8,
            color: "#2f6f5e",
            fillColor: "#4f9f85",
            fillOpacity: 0.75,
          }).addTo(map).bindPopup("Your approximate location (kept private on this device).").openPopup();
          map.setView([latitude, longitude], 10);
          setStatus("Centered on your approximate device location. It is never uploaded or published.", false);
        },
        (err) => {
          const msg = err.code === 1
            ? "Location permission denied. You can still browse all public birding locations below."
            : "Could not determine your location right now.";
          setStatus(msg, true);
        },
        { enableHighAccuracy: false, timeout: 10000 }
      );
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initMap);
  } else {
    initMap();
  }
})();
