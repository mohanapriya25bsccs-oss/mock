"""JSON API for BirdBuddy: CRUD, AI vision, assistant, BirdNET audio, discovery, migration, and map."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from config import MAX_AUDIO_LENGTH, MAX_CONTENT_LENGTH
from . import ai_service, audio_service, auth, identification, models
from .uploads import delete_photo, save_photo, validate_audio_bytes, validate_image_bytes

api = Blueprint("api", __name__, url_prefix="/api")

_CSRF_EXEMPT_ENDPOINTS = frozenset({
    "api.health",
    "api.me",
    "api.login",
    "api.register",
})


def _payload() -> dict:
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form.to_dict()


def _ok(data=None, status: int = 200):
    return jsonify({"ok": True, "data": data}), status


def _error(message: str, status: int = 400, errors: dict | None = None, **extra):
    body = {"ok": False, "error": message}
    if errors:
        body["errors"] = errors
    body.update(extra)
    return jsonify(body), status


@api.before_request
def api_csrf_guard():
    """Enforce session CSRF token on state-changing API requests when enabled."""
    if not auth.csrf_enabled():
        return None
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return None
    if request.endpoint in _CSRF_EXEMPT_ENDPOINTS:
        return None
    if request.endpoint == "api.logout" and auth.get_current_user() is None:
        return None
    submitted = (
        request.headers.get("X-CSRF-Token")
        or request.form.get("csrf_token")
        or (request.get_json(silent=True) or {}).get("csrf_token")
    )
    if not auth.validate_csrf(submitted):
        return _error("Your security token expired or is missing. Please refresh and try again.", 403)
    return None


@api.get("/health")
def health():
    return _ok({
        "status": "ok",
        "ai": ai_service.ai_status(),
        "audio": audio_service.audio_status(),
    })


@api.get("/me")
def me():
    data = {"user": auth.public_user(auth.get_current_user())}
    if auth.csrf_enabled():
        data["csrf_token"] = auth.csrf_token()
    return _ok(data)


@api.post("/register")
def register():
    values, errors = auth.validate_registration(_payload())
    if errors:
        return _error("Please fix the highlighted fields.", 400, errors)
    try:
        user = auth.create_user(values)
    except auth.DuplicateEmailError as exc:
        return _error(str(exc), 409, {"email": str(exc)})
    auth.sign_in(user)
    return _ok(auth.public_user(user), 201)


@api.post("/login")
def login():
    values, errors = auth.validate_login(_payload())
    if errors:
        return _error("Please fix the highlighted fields.", 400, errors)
    if auth.too_many_login_attempts(values["email"]):
        return _error(auth.FRIENDLY_RATE_LIMIT_ERROR, 429)
    user = auth.authenticate(values["email"], values["password"])
    if user is None:
        auth.note_failed_login(values["email"])
        return _error(auth.FRIENDLY_LOGIN_ERROR, 401)
    auth.sign_in(user)
    return _ok(auth.public_user(user))


@api.post("/logout")
def logout():
    auth.sign_out()
    return _ok({"signed_out": True})


@api.get("/stats")
def stats():
    return _ok(models.get_stats())


@api.get("/dashboard")
def dashboard():
    return _ok(models.get_dashboard_data())


@api.get("/profile")
def profile():
    data = models.get_profile_data()
    data["user"] = auth.public_user(auth.get_current_user())
    return _ok(data)


@api.get("/birds")
def birds():
    return _ok(
        models.get_birds(
            search=request.args.get("q", "").strip(),
            family=request.args.get("family", "").strip(),
            habitat=request.args.get("habitat", "").strip(),
            size=request.args.get("size", "").strip(),
            region=request.args.get("region", "").strip(),
            conservation_status=request.args.get("status", "").strip(),
            favorites_only=request.args.get("favorites") == "1",
        )
    )


@api.get("/birds/suggest")
def suggest_birds():
    q = request.args.get("q", "").strip()
    return _ok(models.suggest_birds(q, limit=8))


@api.get("/birds/<int:bird_id>")
def bird(bird_id: int):
    record = models.get_bird(bird_id)
    if record is None:
        return _error("Bird not found.", 404)
    return _ok(record)


@api.post("/favorites/<int:bird_id>")
def toggle_favorite(bird_id: int):
    try:
        favorited = models.toggle_favorite(bird_id)
    except LookupError:
        return _error("Bird not found.", 404)
    return _ok({"bird_id": bird_id, "is_favorite": favorited})


@api.get("/sightings")
def sightings():
    try:
        bird_id = int(request.args["bird_id"]) if request.args.get("bird_id") else None
        page = int(request.args.get("page", 1))
    except ValueError:
        return _error("Invalid filter value.")
    user = auth.get_current_user()
    return _ok(
        models.get_sightings(
            search=request.args.get("q", "").strip(),
            bird_id=bird_id,
            location=request.args.get("location", "").strip(),
            date_from=request.args.get("from", "").strip(),
            date_to=request.args.get("to", "").strip(),
            sort=request.args.get("sort", "newest").strip(),
            user_id=user["id"] if user else None,
            include_all_users=user is None,
            page=max(1, page),
        )
    )


@api.get("/sightings/<int:sighting_id>")
def sighting(sighting_id: int):
    record = models.get_sighting(sighting_id)
    if record is None:
        return _error("Sighting not found.", 404)
    user = auth.get_current_user()
    if not models.can_access_sighting(record, user["id"] if user else None):
        return _error("Sighting not found.", 404)
    return _ok(record)


@api.post("/sightings")
def create_sighting():
    data = _payload()
    photo_filename, photo_error = save_photo(request.files.get("photo"))
    if photo_error:
        return _error(photo_error, 400, {"photo": photo_error})
    user = auth.get_current_user()
    values, errors = models.validate_sighting(
        {**data, "photo_filename": photo_filename, "user_id": user["id"] if user else None}
    )
    if errors:
        delete_photo(photo_filename)
        return _error("Please fix the highlighted fields.", 400, errors)
    sighting_id = models.create_sighting(values)
    return _ok(models.get_sighting(sighting_id), 201)


@api.route("/sightings/<int:sighting_id>", methods=["PUT", "PATCH"])
def update_sighting(sighting_id: int):
    existing = models.get_sighting(sighting_id)
    if existing is None:
        return _error("Sighting not found.", 404)
    user = auth.get_current_user()
    if not models.can_access_sighting(existing, user["id"] if user else None):
        return _error("You do not have permission to edit that sighting.", 403)
    data = {**existing, **_payload()}
    photo_filename, photo_error = save_photo(request.files.get("photo"))
    if photo_error:
        return _error(photo_error, 400, {"photo": photo_error})
    values, errors = models.validate_sighting(
        {**data, "photo_filename": photo_filename or existing["photo_filename"]}
    )
    if errors:
        delete_photo(photo_filename)
        return _error("Please fix the highlighted fields.", 400, errors)
    models.update_sighting(sighting_id, values)
    if photo_filename and existing["photo_filename"]:
        delete_photo(existing["photo_filename"])
    return _ok(models.get_sighting(sighting_id))


@api.delete("/sightings/<int:sighting_id>")
def delete_sighting(sighting_id: int):
    existing = models.get_sighting(sighting_id)
    if existing is None:
        return _error("Sighting not found.", 404)
    user = auth.get_current_user()
    if not models.can_access_sighting(existing, user["id"] if user else None):
        return _error("You do not have permission to delete that sighting.", 403)
    models.delete_sighting(sighting_id)
    delete_photo(existing["photo_filename"])
    return _ok({"deleted": sighting_id})


@api.get("/settings")
def get_settings():
    return _ok(models.get_settings())


@api.post("/settings")
def update_settings():
    data = _payload()
    try:
        for key, value in data.items():
            if key in ("profile_name", "theme", "units"):
                models.set_setting(key, str(value))
    except ValueError as exc:
        return _error(str(exc))
    return _ok(models.get_settings())


@api.get("/export")
def export():
    return _ok(models.export_data())


@api.post("/identify")
def identify():
    """Identify a bird via genuine AI vision (when configured) or transparent field-guide clues."""
    data = _payload()
    photo_bytes: bytes | None = None
    image_subtype: str | None = None
    photo_file = next((f for f in request.files.getlist("photo") if f.filename), None)

    if photo_file is not None:
        max_img = int(current_app.config.get("MAX_IMAGE_LENGTH", MAX_CONTENT_LENGTH))
        photo_bytes = photo_file.read(max_img + 1)
        if len(photo_bytes) > max_img:
            return _error("Photo must be smaller than 5 MB.", 400, {"photo": "File too large."})
        image_subtype, img_error = validate_image_bytes(photo_bytes, photo_file.filename)
        if img_error:
            return _error(img_error, 400, {"photo": img_error})

    color = str(data.get("color", "")).strip()
    size = str(data.get("size", "")).strip()
    habitat = str(data.get("habitat", "")).strip()
    notes = str(data.get("notes", "")).strip()

    # Genuine AI Vision path when a photo is uploaded and a backend AI key is configured.
    if photo_bytes is not None and image_subtype and ai_service.active_provider() != "none":
        context_note = " · ".join(v for v in (color, size, habitat, notes) if v)
        ai_res = ai_service.identify_bird_with_ai(photo_bytes, image_subtype, context_note)
        if ai_res["status"] == "no_bird":
            return _error(
                ai_res["message"],
                422,
                ai_status="no_bird",
                image_quality=ai_res.get("image_quality", "unclear"),
                provider=ai_res.get("provider", "none"),
            )
        if ai_res["status"] == "error":
            return _error(ai_res["message"], 502, ai_status="error", provider=ai_res.get("provider", "none"))

        top = ai_res["matches"][0]
        # Link to a local field-guide bird ID if common name matches.
        guide_lookup = {b["common_name"].lower(): b for b in models.get_birds()}
        for match in ai_res["matches"]:
            matched_guide = guide_lookup.get(match["bird"]["common_name"].lower())
            if matched_guide:
                match["bird"]["id"] = matched_guide["id"]
                match["bird"]["photo_path"] = matched_guide.get("photo_path") or match["bird"]["photo_path"]
        models.record_identification(
            top["bird"],
            top["confidence"],
            context_note or "AI photo identification",
            source="ai_vision",
            uncertain=ai_res["uncertain"],
        )
        return _ok({
            **ai_res,
            "ai_configured": True,
            "photo_colors": [],
            "photo_analyzed": True,
        })

    # Transparent local field-guide matcher path (clearly labeled; never claims to be AI vision).
    result = identification.identify_bird(
        color=color,
        size=size,
        habitat=habitat,
        notes=notes,
        photo_bytes=photo_bytes,
    )
    if not result["matches"]:
        return _error(result["message"], 400)

    top = result["matches"][0]
    runner_up = result["matches"][1]["confidence"] if len(result["matches"]) > 1 else 0
    uncertain = bool(photo_bytes) or top["confidence"] < 75 or (top["confidence"] - runner_up) <= 10
    clues = [val for val in (color, size, habitat, notes) if val]
    clue_summary = " · ".join(clues)
    if not clue_summary and photo_bytes:
        clue_summary = "Color histogram (AI vision not configured)"

    models.record_identification(
        top["bird"],
        top["confidence"],
        clue_summary,
        source="field_guide",
        uncertain=uncertain,
    )
    result["mode"] = "field_guide_matcher"
    result["ai_configured"] = ai_service.active_provider() != "none"
    result["uncertain"] = uncertain
    result["provider"] = "none"
    if photo_bytes and not result["ai_configured"]:
        result["ai_message"] = (
            "Live AI vision is not configured (set GEMINI_API_KEY or OPENAI_API_KEY in .env). "
            "Results below use only the local color/field-guide matcher and are not confirmed AI identifications."
        )
    return _ok(result)


@api.post("/identify/vision")
def identify_vision_strict():
    """Strict AI-only vision endpoint — never falls back to local color matching."""
    photo_file = next((f for f in request.files.getlist("photo") if f.filename), None)
    if photo_file is None:
        return _error("Please upload or capture a bird photo.", 400, {"photo": "Photo required."})
    max_img = int(current_app.config.get("MAX_IMAGE_LENGTH", MAX_CONTENT_LENGTH))
    raw = photo_file.read(max_img + 1)
    if len(raw) > max_img:
        return _error("Photo must be smaller than 5 MB.", 400, {"photo": "File too large."})
    subtype, img_error = validate_image_bytes(raw, photo_file.filename)
    if img_error or not subtype:
        return _error(img_error or "Invalid image file.", 400, {"photo": img_error or "Invalid image."})

    res = ai_service.identify_bird_with_ai(raw, subtype, str(_payload().get("notes", "")).strip())
    if res["status"] == "not_configured":
        return _error(res["message"], 503, ai_status="not_configured")
    if res["status"] == "no_bird":
        return _error(res["message"], 422, ai_status="no_bird", image_quality=res.get("image_quality"))
    if res["status"] == "error":
        return _error(res["message"], 502, ai_status="error")
    return _ok(res)


@api.post("/identify/audio")
def identify_audio():
    """BirdNET-based audio bird-call identification endpoint (never fabricates predictions)."""
    audio_file = next((f for f in request.files.getlist("audio") if f.filename), None)
    if audio_file is None:
        return _error("Please record or upload a bird call audio file.", 400, {"audio": "Audio file required."})
    raw = audio_file.read(MAX_AUDIO_LENGTH + 1)
    ext, err = validate_audio_bytes(raw, audio_file.filename)
    if err or not ext:
        return _error(err or "Unsupported audio file.", 400, {"audio": err or "Invalid audio."})

    res = audio_service.analyze_bird_audio(raw, audio_file.filename, ext)
    if res["status"] == "not_configured":
        return _error(res["message"], 503, audio_status="not_configured", recording=res["recording"])
    if res["status"] == "error":
        return _error(res["message"], 502, audio_status="error", recording=res["recording"])
    if res["status"] == "no_match":
        return _error(res["message"], 422, audio_status="no_match", recording=res["recording"])
    return _ok(res)


@api.post("/assistant")
def assistant():
    """Educational AI Bird Information Assistant grounded in verified bird records."""
    data = _payload()
    question = str(data.get("question", "")).strip()
    if not question:
        return _error("Please enter a question about this bird.", 400, {"question": "Question required."})

    bird_record = None
    bird_id = data.get("bird_id")
    if bird_id not in (None, "", 0, "0"):
        try:
            bird_record = models.get_bird(int(bird_id))
        except (TypeError, ValueError):
            bird_record = None
    if bird_record is None:
        bird_name = str(data.get("common_name", "")).strip()
        if bird_name:
            matches = [b for b in models.get_birds() if b["common_name"].lower() == bird_name.lower()]
            bird_record = matches[0] if matches else {
                "common_name": bird_name,
                "scientific_name": str(data.get("scientific_name", "")).strip(),
                "family": str(data.get("family", "")).strip(),
                "habitat": str(data.get("habitat", "")).strip(),
                "diet": str(data.get("diet", "")).strip(),
                "characteristics": str(data.get("characteristics", "")).strip(),
                "distribution": str(data.get("distribution", "")).strip(),
                "conservation_status": str(data.get("conservation_status", "")).strip(),
                "interesting_facts": str(data.get("interesting_facts", "")).strip(),
                "migration_note": str(data.get("migration_note", "")).strip(),
            }
    if bird_record is None:
        return _error("Please specify which bird you want to ask about.", 400)

    try:
        answer = ai_service.ask_bird_assistant(bird_record, question)
    except ValueError as exc:
        return _error(str(exc), 400)
    return _ok(answer)


@api.get("/identifications")
def identifications():
    return _ok(models.get_recent_identifications(12))


@api.get("/migration")
def migration():
    season = request.args.get("season", "").strip()
    return _ok({
        "routes": models.get_migration_routes(season=season),
        "realtime_tracking": False,
        "disclaimer": (
            "Educational seasonal overview. Routes labeled 'verified_general' describe "
            "widely documented seasonal patterns; routes labeled 'illustrative_sample' are "
            "simplified examples. BirdBuddy does not report live real-time migration events."
        ),
    })


@api.get("/locations")
def locations():
    category = request.args.get("category", "").strip()
    return _ok({
        "locations": models.get_birding_locations(category=category),
        "approximate_only": True,
        "privacy_note": "All coordinates are approximate public nature reserves, wetlands, lakes, or forests. Private home locations are never published.",
    })
