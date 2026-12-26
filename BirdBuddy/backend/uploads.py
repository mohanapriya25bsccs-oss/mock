"""Safe local photo and audio upload validation for BirdBuddy."""

from __future__ import annotations

import io
import uuid
from pathlib import Path

from flask import current_app
from werkzeug.utils import secure_filename

from config import ALLOWED_AUDIO_EXTENSIONS, ALLOWED_IMAGE_EXTENSIONS, MAX_AUDIO_LENGTH, MAX_CONTENT_LENGTH

_IMAGE_FORMAT_MAP = {
    "PNG": "png",
    "JPEG": "jpg",
    "WEBP": "webp",
    "GIF": "gif",
}


def validate_image_bytes(raw: bytes, filename: str = "") -> tuple[str | None, str | None]:
    """Verify extension, size, magic bytes, and real image structure.

    Returns ``(detected_mime_subtype, error_message)``.
    """
    if not raw:
        return None, "The selected image file is empty."
    max_bytes = int(current_app.config.get("MAX_IMAGE_LENGTH", MAX_CONTENT_LENGTH)) if current_app else MAX_CONTENT_LENGTH
    if len(raw) > max_bytes:
        return None, "Photo must be smaller than 5 MB."
    if filename:
        ext = Path(secure_filename(filename)).suffix.lower().lstrip(".")
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            return None, "Photo must be a PNG, JPG, WEBP, or GIF image."

    detected = _sniff_image_magic(raw)
    if detected is None:
        return None, "That file does not appear to be a valid PNG, JPG, WEBP, or GIF image."

    try:
        from PIL import Image, UnidentifiedImageError

        try:
            with Image.open(io.BytesIO(raw)) as img:
                img.verify()
            with Image.open(io.BytesIO(raw)) as img:
                fmt = (img.format or "").upper()
                width, height = img.size
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
            return None, "That image could not be decoded. Please try a clearer PNG, JPG, WEBP, or GIF photo."
        if fmt not in _IMAGE_FORMAT_MAP:
            return None, "Unsupported image format. Please use PNG, JPG, WEBP, or GIF."
        if width < 2 or height < 2:
            return None, "That image is too small to analyze. Please upload a clearer photo."
        return _IMAGE_FORMAT_MAP[fmt], None
    except ImportError:
        return detected, None


def _sniff_image_magic(raw: bytes) -> str | None:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if raw.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return None


def validate_audio_bytes(raw: bytes, filename: str = "") -> tuple[str | None, str | None]:
    """Validate uploaded/recorded audio files by extension, size, and header signature."""
    if not raw:
        return None, "The audio recording is empty."
    max_bytes = int(current_app.config.get("MAX_AUDIO_LENGTH", MAX_AUDIO_LENGTH)) if current_app else MAX_AUDIO_LENGTH
    if len(raw) > max_bytes:
        return None, "Audio file must be smaller than 10 MB."
    ext = Path(secure_filename(filename)).suffix.lower().lstrip(".") if filename else ""
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        return None, "Audio must be a WAV, MP3, OGG, FLAC, M4A, or WEBM recording."
    detected = _sniff_audio_magic(raw)
    if detected is None:
        return None, "That file does not appear to be a valid audio recording."
    return ext, None


def _sniff_audio_magic(raw: bytes) -> str | None:
    if len(raw) < 4:
        return None
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        return "wav"
    if raw.startswith(b"ID3") or (raw[0] == 0xFF and (raw[1] & 0xE0) == 0xE0):
        return "mp3"
    if raw.startswith(b"OggS"):
        return "ogg"
    if raw.startswith(b"fLaC"):
        return "flac"
    if len(raw) >= 12 and raw[4:8] == b"ftyp":
        return "m4a"
    if raw.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    return None


def save_photo(file_storage) -> tuple[str, str | None]:
    """Save a validated uploaded image and return ``(filename, error)``."""
    if file_storage is None or not file_storage.filename:
        return "", None
    max_bytes = int(current_app.config.get("MAX_IMAGE_LENGTH", MAX_CONTENT_LENGTH)) if current_app else MAX_CONTENT_LENGTH
    raw = file_storage.read(max_bytes + 1)
    if len(raw) > max_bytes:
        return "", "Photo must be smaller than 5 MB."
    detected, error = validate_image_bytes(raw, file_storage.filename)
    if error:
        return "", error
    folder = Path(current_app.config["UPLOAD_FOLDER"])
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex[:16]}.{detected}"
    (folder / filename).write_bytes(raw)
    return filename, None


def delete_photo(filename: str | None) -> None:
    """Remove a saved photo if it exists inside the upload folder."""
    if not filename:
        return
    folder = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target = (folder / Path(filename).name).resolve()
    if target.parent == folder and target.is_file():
        target.unlink(missing_ok=True)
