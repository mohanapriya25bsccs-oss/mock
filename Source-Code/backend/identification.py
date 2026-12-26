"""On-device bird identification assistant backed by the local field guide.

This is a transparent, guide-powered matcher: it scores the 12 starter species
against user-selected visual clues, free-text field marks, and (optionally) the
dominant plumage colors of an uploaded photo. No external AI service or cloud
upload is required, and uploaded photos are analyzed in memory and discarded.
"""

from __future__ import annotations

import colorsys
import io
import re
from pathlib import Path

from . import models

COLOR_CHOICES = (
    ("red", "Red / crimson"),
    ("orange", "Orange / rust"),
    ("yellow", "Yellow / gold"),
    ("blue", "Blue"),
    ("green", "Green / iridescent"),
    ("black-white", "Black & white"),
    ("brown", "Brown / buff"),
    ("grey", "Grey / tan"),
)
SIZE_CHOICES = (
    ("tiny", "Tiny (≤10 cm)"),
    ("small", "Small (11–16 cm)"),
    ("medium", "Medium (17–26 cm)"),
    ("large", "Large (27+ cm)"),
)
HABITAT_CHOICES = (
    ("feeder", "At a feeder"),
    ("garden", "Garden / shrubs"),
    ("woods", "Woods / trees"),
    ("open", "Lawn / open country"),
    ("urban", "Towns / buildings"),
)

_COLOR_KEYWORDS = (
    ("ruby", "red"), ("crimson", "red"), ("bright red", "red"), ("red", "red"),
    ("orange-red", "orange"), ("orange", "orange"), ("rust", "orange"),
    ("lemon", "yellow"), ("yellow", "yellow"), ("gold", "yellow"),
    ("iridescent green", "green"), ("green", "green"),
    ("blue", "blue"),
    ("black", "black-white"), ("white", "black-white"),
    ("chestnut", "brown"), ("buff", "brown"), ("brown", "brown"),
    ("grey", "grey"), ("gray", "grey"),
)
_STOPWORDS = frozenset({
    "a", "an", "and", "at", "bird", "birds", "big", "but", "has", "i", "in",
    "is", "it", "little", "my", "near", "on", "saw", "small", "the", "with",
})
_CLUE_SYNONYMS = {
    "drumming": ("drums", "drumming"),
    "trunk": ("trunk", "branch", "branches", "tree"),
    "hovering": ("hovers", "hover", "hovering"),
    "singing": ("sing", "sings", "singing"),
    "feeding": ("feeder", "feeders", "feeding"),
    "calling": ("call", "calls", "calling"),
    "flock": ("flock", "flocks"),
}
_SIZE_LABELS = {
    "tiny": "tiny",
    "small": "small",
    "medium": "medium-sized",
    "large": "large",
}
_HABITAT_LABELS = dict(HABITAT_CHOICES)


def hex_to_color_family(color_hex: str) -> str:
    """Map a hex accent color to one of the UI color families."""
    raw = (color_hex or "").strip().lstrip("#")
    if len(raw) != 6:
        return ""
    try:
        r, g, b = (int(raw[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return ""
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    hue = h * 360
    if s < 0.18 or v < 0.20:
        return "black-white" if v < 0.55 else "grey"
    if 18 <= hue < 42 and v < 0.72:
        return "brown"
    if hue < 18 or hue >= 340:
        return "red"
    if hue < 42:
        return "orange"
    if hue < 70:
        return "yellow"
    if hue < 165:
        return "green"
    if hue < 250:
        return "blue"
    return "red"


def _bird_color_tags(bird: dict) -> set[str]:
    tags = set()
    family = hex_to_color_family(bird.get("color_hex", ""))
    if family:
        tags.add(family)
    text = " ".join(str(bird.get(key) or "") for key in ("common_name", "description")).lower()
    for keyword, tag in _COLOR_KEYWORDS:
        if keyword in text:
            tags.add(tag)
    # Species described as black-and-white are not usually "grey" plumage.
    if "black-white" in tags and family == "grey" and "grey" not in text and "gray" not in text:
        tags.discard("grey")
    return tags


def _size_bucket(size_cm: int | None) -> str:
    if not size_cm:
        return ""
    if size_cm <= 10:
        return "tiny"
    if size_cm <= 16:
        return "small"
    if size_cm <= 26:
        return "medium"
    return "large"


def _habitat_tags(bird: dict) -> set[str]:
    text = " ".join(
        str(bird.get(key) or "") for key in ("habitat", "diet", "description")
    ).lower()
    tags = set()
    if "feeder" in text or "suet" in text or "nyjer" in text:
        tags.add("feeder")
    if "garden" in text or "flowers" in text or "flowering" in text or "backyard" in text or "shrub" in text:
        tags.add("garden")
    if "wood" in text or "forest" in text or "thicket" in text or "tree" in text or "birch" in text:
        tags.add("woods")
    if "lawn" in text or "open country" in text or "field" in text or "park" in text:
        tags.add("open")
    if "town" in text or "urban" in text or "building" in text or "suburb" in text:
        tags.add("urban")
    return tags


def _parse_clues(text: str) -> list[str]:
    words = re.findall(r"[a-z]{3,}", text.lower())
    return [word for word in words if word not in _STOPWORDS]


def dominant_photo_colors(photo_bytes: bytes) -> list[str]:
    """Extract up to two dominant saturated plumage color families from a photo.

    Returns an empty list if Pillow is unavailable or the image cannot be read.
    """
    try:
        from PIL import Image
    except ImportError:
        return []
    try:
        with Image.open(io.BytesIO(photo_bytes)) as img:
            img = img.convert("RGB")
            w, h = img.size
            # Focus on the central region where a perched bird is usually framed.
            crop = img.crop((int(w * 0.15), int(h * 0.1), int(w * 0.85), int(h * 0.85)))
            crop.thumbnail((80, 80))
            scores: dict[str, float] = {}
            pixels = crop.get_flattened_data() if hasattr(crop, "get_flattened_data") else crop.getdata()
            for r, g, b in pixels:
                hue, sat, val = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
                if sat < 0.28 or val < 0.16 or val > 0.96:
                    continue  # ignore neutral background / shadows / highlights
                deg = hue * 360
                if 18 <= deg < 42 and val < 0.72:
                    family = "brown"
                elif deg < 18 or deg >= 340:
                    family = "red"
                elif deg < 42:
                    family = "orange"
                elif deg < 70:
                    family = "yellow"
                elif deg < 165:
                    family = "green"
                elif deg < 250:
                    family = "blue"
                else:
                    family = "red"
                scores[family] = scores.get(family, 0.0) + sat * val
    except Exception:
        return []
    return [name for name, _ in sorted(scores.items(), key=lambda item: item[1], reverse=True)[:2]]


def identify_bird(
    *,
    color: str = "",
    size: str = "",
    habitat: str = "",
    notes: str = "",
    photo_bytes: bytes | None = None,
    limit: int = 4,
) -> dict:
    """Score guide species against clues and return ranked identification matches."""
    color = (color or "").strip().lower()
    size = (size or "").strip().lower()
    habitat = (habitat or "").strip().lower()
    notes = (notes or "").strip()[:300]
    photo_colors = dominant_photo_colors(photo_bytes) if photo_bytes else []

    valid_colors = {key for key, _ in COLOR_CHOICES}
    valid_sizes = {key for key, _ in SIZE_CHOICES}
    valid_habitats = {key for key, _ in HABITAT_CHOICES}
    if color not in valid_colors:
        color = ""
    if size not in valid_sizes:
        size = ""
    if habitat not in valid_habitats:
        habitat = ""

    clues = _parse_clues(notes)
    if not any((color, size, habitat, clues, photo_colors, photo_bytes)):
        return {
            "matches": [],
            "photo_colors": [],
            "photo_analyzed": False,
            "message": "Choose a clue or add a photo to get matched species.",
        }

    scored = []
    for bird in models.get_birds():
        bird_colors = _bird_color_tags(bird)
        bird_size = _size_bucket(bird.get("size_cm"))
        bird_habitats = _habitat_tags(bird)
        corpus = " ".join(
            str(bird.get(key) or "") for key in (
                "common_name", "scientific_name", "family", "habitat",
                "description", "diet", "conservation_status",
            )
        ).lower()

        score = 8
        reasons: list[str] = []

        if color:
            if color in bird_colors:
                score += 36
                reasons.append(f"Matches {dict(COLOR_CHOICES)[color].lower()} plumage")
            elif color == "black-white" and "black-white" in bird_colors:
                score += 36
                reasons.append("Black-and-white markings")

        if size:
            if bird_size == size:
                score += 18
                reasons.append(f"{_SIZE_LABELS[size].capitalize()} build ({bird.get('size_cm')} cm)")
            elif size in ("tiny", "small") and bird_size == "medium" and (bird.get("size_cm") or 99) <= 22:
                score += 5

        if habitat:
            if habitat in bird_habitats:
                score += 14
                reasons.append(f"Often found {_HABITAT_LABELS[habitat].lower()}")

        matched_clues = [
            word for word in set(clues)
            if any(term in corpus for term in _CLUE_SYNONYMS.get(word, (word,)))
        ]
        if matched_clues:
            score += min(30, 10 * len(matched_clues))
            reasons.append(f"Field marks: {', '.join(sorted(matched_clues)[:3])}")

        photo_hits = [c for c in photo_colors if c in bird_colors]
        if photo_hits:
            score += 24
            reasons.append(f"Photo colors suggest {', '.join(photo_hits)}")

        scored.append({
            "bird": bird,
            "score": score,
            "confidence": min(97, max(15, round(12 + score * 1.25))),
            "reasons": reasons[:3],
            "explicit_match": bool((color and color in bird_colors) or matched_clues or photo_hits),
        })

    scored.sort(key=lambda item: (item["explicit_match"], item["score"], item["bird"]["common_name"]), reverse=True)
    matches = [
        {
            "bird": item["bird"],
            "confidence": item["confidence"],
            "reasons": item["reasons"] or ["General guide match"],
        }
        for item in scored[:limit]
    ]
    return {
        "matches": matches,
        "photo_colors": photo_colors,
        "photo_analyzed": bool(photo_bytes) and bool(photo_colors),
        "message": "",
    }
