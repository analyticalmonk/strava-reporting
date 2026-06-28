"""Edit these for your own stats.

This is the only file you need to change to make the pipeline yours. Everything
else is computed from your Strava data in cache/.
"""
from datetime import datetime, timezone

# Fetch window (inclusive start). Change the year to your training year.
START_DATE = datetime(2026, 1, 1, tzinfo=timezone.utc)
YEAR = START_DATE.year

# Editorial copy for the infographic poster (HTML <br>/&nbsp; allowed).
HEADLINE = f"How I trained<br>in {YEAR}, so&nbsp;far."
SUBTITLE = "Consistency over perfection.<br>Half a year of training, one session at a time."
TAGLINE = ("Built on running and strength. Mobility to keep it all moving.<br>"
           "Fueled by good food and steady habits.")
PAGE_TITLE = f"How I trained in {YEAR}"

# Curated race milestones. Strava's summary feed has no description field, so
# race names / "first" milestones are listed by hand. `highlight: True` features
# the race in the poster. Leave this list empty if you have no races to call out.
RACES = [
    {"label": "First half marathon", "name": "Spring Half", "when": "Feb",
     "detail": "21.1 km", "highlight": True},
    {"label": "Road 10K", "name": "City 10K", "when": "Mar",
     "detail": "10 km", "highlight": False},
    {"label": "Road 10K", "name": "River Run", "when": "Apr",
     "detail": "10 km", "highlight": False},
    {"label": "First trail race", "name": "Forest Trail", "when": "Jun",
     "detail": "12 km trail", "highlight": True},
]

# Workout titles to exclude from strength/mobility counts (matched as substrings,
# case-insensitive). Defaults skip "Martial arts workshop" and "Light core workout".
EXCLUDED_TITLE_KEYWORDS = ("martial", "core")
