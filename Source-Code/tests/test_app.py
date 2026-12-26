"""Integration tests for BirdBuddy (Flask test client + in-memory SQLite)."""

from __future__ import annotations

import io
import json
import re
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from backend import db as db_module
from backend.db import reset_demo_data
from config import TestConfig


class BirdBuddyTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.app.config["TESTING"] = True
        with self.app.app_context():
            reset_demo_data()
        self.client = self.app.test_client()

    def tearDown(self):
        with db_module._memory_lock:
            if db_module._memory_conn is not None:
                db_module._memory_conn.close()
                db_module._memory_conn = None

    def test_dashboard_and_health(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"BirdBuddy", res.data)
        self.assertIn(b"Recent sightings", res.data)
        self.assertEqual(self.client.get("/health").get_json()["status"], "ok")
        self.assertEqual(self.client.get("/api/health").get_json()["data"]["status"], "ok")

    def test_guide_and_bird_detail(self):
        guide = self.client.get("/guide")
        self.assertEqual(guide.status_code, 200)
        self.assertIn(b"American Robin", guide.data)
        detail = self.client.get("/guide/1")
        self.assertEqual(detail.status_code, 200)
        self.assertIn(b"Turdus migratorius", detail.data)
        self.assertEqual(self.client.get("/guide/9999").status_code, 404)

    def test_view_create_edit_delete_sighting(self):
        res = self.client.post(
            "/sightings/new",
            data={
                "bird_id": "1",
                "common_name": "American Robin",
                "location": "Side garden",
                "observed_at": "2026-06-01T08:30",
                "count": "3",
                "weather": "Sunny",
                "notes": "Singing from the maple.",
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        detail_url = res.headers["Location"]
        self.assertIn(b"Singing from the maple.", self.client.get(detail_url).data)

        edit_url = detail_url.rstrip("/") + "/edit"
        res = self.client.post(
            edit_url,
            data={
                "bird_id": "1",
                "common_name": "American Robin",
                "location": "Front porch",
                "observed_at": "2026-06-01T09:00",
                "count": "1",
                "weather": "Breezy",
                "notes": "Updated note.",
            },
        )
        self.assertEqual(res.status_code, 302)
        self.assertIn(b"Front porch", self.client.get(detail_url).data)

        res = self.client.post(detail_url.rstrip("/") + "/delete")
        self.assertEqual(res.status_code, 302)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    def test_validation_rejects_bad_sighting(self):
        res = self.client.post("/sightings/new", data={"common_name": "", "count": "0"})
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Tell us which bird you saw.", res.data)
        self.assertIn(b"between 1 and 999", res.data)

    def test_filters_and_search(self):
        res = self.client.get("/sightings?q=Cardinal")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Northern Cardinal</a>", res.data)
        self.assertNotIn(b"Mourning Dove</a>", res.data)
        res = self.client.get("/guide?family=Wrens")
        self.assertIn(b"Carolina Wren</a>", res.data)
        self.assertNotIn(b"Blue Jay</a>", res.data)

    def test_api_crud_favorites_and_stats(self):
        created = self.client.post(
            "/api/sightings",
            json={
                "bird_id": 7,
                "common_name": "American Goldfinch",
                "location": "Nyjer feeder",
                "observed_at": "2026-05-20T07:15",
                "count": 4,
                "notes": "Bright males.",
            },
        )
        self.assertEqual(created.status_code, 201)
        sighting_id = created.get_json()["data"]["id"]

        updated = self.client.patch(
            f"/api/sightings/{sighting_id}", json={"count": 6, "notes": "Six at once."}
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["data"]["count"], 6)

        bad = self.client.post("/api/sightings", json={"common_name": "", "count": -2})
        self.assertEqual(bad.status_code, 400)
        self.assertIn("common_name", bad.get_json()["errors"])

        fav = self.client.post("/api/favorites/1").get_json()["data"]
        self.assertTrue(fav["is_favorite"])
        self.assertFalse(self.client.post("/api/favorites/1").get_json()["data"]["is_favorite"])
        self.assertEqual(self.client.post("/api/favorites/9999").status_code, 404)

        stats = self.client.get("/api/stats").get_json()["data"]
        self.assertGreaterEqual(stats["total_sightings"], 9)
        self.assertEqual(len(stats["weekly"]), 7)

        deleted = self.client.delete(f"/api/sightings/{sighting_id}")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get(f"/api/sightings/{sighting_id}").status_code, 404)

    def test_settings_and_exports(self):
        res = self.client.post(
            "/settings",
            data={
                "action": "save",
                "profile_name": "Maya",
                "theme": "dark",
                "units": "imperial",
            },
        )
        self.assertEqual(res.status_code, 302)
        self.assertEqual(self.client.get("/api/settings").get_json()["data"]["profile_name"], "Maya")

        exported = self.client.get("/export.json")
        self.assertEqual(exported.status_code, 200)
        payload = json.loads(exported.data)
        self.assertEqual(payload["app"], "BirdBuddy")
        self.assertEqual(len(payload["birds"]), 12)
        self.assertGreaterEqual(len(payload["sightings"]), 8)
        self.assertIn(b"common_name", self.client.get("/export.csv").data)

        self.assertEqual(self.client.post("/settings", data={"action": "reset"}).status_code, 302)
        self.assertEqual(self.client.get("/api/settings").get_json()["data"]["profile_name"], "Bird Watcher")

    def test_rejects_invalid_photo_type(self):
        res = self.client.post(
            "/api/sightings",
            data={
                "common_name": "House Sparrow",
                "photo": (io.BytesIO(b"not an image"), "malware.exe"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("photo", res.get_json()["errors"])

    def test_custom_species_without_guide_entry(self):
        res = self.client.post(
            "/api/sightings",
            json={"common_name": "Peregrine Falcon", "location": "City ledge"},
        )
        self.assertEqual(res.status_code, 201)
        self.assertIsNone(res.get_json()["data"]["bird_id"])

    def test_landing_page_sections_and_functional_links(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.data.decode("utf-8")
        for expected in (
            "landing-hero",
            "Your backyard,",
            "landing-hero__gallery",
            "id=\"introduction\"",
            "id=\"identify\"",
            "id=\"features\"",
            "id=\"logbook\"",
            "AI bird identification",
            "id=\"identify-form\"",
            "id=\"identify-preview\"",
            "capture=\"environment\"",
            "data-identify-preset",
            "identify.js",
            "identify.css",
            "landing.css",
            "Recent sightings",
        ):
            self.assertIn(expected, html)
        # Every internal page link on the landing page resolves successfully.
        hrefs = set(re.findall(r'href="(/(?:[^"#]*))', html))
        for href in hrefs:
            with self.subTest(href=href), self.client.get(href) as response:
                self.assertEqual(response.status_code, 200)
        # Section anchors point to real IDs on the page.
        for anchor in re.findall(r'href="#([a-z0-9-]+)"', html):
            self.assertIn(f'id="{anchor}"', html)

    def test_identification_shortcut_api(self):
        empty = self.client.post("/api/identify", json={})
        self.assertEqual(empty.status_code, 400)

        cardinal = self.client.post("/api/identify", json={"color": "red", "notes": "crest singing shrub"})
        self.assertEqual(cardinal.status_code, 200)
        matches = cardinal.get_json()["data"]["matches"]
        self.assertTrue(matches)
        self.assertEqual(matches[0]["bird"]["common_name"], "Northern Cardinal")
        self.assertGreaterEqual(matches[0]["confidence"], 50)
        self.assertTrue(matches[0]["reasons"])

        goldfinch = self.client.post("/api/identify", json={
            "color": "yellow", "size": "small", "habitat": "feeder",
        })
        self.assertEqual(goldfinch.get_json()["data"]["matches"][0]["bird"]["common_name"], "American Goldfinch")

        wren_or_woodpecker = self.client.post("/api/identify", json={
            "color": "black-white", "notes": "drumming trunk",
        })
        top = wren_or_woodpecker.get_json()["data"]["matches"][0]["bird"]["common_name"]
        self.assertIn(top, ("Downy Woodpecker", "Black-capped Chickadee"))

        bad_photo = self.client.post(
            "/api/identify",
            data={"color": "red", "photo": (io.BytesIO(b"not an image"), "malware.exe")},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_photo.status_code, 400)
        self.assertIn("photo", bad_photo.get_json()["errors"])

        # A real photo is analyzed in memory and must not be written to uploads.
        try:
            from PIL import Image
        except ImportError:
            Image = None
        if Image is not None:
            buffer = io.BytesIO()
            Image.new("RGB", (32, 32), (211, 63, 73)).save(buffer, format="PNG")
            image_bytes = buffer.getvalue()
        else:
            image_bytes = (
                b"\x89PNG\r\n\x1a\n"
                + struct.pack(">II", 13) + b"IHDR"
                + struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)
                + b"\x00\x00\x00\x00\x00IEND\xaeB`\x82"
            )
        before = set((Path(__file__).resolve().parents[1] / "static" / "uploads").glob("*.*"))
        with_photo = self.client.post(
            "/api/identify",
            data={"photo": (io.BytesIO(image_bytes), "bird.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(with_photo.status_code, 200)
        data = with_photo.get_json()["data"]
        self.assertTrue(data["matches"])
        if Image is not None:
            self.assertIn("red", data["photo_colors"])
            self.assertTrue(data["photo_analyzed"])
        after = set((Path(__file__).resolve().parents[1] / "static" / "uploads").glob("*.*"))
        self.assertEqual(before, after)

    def test_personalized_sqlite_dashboard(self):
        with self.client.get("/dashboard") as response:
            self.assertEqual(response.status_code, 200)
            html = response.data.decode("utf-8")
        for expected in (
            "Your Dashboard", "Total sightings", "Unique species", "Favourite birds",
            "Recently identified birds", "Birdwatching statistics", "Northern Cardinal",
            "Field guide explored", "Top locations", "Most spotted species",
            "dashboard.css", "Identify a bird",
        ):
            self.assertIn(expected, html)

        api_data = self.client.get("/api/dashboard").get_json()["data"]
        self.assertEqual(api_data["stats"]["total_sightings"], 8)
        self.assertEqual(api_data["stats"]["species_seen"], 8)
        self.assertEqual(api_data["stats"]["favorites"], 3)
        self.assertEqual(len(api_data["favorite_birds"]), 3)
        self.assertEqual(api_data["statistics"]["identifications_count"], 4)
        self.assertTrue(api_data["recent_identifications"])
        self.assertTrue(api_data["recently_identified"])
        self.assertTrue(api_data["statistics"]["top_locations"])
        self.assertTrue(api_data["statistics"]["busiest_day"])
        self.assertEqual(api_data["statistics"]["guide_completion"], 67)

        # SQLite reflects new identifications and favorites immediately.
        before = api_data["statistics"]["identifications_count"]
        match = self.client.post("/api/identify", json={"color": "blue", "size": "large"})
        self.assertEqual(match.status_code, 200)
        after_data = self.client.get("/api/dashboard").get_json()["data"]
        self.assertEqual(after_data["statistics"]["identifications_count"], before + 1)
        self.assertEqual(
            after_data["recent_identifications"][0]["common_name"],
            match.get_json()["data"]["matches"][0]["bird"]["common_name"],
        )
        self.assertEqual(self.client.post("/api/favorites/3").status_code, 200)
        self.assertEqual(self.client.get("/api/dashboard").get_json()["data"]["stats"]["favorites"], 4)
        exported = self.client.get("/api/export").get_json()["data"]
        self.assertEqual(len(exported["identifications"]), before + 1)

        # Every internal link on the dashboard resolves to a real route.
        for href in set(re.findall(r'href="(/[^"#]*)"', html)):
            with self.subTest(href=href), self.client.get(href) as linked:
                self.assertEqual(linked.status_code, 200)


class BirdBuddyPwaTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

    def test_manifest_installability(self):
        with self.client.get("/manifest.json") as res:
            self.assertEqual(res.status_code, 200)
            self.assertIn("manifest+json", res.content_type)
            manifest = json.loads(res.data)
        for key in ("name", "short_name", "start_url", "display", "icons"):
            self.assertIn(key, manifest)
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["start_url"], "/")
        sizes = {(i["sizes"], i.get("purpose")) for i in manifest["icons"] if i["type"] == "image/png"}
        self.assertIn(("192x192", "any"), sizes)
        self.assertIn(("512x512", "any"), sizes)
        self.assertIn(("192x192", "maskable"), sizes)
        self.assertIn(("512x512", "maskable"), sizes)
        self.assertTrue(manifest.get("shortcuts"))

    def test_android_viewport_and_install_markup(self):
        html = self.client.get("/").data.decode("utf-8")
        for expected in (
            "width=device-width",
            "viewport-fit=cover",
            "interactive-widget=resizes-content",
            'name="mobile-web-app-capable"',
            'name="theme-color"',
            'rel="manifest" href="/manifest.json"',
            'rel="apple-touch-icon"',
            'id="install-banner"',
            'id="install-accept"',
        ):
            self.assertIn(expected, html)

    def test_png_icons_have_valid_dimensions(self):
        icons = {
            "icon-192.png": 192,
            "icon-512.png": 512,
            "icon-maskable-192.png": 192,
            "icon-maskable-512.png": 512,
            "apple-touch-icon.png": 180,
        }
        img_dir = Path(__file__).resolve().parents[1] / "static" / "img"
        for name, size in icons.items():
            data = (img_dir / name).read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"), name)
            width, height = struct.unpack(">II", data[16:24])
            self.assertEqual((width, height), (size, size), name)

    def test_service_worker_and_offline_fallback(self):
        with self.client.get("/sw.js") as res:
            self.assertEqual(res.status_code, 200)
            self.assertIn("javascript", res.content_type)
            self.assertEqual(res.headers.get("Service-Worker-Allowed"), "/")
            sw = res.data.decode("utf-8")
        self.assertIn('"/api/"', sw)
        self.assertIn("birdbuddy-v12", sw)
        precache_block = sw.split("const PRECACHE = [", 1)[1].split("];", 1)[0]
        paths = re.findall(r'ROOT \+ "([^"]+)"', precache_block)
        self.assertGreaterEqual(len(paths), 15)
        for path in paths:
            with self.client.get("/" + path) as res:
                self.assertEqual(res.status_code, 200, path)
        with self.client.get("/offline") as offline:
            self.assertEqual(offline.status_code, 200)
            self.assertIn(b"You're offline", offline.data)
        with self.client.get("/settings") as settings:
            self.assertIn(b'id="install-action"', settings.data)

    def test_nature_inspired_ui_and_bird_portraits(self):
        with self.client.get("/") as home:
            html = home.data.decode("utf-8")
        for expected in (
            "/static/img/birds/american-robin.svg",
            "featured-bird__art",
            "stat-card--accent",
        ):
            self.assertIn(expected, html)
        with self.client.get("/static/css/pages.css") as pages_css:
            self.assertIn("/static/img/birds/hero-garden.svg", pages_css.data.decode("utf-8"))
        with self.client.get("/guide") as guide:
            guide_html = guide.data.decode("utf-8")
        self.assertIn("/static/img/birds/northern-cardinal.svg", guide_html)
        self.assertIn("bird-card__art", guide_html)
        with self.client.get("/guide/1") as detail:
            detail_html = detail.data.decode("utf-8")
        self.assertIn("/static/img/birds/american-robin.svg", detail_html)
        with self.client.get("/sightings/1") as sighting:
            self.assertIn(b"/static/img/birds/", sighting.data)
        with self.client.get("/static/css/tokens.css") as tokens:
            css = tokens.data.decode("utf-8")
        for token in ("--font-display", "--color-clay", "--color-gold", "--ease-out"):
            self.assertIn(token, css)
        for path in (
            "/static/img/birds/hero-garden.svg",
            "/static/img/birds/american-robin.svg",
            "/static/img/birds/ruby-throated-hummingbird.svg",
        ):
            with self.client.get(path) as image:
                self.assertEqual(image.status_code, 200, path)
                self.assertIn("svg", image.content_type)

    def test_splash_screen_and_redirect(self):
        with self.client.get("/splash") as page:
            self.assertEqual(page.status_code, 200)
            html = page.data.decode("utf-8")
        for expected in (
            "BirdBuddy",
            "Discover",
            "Identify",
            "Explore",
            "Discover. Identify. Explore.",
            "splash-illustration",
            "splash-brand__mark",
            "splash-loader__bar",
            "data-splash-redirect=\"true\"",
            "data-splash-target=\"/\"",
            "splash.js",
        ):
            self.assertIn(expected, html)
        with self.client.get("/") as home:
            home_html = home.data.decode("utf-8")
        self.assertIn('id="app-splash"', home_html)
        self.assertIn("birdbuddy-splash-seen", home_html)
        self.assertIn("splash.css", home_html)
        with self.client.get("/static/css/splash.css") as css:
            self.assertIn("splash-wing-front", css.data.decode("utf-8"))
        with self.client.get("/static/js/splash.js") as js:
            script = js.data.decode("utf-8")
            self.assertIn("location.replace(target)", script)
            self.assertIn("prefers-reduced-motion", script)


class BirdBuddyMobileNavTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.app.config["TESTING"] = True
        with self.app.app_context():
            reset_demo_data()
        self.client = self.app.test_client()

    def tearDown(self):
        with db_module._memory_lock:
            if db_module._memory_conn is not None:
                db_module._memory_conn.close()
                db_module._memory_conn = None

    def test_six_destination_mobile_navigation_bar(self):
        from app import NAV_ITEMS

        self.assertEqual(
            tuple(item["label"] for item in NAV_ITEMS),
            ("Home", "Identify", "Explore", "Sightings", "Life List", "Profile"),
        )
        self.assertEqual(
            tuple(item["icon"] for item in NAV_ITEMS),
            ("home", "sparkle", "compass", "binoculars", "feather", "user"),
        )
        with self.client.get("/") as home:
            html = home.data.decode("utf-8")
        self.assertIn('aria-label="Primary mobile navigation"', html)
        self.assertIn("mobile-fab", html)
        self.assertIn('id="i-user"', html)
        self.assertIn('id="i-sparkle"', html)
        self.assertIn('id="i-compass"', html)
        self.assertIn('id="i-feather"', html)

        active_map = {
            "/": "home",
            "/identify": "identify",
            "/guide": "explore",
            "/sightings": "sightings",
            "/life-list": "life-list",
            "/profile": "profile",
        }
        for path, key in active_map.items():
            with self.subTest(path=path), self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)
                page = response.data.decode("utf-8")
                self.assertIn("bottom-nav__btn", page)
                self.assertIn(f'aria-current="page"', page)
                self.assertIn(f'#i-{dict((i["key"], i["icon"]) for i in NAV_ITEMS)[key]}', page)
        with self.client.get("/static/css/layout.css") as css:
            layout_css = css.data.decode("utf-8")
        self.assertIn("repeat(6, minmax(0, 1fr))", layout_css)
        self.assertIn(".mobile-fab", layout_css)

    def test_dedicated_identify_life_list_and_profile_pages(self):
        with self.client.get("/identify") as identify:
            self.assertEqual(identify.status_code, 200)
            html = identify.data.decode("utf-8")
        for expected in ("Identify a bird", "identify-form", "data-identify-preset", "identify.js"):
            self.assertIn(expected, html)

        with self.client.get("/life-list") as life_list:
            self.assertEqual(life_list.status_code, 200)
            html = life_list.data.decode("utf-8")
        for expected in ("Life List", "life-progress", "life-tabs", "life-card", "/static/img/birds/"):
            self.assertIn(expected, html)
        self.assertIn('href="/life-list?view=seen"', html)
        self.assertIn('href="/life-list?view=todo"', html)
        with self.client.get("/life-list?view=todo") as todo:
            self.assertEqual(todo.status_code, 200)
            self.assertIn("To discover", todo.data.decode("utf-8"))

        with self.client.get("/profile") as profile:
            self.assertEqual(profile.status_code, 200)
            html = profile.data.decode("utf-8")
        for expected in (
            "Bird Watcher", "profile-hero", "Field milestones", "Life List",
            "Favourite birds", "Species discovered", "Birdwatching activity",
            "Personal activity", "profile.css", "Export your data",
        ):
            self.assertIn(expected, html)


class BirdBuddyAuthTestCase(unittest.TestCase):
    """Registration, login, password hashing, and duplicate-email protection."""

    def setUp(self):
        self.app = create_app(TestConfig)
        self.app.config["TESTING"] = True
        with self.app.app_context():
            reset_demo_data()
        self.client = self.app.test_client()

    def tearDown(self):
        with db_module._memory_lock:
            if db_module._memory_conn is not None:
                db_module._memory_conn.close()
                db_module._memory_conn = None

    def test_registration_validation_and_duplicate_email(self):
        with self.client.get("/register") as page:
            self.assertEqual(page.status_code, 200)
            html = page.data.decode("utf-8")
        for expected in ("Create your account", 'name="name"', 'name="email"', 'name="password"',
                         'name="confirm_password"', "auth.js"):
            self.assertIn(expected, html)

        bad = self.client.post("/api/register", json={
            "name": "M3", "email": "not-an-email", "password": "short", "confirm_password": "different",
        })
        self.assertEqual(bad.status_code, 400)
        errors = bad.get_json()["errors"]
        self.assertEqual(set(errors), {"name", "email", "password", "confirm_password"})

        valid = {
            "name": "Maya Robin",
            "email": "Maya@Example.COM",
            "password": "Feather42",
            "confirm_password": "Feather42",
        }
        created = self.client.post("/api/register", json=valid)
        self.assertEqual(created.status_code, 201)
        user = created.get_json()["data"]
        self.assertEqual(user["name"], "Maya Robin")
        self.assertEqual(user["email"], "maya@example.com")
        self.assertNotIn("password_hash", user)
        self.assertEqual(self.client.get("/api/me").get_json()["data"]["user"]["email"], "maya@example.com")

        duplicate = self.client.post("/api/register", json={**valid, "email": "MAYA@example.com"})
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn("email", duplicate.get_json()["errors"])
        with self.app.app_context():
            count = db_module.get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0]
        self.assertEqual(count, 1)

        self.client.post("/api/logout")
        html_duplicate = self.client.post("/register", data={
            "name": "Another Birder", "email": "maya@example.com",
            "password": "Feather42", "confirm_password": "Feather42",
        })
        self.assertEqual(html_duplicate.status_code, 409)
        self.assertIn("An account with this email already exists.", html_duplicate.data.decode("utf-8"))

    def test_password_hashing_login_and_logout(self):
        from backend import auth

        reg = self.client.post("/api/register", json={
            "name": "Sam Finch", "email": "sam@example.com",
            "password": "Songbird9", "confirm_password": "Songbird9",
        })
        self.assertEqual(reg.status_code, 201)
        with self.app.app_context():
            row = db_module.get_db().execute(
                "SELECT password_hash FROM users WHERE email = ?", ("sam@example.com",)
            ).fetchone()
        stored = row["password_hash"]
        self.assertTrue(stored.startswith("pbkdf2_sha256$"))
        self.assertNotIn("Songbird9", stored)
        self.assertTrue(auth.verify_password("Songbird9", stored))
        self.assertFalse(auth.verify_password("Songbird8", stored))

        self.assertEqual(self.client.post("/api/logout").status_code, 200)
        self.assertIsNone(self.client.get("/api/me").get_json()["data"]["user"])

        self.assertEqual(self.client.post("/api/login", json={
            "email": "sam@example.com", "password": "wrongpassword",
        }).status_code, 401)
        self.assertEqual(self.client.post("/api/login", json={
            "email": "nobody@example.com", "password": "Songbird9",
        }).status_code, 401)
        logged_in = self.client.post("/api/login", json={
            "email": "SAM@example.com", "password": "Songbird9",
        })
        self.assertEqual(logged_in.status_code, 200)
        self.assertEqual(logged_in.get_json()["data"]["name"], "Sam Finch")

        self.assertEqual(self.client.get("/logout").status_code, 302)
        html_bad = self.client.post("/login", data={"email": "sam@example.com", "password": "nope"})
        self.assertEqual(html_bad.status_code, 401)
        self.assertIn("Check your details, or create an account.", html_bad.data.decode("utf-8"))
        html_ok = self.client.post("/login", data={"email": "sam@example.com", "password": "Songbird9"})
        self.assertEqual(html_ok.status_code, 302)
        self.assertIn("/dashboard", html_ok.headers["Location"])
        self.assertIn("Signed in as Sam Finch", self.client.get("/").data.decode("utf-8"))

    def test_profile_account_state_and_auth_assets(self):
        guest = self.client.get("/profile").data.decode("utf-8")
        self.assertIn("Guest mode", guest)
        self.assertIn('href="/register"', guest)
        self.assertIn('href="/login"', guest)
        self.assertEqual(self.client.get("/login").status_code, 200)

        self.assertEqual(self.client.post("/api/register", json={
            "name": "Alex Wren", "email": "alex@example.com",
            "password": "Wren1234", "confirm_password": "Wren1234",
        }).status_code, 201)
        profile = self.client.get("/profile").data.decode("utf-8")
        self.assertIn("alex@example.com", profile)
        self.assertIn("Signed in", profile)
        self.assertIn("Alex Wren", profile)
        self.assertIn('action="/logout"', profile)
        self.assertEqual(self.client.get("/register").status_code, 302)
        self.assertEqual(self.client.get("/login").status_code, 302)

        for asset in ("/static/css/auth.css", "/static/js/auth.js"):
            with self.subTest(asset=asset), self.client.get(asset) as res:
                self.assertEqual(res.status_code, 200)
        with self.client.get("/static/js/auth.js") as res:
            js = res.data.decode("utf-8")
        self.assertIn("validateEmail", js)
        self.assertIn("validatePassword", js)

    def test_secure_session_csrf_fingerprint_and_throttling(self):
        from backend import auth

        self.app.config["WTF_CSRF_ENABLED"] = True
        client = self.app.test_client()
        with client.get("/login") as page:
            html = page.data.decode("utf-8")
            self.assertEqual(page.status_code, 200)
            self.assertEqual(page.headers["Cache-Control"], "no-store, max-age=0")
            self.assertEqual(page.headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(page.headers["X-Frame-Options"], "DENY")
            self.assertEqual(page.headers["Referrer-Policy"], "same-origin")
            token = html.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
        self.assertIn('name="csrf-token"', html)

        # Missing CSRF token is rejected with a friendly message, no account created.
        missing = client.post("/register", data={
            "name": "Elena Finch", "email": "elena@example.com",
            "password": "Nestling7", "confirm_password": "Nestling7",
        })
        self.assertEqual(missing.status_code, 302)
        self.assertIn("security token", client.get("/dashboard").data.decode("utf-8"))

        with client.get("/register") as page:
            token = page.data.decode("utf-8").split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
        registered = client.post("/register", data={
            "csrf_token": token, "name": "Elena Finch", "email": "elena@example.com",
            "password": "Nestling7", "confirm_password": "Nestling7",
        })
        self.assertEqual(registered.status_code, 302)
        self.assertEqual(client.get("/api/me").get_json()["data"]["user"]["email"], "elena@example.com")
        self.assertIn("HttpOnly", registered.headers.get("Set-Cookie", ""))
        self.assertIn("SameSite=Lax", registered.headers.get("Set-Cookie", ""))

        # API logout requires the session CSRF token when protection is enabled.
        self.assertEqual(client.post("/api/logout").status_code, 403)
        api_token = client.get("/api/me").get_json()["data"]["csrf_token"]
        self.assertEqual(
            client.post("/api/logout", headers={"X-CSRF-Token": api_token}).status_code, 200
        )

        # A different User-Agent invalidates the fingerprint-bound session.
        client.post("/api/login", json={"email": "elena@example.com", "password": "Nestling7"})
        with client.session_transaction() as sess:
            self.assertIn("_fingerprint", sess)
        other_agent = self.app.test_client()
        with other_agent.get("/login", headers={"User-Agent": "OtherBrowser/1.0"}) as r:
            pass
        # Copy the signed session cookie to a request with a different User-Agent.
        session_cookie = client.get_cookie("session")
        self.assertIsNotNone(session_cookie)
        other_agent.set_cookie("session", session_cookie.value)
        hijacked = other_agent.get("/profile", headers={"User-Agent": "OtherBrowser/1.0"})
        self.assertIn("session was closed for safety", hijacked.data.decode("utf-8"))
        self.assertIsNone(other_agent.get("/api/me").get_json()["data"]["user"])

        # Repeated failures trigger a friendly rate-limit error.
        for _ in range(auth.MAX_FAILED_ATTEMPTS):
            res = client.post("/api/login", json={
                "email": "throttle@example.com", "password": "WrongPass1",
            })
            self.assertEqual(res.status_code, 401)
        limited = client.post("/api/login", json={
            "email": "throttle@example.com", "password": "WrongPass1",
        })
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Too many sign-in attempts", limited.get_json()["error"])

    def test_personal_profile_page_and_api(self):
        reg = self.client.post("/api/register", json={
            "name": "Clara Wren", "email": "clara@example.com",
            "password": "Wrenfield8", "confirm_password": "Wrenfield8",
        })
        self.assertEqual(reg.status_code, 201)
        with self.client.get("/profile") as page:
            self.assertEqual(page.status_code, 200)
            html = page.data.decode("utf-8")
        for expected in (
            "Clara Wren", "clara@example.com", "User details", "Total sightings",
            "Species discovered", "Favourite birds", "Birdwatching activity",
            "Personal activity", "Species discovered", "Field milestones",
            "profile-chart", "activity-list", "profile-bird-grid",
        ):
            self.assertIn(expected, html)

        with self.client.get("/api/profile") as res:
            self.assertEqual(res.status_code, 200)
            data = res.get_json()["data"]
        self.assertEqual(data["user"]["name"], "Clara Wren")
        self.assertEqual(data["stats"]["total_sightings"], 8)
        self.assertGreaterEqual(data["stats"]["species_seen"], 5)
        self.assertGreaterEqual(len(data["favorite_birds"]), 1)
        self.assertEqual(len(data["discovered_species"]), data["stats"]["species_seen"])
        self.assertEqual(len(data["stats"]["weekly"]), 7)
        self.assertTrue(data["activity"])
        self.assertTrue(all("kind" in item and "when" in item for item in data["activity"]))
        self.assertTrue(any(m["earned"] for m in data["milestones"]))


class BirdBuddyAiIdentificationTestCase(unittest.TestCase):
    """Prompt 11: dedicated AI identification studio with capture, preview, and history."""

    def setUp(self):
        self.app = create_app(TestConfig)
        self.app.config["TESTING"] = True
        with self.app.app_context():
            reset_demo_data()
        self.client = self.app.test_client()

    def tearDown(self):
        with db_module._memory_lock:
            if db_module._memory_conn is not None:
                db_module._memory_conn.close()
                db_module._memory_conn = None

    def test_dedicated_ai_identification_interface(self):
        with self.client.get("/identify") as page:
            self.assertEqual(page.status_code, 200)
            html = page.data.decode("utf-8")
        for expected in (
            "AI bird identification",
            'capture="environment"',
            'id="identify-camera"',
            'id="identify-gallery"',
            'id="identify-preview"',
            'id="identify-preview-img"',
            'id="identify-photo-clear"',
            'id="identify-submit"',
            'id="identify-loading"',
            'id="identify-form"',
            'id="identify-history"',
            'id="identify-history-list"',
            "Take photo",
            "Gallery",
            "Identification history",
            "identify.css",
            "identify.js",
            "data-identify-preset",
        ):
            self.assertIn(expected, html)
        self.assertIn("Northern Cardinal", html)

    def test_mobile_camera_integration_markup(self):
        with self.client.get("/identify") as page:
            self.assertEqual(page.status_code, 200)
            html = page.data.decode("utf-8")
        for expected in (
            'id="identify-video"',
            'id="identify-canvas"',
            'id="identify-camera-open"',
            'id="identify-camera-capture"',
            'id="identify-camera-retake"',
            'id="identify-camera-close"',
            'id="identify-camera-live"',
            "Capture",
            "Retake",
            "Close camera",
            "Camera access is requested only when you tap Take photo.",
            "Camera permission is used only when you open the camera.",
            "playsinline",
            "autoplay",
        ):
            self.assertIn(expected, html)

    def test_identification_studio_assets(self):
        with self.client.get("/static/css/identify.css") as css_res:
            self.assertEqual(css_res.status_code, 200)
            css = css_res.data.decode("utf-8")
        with self.client.get("/static/js/identify.js") as js_res:
            self.assertEqual(js_res.status_code, 200)
            js = js_res.data.decode("utf-8")
        self.assertIn("bb-scan-bar", css)
        self.assertIn(".identify-preview", css)
        self.assertIn(".identify-preview__video", css)
        self.assertIn("bb-live-pulse", css)
        self.assertIn("data-identify-source", js)
        self.assertIn("URL.createObjectURL", js)
        self.assertIn("identify-loading", js)
        self.assertIn("/api/identifications", js)
        self.assertIn("getUserMedia", js)
        self.assertIn("facingMode", js)
        self.assertIn("NotAllowedError", js)
        self.assertIn("canvas.toBlob", js)

    def test_photo_upload_analysis_and_history_persistence(self):
        from PIL import Image
        from config import UPLOAD_FOLDER

        buf = io.BytesIO()
        img = Image.new("RGB", (80, 80), (60, 140, 80))
        for x in range(20, 60):
            for y in range(20, 60):
                img.putpixel((x, y), (215, 45, 55))
        img.save(buf, format="PNG")
        photo_bytes = buf.getvalue()

        before_uploads = len(list(Path(UPLOAD_FOLDER).glob("*")))
        response = self.client.post(
            "/api/identify",
            data={
                "color": "red",
                # Browsers submit an empty file part for the unselected camera input.
                "photo": [(io.BytesIO(b""), ""), (io.BytesIO(photo_bytes), "cardinal.png")],
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()["data"]
        self.assertTrue(data["matches"])
        self.assertTrue(data["photo_analyzed"])
        self.assertIn("red", data["photo_colors"])
        top_name = data["matches"][0]["bird"]["common_name"]

        history = self.client.get("/api/identifications")
        self.assertEqual(history.status_code, 200)
        items = history.get_json()["data"]
        self.assertTrue(items)
        self.assertEqual(items[0]["common_name"], top_name)
        self.assertIn(top_name, self.client.get("/identify").data.decode("utf-8"))
        self.assertEqual(len(list(Path(UPLOAD_FOLDER).glob("*"))), before_uploads)


class BirdBuddyV2FeaturesTestCase(unittest.TestCase):
    """Prompts 13–29: AI vision, validation, assistant, BirdNET audio, discovery, migration, map, security."""

    def setUp(self):
        self.app = create_app(TestConfig)
        self.app.config["TESTING"] = True
        with self.app.app_context():
            reset_demo_data()
        self.client = self.app.test_client()

    def tearDown(self):
        with db_module._memory_lock:
            if db_module._memory_conn is not None:
                db_module._memory_conn.close()
                db_module._memory_conn = None

    def _png_bytes(self, color=(200, 60, 60)) -> bytes:
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (40, 40), color).save(buf, format="PNG")
        return buf.getvalue()

    def _wav_bytes(self) -> bytes:
        import wave

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b"\x00\x00" * 1600)  # 0.1s silence
        return buf.getvalue()

    def test_strict_ai_vision_not_configured_never_fakes_results(self):
        res = self.client.post(
            "/api/identify/vision",
            data={"photo": (io.BytesIO(self._png_bytes()), "bird.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 503)
        body = res.get_json()
        self.assertFalse(body["ok"])
        self.assertEqual(body["ai_status"], "not_configured")

    def test_ai_vision_mocked_gemini_and_non_bird_rejection(self):
        from unittest.mock import MagicMock, patch

        self.app.config["GEMINI_API_KEY"] = "test-only-fake-key"
        self.app.config["BIRDBUDDY_AI_PROVIDER"] = "gemini"

        fake_bird_response = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "is_bird": True,
                            "image_quality": "clear",
                            "overall_message": "Clear profile view of a male cardinal.",
                            "candidates": [{
                                "common_name": "Northern Cardinal",
                                "scientific_name": "Cardinalis cardinalis",
                                "family": "Cardinals",
                                "confidence": 88,
                                "habitat": "Shrubs and gardens",
                                "diet": "Seeds and insects",
                                "characteristics": "Bright red crest and black mask",
                                "distribution": "Eastern North America",
                                "conservation_status": "Least Concern",
                                "interesting_facts": "Both sexes sing.",
                                "reasons": ["Red crest", "Black face mask"],
                            }],
                        })
                    }]
                }
            }]
        }
        mock_ok = MagicMock()
        mock_ok.raise_for_status.return_value = None
        mock_ok.json.return_value = fake_bird_response

        with patch("backend.ai_service.requests.post", return_value=mock_ok):
            res = self.client.post(
                "/api/identify",
                data={"photo": (io.BytesIO(self._png_bytes()), "cardinal.png")},
                content_type="multipart/form-data",
            )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertEqual(data["mode"], "ai_vision")
        self.assertEqual(data["provider"], "gemini")
        self.assertFalse(data["uncertain"])
        self.assertEqual(data["matches"][0]["bird"]["common_name"], "Northern Cardinal")
        self.assertEqual(data["matches"][0]["bird"]["conservation_status"], "Least Concern")
        # Ensure API key is never leaked in HTML or API response
        self.assertNotIn("test-only-fake-key", json.dumps(data))
        self.assertNotIn("test-only-fake-key", self.client.get("/identify").data.decode("utf-8"))

        # Non-bird rejection
        mock_non_bird = MagicMock()
        mock_non_bird.raise_for_status.return_value = None
        mock_non_bird.json.return_value = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "is_bird": False,
                            "image_quality": "not_bird",
                            "overall_message": "Image shows a coffee mug.",
                            "candidates": [],
                        })
                    }]
                }
            }]
        }
        with patch("backend.ai_service.requests.post", return_value=mock_non_bird):
            rejected = self.client.post(
                "/api/identify",
                data={"photo": (io.BytesIO(self._png_bytes()), "mug.png")},
                content_type="multipart/form-data",
            )
        self.assertEqual(rejected.status_code, 422)
        self.assertIn("No confident bird identification found", rejected.get_json()["error"])

    def test_upload_magic_byte_validation_rejects_spoofed_image(self):
        res = self.client.post(
            "/api/identify",
            data={"photo": (io.BytesIO(b"not really a png file"), "fake.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("photo", res.get_json()["errors"])

        sighting_res = self.client.post(
            "/api/sightings",
            data={
                "common_name": "Robin",
                "photo": (io.BytesIO(b"fake jpg bytes"), "spoof.jpg"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(sighting_res.status_code, 400)
        self.assertIn("photo", sighting_res.get_json()["errors"])

    def test_ai_bird_information_assistant_grounded_and_honest(self):
        res = self.client.post(
            "/api/assistant",
            json={"bird_id": 11, "question": "Does this bird migrate?"},
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertEqual(data["mode"], "local_guide_grounded")
        self.assertIn("migrant", data["answer"].lower())
        self.assertIn("no live AI API key", data["uncertainty_note"])

        bad = self.client.post("/api/assistant", json={"bird_id": 11, "question": ""})
        self.assertEqual(bad.status_code, 400)

    def test_audio_birdnet_not_configured_and_mocked_http(self):
        from unittest.mock import MagicMock, patch

        wav = self._wav_bytes()
        # Honest not-configured response when no BirdNET URL or birdnetlib is installed
        res = self.client.post(
            "/api/identify/audio",
            data={"audio": (io.BytesIO(wav), "call.wav")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 503)
        body = res.get_json()
        self.assertEqual(body["audio_status"], "not_configured")
        self.assertEqual(body["recording"]["format"], "WAV")
        self.assertAlmostEqual(body["recording"]["duration_seconds"], 0.1, places=1)

        # Reject spoofed audio header
        bad = self.client.post(
            "/api/identify/audio",
            data={"audio": (io.BytesIO(b"not audio"), "bad.wav")},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad.status_code, 400)

        # Mocked BirdNET HTTP service
        self.app.config["BIRDBUDDY_BIRDNET_URL"] = "http://birdnet.local/analyze"
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "predictions": [{
                "common_name": "American Robin",
                "scientific_name": "Turdus migratorius",
                "confidence": 0.91,
            }]
        }
        with patch("backend.audio_service.requests.post", return_value=mock_resp):
            ok = self.client.post(
                "/api/identify/audio",
                data={"audio": (io.BytesIO(wav), "robin.wav")},
                content_type="multipart/form-data",
            )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["data"]["predictions"][0]["confidence"], 91)

    def test_bird_search_suggestions_filters_and_rich_detail(self):
        sug = self.client.get("/api/birds/suggest?q=Turdus").get_json()["data"]
        self.assertEqual(len(sug), 1)
        self.assertEqual(sug[0]["common_name"], "American Robin")

        tiny = self.client.get("/api/birds?size=tiny").get_json()["data"]
        self.assertEqual(len(tiny), 1)
        self.assertEqual(tiny[0]["common_name"], "Ruby-throated Hummingbird")

        hab = self.client.get("/api/birds?habitat=Nectar").get_json()["data"]
        self.assertIsInstance(hab, list)

        guide = self.client.get("/guide?size=large&region=Eastern+North+America")
        self.assertEqual(guide.status_code, 200)
        html = guide.data.decode("utf-8")
        self.assertIn("Blue Jay", html)
        self.assertIn("Sample", html)

        detail = self.client.get("/guide/11").data.decode("utf-8")
        for expected in (
            "Physical characteristics",
            "Geographic distribution",
            "Conservation status",
            "Interesting facts",
            "AI Bird Information Assistant",
        ):
            self.assertIn(expected, detail)

    def test_sighting_sort_life_list_dedup_migration_and_map(self):
        sorted_res = self.client.get("/sightings?sort=name_asc")
        self.assertEqual(sorted_res.status_code, 200)
        self.assertIn(b"American Goldfinch", sorted_res.data)

        # Duplicate custom sightings must be deduplicated in Life List
        self.client.post("/api/sightings", json={"common_name": "Barn Owl", "location": "Barn"})
        self.client.post("/api/sightings", json={"common_name": "barn owl", "location": "Field"})
        ll = self.client.get("/life-list").data.decode("utf-8")
        self.assertEqual(ll.count("Barn Owl"), 1)

        # Migration page & API
        mig = self.client.get("/migration?season=Spring")
        self.assertEqual(mig.status_code, 200)
        self.assertIn(b"Verified general pattern", mig.data)
        self.assertIn(b"not live radar", mig.data)
        mig_api = self.client.get("/api/migration").get_json()["data"]
        self.assertFalse(mig_api["realtime_tracking"])
        self.assertTrue(mig_api["routes"])

        # Map page & API
        mp = self.client.get("/map?category=Wetland")
        self.assertEqual(mp.status_code, 200)
        self.assertIn(b"approximate public", mp.data)
        self.assertIn(b"leaflet", mp.data)
        loc_api = self.client.get("/api/locations").get_json()["data"]
        self.assertTrue(loc_api["approximate_only"])
        self.assertTrue(loc_api["locations"])

    def test_api_csrf_and_permissions_headers(self):
        self.app.config["WTF_CSRF_ENABLED"] = True
        c = self.app.test_client()
        page = c.get("/guide")
        self.assertIn("camera=(self)", page.headers.get("Permissions-Policy", ""))
        self.assertIn("geolocation=(self)", page.headers.get("Permissions-Policy", ""))
        # State-changing API without CSRF token is blocked
        blocked = c.post("/api/favorites/1")
        self.assertEqual(blocked.status_code, 403)
        token = c.get("/api/me").get_json()["data"]["csrf_token"]
        allowed = c.post("/api/favorites/1", headers={"X-CSRF-Token": token})
        self.assertEqual(allowed.status_code, 200)

    def test_user_scoped_sighting_isolation(self):
        c1 = self.app.test_client()
        c2 = self.app.test_client()
        c1.post("/api/register", json={
            "name": "Alice Bird", "email": "alice@example.com",
            "password": "Password1", "confirm_password": "Password1",
        })
        c2.post("/api/register", json={
            "name": "Bob Bird", "email": "bob@example.com",
            "password": "Password2", "confirm_password": "Password2",
        })
        created = c1.post("/api/sightings", json={"common_name": "Secret Eagle", "location": "Ridge"})
        self.assertEqual(created.status_code, 201)
        sid = created.get_json()["data"]["id"]
        # Bob cannot view or delete Alice's private sighting
        self.assertEqual(c2.get(f"/api/sightings/{sid}").status_code, 404)
        self.assertEqual(c2.delete(f"/api/sightings/{sid}").status_code, 403)
        # Alice can view hers
        self.assertEqual(c1.get(f"/api/sightings/{sid}").status_code, 200)


if __name__ == "__main__":
    unittest.main()
