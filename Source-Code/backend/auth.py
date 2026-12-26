"""User accounts: validation, PBKDF2 password hashing, and SQLite lookup."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
import time

from flask import current_app, flash, request, session

from .db import get_db

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
NAME_ALLOWED = " -'."
MIN_NAME_LENGTH = 2
MAX_NAME_LENGTH = 60
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
HASH_ALGORITHM = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 200_000
MAX_FAILED_ATTEMPTS = 6
ATTEMPT_WINDOW_SECONDS = 600
_FAILED_LOGINS: dict[str, list[float]] = {}
_FAILED_LOCK = threading.Lock()

FRIENDLY_LOGIN_ERROR = "We couldn't match that email and password. Check your details, or create an account."
FRIENDLY_RATE_LIMIT_ERROR = "Too many sign-in attempts. Please wait a few minutes and try again."


class DuplicateEmailError(ValueError):
    """Raised when an account already exists for the normalized email."""


def normalize_email(value: str) -> str:
    return str(value or "").strip().lower()


def validate_name(value: str) -> str:
    name = re.sub(r"\s+", " ", str(value or "").strip())
    if not name:
        raise ValueError("Please enter your name.")
    if len(name) < MIN_NAME_LENGTH or len(name) > MAX_NAME_LENGTH:
        raise ValueError(f"Name must be between {MIN_NAME_LENGTH} and {MAX_NAME_LENGTH} characters.")
    if not all(char.isalpha() or char in NAME_ALLOWED for char in name):
        raise ValueError("Name may only contain letters, spaces, hyphens, apostrophes, and periods.")
    return name


def validate_email(value: str) -> str:
    email = normalize_email(value)
    if not email:
        raise ValueError("Please enter your email address.")
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        raise ValueError("Please enter a valid email address.")
    return email


def validate_password(value: str) -> str:
    password = str(value or "")
    if not password:
        raise ValueError("Please choose a password.")
    if len(password) < MIN_PASSWORD_LENGTH or len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must be between {MIN_PASSWORD_LENGTH} and {MAX_PASSWORD_LENGTH} characters.")
    if not any(char.isalpha() for char in password):
        raise ValueError("Password must include at least one letter.")
    if not any(char.isdigit() for char in password):
        raise ValueError("Password must include at least one number.")
    return password


def validate_registration(data: dict) -> tuple[dict, dict[str, str]]:
    """Return (clean_values, errors) for registration form/API payloads."""
    values: dict = {}
    errors: dict[str, str] = {}

    for field, validator in (
        ("name", validate_name),
        ("email", validate_email),
        ("password", validate_password),
    ):
        try:
            values[field] = validator(data.get(field, ""))
        except ValueError as exc:
            errors[field] = str(exc)

    confirm = str(data.get("confirm_password", ""))
    if not confirm:
        errors["confirm_password"] = "Please confirm your password."
    elif confirm != str(data.get("password", "")):
        errors["confirm_password"] = "Passwords do not match."

    return values, errors


def validate_login(data: dict) -> tuple[dict, dict[str, str]]:
    values: dict = {}
    errors: dict[str, str] = {}
    try:
        values["email"] = validate_email(data.get("email", ""))
    except ValueError as exc:
        errors["email"] = str(exc)
    if not str(data.get("password", "")):
        errors["password"] = "Please enter your password."
    else:
        values["password"] = str(data["password"])
    return values, errors


def hash_password(password: str) -> str:
    """Hash a password with a fresh random salt using PBKDF2-HMAC-SHA256."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS
    ).hex()
    return f"{HASH_ALGORITHM}${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2 hash in constant time."""
    try:
        algorithm, iterations, salt, digest = str(stored_hash or "").split("$")
        if algorithm != HASH_ALGORITHM:
            return False
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations)
        ).hex()
        return hmac.compare_digest(candidate, digest)
    except (ValueError, TypeError):
        return False


def public_user(row: dict | sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "created_at": row["created_at"],
    }


def get_user_by_email(email: str) -> dict | None:
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE email = ?", (normalize_email(email),)).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict | None:
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def create_user(values: dict) -> dict:
    """Insert a new user; raises DuplicateEmailError for an existing email."""
    email = normalize_email(values["email"])
    if get_user_by_email(email) is not None:
        raise DuplicateEmailError("An account with this email already exists.")
    db = get_db()
    try:
        cursor = db.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (values["name"], email, hash_password(values["password"])),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        db.rollback()
        raise DuplicateEmailError("An account with this email already exists.") from exc
    return get_user_by_id(int(cursor.lastrowid))


def authenticate(email: str, password: str) -> dict | None:
    user = get_user_by_email(email)
    if user is None:
        # Run a hash comparison anyway to avoid timing-based email enumeration.
        verify_password(password, f"{HASH_ALGORITHM}${PBKDF2_ITERATIONS}${'00' * 16}${'00' * 32}")
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return user


def _session_fingerprint() -> str:
    """Bind a session to its browser User-Agent to blunt cookie theft."""
    agent = request.headers.get("User-Agent", "") if request else ""
    return hashlib.sha256(agent.encode("utf-8")).hexdigest()[:32]


def csrf_enabled() -> bool:
    return bool(current_app.config.get("WTF_CSRF_ENABLED", True))


def csrf_token() -> str:
    """Return (and lazily create) the per-session CSRF token for HTML forms."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def validate_csrf(submitted: str | None) -> bool:
    expected = session.get("csrf_token") or ""
    return bool(expected) and hmac.compare_digest(str(submitted or ""), expected)


def _attempt_key(email: str) -> str:
    addr = request.remote_addr if request else "local"
    return f"{addr}:{normalize_email(email)}"


def too_many_login_attempts(email: str) -> bool:
    now = time.monotonic()
    key = _attempt_key(email)
    with _FAILED_LOCK:
        recent = [t for t in _FAILED_LOGINS.get(key, []) if now - t < ATTEMPT_WINDOW_SECONDS]
        _FAILED_LOGINS[key] = recent
        return len(recent) >= MAX_FAILED_ATTEMPTS


def note_failed_login(email: str) -> None:
    key = _attempt_key(email)
    with _FAILED_LOCK:
        _FAILED_LOGINS.setdefault(key, []).append(time.monotonic())


def clear_login_attempts(email: str) -> None:
    with _FAILED_LOCK:
        _FAILED_LOGINS.pop(_attempt_key(email), None)


def sign_in(user: dict) -> None:
    """Regenerate the session on authentication to prevent fixation."""
    session.clear()
    session["user_id"] = int(user["id"])
    session["_fingerprint"] = _session_fingerprint()
    session["_auth_at"] = int(time.time())
    session.permanent = True
    clear_login_attempts(user["email"])


def sign_out() -> None:
    session.clear()


def protect_session() -> None:
    """Validate the signed-in session on every request and expire hijacked/stale ones."""
    if session.get("user_id") is None:
        return
    user = get_current_user()
    if user is None:
        sign_out()
        flash("Your session is no longer valid. Please sign in again.", "warning")
        return
    stored = session.get("_fingerprint")
    if stored and stored != _session_fingerprint():
        sign_out()
        flash("Your session was closed for safety. Please sign in again.", "warning")
        return
    session.permanent = True


def get_current_user() -> dict | None:
    user_id = session.get("user_id")
    if user_id is None:
        return None
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return None
    return public_user(get_user_by_id(user_id))
