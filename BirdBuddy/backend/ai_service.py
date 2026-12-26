"""Genuine backend-only AI vision recognition & Bird Information Assistant.

Supports Google Gemini Vision API and OpenAI Vision API via environment
variables (``GEMINI_API_KEY`` or ``OPENAI_API_KEY``). Credentials are never
sent to templates or JavaScript, and this module never fabricates AI results
when no provider is configured or when a request fails.
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any

import requests
from flask import current_app

from config import AI_CERTAIN_THRESHOLD, AI_MIN_CONFIDENCE

_VISION_PROMPT = """You are an expert ornithologist assisting a backyard birdwatching app.
Examine the provided image carefully and respond ONLY with a single JSON object (no markdown fences) matching this exact schema:
{
  "is_bird": true or false,
  "image_quality": "clear" | "blurry" | "dark" | "distant" | "not_bird",
  "overall_message": "Short plain-English note about the image or why identification is uncertain.",
  "candidates": [
    {
      "common_name": "string",
      "scientific_name": "string",
      "family": "string",
      "confidence": 0 to 100 integer,
      "habitat": "string",
      "diet": "string",
      "characteristics": "string",
      "distribution": "string",
      "conservation_status": "string",
      "interesting_facts": "string",
      "reasons": ["short visual clue 1", "short visual clue 2"]
    }
  ]
}

Rules:
- If the image does NOT clearly contain a real wild/pet bird, set "is_bird": false, "image_quality": "not_bird", "candidates": [], and explain plainly.
- Never inflate confidence. If plumage or pose is blurry/distant/obscured, return realistic lower confidence and include up to 3 plausible alternative species.
- If the image is unclear or non-bird, do not guess wildly.
"""

_JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)


def active_provider() -> str:
    """Return the configured AI provider name: 'gemini', 'openai', or 'none'."""
    cfg = current_app.config
    pref = str(cfg.get("BIRDBUDDY_AI_PROVIDER", "auto")).lower()
    has_gemini = bool(cfg.get("GEMINI_API_KEY"))
    has_openai = bool(cfg.get("OPENAI_API_KEY"))

    if pref == "none":
        return "none"
    if pref == "gemini":
        return "gemini" if has_gemini else "none"
    if pref == "openai":
        return "openai" if has_openai else "none"
    if has_gemini:
        return "gemini"
    if has_openai:
        return "openai"
    return "none"


def ai_status() -> dict[str, Any]:
    """Safe, key-free status summary for UI badges."""
    provider = active_provider()
    model = ""
    if provider == "gemini":
        model = str(current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash"))
    elif provider == "openai":
        model = str(current_app.config.get("OPENAI_MODEL", "gpt-4o-mini"))
    return {
        "configured": provider != "none",
        "provider": provider,
        "model": model,
    }


def _extract_json(text: str) -> dict[str, Any]:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    match = _JSON_BLOCK_RE.search(raw)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("AI provider did not return valid JSON.")


def _call_gemini_vision(photo_bytes: bytes, mime_type: str, context_note: str) -> dict[str, Any]:
    api_key = current_app.config["GEMINI_API_KEY"]
    model = current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    prompt = _VISION_PROMPT + (f"\nUser-supplied context clues: {context_note}" if context_note else "")
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": base64.b64encode(photo_bytes).decode("ascii"),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    response = requests.post(url, params={"key": api_key}, json=payload, timeout=30)
    response.raise_for_status()
    data = response.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return _extract_json(text)


def _call_openai_vision(photo_bytes: bytes, mime_type: str, context_note: str) -> dict[str, Any]:
    api_key = current_app.config["OPENAI_API_KEY"]
    model = current_app.config.get("OPENAI_MODEL", "gpt-4o-mini")
    url = "https://api.openai.com/v1/chat/completions"
    b64 = base64.b64encode(photo_bytes).decode("ascii")
    prompt = _VISION_PROMPT + (f"\nUser-supplied context clues: {context_note}" if context_note else "")
    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                ],
            }
        ],
    }
    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    text = data["choices"][0]["message"]["content"]
    return _extract_json(text)


def identify_bird_with_ai(
    photo_bytes: bytes,
    image_subtype: str,
    context_note: str = "",
) -> dict[str, Any]:
    """Run genuine AI image recognition on a validated image.

    Returns a normalized dict with ``status`` in:
    - ``"ok"``: confident or uncertain bird candidates returned
    - ``"no_bird"``: no confident bird identification found (non-bird, unclear, low confidence)
    - ``"not_configured"``: no AI API key is set in the backend environment
    - ``"error"``: upstream provider error
    """
    provider = active_provider()
    if provider == "none":
        return {
            "status": "not_configured",
            "mode": "ai_not_configured",
            "provider": "none",
            "matches": [],
            "uncertain": True,
            "message": (
                "AI image recognition is not configured on this server yet. "
                "Set GEMINI_API_KEY or OPENAI_API_KEY in your .env file to enable live photo identification. "
                "No fake AI results were generated."
            ),
        }

    mime_type = "image/jpeg" if image_subtype == "jpg" else f"image/{image_subtype}"
    try:
        parsed = (
            _call_gemini_vision(photo_bytes, mime_type, context_note)
            if provider == "gemini"
            else _call_openai_vision(photo_bytes, mime_type, context_note)
        )
    except requests.RequestException:
        return {
            "status": "error",
            "mode": "ai_vision",
            "provider": provider,
            "matches": [],
            "uncertain": True,
            "message": "Could not reach the configured AI vision service. Please retry in a moment.",
        }
    except (KeyError, IndexError, ValueError, TypeError):
        return {
            "status": "error",
            "mode": "ai_vision",
            "provider": provider,
            "matches": [],
            "uncertain": True,
            "message": "The AI vision service returned an unexpected response. Please try another photograph.",
        }

    is_bird = bool(parsed.get("is_bird", False))
    quality = str(parsed.get("image_quality", "unclear")).lower()
    raw_candidates = parsed.get("candidates") or []
    matches: list[dict[str, Any]] = []
    for item in raw_candidates[:4]:
        if not isinstance(item, dict):
            continue
        name = str(item.get("common_name", "")).strip()
        if not name:
            continue
        try:
            conf = max(0, min(100, int(round(float(item.get("confidence", 0))))))
        except (TypeError, ValueError):
            conf = 0
        matches.append({
            "bird": {
                "id": None,
                "common_name": name,
                "scientific_name": str(item.get("scientific_name", "")).strip(),
                "family": str(item.get("family", "")).strip() or "Unknown family",
                "habitat": str(item.get("habitat", "")).strip() or "Not provided",
                "diet": str(item.get("diet", "")).strip() or "Not provided",
                "characteristics": str(item.get("characteristics", "")).strip() or "Not provided",
                "distribution": str(item.get("distribution", "")).strip() or "Not provided",
                "conservation_status": str(item.get("conservation_status", "")).strip() or "Unknown",
                "interesting_facts": str(item.get("interesting_facts", "")).strip() or "",
                "photo_path": "/static/img/bird-placeholder.svg",
            },
            "confidence": conf,
            "reasons": [str(r).strip() for r in (item.get("reasons") or []) if str(r).strip()][:3],
        })

    matches.sort(key=lambda m: m["confidence"], reverse=True)
    top_conf = matches[0]["confidence"] if matches else 0

    if not is_bird or quality == "not_bird" or not matches or top_conf < AI_MIN_CONFIDENCE:
        reason_note = str(parsed.get("overall_message", "")).strip()
        return {
            "status": "no_bird",
            "mode": "ai_vision",
            "provider": provider,
            "image_quality": quality,
            "matches": [],
            "uncertain": True,
            "message": (
                "No confident bird identification found. "
                + (reason_note or "Please retry with a clearer, closer photograph of a single bird.")
            ),
        }

    close_runner_up = len(matches) >= 2 and (top_conf - matches[1]["confidence"]) <= 15
    uncertain = top_conf < AI_CERTAIN_THRESHOLD or quality in ("blurry", "dark", "distant") or close_runner_up
    note = str(parsed.get("overall_message", "")).strip()
    if uncertain and not note:
        note = "Identification is uncertain — compare the possible species below before logging."
    return {
        "status": "ok",
        "mode": "ai_vision",
        "provider": provider,
        "image_quality": quality,
        "matches": matches,
        "uncertain": uncertain,
        "message": note,
    }


def _grounded_fallback_answer(bird: dict[str, Any], question: str) -> dict[str, Any]:
    """Answer strictly from verified local SQLite bird record fields when no AI key is configured."""
    q = (question or "").lower()
    name = bird.get("common_name") or "this bird"
    sci = bird.get("scientific_name") or ""
    family = bird.get("family") or ""
    habitat = bird.get("habitat") or ""
    diet = bird.get("diet") or ""
    chars = bird.get("characteristics") or ""
    dist = bird.get("distribution") or ""
    status = bird.get("conservation_status") or ""
    facts = bird.get("interesting_facts") or ""
    migration = bird.get("migration_note") or ""
    desc = bird.get("description") or ""

    parts: list[str] = []
    if any(k in q for k in ("diet", "eat", "food", "feed", "seed", "nectar", "insect")):
        if diet:
            parts.append(f"**Diet:** {diet}.")
    if any(k in q for k in ("habitat", "live", "where", "find", "home", "tree", "garden")):
        if habitat:
            parts.append(f"**Habitat:** {habitat}.")
        if dist:
            parts.append(f"**Distribution:** {dist}.")
    if any(k in q for k in ("migrat", "winter", "summer", "season", "travel", "flyway")):
        if migration:
            parts.append(f"**Migration:** {migration}")
    if any(k in q for k in ("conserv", "endanger", "threat", "status", "protect", "rare")):
        if status:
            parts.append(f"**Conservation status:** {status}.")
    if any(k in q for k in ("look", "color", "colour", "size", "identif", "mark", "feature", "charact", "appear")):
        if chars:
            parts.append(f"**Physical characteristics:** {chars}")
        elif desc:
            parts.append(desc)
        if bird.get("size_cm"):
            parts.append(f"Typical length: about {bird['size_cm']} cm.")
    if any(k in q for k in ("fact", "behavior", "behaviour", "call", "sing", "song", "interest")):
        if facts:
            parts.append(f"**Interesting fact:** {facts}")
        if desc and desc not in " ".join(parts):
            parts.append(desc)

    if not parts:
        summary = [f"**{name}**" + (f" (*{sci}*)" if sci else "") + (f", family {family}." if family else ".")]
        if habitat:
            summary.append(f"Habitat: {habitat}.")
        if diet:
            summary.append(f"Diet: {diet}.")
        if migration:
            summary.append(f"Migration: {migration}")
        if status:
            summary.append(f"Conservation status: {status}.")
        if facts:
            summary.append(f"Fact: {facts}")
        parts = summary

    return {
        "answer": " ".join(parts),
        "mode": "local_guide_grounded",
        "provider": "none",
        "grounded_on": name,
        "uncertainty_note": (
            "Answered strictly from BirdBuddy's local sample field-guide record because no live AI API key "
            "(GEMINI_API_KEY / OPENAI_API_KEY) is configured. Specific details outside this record are not guessed."
        ),
    }


def ask_bird_assistant(bird: dict[str, Any], question: str) -> dict[str, Any]:
    """Answer an educational question grounded in a bird record."""
    clean_q = (question or "").strip()[:500]
    if not clean_q:
        raise ValueError("Please enter a question about this bird.")

    provider = active_provider()
    if provider == "none":
        return _grounded_fallback_answer(bird, clean_q)

    context = {
        "common_name": bird.get("common_name", ""),
        "scientific_name": bird.get("scientific_name", ""),
        "family": bird.get("family", ""),
        "habitat": bird.get("habitat", ""),
        "diet": bird.get("diet", ""),
        "characteristics": bird.get("characteristics", ""),
        "distribution": bird.get("distribution", ""),
        "conservation_status": bird.get("conservation_status", ""),
        "migration_note": bird.get("migration_note", ""),
        "interesting_facts": bird.get("interesting_facts", ""),
        "description": bird.get("description", ""),
    }
    prompt = (
        "You are BirdBuddy's educational ornithology assistant.\n"
        f"Bird record (verified context):\n{json.dumps(context, ensure_ascii=False)}\n\n"
        f"User question: {clean_q}\n\n"
        "Instructions:\n"
        "- Answer concisely in 2-4 plain sentences covering behavior, habitat, diet, migration, or conservation as relevant.\n"
        "- Ground your answer in the bird record above and established ornithology.\n"
        "- Clearly state when something is uncertain, region-dependent, or not verified in the record. Never invent sightings or real-time events."
    )

    try:
        if provider == "gemini":
            api_key = current_app.config["GEMINI_API_KEY"]
            model = current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            resp = requests.post(
                url,
                params={"key": api_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.3},
                },
                timeout=25,
            )
            resp.raise_for_status()
            answer = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        else:
            api_key = current_app.config["OPENAI_API_KEY"]
            model = current_app.config.get("OPENAI_MODEL", "gpt-4o-mini")
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "temperature": 0.3,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=25,
            )
            resp.raise_for_status()
            answer = resp.json()["choices"][0]["message"]["content"].strip()
    except (requests.RequestException, KeyError, IndexError, ValueError, TypeError):
        fallback = _grounded_fallback_answer(bird, clean_q)
        fallback["uncertainty_note"] = (
            "The live AI assistant could not be reached right now, so this answer uses only "
            "BirdBuddy's local field-guide record."
        )
        return fallback

    return {
        "answer": answer,
        "mode": "ai_assistant",
        "provider": provider,
        "grounded_on": bird.get("common_name", ""),
        "uncertainty_note": (
            "Educational summary generated with AI and grounded in the bird record. "
            "Regional behavior and timing can vary; verify rare observations with local experts."
        ),
    }
