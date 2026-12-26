/* Filter enhancements for the logbook and field guide. */
(function () {
  "use strict";

  function enhanceFilters() {
    const form = document.getElementById("sighting-filters") || document.getElementById("guide-filters");
    if (!form) return;

    const advanced = document.getElementById("advanced-filters");
    const toggle = document.getElementById("toggle-advanced");
    const hasAdvancedValues = ["location", "from", "to"].some((name) => {
      const input = form.elements.namedItem(name);
      return input && input.value;
    });

    function setAdvanced(open) {
      if (!advanced) return;
      advanced.hidden = !open;
      if (toggle) toggle.setAttribute("aria-expanded", String(open));
    }
    setAdvanced(hasAdvancedValues);
    toggle?.addEventListener("click", () => setAdvanced(advanced.hidden));

    // Auto-apply selects/checkboxes immediately; debounce text search.
    let timer;
    form.addEventListener("input", (event) => {
      const target = event.target;
      if (target.type === "search" || target.name === "location") {
        clearTimeout(timer);
        timer = setTimeout(() => form.requestSubmit(), 400);
      }
    });
    form.addEventListener("change", (event) => {
      if (event.target.matches("select, input[type='checkbox'], input[type='date']")) {
        form.requestSubmit();
      }
    });
  }

  enhanceFilters();
})();
