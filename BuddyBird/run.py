"""Development entrypoint for BirdBuddy."""

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    host = os.environ.get("BIRDBUDDY_HOST", "127.0.0.1")
    port = int(os.environ.get("BIRDBUDDY_PORT", "5000"))
    debug = os.environ.get("BIRDBUDDY_DEBUG", "1") == "1"
    print(f"BirdBuddy running at http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)
