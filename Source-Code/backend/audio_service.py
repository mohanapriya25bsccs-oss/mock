"""BirdNET-based audio bird-call recognition integration.

Supports:
1. A configured BirdNET HTTP analysis endpoint via ``BIRDBUDDY_BIRDNET_URL``
   (with optional ``BIRDBUDDY_BIRDNET_API_KEY``).
2. A locally installed ``birdnetlib`` package when available in Python.

If neither is configured/installed, this module honestly reports
``status: "not_configured"`` and NEVER invents audio recognition results.
"""

from __future__ import annotations

import importlib.util
import io
import os
import tempfile
import wave
from pathlib import Path
from typing import Any

import requests
from flask import current_app


def _birdnetlib_available() -> bool:
    return importlib.util.find_spec("birdnetlib") is not None


def audio_status() -> dict[str, Any]:
    """Return safe status metadata for the audio identification UI."""
    url = str(current_app.config.get("BIRDBUDDY_BIRDNET_URL", "")).strip()
    if url:
        return {"configured": True, "backend": "birdnet_http"}
    if _birdnetlib_available():
        return {"configured": True, "backend": "birdnetlib"}
    return {"configured": False, "backend": "none"}


def inspect_recording_metadata(audio_bytes: bytes, filename: str, ext: str) -> dict[str, Any]:
    """Extract honest metadata from the uploaded audio recording."""
    meta: dict[str, Any] = {
        "filename": Path(filename).name if filename else f"recording.{ext}",
        "format": ext.upper(),
        "size_bytes": len(audio_bytes),
        "size_kb": round(len(audio_bytes) / 1024, 1),
        "duration_seconds": None,
        "sample_rate": None,
        "channels": None,
    }
    if ext == "wav":
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wav_file:
                frames = wav_file.getnframes()
                rate = wav_file.getframerate()
                meta["sample_rate"] = rate
                meta["channels"] = wav_file.getnchannels()
                if rate > 0:
                    meta["duration_seconds"] = round(frames / float(rate), 2)
        except (wave.Error, EOFError):
            pass
    return meta


def analyze_bird_audio(audio_bytes: bytes, filename: str, ext: str) -> dict[str, Any]:
    """Run genuine BirdNET analysis on validated audio bytes."""
    recording = inspect_recording_metadata(audio_bytes, filename, ext)
    endpoint = str(current_app.config.get("BIRDBUDDY_BIRDNET_URL", "")).strip()
    api_key = str(current_app.config.get("BIRDBUDDY_BIRDNET_API_KEY", "")).strip()

    if endpoint:
        return _analyze_via_http(endpoint, api_key, audio_bytes, recording, ext)

    if _birdnetlib_available():
        return _analyze_via_birdnetlib(audio_bytes, recording, ext)

    return {
        "status": "not_configured",
        "backend": "none",
        "recording": recording,
        "predictions": [],
        "message": (
            "BirdNET audio recognition is not configured on this server yet. "
            "Set BIRDBUDDY_BIRDNET_URL to a BirdNET analysis API or install birdnetlib locally "
            "to analyze bird calls. No audio predictions were invented."
        ),
    }


def _analyze_via_http(
    endpoint: str,
    api_key: str,
    audio_bytes: bytes,
    recording: dict[str, Any],
    ext: str,
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    mime = f"audio/{'mpeg' if ext == 'mp3' else ext}"
    try:
        response = requests.post(
            endpoint,
            headers=headers,
            files={"audio": (recording["filename"], audio_bytes, mime)},
            timeout=45,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException:
        return {
            "status": "error",
            "backend": "birdnet_http",
            "recording": recording,
            "predictions": [],
            "message": "Could not reach the configured BirdNET service. Please try again later.",
        }
    except ValueError:
        return {
            "status": "error",
            "backend": "birdnet_http",
            "recording": recording,
            "predictions": [],
            "message": "The BirdNET service returned an invalid response.",
        }

    raw_preds = payload.get("predictions") or payload.get("results") or payload.get("detections") or []
    predictions = _normalize_predictions(raw_preds)
    if not predictions:
        return {
            "status": "no_match",
            "backend": "birdnet_http",
            "recording": recording,
            "predictions": [],
            "message": "No confident bird call was detected in this recording. Try a quieter, closer clip.",
        }
    return {
        "status": "ok",
        "backend": "birdnet_http",
        "recording": recording,
        "predictions": predictions,
        "message": "Predicted by the configured BirdNET service.",
    }


def _analyze_via_birdnetlib(
    audio_bytes: bytes,
    recording: dict[str, Any],
    ext: str,
) -> dict[str, Any]:
    temp_path = ""
    try:
        from birdnetlib import Recording
        from birdnetlib.analyzer import Analyzer

        with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp:
            tmp.write(audio_bytes)
            temp_path = tmp.name

        analyzer = Analyzer()
        rec = Recording(analyzer, temp_path, min_conf=0.25)
        rec.analyze()
        predictions = _normalize_predictions(rec.detections or [])
    except Exception:
        return {
            "status": "error",
            "backend": "birdnetlib",
            "recording": recording,
            "predictions": [],
            "message": "Local BirdNET analysis failed for this audio clip. Try a clean WAV or MP3 recording.",
        }
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass

    if not predictions:
        return {
            "status": "no_match",
            "backend": "birdnetlib",
            "recording": recording,
            "predictions": [],
            "message": "No confident bird call was detected in this recording. Try a quieter, closer clip.",
        }
    return {
        "status": "ok",
        "backend": "birdnetlib",
        "recording": recording,
        "predictions": predictions,
        "message": "Predicted locally using BirdNET.",
    }


def _normalize_predictions(raw_preds: list[Any]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for item in raw_preds:
        if not isinstance(item, dict):
            continue
        name = str(item.get("common_name") or item.get("species") or "").strip()
        if not name:
            continue
        raw_conf = item.get("confidence", 0)
        try:
            conf_float = float(raw_conf)
            if 0 <= conf_float <= 1:
                conf_pct = round(conf_float * 100)
            else:
                conf_pct = max(0, min(100, round(conf_float)))
        except (TypeError, ValueError):
            conf_pct = 0
        normalized.append({
            "common_name": name,
            "scientific_name": str(item.get("scientific_name") or "").strip(),
            "confidence": conf_pct,
            "start_time": item.get("start_time"),
            "end_time": item.get("end_time"),
        })
    normalized.sort(key=lambda p: p["confidence"], reverse=True)
    return normalized[:5]
