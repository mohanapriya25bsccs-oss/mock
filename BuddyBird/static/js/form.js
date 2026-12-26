/* Sighting form enhancements: guide sync, character counter, photo preview. */
(function () {
  "use strict";

  const form = document.getElementById("sighting-form");
  if (!form) return;

  const birdSelect = document.getElementById("bird-select");
  const nameInput = document.getElementById("common-name");
  const notesInput = document.getElementById("notes-input");
  const notesCount = document.getElementById("notes-count");
  const photoInput = document.getElementById("photo-input");
  const photoPreview = document.getElementById("photo-preview");
  const photoLabel = document.getElementById("photo-label");

  let lastSelectedName = "";
  birdSelect?.addEventListener("change", () => {
    const option = birdSelect.selectedOptions[0];
    const chosen = option && option.value ? option.textContent.trim().replace(/^\S+\s+/, "") : "";
    if (chosen && (!nameInput.value || nameInput.value === lastSelectedName)) {
      nameInput.value = chosen;
    }
    lastSelectedName = chosen;
  });

  notesInput?.addEventListener("input", () => {
    if (notesCount) notesCount.textContent = String(notesInput.value.length);
  });

  photoInput?.addEventListener("change", () => {
    const file = photoInput.files && photoInput.files[0];
    if (!file) return;
    if (photoLabel) photoLabel.textContent = file.name;
    if (photoPreview) {
      photoPreview.src = URL.createObjectURL(file);
      photoPreview.hidden = false;
      photoPreview.onload = () => URL.revokeObjectURL(photoPreview.src);
    }
  });

  // Native HTML constraint validation runs automatically; the server validates again.
})();
