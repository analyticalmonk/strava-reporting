# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A local pipeline that pulls a year's Strava activities (and their photos), uses
Claude Code's vision to read workout-tracker screenshots, and renders two static
outputs: `report.html` (detailed tables/charts) and `infographic.html` (an
editorial poster, screenshotted to a PNG) summarizing training volume and
workout content.

## Pipeline

Ingest stages run in order; each reads/writes `cache/` so they are resumable and
idempotent. `build_report.py` and `build_infographic.py` are two independent
renderers off the same `cache/`.

```
auth_setup.py        # one-time: OAuth -> writes .env (refresh token)
fetch_strava.py      # activities + photos -> cache/, lists photos needing vision
<vision step>        # Claude Code reads each photo, writes cache/vision/<photo>.json
build_report.py      # cache/* -> report.html
build_infographic.py # cache/* -> infographic.html  (then render to PNG, see Infographic)
```

```bash
pip install -r requirements.txt
python auth_setup.py        # only the first time, or to re-auth
python fetch_strava.py      # idempotent; skips already-downloaded photos
python build_report.py      # regenerates report.html
python build_infographic.py # regenerates infographic.html
```

There are no tests, linters, or build tooling.

All user-editable personalization (fetch window, race milestones, poster copy,
workout exclusions) lives in `config.py` - it's the only file a new user edits.
See `README.md` for human-facing setup.

## The vision step (optional, done by a coding agent)

`fetch_strava.py` deliberately stops after downloading photos and prints the list
of `cache/photos/*.jpg` that lack a `cache/vision/<stem>.json` sidecar. Filling
those sidecars is a manual task for a coding agent (Claude Code, Codex, etc.):
read each photo and write the JSON sidecar. Prefer reading the image directly
over wiring in a vision API.

This step is optional: with no sidecars the infographic still renders (the "What
Strength Covered" section is just empty, and `WeightTraining` sessions are still
counted). A photo is "processed" iff its sidecar exists, so to reprocess a photo,
delete its sidecar and recreate it.

## Vision sidecar schema

One file per photo: `cache/vision/<activity_id>_<photo_index>.json`. The
canonical schema lives in the docstring of `build_report.py`; in brief:

```json
{ "type": "workout" | "other", "exercises": [ {"name": "...", "sets": 4,
  "reps": "8-10", "weight": "24kg", "muscle_groups": ["legs"]} ], "notes": "..." }
```

- `type: "other"` (with empty `exercises`) marks a non-workout photo (e.g. a
  scenery shot); `build_report.py` ignores these. Always write a sidecar even for
  non-workout photos, so they aren't re-listed as unprocessed.
- `sets`/`reps`/`weight` are optional and may be strings. `muscle_groups` should
  have at least one entry when `type` is `workout`.

## Workout classification (strength vs mobility)

Strava logs two kinds of gym session and the tags are inconsistent, so
`build_report.py` (`workout_category()`) splits them, and `build_infographic.py`
reuses that function:

- **Strength** = `sport_type == "WeightTraining"`, OR a `"Workout"` whose photo
  is a strength log (catches sessions retagged inconsistently, e.g. an
  `"Evening Workout"` whose sidecar shows push/pull/legs exercises).
- **Mobility** = a `"Workout"` titled mobility/stability/animal flow, or whose
  photo is a mobility list.
- Excluded (counted under neither): `"Martial arts workshop"`, `"Light core
  workout"`.

The rule is **title-first**; the photo only decides genuinely ambiguous titles.
It keys off the sidecar `muscle_groups` (`{push, pull, legs}` => strength,
`mobility` => mobility), so keep that vocabulary consistent when writing
sidecars.

## Infographic

`build_infographic.py` renders `infographic.html` - an editorial "How I trained"
poster (1080px wide) reverse-engineered from `sample_fitness_infographic_*.png`.
Most numbers are computed from `cache/`; the curated bits live in `config.py`:

- `RACES` - race milestones (Strava's summary feed has no `description`, so race
  names/first-HM/first-trail are listed by hand).
- `HEADLINE` / `SUBTITLE` / `TAGLINE` / `PAGE_TITLE` - the poster's editorial copy.
- Fonts are embedded as base64 in `fonts.css` (Archivo + Source Serif 4) so the
  HTML is self-contained and renders identically offline. Regenerate `fonts.css`
  only if changing typefaces.

Bar widths use two different denominators on purpose:

- **Training Mix** bars are each category's share of *all* logged activities
  (`n / total`), so the five bars do **not** sum to 100%: walks/hikes appear only
  in the footnote, and `Pickleball` / `Martial arts workshop` / `Light core
  workout` are uncounted (see the classification section). The note reads "share
  of all activities" to match this.
- **What Strength Covered** bars are each muscle group's share of *all* strength
  sessions (`sessions-touching / strength-n`); the counts sum to more than the
  strength total because one session touches several groups.

Render to PNG with headless Chrome, then auto-crop the body margin below the
poster (background `#cfc9ba`):

```bash
google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars \
  --force-device-scale-factor=2 --screenshot=_raw.png --window-size=1080,3200 \
  "file://$PWD/infographic.html"
# then crop _raw.png down to the poster (PIL) -> infographic_<DDMMYYYY>.png
```

The poster background is `#f7f4ef` to match the sample; keep it in sync if the
sample changes.

## Caching & data shapes

- `cache/activities.json` - full Strava activity objects. `build_report.py` keys
  off `sport_type` (falling back to `type`), `distance` (meters), `moving_time`
  (seconds), `total_elevation_gain` (meters).
- `cache/photos/<activity_id>_<index>.jpg` - largest available size per photo.
- `START_DATE` in `config.py` bounds the fetch window (default 2026-01-01).

## Secrets

`.env` holds `STRAVA_CLIENT_ID`, `STRAVA_CLIENT_SECRET`, `STRAVA_REFRESH_TOKEN`
(template in `.env.example`). It is gitignored along with `cache/` and
`report.html`. OAuth scope is `activity:read_all`.
