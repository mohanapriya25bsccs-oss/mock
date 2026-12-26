/* BirdBuddy field-guide search suggestions & bird-detail AI Information Assistant. */
(function () {
  "use strict";

  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[char]));
  }

  function formatMd(text) {
    return esc(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*(.+?)\*/g, "<em>$1</em>");
  }

  // Instant search suggestions on /guide
  const searchInput = document.getElementById("guide-search-input");
  const suggestList = document.getElementById("guide-suggest-list");
  let timer = null;

  if (searchInput && suggestList) {
    const closeSuggestions = () => { suggestList.hidden = true; suggestList.innerHTML = ""; };

    searchInput.addEventListener("input", () => {
      const q = searchInput.value.trim();
      clearTimeout(timer);
      if (q.length < 1) { closeSuggestions(); return; }
      timer = setTimeout(async () => {
        try {
          const res = await fetch(`/api/birds/suggest?q=${encodeURIComponent(q)}`);
          const payload = await res.json();
          if (!res.ok || !payload.ok) { closeSuggestions(); return; }
          const items = payload.data || [];
          if (!items.length) {
            suggestList.innerHTML = `<li style="padding:0.6rem 0.8rem;font-size:0.85rem;color:var(--color-text-muted)">No matching birds found for "${esc(q)}"</li>`;
            suggestList.hidden = false;
            return;
          }
          suggestList.innerHTML = items.map((bird) => `
            <li role="option">
              <a href="/guide/${encodeURIComponent(bird.id)}">
                <img src="${esc(bird.photo_path || "/static/img/bird-placeholder.svg")}" alt="${esc(bird.common_name)}">
                <div><strong>${esc(bird.common_name)}</strong><small>${esc(bird.scientific_name)}</small></div>
              </a>
            </li>`).join("");
          suggestList.hidden = false;
        } catch (_) {
          closeSuggestions();
        }
      }, 150);
    });

    document.addEventListener("click", (ev) => {
      if (!searchInput.contains(ev.target) && !suggestList.contains(ev.target)) closeSuggestions();
    });
    searchInput.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") closeSuggestions();
    });
  }

  // Bird Information Assistant on /guide/<id>
  const detailForm = document.getElementById("bird-assistant-form");
  const detailInput = document.getElementById("bird-assistant-input");
  const detailAnswer = document.getElementById("bird-assistant-answer");

  if (detailForm && detailInput && detailAnswer) {
    const birdId = detailForm.dataset.birdId;
    const headersFn = window.BirdBuddyCsrfHeaders || ((h) => h || {});

    async function ask(question) {
      const q = (question || "").trim();
      if (!q) return;
      detailAnswer.hidden = false;
      detailAnswer.textContent = "Checking verified bird details…";
      try {
        const res = await fetch("/api/assistant", {
          method: "POST",
          headers: headersFn({ "Content-Type": "application/json" }),
          credentials: "same-origin",
          body: JSON.stringify({ bird_id: birdId, question: q }),
        });
        const payload = await res.json().catch(() => ({}));
        if (!res.ok || !payload.ok) {
          detailAnswer.textContent = payload.error || "Could not answer that question right now.";
          return;
        }
        const d = payload.data;
        detailAnswer.innerHTML = `<p>${formatMd(d.answer)}</p><p class="assistant-answer__note">${esc(d.uncertainty_note || "")}</p>`;
      } catch (_) {
        detailAnswer.textContent = "Network error contacting the bird assistant.";
      }
    }

    detailForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      ask(detailInput.value);
    });
    document.querySelectorAll("[data-detail-assistant-q]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const q = btn.dataset.detailAssistantQ || "";
        detailInput.value = q;
        ask(q);
      });
    });
  }
})();
