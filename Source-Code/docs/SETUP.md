# Setup & Running BirdBuddy

## Requirements

- Python 3.10 or newer (tested on Python 3.15)
- Flask 3.x (`python -m pip install -r requirements.txt`)
- No Node.js, Flutter, React, or database server required — SQLite ships with Python.

## Local development (Windows PowerShell)

```powershell
cd C:\Bird\mock\BirdBuddy
python -m pip install -r requirements.txt
python run.py
```

Visit <http://127.0.0.1:5000>. On first startup `app.py` calls `init_db()`, which creates `database/birdbuddy.db`, applies `database/schema.sql`, and loads `database/seed.sql` if the `birds` table is empty.

Alternative Flask CLI:

```powershell
$env:FLASK_APP = "app"
flask run --host=0.0.0.0 --port=5000
```

To test PWA installation on an Android phone over USB (no HTTPS certificate needed):

```powershell
# Computer: python run.py (default port 5000)
adb reverse tcp:5000 tcp:5000
```

Then open `http://localhost:5000` in Chrome on the phone — it is a secure context, so the service worker, manifest, and install prompt all activate. Testing over Wi-Fi via `http://<lan-ip>:5000` works online, but Android Chrome requires HTTPS or `localhost` for service workers and installation.

Regenerate PNG application icons after changing the icon design:

```powershell
python -m pip install Pillow
python scripts/generate_icons.py
```

## Database management

```powershell
python scripts/init_db.py            # create schema + seed if empty
python scripts/init_db.py --reset    # wipe all data and restore demo content
python scripts/init_db.py --no-seed  # create empty tables only
```

Environment variables override default paths:

```powershell
$env:BIRDBUDDY_DB = "C:\data\birdbuddy.db"
$env:BIRDBUDDY_UPLOADS = "C:\data\birdbuddy-photos"
$env:BIRDBUDDY_SECRET_KEY = "replace-with-a-long-random-string"
```

## Testing

```powershell
python -m unittest discover -s tests -v
```

Tests (23 application + 6 PWA/UI/splash tests) use `config.TestConfig` with an in-memory SQLite database and Flask's test client; they never modify `database/birdbuddy.db`.

## Production serving

For a small single-user deployment, use a WSGI server such as Waitress:

```powershell
python -m pip install "waitress>=3.0,<4.0"
$env:BIRDBUDDY_SECRET_KEY = "replace-with-a-long-random-string"
$env:BIRDBUDDY_DEBUG = "0"
waitress-serve --host=127.0.0.1 --port=8080 --call "app:create_app"
```

Put a reverse proxy (IIS, nginx, Caddy) with TLS in front if exposing the app to the internet or using PWA offline features from another device. Ensure the `database/` and `static/uploads/` directories are writable by the server process and included in backups.

## Troubleshooting

- **"Working outside of application context"** — use `python run.py` or `flask --app app run`, not `python app.py` directly.
- **Photos not showing** — check that `static/uploads/` exists and the upload is PNG/JPG/WEBP/GIF under 5 MB.
- **Stale pages after edits** — HTML and API responses send `Cache-Control: no-store`; hard-refresh the browser if a service worker was installed for offline use.
- **Resetting theme conflicts** — Settings → Save settings syncs the server theme with browser storage; the header sun/moon button sets an explicit light/dark override.
