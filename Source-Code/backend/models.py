"""Data access and validation helpers for BirdBuddy."""

from __future__ import annotations

import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from config import DEFAULT_SETTINGS
from .db import get_db, reset_demo_data

WEATHER_OPTIONS = (
    "",
    "Sunny",
    "Partly cloudy",
    "Overcast",
    "Light rain",
    "Rain",
    "Snow",
    "Breezy",
    "Foggy",
    "Warm",
    "Cold",
)

SORT_OPTIONS = {
    "newest": "s.observed_at DESC, s.id DESC",
    "oldest": "s.observed_at ASC, s.id ASC",
    "name_asc": "s.common_name COLLATE NOCASE ASC, s.observed_at DESC",
    "name_desc": "s.common_name COLLATE NOCASE DESC, s.observed_at DESC",
    "count_desc": "s.count DESC, s.observed_at DESC",
}

SIZE_CATEGORIES = (
    ("tiny", "Tiny (≤10 cm)"),
    ("small", "Small (11–16 cm)"),
    ("medium", "Medium (17–26 cm)"),
    ("large", "Large (27+ cm)"),
)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?$")


def _row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def normalize_observed_at(value: str | None) -> str:
    """Normalize a date/time input to ``YYYY-MM-DDTHH:MM``."""
    if not value or not value.strip():
        return datetime.now().strftime("%Y-%m-%dT%H:%M")
    value = value.strip().replace(" ", "T")
    if not _DATE_RE.match(value):
        raise ValueError("Use a valid date and time (YYYY-MM-DD HH:MM).")
    try:
        parsed = datetime.strptime(value[:16], "%Y-%m-%dT%H:%M")
    except ValueError as exc:
        raise ValueError("Use a valid date and time (YYYY-MM-DD HH:MM).") from exc
    return parsed.strftime("%Y-%m-%dT%H:%M")


def validate_sighting(data: dict) -> tuple[dict, dict[str, str]]:
    """Validate and clean a sighting payload."""
    errors: dict[str, str] = {}
    clean: dict = {}

    common_name = str(data.get("common_name", "")).strip()
    if not common_name:
        errors["common_name"] = "Tell us which bird you saw."
    elif len(common_name) > 120:
        errors["common_name"] = "Keep the name under 120 characters."
    clean["common_name"] = common_name[:120]

    bird_id_raw = data.get("bird_id")
    if bird_id_raw in (None, "", 0, "0"):
        clean["bird_id"] = None
    else:
        try:
            clean["bird_id"] = int(bird_id_raw)
        except (TypeError, ValueError):
            errors["bird_id"] = "Select a bird from the field guide."
            clean["bird_id"] = None

    try:
        clean["observed_at"] = normalize_observed_at(data.get("observed_at"))
    except ValueError as exc:
        errors["observed_at"] = str(exc)
        clean["observed_at"] = ""

    location = str(data.get("location", "")).strip() or "Backyard"
    if len(location) > 120:
        errors["location"] = "Keep the location under 120 characters."
    clean["location"] = location[:120]

    count_raw = data.get("count", 1)
    try:
        count = int(count_raw)
        if count < 1 or count > 999:
            raise ValueError
        clean["count"] = count
    except (TypeError, ValueError):
        errors["count"] = "Enter a whole number between 1 and 999."
        clean["count"] = 1

    clean["weather"] = str(data.get("weather", "")).strip()[:60]
    clean["notes"] = str(data.get("notes", "")).strip()[:2000]

    photo = str(data.get("photo_filename", "")).strip()
    clean["photo_filename"] = Path(photo).name if photo else ""

    if data.get("user_id") is not None:
        try:
            clean["user_id"] = int(data["user_id"])
        except (TypeError, ValueError):
            clean["user_id"] = None
    else:
        clean["user_id"] = None

    if not errors and clean["bird_id"] is not None:
        db = get_db()
        bird = db.execute("SELECT id FROM birds WHERE id = ?", (clean["bird_id"],)).fetchone()
        if bird is None:
            errors["bird_id"] = "That bird is not in the field guide."

    return clean, errors


# --------------------------------------------------------------------------- #
# Field guide, filters, search suggestions & favorites
# --------------------------------------------------------------------------- #


def get_birds(
    *,
    search: str = "",
    family: str = "",
    habitat: str = "",
    size: str = "",
    region: str = "",
    conservation_status: str = "",
    favorites_only: bool = False,
) -> list[dict]:
    db = get_db()
    clauses: list[str] = []
    params: list = []
    if search:
        clauses.append("(b.common_name LIKE ? OR b.scientific_name LIKE ? OR b.family LIKE ?)")
        term = f"%{search.strip()}%"
        params.extend([term, term, term])
    if family:
        clauses.append("b.family = ?")
        params.append(family)
    if habitat:
        clauses.append("b.habitat LIKE ?")
        params.append(f"%{habitat.strip()}%")
    if size:
        clauses.append("b.size_category = ?")
        params.append(size.strip().lower())
    if region:
        clauses.append("b.region = ?")
        params.append(region.strip())
    if conservation_status:
        clauses.append("b.conservation_status = ?")
        params.append(conservation_status.strip())
    if favorites_only:
        clauses.append("EXISTS (SELECT 1 FROM favorites f WHERE f.bird_id = b.id)")
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    rows = db.execute(
        f"""
        SELECT b.*,
               CASE WHEN f.bird_id IS NULL THEN 0 ELSE 1 END AS is_favorite,
               (SELECT COUNT(*) FROM sightings s WHERE s.bird_id = b.id) AS sighting_count
        FROM birds b
        LEFT JOIN favorites f ON f.bird_id = b.id
        {where}
        ORDER BY b.common_name COLLATE NOCASE
        """,
        params,
    ).fetchall()
    return [dict(row) for row in rows]


def suggest_birds(query: str, limit: int = 8) -> list[dict]:
    """Instant search suggestions matching common name or scientific name."""
    term = (query or "").strip()
    if not term:
        return []
    db = get_db()
    like = f"%{term}%"
    prefix = f"{term}%"
    rows = db.execute(
        """
        SELECT id, common_name, scientific_name, family, photo_path
        FROM birds
        WHERE common_name LIKE ? OR scientific_name LIKE ?
        ORDER BY
            CASE WHEN common_name LIKE ? THEN 0 WHEN scientific_name LIKE ? THEN 1 ELSE 2 END,
            common_name COLLATE NOCASE
        LIMIT ?
        """,
        (like, like, prefix, prefix, limit),
    ).fetchall()
    return [dict(row) for row in rows]


def get_bird(bird_id: int) -> dict | None:
    db = get_db()
    row = db.execute(
        """
        SELECT b.*,
               CASE WHEN f.bird_id IS NULL THEN 0 ELSE 1 END AS is_favorite,
               (SELECT COUNT(*) FROM sightings s WHERE s.bird_id = b.id) AS sighting_count
        FROM birds b
        LEFT JOIN favorites f ON f.bird_id = b.id
        WHERE b.id = ?
        """,
        (bird_id,),
    ).fetchone()
    return _row_to_dict(row)


def get_families() -> list[str]:
    db = get_db()
    rows = db.execute("SELECT DISTINCT family FROM birds ORDER BY family COLLATE NOCASE").fetchall()
    return [row["family"] for row in rows]


def get_filter_options() -> dict:
    db = get_db()
    families = [r["family"] for r in db.execute("SELECT DISTINCT family FROM birds ORDER BY family COLLATE NOCASE")]
    regions = [r["region"] for r in db.execute("SELECT DISTINCT region FROM birds WHERE region != '' ORDER BY region COLLATE NOCASE")]
    statuses = [
        r["conservation_status"]
        for r in db.execute(
            "SELECT DISTINCT conservation_status FROM birds WHERE conservation_status != '' ORDER BY conservation_status COLLATE NOCASE"
        )
    ]
    habitats = ("Backyard", "Feeder", "Garden", "Lawn", "Woods", "Forest", "Shrub", "Field", "Urban", "Towns")
    return {
        "families": families,
        "regions": regions,
        "statuses": statuses,
        "habitats": habitats,
        "sizes": SIZE_CATEGORIES,
    }


def get_favorite_ids() -> set[int]:
    db = get_db()
    return {row["bird_id"] for row in db.execute("SELECT bird_id FROM favorites")}


def toggle_favorite(bird_id: int) -> bool:
    """Toggle a bird's favorite status; returns True when now favorited."""
    db = get_db()
    exists = db.execute("SELECT id FROM birds WHERE id = ?", (bird_id,)).fetchone()
    if exists is None:
        raise LookupError("Bird not found.")
    current = db.execute("SELECT 1 FROM favorites WHERE bird_id = ?", (bird_id,)).fetchone()
    if current:
        db.execute("DELETE FROM favorites WHERE bird_id = ?", (bird_id,))
        favorited = False
    else:
        db.execute("INSERT INTO favorites (bird_id) VALUES (?)", (bird_id,))
        favorited = True
    db.commit()
    return favorited


# --------------------------------------------------------------------------- #
# Sightings
# --------------------------------------------------------------------------- #


def _user_scope_clause(user_id: int | None) -> tuple[str, list]:
    """Scope private user sightings while keeping shared sample records visible."""
    if user_id is None:
        return "s.user_id IS NULL", []
    return "(s.user_id = ? OR s.user_id IS NULL)", [user_id]


def get_sightings(
    *,
    search: str = "",
    bird_id: int | None = None,
    location: str = "",
    date_from: str = "",
    date_to: str = "",
    sort: str = "newest",
    user_id: int | None = None,
    include_all_users: bool = False,
    page: int = 1,
    per_page: int = 20,
) -> dict:
    db = get_db()
    clauses: list[str] = []
    params: list = []
    if not include_all_users:
        scope_sql, scope_params = _user_scope_clause(user_id)
        clauses.append(scope_sql)
        params.extend(scope_params)
    if search:
        term = f"%{search.strip()}%"
        clauses.append(
            "(s.common_name LIKE ? OR s.location LIKE ? OR s.notes LIKE ? "
            "OR COALESCE(b.scientific_name, '') LIKE ?)"
        )
        params.extend([term, term, term, term])
    if bird_id is not None:
        clauses.append("s.bird_id = ?")
        params.append(bird_id)
    if location:
        clauses.append("s.location = ?")
        params.append(location)
    if date_from:
        clauses.append("substr(s.observed_at, 1, 10) >= ?")
        params.append(date_from)
    if date_to:
        clauses.append("substr(s.observed_at, 1, 10) <= ?")
        params.append(date_to)
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    order_by = SORT_OPTIONS.get(sort, SORT_OPTIONS["newest"])

    total = db.execute(
        f"SELECT COUNT(*) FROM sightings s LEFT JOIN birds b ON b.id = s.bird_id {where}",
        params,
    ).fetchone()[0]
    pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, pages))
    offset = (page - 1) * per_page

    rows = db.execute(
        f"""
        SELECT s.*,
               b.icon AS bird_icon,
               b.color_hex AS bird_color,
               b.family AS bird_family,
               b.scientific_name AS scientific_name,
               b.photo_path AS bird_photo_path
        FROM sightings s
        LEFT JOIN birds b ON b.id = s.bird_id
        {where}
        ORDER BY {order_by}
        LIMIT ? OFFSET ?
        """,
        [*params, per_page, offset],
    ).fetchall()
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages,
        "sort": sort if sort in SORT_OPTIONS else "newest",
    }


def get_sighting(sighting_id: int) -> dict | None:
    db = get_db()
    row = db.execute(
        """
        SELECT s.*,
               b.icon AS bird_icon,
               b.color_hex AS bird_color,
               b.family AS bird_family,
               b.scientific_name AS scientific_name,
               b.photo_path AS bird_photo_path,
               b.habitat AS bird_habitat,
               b.description AS bird_description
        FROM sightings s
        LEFT JOIN birds b ON b.id = s.bird_id
        WHERE s.id = ?
        """,
        (sighting_id,),
    ).fetchone()
    return _row_to_dict(row)


def can_access_sighting(sighting: dict, user_id: int | None) -> bool:
    owner = sighting.get("user_id")
    return owner is None or owner == user_id


def get_locations() -> list[str]:
    db = get_db()
    rows = db.execute(
        "SELECT DISTINCT location FROM sightings ORDER BY location COLLATE NOCASE"
    ).fetchall()
    return [row["location"] for row in rows]


def create_sighting(values: dict) -> int:
    db = get_db()
    payload = {"user_id": None, **values}
    cursor = db.execute(
        """
        INSERT INTO sightings
            (user_id, bird_id, common_name, location, observed_at, count, weather, notes, photo_filename)
        VALUES (:user_id, :bird_id, :common_name, :location, :observed_at, :count,
                :weather, :notes, :photo_filename)
        """,
        payload,
    )
    db.commit()
    return int(cursor.lastrowid)


def update_sighting(sighting_id: int, values: dict) -> bool:
    db = get_db()
    cursor = db.execute(
        """
        UPDATE sightings SET
            bird_id = :bird_id,
            common_name = :common_name,
            location = :location,
            observed_at = :observed_at,
            count = :count,
            weather = :weather,
            notes = :notes,
            photo_filename = :photo_filename,
            updated_at = datetime('now')
        WHERE id = :id
        """,
        {**values, "id": sighting_id},
    )
    db.commit()
    return cursor.rowcount > 0


def delete_sighting(sighting_id: int) -> bool:
    db = get_db()
    cursor = db.execute("DELETE FROM sightings WHERE id = ?", (sighting_id,))
    db.commit()
    return cursor.rowcount > 0


def get_stats() -> dict:
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM sightings").fetchone()[0]
    species_seen = db.execute(
        "SELECT COUNT(DISTINCT lower(common_name)) FROM sightings"
    ).fetchone()[0]
    this_week = db.execute(
        "SELECT COUNT(*) FROM sightings WHERE observed_at >= ?",
        ((datetime.now() - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M"),),
    ).fetchone()[0]
    favorites = db.execute("SELECT COUNT(*) FROM favorites").fetchone()[0]
    species_in_guide = db.execute("SELECT COUNT(*) FROM birds").fetchone()[0]
    total_birds = db.execute("SELECT COALESCE(SUM(count), 0) FROM sightings").fetchone()[0]

    top_species = [
        dict(row)
        for row in db.execute(
            """
            SELECT common_name, SUM(count) AS total_count, COUNT(*) AS visit_count,
                   MAX(observed_at) AS last_seen
            FROM sightings
            GROUP BY common_name
            ORDER BY visit_count DESC, last_seen DESC
            LIMIT 5
            """
        )
    ]
    weekly = []
    today = date.today()
    counts = {
        row["day"]: row["n"]
        for row in db.execute(
            """
            SELECT substr(observed_at, 1, 10) AS day, COUNT(*) AS n
            FROM sightings
            WHERE substr(observed_at, 1, 10) >= ?
            GROUP BY day
            """,
            ((today - timedelta(days=6)).isoformat(),),
        )
    }
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        weekly.append({"day": day.isoformat(), "label": day.strftime("%a"), "count": counts.get(day.isoformat(), 0)})

    return {
        "total_sightings": total,
        "total_birds": total_birds,
        "species_seen": species_seen,
        "species_in_guide": species_in_guide,
        "this_week": this_week,
        "favorites": favorites,
        "top_species": top_species,
        "weekly": weekly,
    }


# --------------------------------------------------------------------------- #
# Life List (deduplicated across sightings + AI identifications)
# --------------------------------------------------------------------------- #


def get_life_list_data(user_id: int | None = None) -> dict:
    db = get_db()
    birds = get_birds()
    scope_sql, scope_params = _user_scope_clause(user_id)

    seen_rows = db.execute(
        f"""
        SELECT lower(s.common_name) AS name_key,
               MIN(s.common_name) AS common_name,
               MAX(s.bird_id) AS bird_id,
               COUNT(*) AS sighting_count,
               MIN(s.observed_at) AS first_seen,
               MAX(s.observed_at) AS last_seen
        FROM sightings s
        WHERE {scope_sql}
        GROUP BY lower(s.common_name)
        """,
        scope_params,
    ).fetchall()
    seen_map = {row["name_key"]: dict(row) for row in seen_rows}

    id_rows = db.execute(
        """
        SELECT lower(common_name) AS name_key,
               MIN(common_name) AS common_name,
               MAX(bird_id) AS bird_id,
               MAX(confidence) AS best_confidence,
               MAX(created_at) AS last_identified,
               MAX(source) AS source
        FROM identifications
        WHERE uncertain = 0 OR source = 'field_guide'
        GROUP BY lower(common_name)
        """
    ).fetchall()
    id_map = {row["name_key"]: dict(row) for row in id_rows}

    last_seen: dict[int, str] = {}
    guide_names: set[str] = set()
    seen: list[dict] = []
    todo: list[dict] = []

    for bird in birds:
        key = bird["common_name"].lower()
        guide_names.add(key)
        entry = seen_map.get(key)
        if entry:
            last_seen[bird["id"]] = entry["last_seen"]
            seen.append(bird)
        elif key in id_map:
            bird["identified_only"] = True
            todo.append(bird)
        else:
            todo.append(bird)

    # Deduplicated custom species logged or identified outside the 12-bird starter guide.
    custom_species: dict[str, dict] = {}
    for key, row in seen_map.items():
        if key in guide_names:
            continue
        custom_species[key] = {
            "common_name": row["common_name"],
            "source": "Sighting journal",
            "sighting_count": row["sighting_count"],
            "first_seen": row["first_seen"],
            "last_seen": row["last_seen"],
        }
    for key, row in id_map.items():
        if key in guide_names:
            continue
        if key in custom_species:
            custom_species[key]["identified"] = True
        else:
            custom_species[key] = {
                "common_name": row["common_name"],
                "source": "AI identification",
                "sighting_count": 0,
                "first_seen": row["last_identified"],
                "last_seen": row["last_identified"],
            }

    unique_total = len({*seen_map.keys(), *id_map.keys()})
    return {
        "birds": birds,
        "seen": seen,
        "todo": todo,
        "last_seen": last_seen,
        "custom_species": sorted(custom_species.values(), key=lambda x: x["common_name"].lower()),
        "unique_total": unique_total,
        "identified_species_count": len(id_map),
    }


# --------------------------------------------------------------------------- #
# Personalized dashboard (SQLite-backed)
# --------------------------------------------------------------------------- #


def get_favorite_birds() -> list[dict]:
    """Return favorited species joined with their sighting counts and last visit."""
    db = get_db()
    rows = db.execute(
        """
        SELECT b.*,
               f.created_at AS favorited_at,
               (SELECT COUNT(*) FROM sightings s WHERE s.bird_id = b.id) AS sighting_count,
               (SELECT MAX(observed_at) FROM sightings s WHERE s.bird_id = b.id) AS last_seen
        FROM favorites f
        JOIN birds b ON b.id = f.bird_id
        ORDER BY f.created_at DESC, b.common_name COLLATE NOCASE
        """
    ).fetchall()
    return [dict(row) for row in rows]


def record_identification(
    bird: dict,
    confidence: int,
    clue_summary: str = "",
    *,
    source: str = "field_guide",
    uncertain: bool = False,
) -> int:
    """Persist an identification match for dashboard history and life list tracking."""
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO identifications (bird_id, common_name, confidence, clue_summary, source, uncertain)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            bird.get("id"),
            bird.get("common_name", ""),
            int(confidence),
            (clue_summary or "")[:160],
            (source or "field_guide")[:40],
            1 if uncertain else 0,
        ),
    )
    db.commit()
    return int(cursor.lastrowid)


def get_recent_identifications(limit: int = 8) -> list[dict]:
    db = get_db()
    rows = db.execute(
        """
        SELECT i.*, b.scientific_name, b.photo_path, b.color_hex, b.family, b.icon
        FROM identifications i
        LEFT JOIN birds b ON b.id = i.bird_id
        ORDER BY i.created_at DESC, i.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_dashboard_data() -> dict:
    """Aggregate everything shown on the personalized SQLite-backed dashboard."""
    db = get_db()
    stats = get_stats()
    today = date.today()
    month_start = (today - timedelta(days=30)).isoformat()

    this_month = db.execute(
        "SELECT COUNT(*) FROM sightings WHERE substr(observed_at, 1, 10) >= ?",
        (month_start,),
    ).fetchone()[0]
    days_birding = db.execute(
        "SELECT COUNT(DISTINCT substr(observed_at, 1, 10)) FROM sightings"
    ).fetchone()[0]
    locations_count = db.execute(
        "SELECT COUNT(DISTINCT location) FROM sightings"
    ).fetchone()[0]
    families_seen = db.execute(
        """
        SELECT COUNT(DISTINCT b.family)
        FROM sightings s JOIN birds b ON b.id = s.bird_id
        """
    ).fetchone()[0]
    identifications_count = db.execute("SELECT COUNT(*) FROM identifications").fetchone()[0]

    top_locations = [
        dict(row)
        for row in db.execute(
            """
            SELECT location, COUNT(*) AS visits
            FROM sightings
            GROUP BY location
            ORDER BY visits DESC, location COLLATE NOCASE
            LIMIT 5
            """
        )
    ]
    busiest_row = db.execute(
        """
        SELECT strftime('%w', substr(observed_at, 1, 10)) AS weekday, COUNT(*) AS visits
        FROM sightings
        GROUP BY weekday
        ORDER BY visits DESC, weekday
        LIMIT 1
        """
    ).fetchone()
    weekday_names = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
    busiest_day = ""
    if busiest_row is not None:
        try:
            busiest_day = weekday_names[int(busiest_row["weekday"])]
        except (TypeError, ValueError):
            busiest_day = ""

    guide_total = stats["species_in_guide"] or 0
    completion = round(stats["species_seen"] / guide_total * 100) if guide_total else 0

    recently_identified: list[dict] = []
    seen_names: set[str] = set()
    for row in get_recent_identifications(12):
        name = row["common_name"]
        if name in seen_names:
            continue
        seen_names.add(name)
        recently_identified.append({
            "common_name": name,
            "scientific_name": row.get("scientific_name") or "",
            "photo_path": row.get("photo_path") or "",
            "photo_filename": "",
            "bird_icon": row.get("icon") or "🐦",
            "bird_color": row.get("color_hex") or "var(--color-accent)",
            "source": "AI vision" if row.get("source") == "ai_vision" else "Guide match",
            "detail": f"{row['confidence']}% match · {row['created_at']}",
            "clue_summary": row.get("clue_summary", ""),
            "bird_id": row.get("bird_id"),
            "when": row["created_at"],
        })
    for sighting in get_sightings(per_page=60, include_all_users=True)["items"]:
        name = sighting["common_name"]
        if name in seen_names:
            continue
        seen_names.add(name)
        recently_identified.append({
            "common_name": name,
            "scientific_name": sighting.get("scientific_name") or "",
            "photo_path": sighting.get("bird_photo_path") or "",
            "photo_filename": sighting.get("photo_filename") or "",
            "bird_icon": sighting.get("bird_icon") or "🐦",
            "bird_color": sighting.get("bird_color") or "var(--color-accent)",
            "source": "Logged",
            "detail": f"{sighting['location']} · {sighting['observed_at'][:10]}",
            "clue_summary": "",
            "bird_id": sighting.get("bird_id"),
            "when": sighting["observed_at"],
        })

    return {
        "stats": stats,
        "favorite_birds": get_favorite_birds(),
        "recent_identifications": get_recent_identifications(6),
        "recently_identified": recently_identified[:8],
        "recent_sightings": get_sightings(per_page=5, include_all_users=True)["items"],
        "statistics": {
            "total_birds": stats["total_birds"],
            "this_month": this_month,
            "days_birding": days_birding,
            "locations_count": locations_count,
            "families_seen": families_seen,
            "identifications_count": identifications_count,
            "guide_completion": min(100, completion),
            "top_locations": top_locations,
            "busiest_day": busiest_day,
        },
    }


# --------------------------------------------------------------------------- #
# Personal user profile (Prompt 10)
# --------------------------------------------------------------------------- #


def get_profile_data() -> dict:
    """Aggregate the signed-in/guest birder's details, species, favourites, and activity."""
    db = get_db()
    dashboard = get_dashboard_data()
    stats = dashboard["stats"]
    extras = dashboard["statistics"]
    favorites = dashboard["favorite_birds"]

    discovered = [
        dict(row)
        for row in db.execute(
            """
            SELECT s.common_name,
                   MAX(b.scientific_name) AS scientific_name,
                   MAX(b.family) AS family,
                   MAX(b.icon) AS bird_icon,
                   MAX(b.color_hex) AS bird_color,
                   MAX(b.photo_path) AS bird_photo_path,
                   MAX(s.photo_filename) AS photo_filename,
                   COUNT(*) AS sighting_count,
                   SUM(s.count) AS total_birds,
                   MIN(s.observed_at) AS first_seen,
                   MAX(s.observed_at) AS last_seen
            FROM sightings s
            LEFT JOIN birds b ON b.id = s.bird_id
            GROUP BY s.common_name
            ORDER BY last_seen DESC, sighting_count DESC, s.common_name COLLATE NOCASE
            """
        )
    ]

    activity: list[dict] = []
    for sighting in get_sightings(per_page=12, include_all_users=True)["items"]:
        activity.append({
            "kind": "sighting",
            "when": sighting["observed_at"],
            "title": sighting["common_name"],
            "detail": f"{sighting['count']} bird{'s' if sighting['count'] != 1 else ''} · {sighting['location']}",
            "photo_path": sighting.get("bird_photo_path") or "",
            "photo_filename": sighting.get("photo_filename") or "",
            "url": "/sightings/" + str(sighting["id"]),
        })
    for identification in get_recent_identifications(8):
        activity.append({
            "kind": "identification",
            "when": identification["created_at"],
            "title": identification["common_name"],
            "detail": f"Identified with {identification['confidence']}% confidence",
            "photo_path": identification.get("photo_path") or "",
            "photo_filename": "",
            "url": "/identify",
        })
    for bird in favorites:
        activity.append({
            "kind": "favorite",
            "when": bird.get("favorited_at") or "",
            "title": bird["common_name"],
            "detail": "Added to your favourite birds",
            "photo_path": bird.get("photo_path") or "",
            "photo_filename": "",
            "url": "/guide/" + str(bird["id"]),
        })
    activity.sort(key=lambda item: (item["when"] or ""), reverse=True)

    milestones = [
        {"icon": "🌱", "title": "First feather", "detail": "Log your first sighting", "earned": stats["total_sightings"] >= 1},
        {"icon": "🔭", "title": "Five species", "detail": "Spot 5 different birds", "earned": stats["species_seen"] >= 5},
        {"icon": "☀️", "title": "Weekly watcher", "detail": "3 sightings in a week", "earned": stats["this_week"] >= 3},
        {"icon": "💛", "title": "Heart collector", "detail": "Save 3 favourite birds", "earned": stats["favorites"] >= 3},
        {"icon": "📅", "title": "Weekend naturalist", "detail": "Bird on 5 different days", "earned": extras["days_birding"] >= 5},
        {"icon": "🧭", "title": "Local explorer", "detail": "Log 3 different locations", "earned": extras["locations_count"] >= 3},
    ]

    return {
        "stats": stats,
        "statistics": extras,
        "discovered_species": discovered,
        "favorite_birds": favorites,
        "recent_identifications": dashboard["recent_identifications"],
        "recent_sightings": dashboard["recent_sightings"],
        "activity": activity[:10],
        "milestones": milestones,
    }


# --------------------------------------------------------------------------- #
# Migration routes & public birdwatching map locations (Prompts 27 & 28)
# --------------------------------------------------------------------------- #


def get_migration_routes(season: str = "") -> list[dict]:
    db = get_db()
    if season and season.lower() != "all":
        rows = db.execute(
            """
            SELECT m.*, b.photo_path, b.family, b.conservation_status
            FROM migration_routes m
            LEFT JOIN birds b ON b.id = m.bird_id
            WHERE lower(m.season) = lower(?)
            ORDER BY m.data_status DESC, m.species_name COLLATE NOCASE
            """,
            (season.strip(),),
        ).fetchall()
    else:
        rows = db.execute(
            """
            SELECT m.*, b.photo_path, b.family, b.conservation_status
            FROM migration_routes m
            LEFT JOIN birds b ON b.id = m.bird_id
            ORDER BY
                CASE m.season WHEN 'Spring' THEN 1 WHEN 'Summer' THEN 2 WHEN 'Autumn' THEN 3 ELSE 4 END,
                m.data_status DESC,
                m.species_name COLLATE NOCASE
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_birding_locations(category: str = "") -> list[dict]:
    db = get_db()
    if category and category.lower() != "all":
        rows = db.execute(
            """
            SELECT * FROM birding_locations
            WHERE lower(category) = lower(?)
            ORDER BY region COLLATE NOCASE, name COLLATE NOCASE
            """,
            (category.strip(),),
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM birding_locations ORDER BY region COLLATE NOCASE, name COLLATE NOCASE"
        ).fetchall()
    return [dict(row) for row in rows]


# --------------------------------------------------------------------------- #
# Settings & export
# --------------------------------------------------------------------------- #


def get_settings() -> dict:
    db = get_db()
    settings = dict(DEFAULT_SETTINGS)
    for row in db.execute("SELECT key, value FROM app_settings"):
        settings[row["key"]] = row["value"]
    return settings


def set_setting(key: str, value: str) -> bool:
    if key not in DEFAULT_SETTINGS:
        raise ValueError("Unknown setting.")
    allowed = {
        "theme": {"light", "dark", "system"},
        "units": {"metric", "imperial"},
    }
    if key in allowed and value not in allowed[key]:
        raise ValueError("Invalid value for " + key)
    if key == "profile_name":
        value = str(value).strip()[:60] or DEFAULT_SETTINGS["profile_name"]
    db = get_db()
    db.execute(
        """
        INSERT INTO app_settings (key, value, updated_at)
        VALUES (?, ?, datetime('now'))
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
        """,
        (key, value),
    )
    db.commit()
    return True


def export_data() -> dict:
    db = get_db()
    return {
        "app": "BirdBuddy",
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "settings": get_settings(),
        "birds": [dict(r) for r in db.execute("SELECT * FROM birds ORDER BY id")],
        "sightings": [dict(r) for r in db.execute("SELECT * FROM sightings ORDER BY observed_at DESC")],
        "favorites": [dict(r) for r in db.execute("SELECT * FROM favorites ORDER BY bird_id")],
        "identifications": [dict(r) for r in db.execute("SELECT * FROM identifications ORDER BY created_at DESC")],
        "migration_routes": [dict(r) for r in db.execute("SELECT * FROM migration_routes ORDER BY id")],
        "birding_locations": [dict(r) for r in db.execute("SELECT * FROM birding_locations ORDER BY id")],
    }


def restore_demo_data() -> None:
    reset_demo_data()
