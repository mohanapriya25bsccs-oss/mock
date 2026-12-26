/* BirdBuddy AI identification studio — camera/gallery capture, genuine AI/guide results, assistant, and BirdNET audio. */
(function () {
  "use strict";

  const form = document.getElementById("identify-form");
  if (!form) return;

  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
  const apiHeaders = (extra) => ({ ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}), ...(extra || {}) });

  // Tabs (Photo vs Audio)
  const tabPhoto = document.getElementById("tab-photo-id");
  const tabAudio = document.getElementById("tab-audio-id");
  const panelPhoto = document.getElementById("panel-photo-id");
  const panelAudio = document.getElementById("panel-audio-id");

  function switchTab(which) {
    const isPhoto = which === "photo";
    if (tabPhoto) { tabPhoto.classList.toggle("is-active", isPhoto); tabPhoto.setAttribute("aria-selected", String(isPhoto)); }
    if (tabAudio) { tabAudio.classList.toggle("is-active", !isPhoto); tabAudio.setAttribute("aria-selected", String(!isPhoto)); }
    if (panelPhoto) panelPhoto.hidden = !isPhoto;
    if (panelAudio) panelAudio.hidden = isPhoto;
  }
  tabPhoto?.addEventListener("click", () => switchTab("photo"));
  tabAudio?.addEventListener("click", () => switchTab("audio"));

  const results = document.getElementById("identify-results");
  const status = document.getElementById("identify-status");
  const loading = document.getElementById("identify-loading");
  const retryWrap = document.getElementById("identify-retry");
  const retryBtn = document.getElementById("identify-retry-btn");
  const submitButton = document.getElementById("identify-submit") || form.querySelector('button[type="submit"]');
  const resetButton = document.getElementById("identify-reset");
  const photoSources = Array.from(form.querySelectorAll("[data-identify-source]"));
  const cameraInput = document.getElementById("identify-camera");
  const preview = document.getElementById("identify-preview");
  const previewImg = document.getElementById("identify-preview-img");
  const previewEmpty = document.getElementById("identify-preview-empty");
  const clearButton = document.getElementById("identify-photo-clear");
  const photoName = document.getElementById("identify-photo-name");
  const historyList = document.getElementById("identify-history-list");
  const cameraOpenButton = document.getElementById("identify-camera-open");
  const cameraCaptureButton = document.getElementById("identify-camera-capture");
  const cameraRetakeButton = document.getElementById("identify-camera-retake");
  const cameraCloseButton = document.getElementById("identify-camera-close");
  const galleryLabel = document.getElementById("identify-gallery-label");
  const cameraHint = document.getElementById("identify-camera-hint");
  const video = document.getElementById("identify-video");
  const canvas = document.getElementById("identify-canvas");
  const liveBadge = document.getElementById("identify-camera-live");

  const assistantWrap = document.getElementById("identify-assistant-wrap");
  const assistantTitle = document.getElementById("assistant-bird-title");
  const assistantForm = document.getElementById("identify-assistant-form");
  const assistantInput = document.getElementById("identify-assistant-input");
  const assistantAnswer = document.getElementById("identify-assistant-answer");
  let activeBirdContext = null;

  const DEFAULT_NAME = "PNG, JPG, WEBP or GIF · up to 5 MB";
  const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
  const ALLOWED = /\.(png|jpe?g|webp|gif)$/i;
  let previewUrl = null;
  let cameraStream = null;
  let capturedFile = null;
  let capturedUrl = null;
  let loadingTimer = null;

  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[char]));
  }

  function setStatus(message, isError) {
    if (!status) return;
    status.textContent = message || "";
    status.hidden = !message;
    status.classList.toggle("is-error", Boolean(isError));
  }

  function setLoading(active) {
    if (loading) loading.hidden = !active;
    if (submitButton) {
      submitButton.disabled = Boolean(active);
      const label = submitButton.querySelector("span");
      if (label) label.textContent = active ? "Identifying…" : "Identify bird";
    }
  }

  function delay(ms) {
    return new Promise((resolve) => { loadingTimer = window.setTimeout(resolve, ms); });
  }

  function supportsLiveCamera() {
    return !!(navigator.mediaDevices && typeof navigator.mediaDevices.getUserMedia === "function");
  }

  function revokePreview() {
    if (previewUrl) { URL.revokeObjectURL(previewUrl); previewUrl = null; }
  }

  function revokeCaptured() {
    if (capturedUrl) { URL.revokeObjectURL(capturedUrl); capturedUrl = null; }
    capturedFile = null;
  }

  function stopCameraStream() {
    if (cameraStream) {
      cameraStream.getTracks().forEach((track) => track.stop());
      cameraStream = null;
    }
    if (video) {
      if (typeof video.pause === "function") video.pause();
      video.srcObject = null;
      video.hidden = true;
    }
    if (liveBadge) liveBadge.hidden = true;
    if (preview) preview.classList.remove("is-live");
  }

  function showImagePreview(src) {
    if (previewImg) { previewImg.src = src; previewImg.hidden = false; }
    if (previewEmpty) previewEmpty.hidden = true;
    if (preview) preview.classList.add("has-photo");
    if (clearButton) clearButton.hidden = false;
  }

  function showEmptyPreview() {
    if (previewImg) { previewImg.removeAttribute("src"); previewImg.hidden = true; }
    if (previewEmpty) previewEmpty.hidden = false;
    if (preview) preview.classList.remove("has-photo");
    if (clearButton) clearButton.hidden = true;
  }

  function setCameraUi(state) {
    const live = state === "live";
    if (cameraOpenButton) cameraOpenButton.hidden = live;
    if (galleryLabel) galleryLabel.hidden = live;
    if (cameraCaptureButton) cameraCaptureButton.hidden = !live;
    if (cameraCloseButton) cameraCloseButton.hidden = !live;
    if (cameraRetakeButton) cameraRetakeButton.hidden = !(state === "captured");
  }

  function clearPhoto(options) {
    const keepStatus = options && options.keepStatus;
    stopCameraStream();
    photoSources.forEach((input) => { input.value = ""; });
    revokePreview();
    revokeCaptured();
    showEmptyPreview();
    setCameraUi("idle");
    if (photoName) photoName.textContent = DEFAULT_NAME;
    if (cameraHint) cameraHint.textContent = "Camera permission is requested only when you tap Take photo.";
    if (retryWrap) retryWrap.hidden = true;
    if (!keepStatus) setStatus("", false);
  }

  function humanSize(bytes) {
    return bytes >= 1024 * 1024
      ? (bytes / (1024 * 1024)).toFixed(1) + " MB"
      : Math.max(1, Math.round(bytes / 1024)) + " KB";
  }

  function validateFile(file) {
    if (!file) return "Please choose a photo to identify.";
    if (!(file.type.startsWith("image/") || ALLOWED.test(file.name))) {
      return "Please choose a PNG, JPG, WEBP, or GIF image.";
    }
    if (file.size > MAX_PHOTO_BYTES) return "Photo must be smaller than 5 MB.";
    return "";
  }

  function useSelectedFile(file, sourceLabel) {
    const error = validateFile(file);
    if (error) {
      clearPhoto({ keepStatus: true });
      setStatus(error, true);
      if (retryWrap) retryWrap.hidden = false;
      return false;
    }
    stopCameraStream();
    revokePreview();
    revokeCaptured();
    previewUrl = URL.createObjectURL(file);
    showImagePreview(previewUrl);
    setCameraUi("idle");
    if (photoName) photoName.textContent = file.name + " · " + humanSize(file.size) + (sourceLabel ? " · " + sourceLabel : "");
    if (cameraHint) cameraHint.textContent = "Photo ready. You can retake it, choose another, or submit for identification.";
    if (retryWrap) retryWrap.hidden = true;
    setStatus("", false);
    results.hidden = true;
    return true;
  }

  function selectPhoto(input) {
    const file = input.files && input.files[0];
    if (!file) return;
    photoSources.forEach((other) => { if (other !== input) other.value = ""; });
    const sourceLabel = input.dataset.identifyFallback === "camera" ? "camera" : "gallery";
    if (!useSelectedFile(file, sourceLabel)) input.value = "";
  }

  async function openCamera() {
    setStatus("", false);
    results.hidden = true;
    if (retryWrap) retryWrap.hidden = true;
    if (!supportsLiveCamera()) {
      if (cameraInput) cameraInput.click();
      return;
    }
    stopCameraStream();
    revokePreview();
    revokeCaptured();
    photoSources.forEach((input) => { input.value = ""; });
    showEmptyPreview();
    setCameraUi("live");
    if (cameraHint) cameraHint.textContent = "Asking for camera permission…";
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1600 }, height: { ideal: 1200 } },
        audio: false,
      });
      if (!video) throw new Error("Camera preview unavailable.");
      video.srcObject = cameraStream;
      video.hidden = false;
      if (liveBadge) liveBadge.hidden = false;
      if (preview) { preview.classList.add("is-live"); preview.classList.remove("has-photo"); }
      if (previewEmpty) previewEmpty.hidden = true;
      if (clearButton) clearButton.hidden = false;
      if (photoName) photoName.textContent = "Camera ready";
      if (cameraHint) cameraHint.textContent = "Camera access granted. Frame the bird, then tap Capture.";
      if (typeof video.play === "function") await video.play().catch(() => {});
    } catch (error) {
      stopCameraStream();
      showEmptyPreview();
      setCameraUi("idle");
      if (photoName) photoName.textContent = DEFAULT_NAME;
      const denied = error && (error.name === "NotAllowedError" || error.name === "SecurityError");
      if (denied) {
        setStatus("Camera permission was not granted. Allow camera access in browser settings or choose a photo from your gallery.", true);
        if (cameraHint) cameraHint.textContent = "Camera permission is optional — gallery upload still works.";
        return;
      }
      if (cameraInput) {
        setStatus("Live camera isn't available here. Opening your device camera instead.", false);
        cameraInput.click();
        return;
      }
      setStatus("Could not access the camera on this device. Please choose a photo from your gallery.", true);
    }
  }

  function capturePhoto() {
    if (!video || !canvas || !cameraStream) return;
    const width = video.videoWidth || 1280;
    const height = video.videoHeight || 720;
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx || typeof canvas.toBlob !== "function") {
      setStatus("Could not capture the photo. Please try again or use Gallery.", true);
      return;
    }
    ctx.drawImage(video, 0, 0, width, height);
    canvas.toBlob((blob) => {
      if (!blob) {
        setStatus("Could not capture the photo. Please try again or use Gallery.", true);
        return;
      }
      capturedFile = new File([blob], "birdbuddy-camera-photo.jpg", { type: "image/jpeg", lastModified: Date.now() });
      revokeCaptured();
      capturedUrl = URL.createObjectURL(capturedFile);
      stopCameraStream();
      showImagePreview(capturedUrl);
      setCameraUi("captured");
      if (photoName) photoName.textContent = "Captured photo · " + humanSize(capturedFile.size);
      if (cameraHint) cameraHint.textContent = "Preview ready. Retake if needed, or tap Identify bird.";
      setStatus("", false);
      results.hidden = true;
    }, "image/jpeg", 0.92);
  }

  function selectedPhotoFile() {
    if (capturedFile) return capturedFile;
    for (const input of photoSources) {
      const file = input.files && input.files[0];
      if (file) return file;
    }
    return null;
  }

  function applyPreset(preset) {
    form.querySelectorAll('input[name="color"]').forEach((input) => {
      input.checked = input.value === (preset.color || "");
    });
    const size = form.querySelector('select[name="size"]');
    const habitat = form.querySelector('select[name="habitat"]');
    const notes = form.querySelector('input[name="notes"]');
    if (size) size.value = preset.size || "";
    if (habitat) habitat.value = preset.habitat || "";
    if (notes) notes.value = preset.notes || "";
    submitIdentification();
  }

  function formatSimpleMd(text) {
    return esc(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*(.+?)\*/g, "<em>$1</em>");
  }

  function renderMatches(payload) {
    const matches = payload.matches || [];
    const uncertain = Boolean(payload.uncertain);
    const isAi = payload.mode === "ai_vision";
    const noticeParts = [];
    if (payload.ai_message) {
      noticeParts.push(`<div class="notice-banner notice-banner--warn"><strong>Local matcher only — AI vision not configured</strong><span>${esc(payload.ai_message)}</span></div>`);
    }
    if (uncertain) {
      noticeParts.push(`<div class="notice-banner notice-banner--warn"><strong>Uncertain identification — do not treat as confirmed</strong><span>${esc(payload.message || "Multiple species may match. Compare the field marks below before logging your sighting.")}</span></div>`);
    }
    if (payload.photo_analyzed && payload.photo_colors?.length) {
      setStatus(`Photo dominant colors scanned locally: ${payload.photo_colors.join(", ")}.`, false);
    } else {
      setStatus("", false);
    }

    const cards = matches.map((match, index) => {
      const bird = match.bird || {};
      const hasGuideId = Boolean(bird.id);
      const profileUrl = hasGuideId ? `/guide/${encodeURIComponent(bird.id)}` : "";
      const logUrl = hasGuideId
        ? `/sightings/new?bird_id=${encodeURIComponent(bird.id)}&name=${encodeURIComponent(bird.common_name || "")}`
        : `/sightings/new?name=${encodeURIComponent(bird.common_name || "")}`;
      const reasons = (match.reasons || []).map(esc).join(" · ");
      const pillClass = uncertain || match.confidence < 75 ? "confidence-pill confidence-pill--uncertain" : "confidence-pill";
      const label = uncertain ? `${esc(match.confidence)}% (possible)` : `${esc(match.confidence)}% match`;
      return `
        <article class="match-card">
          <img class="match-card__art" src="${esc(bird.photo_path || "/static/img/bird-placeholder.svg")}"
               alt="${esc(bird.common_name || "Bird")}" loading="lazy" decoding="async">
          <div class="match-card__body">
            <div class="match-card__top">
              <h4>${profileUrl ? `<a href="${profileUrl}">` : ""}${index === 0 ? (uncertain ? "? " : "★ ") : ""}${esc(bird.common_name)}${profileUrl ? "</a>" : ""}</h4>
              <span class="${pillClass}">${label}</span>
            </div>
            <p class="match-card__sci">${esc(bird.scientific_name || "Scientific name unavailable")} · ${esc(bird.family || "Unknown family")}</p>
            ${reasons ? `<p class="match-card__reasons">${reasons}</p>` : ""}
            <dl class="match-detail-grid">
              <div><dt>Habitat</dt><dd>${esc(bird.habitat || "Not provided")}</dd></div>
              <div><dt>Diet</dt><dd>${esc(bird.diet || "Not provided")}</dd></div>
              <div><dt>Characteristics</dt><dd>${esc(bird.characteristics || bird.description || "Not provided")}</dd></div>
              <div><dt>Distribution</dt><dd>${esc(bird.distribution || bird.region || "Not provided")}</dd></div>
              <div><dt>Conservation</dt><dd>${esc(bird.conservation_status || "Unknown")}</dd></div>
              <div><dt>Family</dt><dd>${esc(bird.family || "Unknown")}</dd></div>
            </dl>
            ${bird.interesting_facts ? `<p class="match-facts"><strong>Interesting fact:</strong> ${esc(bird.interesting_facts)}</p>` : ""}
            <div class="match-card__actions">
              ${profileUrl ? `<a class="btn btn--secondary btn--compact" href="${profileUrl}">View profile</a>` : ""}
              <a class="btn btn--primary btn--compact" href="${logUrl}">Log sighting</a>
            </div>
          </div>
        </article>`;
    }).join("");

    const sourceHeading = isAi ? `AI Vision (${esc(payload.provider)})` : "Local field-guide matcher";
    results.innerHTML = `
      ${noticeParts.join("")}
      <div class="identify-results__head">
        <div>
          <h3>${matches.length === 1 ? "Best match" : "Possible species"}</h3>
          <p>Source: ${sourceHeading}${payload.image_quality ? ` · Image quality: ${esc(payload.image_quality)}` : ""}</p>
        </div>
        <a class="text-link" href="/dashboard">Your dashboard <svg class="icon"><use href="#i-chevron"></use></svg></a>
      </div>
      <div class="match-list">${cards}</div>`;
    results.hidden = false;
    if (retryWrap) retryWrap.hidden = false;

    if (matches[0] && assistantWrap) {
      activeBirdContext = matches[0].bird;
      if (assistantTitle) assistantTitle.textContent = `Ask about ${activeBirdContext.common_name}`;
      if (assistantAnswer) { assistantAnswer.hidden = true; assistantAnswer.innerHTML = ""; }
      assistantWrap.hidden = false;
    }

    results.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "nearest" });
  }

  async function refreshHistory() {
    if (!historyList) return;
    try {
      const response = await fetch("/api/identifications", { credentials: "same-origin" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) return;
      const items = payload.data || [];
      if (!items.length) {
        historyList.innerHTML = `<li class="identify-history__empty"><svg class="icon"><use href="#i-sparkle"></use></svg><p>No identification history yet.</p></li>`;
        return;
      }
      historyList.innerHTML = items.slice(0, 12).map((item) => {
        const birdId = item.bird_id;
        const detailUrl = birdId ? `/guide/${encodeURIComponent(birdId)}` : "/guide";
        const logUrl = birdId
          ? `/sightings/new?bird_id=${encodeURIComponent(birdId)}&name=${encodeURIComponent(item.common_name || "")}`
          : "/sightings/new";
        const summary = item.clue_summary ? `${esc(item.clue_summary)} · ` : "";
        return `
          <li class="identify-history__item">
            <img class="identify-history__art" src="${esc(item.photo_path || "/static/img/bird-placeholder.svg")}" alt="${esc(item.common_name)}" loading="lazy" decoding="async">
            <div class="identify-history__body">
              <div class="identify-history__top">
                <a href="${detailUrl}"><strong>${esc(item.common_name)}</strong></a>
                <span class="confidence-pill">${esc(item.confidence)}%${item.uncertain ? " ?" : ""}</span>
              </div>
              <p class="muted">${summary}${esc(String(item.created_at || "").slice(0, 16))}</p>
            </div>
            <a class="btn btn--secondary btn--compact" href="${logUrl}">Log sighting</a>
          </li>`;
      }).join("");
    } catch (_) { /* keep server-rendered history */ }
  }

  async function submitIdentification() {
    if (cameraStream) {
      setStatus("Capture the photo first, or close the camera to use a gallery image.", true);
      return;
    }
    setLoading(true);
    results.hidden = true;
    if (retryWrap) retryWrap.hidden = true;
    setStatus("", false);
    try {
      const body = new FormData(form);
      body.delete("photo");
      const photo = selectedPhotoFile();
      if (photo) body.append("photo", photo, photo.name || "bird-photo.jpg");
      const response = await fetch("/api/identify", {
        method: "POST",
        headers: apiHeaders(),
        body,
        credentials: "same-origin",
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) {
        setStatus(payload.error || "No confident bird identification found. Please retry with another photo.", true);
        if (retryWrap) retryWrap.hidden = false;
        return;
      }
      if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        await delay(300);
      }
      renderMatches(payload.data || {});
      await refreshHistory();
    } catch (_) {
      setStatus("Could not reach the identification service. Please try again.", true);
      if (retryWrap) retryWrap.hidden = false;
    } finally {
      if (loadingTimer) { window.clearTimeout(loadingTimer); loadingTimer = null; }
      setLoading(false);
    }
  }

  // AI Bird Information Assistant
  async function askAssistant(question) {
    if (!activeBirdContext || !question.trim()) return;
    if (assistantAnswer) {
      assistantAnswer.hidden = false;
      assistantAnswer.textContent = "Checking verified bird details…";
    }
    try {
      const response = await fetch("/api/assistant", {
        method: "POST",
        headers: apiHeaders({ "Content-Type": "application/json" }),
        credentials: "same-origin",
        body: JSON.stringify({
          bird_id: activeBirdContext.id || "",
          common_name: activeBirdContext.common_name,
          scientific_name: activeBirdContext.scientific_name,
          family: activeBirdContext.family,
          habitat: activeBirdContext.habitat,
          diet: activeBirdContext.diet,
          characteristics: activeBirdContext.characteristics,
          distribution: activeBirdContext.distribution,
          conservation_status: activeBirdContext.conservation_status,
          interesting_facts: activeBirdContext.interesting_facts,
          migration_note: activeBirdContext.migration_note,
          question,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) {
        if (assistantAnswer) assistantAnswer.textContent = payload.error || "Could not answer that question right now.";
        return;
      }
      const d = payload.data;
      if (assistantAnswer) {
        assistantAnswer.innerHTML = `<p>${formatSimpleMd(d.answer)}</p><p class="assistant-answer__note">${esc(d.uncertainty_note || "")}</p>`;
      }
    } catch (_) {
      if (assistantAnswer) assistantAnswer.textContent = "Network error contacting the bird assistant.";
    }
  }

  assistantForm?.addEventListener("submit", (event) => {
    event.preventDefault();
    askAssistant(assistantInput?.value || "");
  });
  document.querySelectorAll("[data-assistant-q]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const q = btn.dataset.assistantQ || "";
      if (assistantInput) assistantInput.value = q;
      askAssistant(q);
    });
  });

  // Audio BirdNET recording & upload
  const audioForm = document.getElementById("audio-identify-form");
  const audioInput = document.getElementById("audio-file-input");
  const audioPreview = document.getElementById("audio-preview");
  const audioMeta = document.getElementById("audio-selected-meta");
  const audioStatus = document.getElementById("audio-status");
  const audioResults = document.getElementById("audio-results");
  const recordStartBtn = document.getElementById("audio-record-start");
  const recordStopBtn = document.getElementById("audio-record-stop");
  let recordedAudioFile = null;
  let audioPreviewUrl = null;
  let mediaRecorder = null;
  let mediaStream = null;
  let audioChunks = [];

  function showAudioFile(file, sourceLabel) {
    if (!file) return;
    if (audioPreviewUrl) URL.revokeObjectURL(audioPreviewUrl);
    audioPreviewUrl = URL.createObjectURL(file);
    if (audioPreview) { audioPreview.src = audioPreviewUrl; audioPreview.hidden = false; }
    if (audioMeta) {
      audioMeta.textContent = `${file.name} · ${humanSize(file.size)} · ${sourceLabel}`;
    }
  }

  audioInput?.addEventListener("change", () => {
    const file = audioInput.files && audioInput.files[0];
    if (!file) return;
    recordedAudioFile = null;
    showAudioFile(file, "Uploaded file");
  });

  recordStartBtn?.addEventListener("click", async () => {
    if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder)) {
      if (audioStatus) { audioStatus.hidden = false; audioStatus.classList.add("is-error"); audioStatus.textContent = "In-browser audio recording is unavailable here. Please upload a WAV/MP3/OGG clip."; }
      return;
    }
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioChunks = [];
      mediaRecorder = new MediaRecorder(mediaStream);
      mediaRecorder.ondataavailable = (ev) => { if (ev.data.size > 0) audioChunks.push(ev.data); };
      mediaRecorder.onstop = () => {
        const mime = mediaRecorder.mimeType || "audio/webm";
        const ext = mime.includes("ogg") ? "ogg" : mime.includes("mp4") ? "m4a" : "webm";
        const blob = new Blob(audioChunks, { type: mime });
        recordedAudioFile = new File([blob], `bird-call.${ext}`, { type: mime });
        if (audioInput) audioInput.value = "";
        showAudioFile(recordedAudioFile, "Recorded audio");
        mediaStream?.getTracks().forEach((t) => t.stop());
      };
      mediaRecorder.start();
      if (recordStartBtn) recordStartBtn.hidden = true;
      if (recordStopBtn) recordStopBtn.hidden = false;
      if (audioStatus) { audioStatus.hidden = false; audioStatus.classList.remove("is-error"); audioStatus.textContent = "Recording… Tap Stop when finished."; }
    } catch (_) {
      if (audioStatus) { audioStatus.hidden = false; audioStatus.classList.add("is-error"); audioStatus.textContent = "Microphone permission was denied. You can still upload an audio file."; }
    }
  });

  recordStopBtn?.addEventListener("click", () => {
    if (mediaRecorder && mediaRecorder.state !== "inactive") mediaRecorder.stop();
    if (recordStartBtn) recordStartBtn.hidden = false;
    if (recordStopBtn) recordStopBtn.hidden = true;
    if (audioStatus) audioStatus.textContent = "Recording captured. Ready to analyze.";
  });

  audioForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = recordedAudioFile || (audioInput?.files && audioInput.files[0]);
    if (!file) {
      if (audioStatus) { audioStatus.hidden = false; audioStatus.classList.add("is-error"); audioStatus.textContent = "Please record or upload a bird call audio file first."; }
      return;
    }
    const fd = new FormData();
    fd.append("audio", file, file.name);
    if (audioStatus) { audioStatus.hidden = false; audioStatus.classList.remove("is-error"); audioStatus.textContent = "Analyzing audio with BirdNET…"; }
    if (audioResults) audioResults.hidden = true;
    try {
      const response = await fetch("/api/identify/audio", {
        method: "POST",
        headers: apiHeaders(),
        body: fd,
        credentials: "same-origin",
      });
      const payload = await response.json().catch(() => ({}));
      if (payload.recording && audioMeta) {
        const r = payload.recording;
        audioMeta.textContent = `${r.filename} · ${r.format} · ${r.size_kb} KB${r.duration_seconds ? ` · ${r.duration_seconds}s` : ""}`;
      }
      if (!response.ok || !payload.ok) {
        if (audioStatus) { audioStatus.hidden = false; audioStatus.classList.add("is-error"); audioStatus.textContent = payload.error || "Audio identification unavailable."; }
        return;
      }
      const preds = payload.data?.predictions || [];
      if (audioStatus) { audioStatus.hidden = false; audioStatus.classList.remove("is-error"); audioStatus.textContent = payload.data?.message || "BirdNET analysis complete."; }
      if (audioResults) {
        audioResults.innerHTML = `<div class="match-list">${preds.map((p) => `
          <article class="match-card"><div class="match-card__body">
            <div class="match-card__top"><h4>${esc(p.common_name)}</h4><span class="confidence-pill">${esc(p.confidence)}%</span></div>
            <p class="match-card__sci">${esc(p.scientific_name)}</p>
          </div></article>`).join("")}</div>`;
        audioResults.hidden = false;
      }
    } catch (_) {
      if (audioStatus) { audioStatus.hidden = false; audioStatus.classList.add("is-error"); audioStatus.textContent = "Could not reach the audio analysis endpoint."; }
    }
  });

  photoSources.forEach((input) => input.addEventListener("change", () => selectPhoto(input)));
  cameraOpenButton?.addEventListener("click", openCamera);
  cameraCaptureButton?.addEventListener("click", capturePhoto);
  cameraRetakeButton?.addEventListener("click", openCamera);
  retryBtn?.addEventListener("click", () => {
    clearPhoto();
    results.hidden = true;
    if (assistantWrap) assistantWrap.hidden = true;
  });
  cameraCloseButton?.addEventListener("click", () => {
    stopCameraStream();
    if (capturedFile && capturedUrl) {
      showImagePreview(capturedUrl);
      setCameraUi("captured");
      if (photoName) photoName.textContent = "Captured photo · " + humanSize(capturedFile.size);
      if (cameraHint) cameraHint.textContent = "Preview ready. Retake if needed, or tap Identify bird.";
      return;
    }
    showEmptyPreview();
    setCameraUi("idle");
    if (photoName) photoName.textContent = DEFAULT_NAME;
    if (cameraHint) cameraHint.textContent = "Camera access is requested only when you tap Take photo.";
  });
  clearButton?.addEventListener("click", () => clearPhoto());

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    submitIdentification();
  });

  resetButton?.addEventListener("click", () => {
    form.reset();
    clearPhoto();
    setLoading(false);
    results.hidden = true;
    results.innerHTML = "";
    if (assistantWrap) assistantWrap.hidden = true;
    setStatus("", false);
  });

  document.querySelectorAll("[data-identify-preset]").forEach((button) => {
    button.addEventListener("click", () => {
      try { applyPreset(JSON.parse(button.dataset.identifyPreset || "{}")); }
      catch (_) { submitIdentification(); }
    });
  });

  window.addEventListener("pagehide", stopCameraStream);
})();
