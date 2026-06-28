"""One-time Strava OAuth setup. Run once to populate .env with a refresh token."""
import http.server
import socketserver
import threading
import urllib.parse
import webbrowser
from pathlib import Path

import requests

REDIRECT_HOST = "localhost"
REDIRECT_PORT = 8742
REDIRECT_URI = f"http://{REDIRECT_HOST}:{REDIRECT_PORT}/callback"
SCOPE = "activity:read_all"

_state = {}
_got_code = threading.Event()


class CallbackHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "code" in params:
            _state["code"] = params["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Authorized. You can close this tab.</h1>")
            _got_code.set()
        else:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"Missing code")

    def log_message(self, *args, **kwargs):
        pass


def main():
    print("Strava OAuth setup\n")
    print("Step 1. Register an API application at https://www.strava.com/settings/api")
    print(f"  - Authorization Callback Domain: {REDIRECT_HOST}")
    print("  - Copy Client ID and Client Secret\n")

    client_id = input("Client ID: ").strip()
    client_secret = input("Client Secret: ").strip()

    auth_url = (
        "https://www.strava.com/oauth/authorize?"
        + urllib.parse.urlencode({
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "response_type": "code",
            "scope": SCOPE,
            "approval_prompt": "force",
        })
    )

    server = socketserver.TCPServer((REDIRECT_HOST, REDIRECT_PORT), CallbackHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    print("\nStep 2. Opening browser to authorize.")
    print(f"If it does not open, paste this URL:\n{auth_url}\n")
    webbrowser.open(auth_url)

    print("Waiting for authorization...")
    _got_code.wait()
    server.shutdown()

    print("Exchanging code for refresh token...")
    resp = requests.post(
        "https://www.strava.com/oauth/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": _state["code"],
            "grant_type": "authorization_code",
        },
    )
    resp.raise_for_status()
    data = resp.json()

    env_path = Path(".env")
    env_path.write_text(
        f"STRAVA_CLIENT_ID={client_id}\n"
        f"STRAVA_CLIENT_SECRET={client_secret}\n"
        f"STRAVA_REFRESH_TOKEN={data['refresh_token']}\n"
    )

    athlete = data.get("athlete", {})
    name = f"{athlete.get('firstname', '')} {athlete.get('lastname', '')}".strip()
    print(f"\nSaved {env_path.resolve()}")
    if name:
        print(f"Athlete: {name}")
    print("\nNext: python fetch_strava.py")


if __name__ == "__main__":
    main()
