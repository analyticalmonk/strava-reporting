"""Build report.html from cache/activities.json + cache/vision/*.json.

Vision sidecar schema (one JSON file per photo at cache/vision/<photo_id>.json):
{
  "type": "workout" | "other",       # "other" means not a workout image; ignored
  "exercises": [
    {
      "name": "Goblet squat",
      "sets": 4,                      # optional
      "reps": "8-10",                 # optional, string OK
      "weight": "24kg",               # optional, string OK
      "muscle_groups": ["legs", "core"]  # at least one when type=workout
    }
  ],
  "notes": "..."                      # optional
}

Workout classification
----------------------
Strava logs both kinds of gym session, so we split them into two categories:

  Strength  - sport_type == "WeightTraining", OR a "Workout" whose photo is a
              strength log (used to catch sessions retagged inconsistently).
  Mobility  - a "Workout" titled mobility/stability/animal flow, or whose photo
              is a mobility list.

"Martial arts workshop" and "Light core workout" are counted under neither.
See workout_category(); the rule is title-first, with the photo only deciding
ambiguous titles (e.g. "Evening Workout").
"""
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

from config import EXCLUDED_TITLE_KEYWORDS

CACHE_DIR = Path("cache")
ACTIVITIES_FILE = CACHE_DIR / "activities.json"
VISION_DIR = CACHE_DIR / "vision"
OUTPUT = Path("report.html")

WORKOUT_TYPES = ("Workout", "WeightTraining")
STRENGTH_MG = {"push", "pull", "legs"}
MOBILITY_TITLE = ("mobility", "stability", "animal flow")


def load_activities():
    return json.loads(ACTIVITIES_FILE.read_text())


def load_sidecars_by_activity():
    by_act = defaultdict(list)
    for f in sorted(VISION_DIR.glob("*.json")):
        by_act[int(f.stem.split("_")[0])].append(json.loads(f.read_text()))
    return by_act


def _photo_is_strength(sidecars):
    for s in sidecars:
        if s.get("type") != "workout":
            continue
        mgs = set()
        for e in s.get("exercises") or []:
            mgs.update(m.strip().lower() for m in (e.get("muscle_groups") or []))
        if mgs and "mobility" not in mgs and (mgs & STRENGTH_MG):
            return True
    return False


def workout_category(activity, sidecars):
    """'Strength' / 'Mobility' for workout activities, else None (incl. excluded)."""
    st = activity.get("sport_type") or activity.get("type")
    name = (activity.get("name") or "").lower()
    if st == "WeightTraining":
        return "Strength"
    if st == "Workout":
        if any(k in name for k in MOBILITY_TITLE):
            return "Mobility"
        if any(k in name for k in EXCLUDED_TITLE_KEYWORDS):
            return None
        return "Strength" if _photo_is_strength(sidecars) else "Mobility"
    return None


def category_of(activity, sidecars):
    """Display bucket: Strength/Mobility for gym work, otherwise the sport_type."""
    st = activity.get("sport_type") or activity.get("type")
    if st in WORKOUT_TYPES:
        return workout_category(activity, sidecars) or "Other workout"
    return st


def build_df(activities, sidecars_by_act):
    rows = []
    for a in activities:
        rows.append({
            "id": a["id"],
            "category": category_of(a, sidecars_by_act.get(a["id"], [])),
            "start_date": pd.to_datetime(a["start_date"]),
            "distance_km": a["distance"] / 1000,
            "moving_time_hr": a["moving_time"] / 3600,
            "elevation_m": a.get("total_elevation_gain") or 0,
        })
    df = pd.DataFrame(rows)
    df["month"] = df["start_date"].dt.to_period("M").astype(str)
    return df


def top_line(df):
    return f"""
    <div class="cards">
      <div class="card"><div class="label">Activities</div><div class="value">{len(df)}</div></div>
      <div class="card"><div class="label">Distance</div><div class="value">{df['distance_km'].sum():.0f} km</div></div>
      <div class="card"><div class="label">Moving time</div><div class="value">{df['moving_time_hr'].sum():.0f} hr</div></div>
      <div class="card"><div class="label">Elevation</div><div class="value">{df['elevation_m'].sum():.0f} m</div></div>
    </div>
    """


def by_type_table(df):
    g = (
        df.groupby("category")
        .agg(
            count=("id", "count"),
            distance_km=("distance_km", "sum"),
            moving_time_hr=("moving_time_hr", "sum"),
            elevation_m=("elevation_m", "sum"),
        )
        .sort_values("count", ascending=False)
        .round(1)
    )
    g.columns = ["Count", "Distance (km)", "Time (hr)", "Elevation (m)"]
    g.index.name = "Category"
    return g.to_html(classes="data-table", border=0)


def monthly_chart(df):
    pivot = df.pivot_table(
        index="month",
        columns="category",
        values="moving_time_hr",
        aggfunc="sum",
        fill_value=0,
    ).sort_index()
    fig = go.Figure()
    for col in pivot.columns:
        fig.add_trace(go.Bar(x=pivot.index, y=pivot[col], name=col))
    fig.update_layout(
        barmode="stack",
        xaxis_title="Month",
        yaxis_title="Moving time (hr)",
        margin=dict(l=40, r=20, t=20, b=40),
        height=380,
    )
    return pio.to_html(fig, include_plotlyjs="cdn", full_html=False)


def _table(rows, header):
    body = "".join(f"<tr><td>{n}</td><td>{c}</td></tr>" for n, c in rows)
    return (
        f"<table class='data-table'>"
        f"<thead><tr><th>{header}</th><th>Sessions</th></tr></thead>"
        f"<tbody>{body}</tbody></table>"
    )


def _session_tallies(activities, sidecars_by_act, category):
    """Per-session unique muscle-group and exercise counts for one category."""
    ex_counter, mg_counter, n = Counter(), Counter(), 0
    for a in activities:
        cards = sidecars_by_act.get(a["id"], [])
        if category_of(a, cards) != category:
            continue
        workout_cards = [c for c in cards if c.get("type") == "workout"]
        if not workout_cards:
            continue
        n += 1
        seen_ex, seen_mg = set(), set()
        for card in workout_cards:
            for e in card.get("exercises") or []:
                name = (e.get("name") or "").strip()
                if name and name.lower() not in seen_ex:
                    ex_counter[name] += 1
                    seen_ex.add(name.lower())
                for m in e.get("muscle_groups") or []:
                    m = m.strip().lower()
                    if m and m not in seen_mg:
                        mg_counter[m] += 1
                        seen_mg.add(m)
    return n, mg_counter, ex_counter


def workout_content(activities, sidecars_by_act):
    counts = Counter(
        category_of(a, sidecars_by_act.get(a["id"], []))
        for a in activities
        if (a.get("sport_type") or a.get("type")) in WORKOUT_TYPES
    )
    n_strength = counts.get("Strength", 0)
    n_mobility = counts.get("Mobility", 0)

    s_n, s_mg, s_ex = _session_tallies(activities, sidecars_by_act, "Strength")
    m_n, m_mg, m_ex = _session_tallies(activities, sidecars_by_act, "Mobility")

    html = [f"<p>{n_strength} strength session(s) and {n_mobility} mobility session(s) logged.</p>"]

    html.append("<h3>Strength training</h3>")
    if s_n:
        html.append(f"<p>{s_n} session(s) with a photographed log.</p>")
        # Drop incidental mobility tags from the strength muscle-group view.
        s_mg.pop("mobility", None)
        html.append("<h4>Muscle-group focus</h4>")
        html.append(_table(s_mg.most_common(), "Muscle group"))
        html.append("<h4>Most frequent exercises</h4>")
        html.append(_table(s_ex.most_common(12), "Exercise"))
    else:
        html.append("<p>No strength logs parsed yet.</p>")

    html.append("<h3>Mobility &amp; stability</h3>")
    if m_n:
        html.append(f"<p>{m_n} session(s) with a photographed log.</p>")
        html.append("<h4>Most frequent movements</h4>")
        html.append(_table(m_ex.most_common(12), "Movement"))
    else:
        html.append("<p>No mobility logs parsed yet.</p>")

    return "\n".join(html)


CSS = """
body { font-family: -apple-system, BlinkMacSystemFont, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; color: #222; line-height: 1.5; }
h1 { border-bottom: 2px solid #fc4c02; padding-bottom: 0.5rem; }
h2 { margin-top: 2.5rem; }
h3 { margin-top: 1.5rem; color: #555; }
h4 { margin-top: 1rem; margin-bottom: 0.25rem; color: #777; font-size: 0.95rem; }
.meta { color: #666; font-size: 0.9rem; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 1rem; margin: 1rem 0; }
.card { background: #f7f7f7; padding: 1rem; border-radius: 8px; text-align: center; }
.card .label { font-size: 0.8rem; color: #666; text-transform: uppercase; letter-spacing: 0.05em; }
.card .value { font-size: 1.8rem; font-weight: 700; color: #fc4c02; margin-top: 0.25rem; }
table.data-table { border-collapse: collapse; width: 100%; margin: 0.5rem 0 1rem; }
table.data-table th, table.data-table td { border-bottom: 1px solid #e5e5e5; padding: 0.5rem 0.75rem; text-align: left; }
table.data-table th { background: #f7f7f7; }
"""


def main():
    activities = load_activities()
    sidecars_by_act = load_sidecars_by_activity()
    df = build_df(activities, sidecars_by_act)

    start = df["start_date"].min().date()
    end = df["start_date"].max().date()
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Strava workout report</title>
<style>{CSS}</style>
</head>
<body>
<h1>Strava workout report</h1>
<p class="meta">Date range: {start} to {end} &nbsp;|&nbsp; Generated: {generated}</p>

<h2>Top-line totals</h2>
{top_line(df)}

<h2>By activity type</h2>
{by_type_table(df)}

<h2>Monthly trend</h2>
{monthly_chart(df)}

<h2>Workout content (from images)</h2>
{workout_content(activities, sidecars_by_act)}

</body>
</html>
"""
    OUTPUT.write_text(html)
    print(f"Wrote {OUTPUT.resolve()}")


if __name__ == "__main__":
    main()
