"""Fetch Strava activities and photos for the configured year into ./cache/."""
import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

from config import START_DATE

CACHE_DIR = Path("cache")
ACTIVITIES_FILE = CACHE_DIR / "activities.json"
PHOTOS_DIR = CACHE_DIR / "photos"
VISION_DIR = CACHE_DIR / "vision"
API = "https://www.strava.com/api/v3"


def refresh_access_token():
    resp = requests.post(
        "https://www.strava.com/oauth/token",
        data={
            "client_id": os.environ["STRAVA_CLIENT_ID"],
            "client_secret": os.environ["STRAVA_CLIENT_SECRET"],
            "refresh_token": os.environ["STRAVA_REFRESH_TOKEN"],
            "grant_type": "refresh_token",
        },
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def fetch_activities(token, after_epoch):
    activities = []
    page = 1
    while True:
        resp = requests.get(
            f"{API}/athlete/activities",
            headers={"Authorization": f"Bearer {token}"},
            params={"after": after_epoch, "per_page": 200, "page": page},
        )
        resp.raise_for_status()
        batch = resp.json()
        if not batch:
            break
        activities.extend(batch)
        page += 1
    return activities


def fetch_photos(token, activity_id):
    resp = requests.get(
        f"{API}/activities/{activity_id}/photos",
        headers={"Authorization": f"Bearer {token}"},
        params={"size": 5000, "photo_sources": "true"},
    )
    resp.raise_for_status()
    return resp.json()


def largest_photo_url(photo):
    urls = photo.get("urls") or {}
    sized = [(int(k), v) for k, v in urls.items() if k.isdigit()]
    if not sized:
        return None
    return max(sized)[1]


def main():
    load_dotenv()
    CACHE_DIR.mkdir(exist_ok=True)
    PHOTOS_DIR.mkdir(exist_ok=True)
    VISION_DIR.mkdir(exist_ok=True)

    print("Refreshing Strava access token...")
    token = refresh_access_token()

    after_epoch = int(START_DATE.timestamp())
    print(f"Fetching activities since {START_DATE.date()}...")
    activities = fetch_activities(token, after_epoch)
    print(f"Found {len(activities)} activities")

    ACTIVITIES_FILE.write_text(json.dumps(activities, indent=2))
    print(f"Saved {ACTIVITIES_FILE}")

    print("\nDownloading photos...")
    new_count = 0
    for a in activities:
        if (a.get("total_photo_count") or 0) == 0:
            continue
        photos = fetch_photos(token, a["id"])
        for i, p in enumerate(photos):
            url = largest_photo_url(p)
            if not url:
                continue
            dest = PHOTOS_DIR / f"{a['id']}_{i}.jpg"
            if dest.exists():
                continue
            r = requests.get(url)
            if not r.ok:
                print(f"  skip {dest.name}: HTTP {r.status_code}")
                continue
            dest.write_bytes(r.content)
            new_count += 1
            print(f"  + {dest.name}")
    print(f"Downloaded {new_count} new photo(s)")

    unprocessed = [
        p for p in sorted(PHOTOS_DIR.glob("*.jpg"))
        if not (VISION_DIR / (p.stem + ".json")).exists()
    ]
    print()
    if unprocessed:
        print(f"{len(unprocessed)} photo(s) need vision processing.")
        print("Ask Claude Code to read each and write cache/vision/<photo>.json:")
        for p in unprocessed:
            print(f"  {p}")
    else:
        print("All photos have vision sidecars. Next: python build_report.py")


if __name__ == "__main__":
    main()
