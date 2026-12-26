/* BirdBuddy account forms — client-side validation mirroring backend/auth.py. */
(function () {
  "use strict";

  const form = document.getElementById("auth-form");
  if (!form) return;

  const mode = form.closest("[data-auth-mode]")?.dataset.authMode || "login";
  const formError = document.getElementById("auth-form-error");
  const submitButton = form.querySelector('button[type="submit"]');
  const strength = document.getElementById("auth-strength");
  const strengthBar = document.getElementById("auth-strength-bar");
  const strengthLabel = document.getElementById("auth-strength-label");
  const NAME_ALLOWED = /^[\p{L} -'.]+$/u;
  const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

  function field(input) {
    const id = input.id;
    const error = document.getElementById(id + "-error");
    return { input, error };
  }

  function setFieldError(input, message) {
    const { error } = field(input);
    if (error) error.textContent = message || "";
    if (message) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
    return !message;
  }

  function showFormError(message) {
    if (!formError) return;
    const text = formError.querySelector("span");
    if (text) text.textContent = message || "";
    formError.hidden = !message;
  }

  function validateName(input) {
    const value = input.value.trim().replace(/\s+/g, " ");
    if (!value) return setFieldError(input, "Please enter your name.");
    if (value.length < 2 || value.length > 60) {
      return setFieldError(input, "Name must be between 2 and 60 characters.");
    }
    if (!NAME_ALLOWED.test(value)) {
      return setFieldError(input, "Name may only contain letters, spaces, hyphens, apostrophes, and periods.");
    }
    input.value = value;
    return setFieldError(input, "");
  }

  function validateEmail(input) {
    const value = input.value.trim().toLowerCase();
    if (!value) return setFieldError(input, "Please enter your email address.");
    if (value.length > 254 || !EMAIL_RE.test(value)) {
      return setFieldError(input, "Please enter a valid email address.");
    }
    input.value = value;
    return setFieldError(input, "");
  }

  function validatePassword(input) {
    const value = input.value;
    if (!value) return setFieldError(input, "Please choose a password.");
    if (mode === "register") {
      if (value.length < 8 || value.length > 128) {
        return setFieldError(input, "Password must be between 8 and 128 characters.");
      }
      if (!/\p{L}/u.test(value)) {
        return setFieldError(input, "Password must include at least one letter.");
      }
      if (!/\d/.test(value)) {
        return setFieldError(input, "Password must include at least one number.");
      }
    }
    return setFieldError(input, "");
  }

  function validateConfirm(input) {
    const password = document.getElementById("auth-password");
    if (input.value !== (password ? password.value : "")) {
      return setFieldError(input, "Passwords do not match.");
    }
    return setFieldError(input, "");
  }

  function updateStrength() {
    const input = document.getElementById("auth-password");
    if (!input || !strength || !strengthBar || !strengthLabel) return;
    const value = input.value;
    if (!value) {
      strength.hidden = true;
      strengthBar.style.width = "0%";
      return;
    }
    strength.hidden = false;
    let score = 0;
    if (value.length >= 8) score += 1;
    if (value.length >= 12) score += 1;
    if (/\p{L}/u.test(value) && /\d/.test(value)) score += 1;
    if (/[^A-Za-z0-9]/.test(value)) score += 1;
    const level = score <= 1 ? 0 : score <= 2 ? 1 : score === 3 ? 2 : 3;
    const labels = ["Weak", "Fair", "Good", "Strong"];
    strengthBar.dataset.level = String(level);
    strengthBar.style.width = String((level + 1) * 25) + "%";
    strengthLabel.textContent = "Password strength: " + labels[level];
  }

  document.querySelectorAll("[data-toggle-password]").forEach((button) => {
    button.addEventListener("click", () => {
      const target = document.getElementById(button.dataset.togglePassword);
      if (!target) return;
      const showing = target.type === "text";
      target.type = showing ? "password" : "text";
      button.textContent = showing ? "Show" : "Hide";
      button.setAttribute("aria-pressed", String(!showing));
      button.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    });
  });

  const nameInput = document.getElementById("auth-name");
  const emailInput = document.getElementById("auth-email");
  const passwordInput = document.getElementById("auth-password");
  const confirmInput = document.getElementById("auth-confirm");

  emailInput?.addEventListener("input", () => {
    if (field(emailInput).error?.textContent) validateEmail(emailInput);
  });
  nameInput?.addEventListener("input", () => {
    if (field(nameInput).error?.textContent) validateName(nameInput);
  });
  passwordInput?.addEventListener("input", () => {
    updateStrength();
    if (field(passwordInput).error?.textContent) validatePassword(passwordInput);
    if (confirmInput?.value) validateConfirm(confirmInput);
  });
  confirmInput?.addEventListener("input", () => {
    if (field(confirmInput).error?.textContent) validateConfirm(confirmInput);
  });

  form.addEventListener("submit", (event) => {
    showFormError("");
    const checks = [];
    if (nameInput) checks.push({ input: nameInput, ok: validateName(nameInput) });
    if (emailInput) checks.push({ input: emailInput, ok: validateEmail(emailInput) });
    if (passwordInput) checks.push({ input: passwordInput, ok: validatePassword(passwordInput) });
    if (confirmInput) checks.push({ input: confirmInput, ok: validateConfirm(confirmInput) });

    const firstInvalid = checks.find((check) => !check.ok);
    if (firstInvalid) {
      event.preventDefault();
      firstInvalid.input.focus();
      return;
    }
    if (submitButton) {
      submitButton.disabled = true;
      const label = submitButton.querySelector("span");
      if (label) label.textContent = mode === "register" ? "Creating account…" : "Signing in…";
    }
  });
})();
