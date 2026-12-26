"""BirdBuddy Flask application factory.

Run with ``python run.py`` or ``flask --app app run``.
"""

from __future__ import annotations

import logging
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory

from config import APP_NAME, APP_VERSION, DEFAULT_SECRET_KEY, STATIC_DIR, Config
from backend import ai_service, audio_service, auth, identification
from backend.api import api
from backend.db import close_db, init_db
from backend.models import get_settings
from backend.routes import views

logger = logging.getLogger(__name__)

NAV_ITEMS = (
    {"key": "home", "label": "Home", "endpoint": "views.dashboard", "icon": "home"},
    {"key": "identify", "label": "Identify", "endpoint": "views.identify_page", "icon": "sparkle"},
    {"key": "explore", "label": "Explore", "endpoint": "views.guide", "icon": "compass"},
    {"key": "sightings", "label": "Sightings", "endpoint": "views.sightings", "icon": "binoculars"},
    {"key": "life-list", "label": "Life List", "endpoint": "views.life_list", "icon": "feather"},
    {"key": "profile", "label": "Profile", "endpoint": "views.profile", "icon": "user"},
)


def create_app(config_overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        if isinstance(config_overrides, type):
            app.config.from_object(config_overrides)
        else:
            app.config.update(config_overrides)

    if (
        not app.config.get("TESTING")
        and not app.config.get("DEBUG")
        and app.config.get("SECRET_KEY") == DEFAULT_SECRET_KEY
    ):
        logger.warning(
            "BirdBuddy is using the default development SECRET_KEY. "
            "Set BIRDBUDDY_SECRET_KEY in your environment or .env before public deployment."
        )

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    init_db(app.config["DATABASE"], seed=not app.config.get("BIRDBUDDY_SKIP_SEED", False))
    app.teardown_appcontext(close_db)

    app.register_blueprint(views)
    app.register_blueprint(api)

    @app.before_request
    def verify_session():
        auth.protect_session()

    @app.context_processor
    def inject_globals():
        endpoint = request.endpoint or ""
        active = next(
            (item["key"] for item in NAV_ITEMS if endpoint == item["endpoint"]),
            "",
        )
        if endpoint.startswith("views.sighting") or endpoint in (
            "views.new_sighting", "views.edit_sighting",
        ):
            active = "sightings"
        if endpoint.startswith("views.bird_detail") or endpoint in (
            "views.migration", "views.birding_map",
        ):
            active = "explore"
        if endpoint == "views.favorites":
            active = "life-list"
        if endpoint == "views.settings":
            active = "profile"
        if endpoint == "views.dashboard_page":
            active = "home"
        current_user = auth.get_current_user()
        settings = get_settings()
        return {
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "nav_items": NAV_ITEMS,
            "active_nav": active,
            "current_user": current_user,
            "display_name": current_user["name"] if current_user else settings["profile_name"],
            "settings": settings,
            "csrf_token": auth.csrf_token,
            "csrf_enabled": auth.csrf_enabled,
            "color_choices": identification.COLOR_CHOICES,
            "size_choices": identification.SIZE_CHOICES,
            "habitat_choices": identification.HABITAT_CHOICES,
            "ai_info": ai_service.ai_status(),
            "audio_info": audio_service.audio_status(),
        }

    @app.get("/manifest.json")
    def web_manifest():
        return send_from_directory(STATIC_DIR, "manifest.json", mimetype="application/manifest+json")

    @app.get("/sw.js")
    def service_worker():
        response = send_from_directory(STATIC_DIR, "sw.js", mimetype="application/javascript")
        response.headers["Service-Worker-Allowed"] = "/"
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.after_request
    def apply_security_headers(response):
        if request.path.startswith("/api/") or response.mimetype == "text/html":
            response.headers["Cache-Control"] = "no-store, max-age=0"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(self), microphone=(self), geolocation=(self)",
        )
        return response

    @app.errorhandler(403)
    def forbidden(_error):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Forbidden."}), 403
        return render_template("error.html", code=403, message="You do not have permission to view that page."), 403

    @app.errorhandler(404)
    def page_not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Not found."}), 404
        return render_template("error.html", code=404, message="We couldn't find that page."), 404

    @app.errorhandler(413)
    def upload_too_large(_error):
        message = "That file is too large. Photos max 5 MB; audio recordings max 10 MB."
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": message}), 413
        return render_template("error.html", code=413, message=message), 413

    @app.errorhandler(500)
    def server_error(_error):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Internal server error."}), 500
        return render_template("error.html", code=500, message="Something went wrong. Please try again."), 500

    return app


app = create_app()
