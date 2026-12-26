"""Configuration for BirdBuddy.

Values are loaded from environment variables (and an optional local ``.env``
file when ``python-dotenv`` is installed) so secrets never live in HTML, JS,
or source control.
"""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env", override=False)
except ImportError:
    pass

STATIC_DIR = BASE_DIR / "static"
DATABASE_DIR = BASE_DIR / "database"
DATABASE_PATH = Path(os.environ.get("BIRDBUDDY_DB", DATABASE_DIR / "birdbuddy.db"))
SCHEMA_PATH = DATABASE_DIR / "schema.sql"
SEED_PATH = DATABASE_DIR / "seed.sql"

UPLOAD_FOLDER = Path(os.environ.get("BIRDBUDDY_UPLOADS", BASE_DIR / "static" / "uploads"))
MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB default photo upload cap
MAX_AUDIO_LENGTH = 10 * 1024 * 1024  # 10 MB audio recording upload cap
ALLOWED_IMAGE_EXTENSIONS = frozenset({"png", "jpg", "jpeg", "webp", "gif"})
ALLOWED_AUDIO_EXTENSIONS = frozenset({"wav", "mp3", "ogg", "flac", "m4a", "webm"})

APP_NAME = "BirdBuddy"
APP_VERSION = "2.0.0"
DEFAULT_SECRET_KEY = "dev-only-birdbuddy-secret-change-me"
DEFAULT_SETTINGS = {
    "profile_name": "Bird Watcher",
    "theme": "system",  # light | dark | system
    "units": "metric",  # metric | imperial
}

AI_MIN_CONFIDENCE = 45
AI_CERTAIN_THRESHOLD = 75


class Config:
    """Base Flask configuration."""

    SECRET_KEY = os.environ.get("BIRDBUDDY_SECRET_KEY", DEFAULT_SECRET_KEY)
    DATABASE = str(DATABASE_PATH)
    UPLOAD_FOLDER = str(UPLOAD_FOLDER)
    MAX_CONTENT_LENGTH = MAX_AUDIO_LENGTH  # Individual validators enforce 5 MB for images, 10 MB for audio.
    MAX_IMAGE_LENGTH = MAX_CONTENT_LENGTH
    MAX_AUDIO_LENGTH = MAX_AUDIO_LENGTH
    JSON_SORT_KEYS = False
    TEMPLATES_AUTO_RELOAD = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("BIRDBUDDY_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)

    # AI image recognition & assistant (backend-only; never exposed to templates/JS)
    BIRDBUDDY_AI_PROVIDER = os.environ.get("BIRDBUDDY_AI_PROVIDER", "auto").strip().lower()
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash").strip()
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()

    # BirdNET audio recognition (optional HTTP service or local birdnetlib)
    BIRDBUDDY_BIRDNET_URL = os.environ.get("BIRDBUDDY_BIRDNET_URL", "").strip()
    BIRDBUDDY_BIRDNET_API_KEY = os.environ.get("BIRDBUDDY_BIRDNET_API_KEY", "").strip()


class TestConfig(Config):
    """In-memory database configuration for automated tests."""

    TESTING = True
    DATABASE = ":memory:"
    WTF_CSRF_ENABLED = False
    GEMINI_API_KEY = ""
    OPENAI_API_KEY = ""
    BIRDBUDDY_BIRDNET_URL = ""
    BIRDBUDDY_BIRDNET_API_KEY = ""
    BIRDBUDDY_AI_PROVIDER = "auto"
