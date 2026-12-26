"""Server-rendered HTML views for BirdBuddy."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from urllib.parse import urlparse

from flask import (
    Blueprint,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from . import ai_service, audio_service, auth, identification, models
from .uploads import delete_photo, save_photo

views = Blueprint("views", __name__)

CSRF_ERROR = "Your security token expired or is missing. Please try again."


def _csrf_ok() -> bool:
    if not auth.csrf_enabled():
        return True
    submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    return auth.validate_csrf(submitted)


@views.before_request
def csrf_guard():
    """Reject state-changing form posts without a valid per-session CSRF token."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and not _csrf_ok():
        flash(CSRF_ERROR, "warning")
        referrer = request.referrer or ""
        parsed = urlparse(referrer)
        target = referrer if parsed.netloc == request.host else url_for("views.dashboard")
        return redirect(target)


def _int_arg(name: str, default: int | None = None) -> int | None:
    try:
        return int(request.args.get(name, ""))
    except ValueError:
        return default


def _safe_next(value: str) -> str:
    """Only allow local relative paths as a post-login redirect target."""
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return "/dashboard"


@views.route("/register", methods=["GET", "POST"])
def register():
    if auth.get_current_user() is not None:
        return redirect(url_for("views.profile"))
    errors: dict[str, str] = {}
    form_data: dict[str, str] = {}
    status = 200
    if request.method == "POST":
        form_data = {key: request.form.get(key, "") for key in ("name", "email", "password", "confirm_password")}
        values, errors = auth.validate_registration(form_data)
        if not errors:
            try:
                user = auth.create_user(values)
            except auth.DuplicateEmailError as exc:
                errors["email"] = str(exc)
                status = 409
            else:
                auth.sign_in(user)
                flash(f"Welcome to BirdBuddy, {user['name']}!", "success")
                return redirect(_safe_next(request.args.get("next", "")))
        if errors and status == 200:
            status = 400
        form_data.pop("password", None)
        form_data.pop("confirm_password", None)
    return render_template(
        "auth.html", mode="register", errors=errors, form_data=form_data,
        next=request.args.get("next", ""),
    ), status


@views.route("/login", methods=["GET", "POST"])
def login():
    if auth.get_current_user() is not None:
        return redirect(url_for("views.profile"))
    errors: dict[str, str] = {}
    form_data: dict[str, str] = {}
    status = 200
    if request.method == "POST":
        form_data = {key: request.form.get(key, "") for key in ("email", "password")}
        values, errors = auth.validate_login(form_data)
        if not errors:
            if auth.too_many_login_attempts(values["email"]):
                errors["form"] = auth.FRIENDLY_RATE_LIMIT_ERROR
                status = 429
            else:
                user = auth.authenticate(values["email"], values["password"])
                if user is None:
                    auth.note_failed_login(values["email"])
                    errors["form"] = auth.FRIENDLY_LOGIN_ERROR
                    status = 401
                else:
                    auth.sign_in(user)
                    flash(f"Welcome back, {user['name']}!", "success")
                    return redirect(_safe_next(request.args.get("next", "")))
        if errors and status == 200:
            status = 400
        form_data.pop("password", None)
    return render_template(
        "auth.html", mode="login", errors=errors, form_data=form_data,
        next=request.args.get("next", ""),
    ), status


@views.route("/logout", methods=["GET", "POST"])
def logout():
    auth.sign_out()
    flash("You have been signed out. See you on the next walk!", "info")
    return redirect(url_for("views.dashboard"))


@views.route("/splash")
def splash():
    return render_template("splash.html")


@views.route("/")
def dashboard():
    stats = models.get_stats()
    recent = models.get_sightings(per_page=5, include_all_users=True)["items"]
    birds = models.get_birds()
    featured = birds[datetime.now().timetuple().tm_yday % len(birds)] if birds else None
    peak = max((day["count"] for day in stats["weekly"]), default=1) or 1

    highlights: list[dict] = []
    for sighting in models.get_sightings(per_page=30, include_all_users=True)["items"]:
        if sighting.get("photo_filename") and len(highlights) < 2:
            highlights.append({
                "src": url_for("static", filename="uploads/" + sighting["photo_filename"]),
                "alt": f"{sighting['common_name']} sighting photo",
                "caption": sighting["common_name"],
                "subtitle": sighting["location"],
                "url": url_for("views.sighting_detail", sighting_id=sighting["id"]),
                "tag": "Your photo",
            })
    spotlight_names = (
        "Northern Cardinal",
        "Ruby-throated Hummingbird",
        "American Goldfinch",
        "Blue Jay",
    )
    by_name = {bird["common_name"]: bird for bird in birds}
    spotlight = [by_name[name] for name in spotlight_names if name in by_name]
    for bird in birds:
        if len(spotlight) >= 4:
            break
        if bird not in spotlight:
            spotlight.append(bird)
    for bird in spotlight:
        if len(highlights) >= 4 or not bird.get("photo_path"):
            break
        highlights.append({
            "src": bird["photo_path"],
            "alt": bird["common_name"],
            "caption": bird["common_name"],
            "subtitle": bird["scientific_name"],
            "url": url_for("views.bird_detail", bird_id=bird["id"]),
            "tag": "Field guide",
        })

    return render_template(
        "index.html",
        stats=stats,
        recent=recent,
        featured=featured,
        peak=peak,
        highlights=highlights,
        color_choices=identification.COLOR_CHOICES,
        size_choices=identification.SIZE_CHOICES,
        habitat_choices=identification.HABITAT_CHOICES,
        ai_info=ai_service.ai_status(),
        audio_info=audio_service.audio_status(),
    )


@views.route("/dashboard")
def dashboard_page():
    data = models.get_dashboard_data()
    peak = max((day["count"] for day in data["stats"]["weekly"]), default=1) or 1
    return render_template("dashboard.html", **data, peak=peak)


@views.route("/sightings")
def sightings():
    bird_id = _int_arg("bird_id")
    user = auth.get_current_user()
    sort = request.args.get("sort", "newest").strip()
    if sort not in models.SORT_OPTIONS:
        sort = "newest"
    filters = {
        "search": request.args.get("q", "").strip(),
        "bird_id": bird_id,
        "location": request.args.get("location", "").strip(),
        "date_from": request.args.get("from", "").strip(),
        "date_to": request.args.get("to", "").strip(),
        "sort": sort,
        "page": _int_arg("page", 1) or 1,
    }
    result = models.get_sightings(
        **filters,
        user_id=user["id"] if user else None,
        include_all_users=user is None,
    )
    query = {key: value for key, value in filters.items() if key != "page" and value not in ("", None, 0)}
    prev_url = url_for("views.sightings", **query, page=result["page"] - 1) if result["page"] > 1 else None
    next_url = url_for("views.sightings", **query, page=result["page"] + 1) if result["page"] < result["pages"] else None
    return render_template(
        "sightings.html",
        result=result,
        filters=filters,
        prev_url=prev_url,
        next_url=next_url,
        birds=models.get_birds(),
        locations=models.get_locations(),
        weather_options=models.WEATHER_OPTIONS,
    )


@views.route("/sightings/new", methods=["GET", "POST"])
def new_sighting():
    birds = models.get_birds()
    user = auth.get_current_user()
    form = {
        "bird_id": _int_arg("bird_id") or "",
        "common_name": request.args.get("name", ""),
        "location": "",
        "observed_at": datetime.now().strftime("%Y-%m-%dT%H:%M"),
        "count": 1,
        "weather": "",
        "notes": "",
    }
    errors: dict[str, str] = {}

    if request.method == "POST":
        form = {**form, **request.form}
        photo_filename, photo_error = save_photo(request.files.get("photo"))
        if photo_error:
            errors["photo"] = photo_error
        values, validation_errors = models.validate_sighting(
            {
                **form,
                "photo_filename": photo_filename or form.get("existing_photo", ""),
                "user_id": user["id"] if user else None,
            }
        )
        errors.update(validation_errors)
        if not errors:
            if not values["bird_id"] and form.get("common_name"):
                match = next(
                    (b for b in birds if b["common_name"].lower() == form["common_name"].strip().lower()),
                    None,
                )
                if match:
                    values["bird_id"] = match["id"]
            sighting_id = models.create_sighting(values)
            flash("Sighting logged. Nice spotting!", "success")
            return redirect(url_for("views.sighting_detail", sighting_id=sighting_id))
        if photo_filename:
            delete_photo(photo_filename)

    return render_template(
        "sighting_form.html",
        form=form,
        errors=errors,
        birds=birds,
        locations=models.get_locations(),
        weather_options=models.WEATHER_OPTIONS,
        sighting=None,
    )


@views.route("/sightings/<int:sighting_id>")
def sighting_detail(sighting_id: int):
    sighting = models.get_sighting(sighting_id)
    if sighting is None:
        abort(404)
    user = auth.get_current_user()
    if not models.can_access_sighting(sighting, user["id"] if user else None):
        abort(404)
    return render_template("sighting_detail.html", sighting=sighting)


@views.route("/sightings/<int:sighting_id>/edit", methods=["GET", "POST"])
def edit_sighting(sighting_id: int):
    sighting = models.get_sighting(sighting_id)
    if sighting is None:
        abort(404)
    user = auth.get_current_user()
    if not models.can_access_sighting(sighting, user["id"] if user else None):
        abort(403)
    form = dict(sighting)
    errors: dict[str, str] = {}

    if request.method == "POST":
        form = {**form, **request.form}
        photo_filename, photo_error = save_photo(request.files.get("photo"))
        if photo_error:
            errors["photo"] = photo_error
        values, validation_errors = models.validate_sighting(
            {**form, "photo_filename": photo_filename or form.get("existing_photo", "")}
        )
        errors.update(validation_errors)
        if not errors:
            old_photo = sighting["photo_filename"]
            models.update_sighting(sighting_id, values)
            if photo_filename and old_photo:
                delete_photo(old_photo)
            flash("Sighting updated.", "success")
            return redirect(url_for("views.sighting_detail", sighting_id=sighting_id))
        if photo_filename:
            delete_photo(photo_filename)

    return render_template(
        "sighting_form.html",
        form=form,
        errors=errors,
        birds=models.get_birds(),
        locations=models.get_locations(),
        weather_options=models.WEATHER_OPTIONS,
        sighting=sighting,
    )


@views.route("/sightings/<int:sighting_id>/delete", methods=["POST"])
def delete_sighting(sighting_id: int):
    sighting = models.get_sighting(sighting_id)
    if sighting is None:
        abort(404)
    user = auth.get_current_user()
    if not models.can_access_sighting(sighting, user["id"] if user else None):
        abort(403)
    models.delete_sighting(sighting_id)
    delete_photo(sighting["photo_filename"])
    flash("Sighting deleted.", "info")
    return redirect(url_for("views.sightings"))


@views.route("/guide")
def guide():
    query = request.args.get("q", "").strip()
    family = request.args.get("family", "").strip()
    habitat = request.args.get("habitat", "").strip()
    size = request.args.get("size", "").strip()
    region = request.args.get("region", "").strip()
    conservation_status = request.args.get("status", "").strip()
    favorites_only = request.args.get("favorites") == "1"

    birds = models.get_birds(
        search=query,
        family=family,
        habitat=habitat,
        size=size,
        region=region,
        conservation_status=conservation_status,
        favorites_only=favorites_only,
    )
    options = models.get_filter_options()
    active_filters = any((query, family, habitat, size, region, conservation_status, favorites_only))
    return render_template(
        "guide.html",
        birds=birds,
        families=options["families"],
        regions=options["regions"],
        statuses=options["statuses"],
        habitats=options["habitats"],
        sizes=options["sizes"],
        favorite_ids=models.get_favorite_ids(),
        query=query,
        family=family,
        habitat=habitat,
        size=size,
        region=region,
        conservation_status=conservation_status,
        favorites_only=favorites_only,
        active_filters=active_filters,
    )


@views.route("/guide/<int:bird_id>")
def bird_detail(bird_id: int):
    bird = models.get_bird(bird_id)
    if bird is None:
        abort(404)
    bird_sightings = models.get_sightings(bird_id=bird_id, per_page=10, include_all_users=True)["items"]
    return render_template(
        "bird_detail.html",
        bird=bird,
        sightings=bird_sightings,
        ai_info=ai_service.ai_status(),
    )


@views.route("/favorites")
def favorites():
    birds = models.get_birds(favorites_only=True)
    return render_template("favorites.html", birds=birds, favorite_ids=models.get_favorite_ids())


@views.route("/identify")
def identify_page():
    return render_template(
        "identify.html",
        history=models.get_recent_identifications(12),
        ai_info=ai_service.ai_status(),
        audio_info=audio_service.audio_status(),
    )


@views.route("/life-list")
def life_list():
    user = auth.get_current_user()
    data = models.get_life_list_data(user_id=user["id"] if user else None)
    view = request.args.get("view", "all")
    if view not in ("all", "seen", "todo"):
        view = "all"
    return render_template("life_list.html", **data, view=view)


@views.route("/migration")
def migration():
    season = request.args.get("season", "All").strip()
    if season not in ("All", "Spring", "Summer", "Autumn", "Winter"):
        season = "All"
    routes = models.get_migration_routes(season=season)
    return render_template("migration.html", routes=routes, season=season)


@views.route("/map")
def birding_map():
    category = request.args.get("category", "All").strip()
    if category not in ("All", "Wetland", "Lake", "Forest", "Nature Reserve"):
        category = "All"
    places = models.get_birding_locations(category=category)
    return render_template("map.html", locations=places, category=category)


@views.route("/profile")
def profile():
    profile_data = models.get_profile_data()
    return render_template(
        "profile.html",
        profile=profile_data,
        stats=profile_data["stats"],
        settings=models.get_settings(),
        recent=profile_data["recent_sightings"][:3],
        favorites=profile_data["favorite_birds"],
    )


@views.route("/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        action = request.form.get("action", "save")
        if action == "reset":
            models.restore_demo_data()
            flash("Demo data restored. Your custom sightings were cleared.", "info")
            return redirect(url_for("views.settings"))
        try:
            models.set_setting("profile_name", request.form.get("profile_name", ""))
            models.set_setting("theme", request.form.get("theme", "system"))
            models.set_setting("units", request.form.get("units", "metric"))
            flash("Settings saved.", "success")
        except ValueError as exc:
            flash(str(exc), "error")
        return redirect(url_for("views.settings"))
    return render_template(
        "settings.html",
        settings=models.get_settings(),
        ai_info=ai_service.ai_status(),
        audio_info=audio_service.audio_status(),
    )


@views.route("/export.json")
def export_json():
    payload = models.export_data()
    response = Response(
        json.dumps(payload, indent=2, ensure_ascii=False),
        mimetype="application/json",
    )
    response.headers["Content-Disposition"] = 'attachment; filename="birdbuddy-export.json"'
    return response


@views.route("/export.csv")
def export_csv():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["id", "common_name", "scientific_name", "location", "observed_at", "count", "weather", "notes"]
    )
    for row in models.export_data()["sightings"]:
        writer.writerow(
            [
                row["id"],
                row["common_name"],
                row.get("scientific_name", ""),
                row["location"],
                row["observed_at"],
                row["count"],
                row["weather"],
                row["notes"],
            ]
        )
    response = Response(output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = 'attachment; filename="birdbuddy-sightings.csv"'
    return response


@views.route("/offline")
def offline():
    return render_template("offline.html")


@views.route("/health")
def health():
    return {"status": "ok", "app": "BirdBuddy"}
