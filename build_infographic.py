"""Render infographic.html - an editorial "how I trained" poster.

Reuses the strength/mobility classifier from build_report.py, computes the
season's numbers, and writes a self-contained infographic.html (fonts are
embedded from fonts.css). The render step screenshots it to a PNG.

Race milestones and editorial copy are curated in config.py (Strava's summary
feed has no description field); everything else is computed from cache/.
"""
import json
import os
from collections import Counter
from datetime import datetime

from build_report import (
    load_activities,
    load_sidecars_by_activity,
    category_of,
)
from config import RACES, HEADLINE, SUBTITLE, TAGLINE, PAGE_TITLE

OUTPUT = "infographic.html"
FONTS_CSS = "fonts.css"


def summarize():
    acts = load_activities()
    cards = load_sidecars_by_activity()
    cat = lambda a: category_of(a, cards.get(a["id"], []))
    sport = lambda a: a.get("sport_type") or a.get("type")

    def agg(pred):
        sel = [a for a in acts if pred(a)]
        return {"n": len(sel),
                "km": sum(a["distance"] for a in sel) / 1000,
                "hr": sum(a["moving_time"] for a in sel) / 3600}

    data = {
        "strength": agg(lambda a: cat(a) == "Strength"),
        "mobility": agg(lambda a: cat(a) == "Mobility"),
        "runs": agg(lambda a: sport(a) in ("Run", "TrailRun")),
        "swims": agg(lambda a: sport(a) == "Swim"),
        "yoga": agg(lambda a: sport(a) == "Yoga"),
        "walks": agg(lambda a: sport(a) in ("Walk", "Hike")),
    }
    mg = Counter()
    for a in acts:
        if cat(a) != "Strength":
            continue
        seen = set()
        for c in cards.get(a["id"], []):
            if c.get("type") != "workout":
                continue
            for e in c.get("exercises") or []:
                for m in e.get("muscle_groups") or []:
                    m = m.strip().lower()
                    if m and m != "mobility" and m not in seen:
                        mg[m] += 1
                        seen.add(m)
    dates = sorted(a["start_date"][:10] for a in acts)
    data["total"] = {
        "n": len(acts),
        "hr": sum(a["moving_time"] for a in acts) / 3600,
        "elev": sum(a.get("total_elevation_gain") or 0 for a in acts),
        "start": datetime.fromisoformat(dates[0]),
        "end": datetime.fromisoformat(dates[-1]),
    }
    data["muscle"] = mg.most_common()
    return data


# --- SVG line icons (stroke = currentColor), one distinct glyph per concept --
ICONS = {
    # activity types
    "dumbbell": '<path d="M6.5 9v6M9.5 7.5v9M14.5 7.5v9M17.5 9v6M9.5 12h5M4 10.5v3M20 10.5v3"/>',
    "shoe": '<path d="M3 15.5h15.7c1.5 0 2.5-1.4 1.9-2.8-.4-.9-1-1.3-3.1-1.9-1.9-.6-2.9-1.1-4.3-2.5l-1-1c-.4-.4-1-.4-1.3.1L8 10l-5 .7z"/><path d="M3 13.3v2.2M9.6 10.2l1.3 1.3M11.7 8.8l1.3 1.4"/>',
    "swim": '<circle cx="8" cy="7.4" r="1.5"/><path d="M4 15.8c1.4 1.1 2.9 1.1 4.3 0s2.9-1.1 4.3 0 2.9 1.1 4.3 0M5 12.8l4-2.4 2 1.4M11 8.9l3.4 2.4"/>',
    "stretch": '<circle cx="11.5" cy="5" r="1.6"/><path d="M11.5 6.6v5M11.5 8.2l4-1.6M11.5 11.6l-3 5M11.5 11.6l4.5 3.5"/>',  # mobility: standing reach
    "lotus": '<path d="M12 17c-3 0-5.5-1.6-6.5-3.8 1.2-.7 2.6-.8 3.8-.3M12 17c3 0 5.5-1.6 6.5-3.8-1.2-.7-2.6-.8-3.8-.3M12 17c-1.6-1-2.6-2.8-2.6-4.8 0-1.6.9-3.2 2.6-4.4 1.7 1.2 2.6 2.8 2.6 4.4 0 2-1 3.8-2.6 4.8z"/>',
    # secondary stats
    "clock": '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l2.5 1.5"/>',
    "calendar": '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 9h16M8 3v4M16 3v4"/>',
    "mountain": '<path d="M3 19l6-10 3.5 5.5L15 11l6 8z"/><path d="M9 9l1.6 2.5"/>',
    # strength focus (one per muscle group)
    "legs": '<path d="M10 4v7l-1.6 9M14 4v7l1.6 9M10 11h4"/>',
    "pull": '<path d="M5 7h14M12 7v8M9 12l3 3 3-3"/>',
    "push": '<path d="M5 17h14M12 17V9M9 12l3-3 3 3"/>',
    "core": '<rect x="7.5" y="5" width="9" height="14" rx="2"/><path d="M7.5 10h9M7.5 13.5h9M12 5v14"/>',
    "cardio": '<path d="M12 19l-6.2-6.2a3.6 3.6 0 0 1 5.1-5.1l1.1 1.1 1.1-1.1a3.6 3.6 0 0 1 5.1 5.1z"/><path d="M6.5 12.4h2.2l1.1-2 1.7 3.6 1.1-1.6h2.4"/>',
}


def icon(name, size=24, color="currentColor", sw=1.6):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="{color}" stroke-width="{sw}" stroke-linecap="round" '
            f'stroke-linejoin="round">{ICONS[name]}</svg>')


# Detailed side-profile running shoe (toe pointing right), à la the sample
# poster's tagline icon. Wide viewBox, drawn as clean line art.
SNEAKER = (
    # one continuous silhouette: heel -> outsole bottom -> toe -> vamp ->
    # tongue -> collar opening -> back to heel collar top
    '<path d="M10 16.5 C8 18 8 21 8 25 C8 29 9 31.5 11 33 '
    'C24 34 44 34.2 56 33.4 C61 33 64.6 31.4 65 29 '
    'C65.3 27 64 25.6 61 25 C54 23.5 45 21.5 38 19.6 '
    'C34 18.4 31.5 16.6 30 15.1 C28.6 13.7 26.6 14 25.6 15.6 '
    'C24.6 17.1 22 18 19.6 17.6 C16.6 17 13.4 15.8 10 16.5 Z"/>'
    # midsole line: a single internal stroke separating sole from upper
    '<path d="M11 30 C24 31.2 44 31.4 57 30 C60 29.4 62.5 28.6 64 27.6"/>'
    # collar opening accent
    '<path d="M19.8 17.6 C22 18.2 24.5 18 26 16.8"/>'
    # side stripe (swoosh)
    '<path d="M15 27.5 C26 24 40 23.6 53 27"/>'
    # laces
    '<path d="M29 17.5 L32.5 16"/><path d="M31.5 18.8 L35 17.3"/>'
    '<path d="M34 20 L37.5 18.5"/><path d="M36.5 21 L40 19.5"/>'
)


def sneaker(width=150, color="currentColor", sw=1.4):
    return (f'<svg width="{width}" viewBox="0 0 72 40" fill="none" '
            f'stroke="{color}" stroke-width="{sw}" stroke-linecap="round" '
            f'stroke-linejoin="round">{SNEAKER}</svg>')


def _fonts():
    return open(FONTS_CSS).read() if os.path.exists(FONTS_CSS) else ""


CSS = """
:root{
  --bg:#f7f4ef; --ink:#15120d; --moss:#565b2c; --navy:#21405f;
  --steel:#5d7488; --sand:#a99c83; --clay:#b06a38; --line:#ddd7c8;
  --muted:#857c69; --soft:#4b463b; --track:#e9e4d8;
  --sans:'Archivo',system-ui,Arial,sans-serif; --serif:'Source Serif 4',Georgia,serif;
}
*{box-sizing:border-box;margin:0;padding:0}
body{background:#cfc9ba;font-family:var(--sans);color:var(--ink);-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.poster{width:1080px;margin:0 auto;background:var(--bg);padding:62px 72px 52px}

.head{position:relative;min-height:174px}
h1{font-weight:800;font-size:94px;line-height:.96;letter-spacing:-3.5px;white-space:nowrap}
.daterange{position:absolute;top:9px;right:0;text-align:right;font-size:16px;font-weight:700;letter-spacing:1.5px;color:var(--moss)}
.daterange .rule{width:60px;height:3px;background:var(--moss);margin:9px 0 0 auto}
.kicker{width:78px;height:5px;background:var(--moss);margin:24px 0 18px}
.sub{font-family:var(--serif);font-size:21px;line-height:1.5;color:#3c382f}

.stats{display:flex;justify-content:space-between;margin:44px 0 6px}
.stat{display:flex;flex-direction:column}
.stat .ic{width:56px;height:56px;border-radius:50%;background:#efece4;display:flex;align-items:center;justify-content:center;margin-bottom:16px}
.stat .big{font-size:84px;font-weight:800;line-height:1;letter-spacing:-3px}
.stat .name{font-size:16px;font-weight:700;letter-spacing:.8px;margin-top:11px}
.stat .meta{font-size:16px;margin-top:6px}
.moss{color:var(--moss)} .navy{color:var(--navy)} .steel{color:var(--steel)} .clay{color:var(--clay)} .sand{color:var(--sand)}

.subrule{border:0;border-top:1px solid var(--line);margin:26px 0}
.second{display:flex;justify-content:space-between}
.second .item{display:flex;align-items:center;gap:15px}
.second .ic{color:var(--moss)}
.second .num{font-size:46px;font-weight:800;letter-spacing:-1.5px;line-height:1}
.second .lab{font-size:13px;line-height:1.2;color:var(--muted);text-transform:uppercase;letter-spacing:.5px}

.milestones{margin:32px 0 4px;background:#f2efe7;border:1px solid var(--line);border-radius:12px;padding:22px 30px 18px}
.mhead{font-size:14px;font-weight:800;letter-spacing:2px;color:var(--clay);margin-bottom:16px}
.mrow{display:flex;align-items:center}
.mitem{flex:1;padding:2px 30px}
.mitem:first-child{padding-left:2px}
.mitem:last-child{padding-right:2px}
.mitem+.mitem{border-left:1px solid var(--line)}
.m4{display:flex;align-items:center;gap:13px}
.m4 .n{font-size:54px;font-weight:800;letter-spacing:-2px;color:var(--clay);line-height:.85}
.m4 .t{font-size:15px;font-weight:700;line-height:1.15}
.tag{display:inline-block;font-size:11px;font-weight:800;letter-spacing:.6px;color:#fff;background:var(--clay);border-radius:20px;padding:3px 12px;margin-bottom:10px}
.mcard .nm{font-size:21px;font-weight:800;letter-spacing:-.4px}
.mcard .dt{font-size:13.5px;color:var(--muted);margin-top:3px;font-family:var(--serif)}
.mall{margin-top:16px;padding-top:13px;border-top:1px dashed var(--line);font-size:14px;color:var(--soft);font-family:var(--serif)}
.mall b{color:var(--ink);font-weight:700;font-family:var(--sans)}

.cols{display:grid;grid-template-columns:1fr 1fr;gap:50px;margin-top:38px}
.col h2{font-size:26px;font-weight:800;letter-spacing:.2px;border-bottom:2px solid var(--ink);padding-bottom:10px}
.col .note{font-family:var(--serif);font-style:italic;color:var(--muted);font-size:14px;margin:7px 0 20px}
.row{display:grid;grid-template-columns:30px 1fr auto;gap:13px;align-items:center;margin-bottom:17px}
.row .ic{color:#fff;width:30px;height:30px;border-radius:50%;display:flex;align-items:center;justify-content:center}
.row .lbl{font-size:15px;font-weight:700}
.row .lbl small{display:block;font-weight:400;color:var(--muted);font-size:12.5px;margin-top:2px;font-family:var(--serif)}
.row .val{font-size:23px;font-weight:800;text-align:right;letter-spacing:-1px}
.row .val small{font-size:12.5px;font-weight:400;color:var(--muted);margin-left:6px;letter-spacing:0}
.bar{grid-column:2/4;height:9px;background:var(--track);border-radius:6px;overflow:hidden;margin-top:-7px}
.bar > i{display:block;height:100%;border-radius:6px}
.foot-note{display:flex;align-items:center;gap:12px;color:var(--soft);font-size:14.5px;font-family:var(--serif);font-style:italic;border-top:1px dashed var(--line);padding-top:15px;margin-top:4px}
.foot-note svg{color:var(--moss)}

.tagline{display:flex;align-items:center;gap:28px;border:1px solid var(--line);border-radius:12px;padding:24px 32px;margin-top:42px}
.tagline .big-ic{color:var(--moss)}
.tagline .txt{font-family:var(--serif);font-size:22px;line-height:1.45}
.tagline .accent{width:60px;height:4px;background:var(--moss);margin-top:11px}
"""


def bar(frac, color):
    return f'<div class="bar"><i style="width:{max(4, frac*100):.0f}%;background:{color}"></i></div>'


def hero(ic, cls, big, name, meta, ic_size=28):
    return (f'<div class="stat"><div class="ic">{icon(ic, ic_size)}</div>'
            f'<div class="big {cls}">{big}</div>'
            f'<div class="name">{name}</div><div class="meta {cls}">{meta}</div></div>')


def mix_row(ic, color, label, sub, value, frac):
    return (f'<div class="row"><div class="ic" style="background:{color}">{icon(ic, 17, "#fff", 1.8)}</div>'
            f'<div class="lbl">{label}<small>{sub}</small></div>'
            f'<div class="val" style="color:{color}">{value}</div>{bar(frac, color)}</div>')


def muscle_row(ic, label, sessions, frac):
    c = "var(--moss)"
    return (f'<div class="row"><div class="ic" style="background:{c}">{icon(ic, 16, "#fff", 1.7)}</div>'
            f'<div class="lbl">{label}</div>'
            f'<div class="val" style="color:{c}">{sessions}<small>sessions</small></div>{bar(frac, c)}</div>')


def main():
    d = summarize()
    s, mo, r, sw, yo, wa, tot = (d["strength"], d["mobility"], d["runs"],
                                 d["swims"], d["yoga"], d["walks"], d["total"])
    N = tot["n"]
    span = f"{tot['start'].strftime('%b %-d').upper()} - {tot['end'].strftime('%b %-d, %Y').upper()}"

    heroes = (
        hero("dumbbell", "moss", s["n"], "STRENGTH", f"{s['hr']:.0f} hours", 30)
        + hero("shoe", "navy", r["n"], "RUNS", f"{r['km']:.0f} km / {r['hr']:.0f} hr", 30)
        + hero("stretch", "clay", mo["n"], "MOBILITY", f"{mo['hr']:.0f} hours", 30)
        + hero("swim", "steel", sw["n"], "SWIMS", f"{sw['km']:.1f} km", 30)
    )

    mix = (
        mix_row("dumbbell", "var(--moss)", "Strength", f"{s['hr']:.0f} hr across {s['n']} sessions", s["n"], s["n"]/N)
        + mix_row("shoe", "var(--navy)", "Running", f"{r['km']:.0f} km / {r['hr']:.0f} hr", r["n"], r["n"]/N)
        + mix_row("stretch", "var(--clay)", "Mobility &amp; stability", f"{mo['hr']:.0f} hr", mo["n"], mo["n"]/N)
        + mix_row("swim", "var(--steel)", "Swimming", f"{sw['km']:.1f} km / {sw['hr']:.1f} hr", sw["n"], sw["n"]/N)
        + mix_row("lotus", "var(--sand)", "Yoga", f"{yo['hr']:.1f} hr", yo["n"], yo["n"]/N)
    )

    mg_icon = {"legs": "legs", "pull": "pull", "push": "push", "core": "core", "cardio": "cardio"}
    denom = s["n"] or 1  # bar width = share of all strength sessions
    muscle = "".join(
        muscle_row(mg_icon.get(m, "dumbbell"), m.capitalize(), c, c/denom) for m, c in d["muscle"]
    )

    cards = "".join(
        f'<div class="mitem mcard"><span class="tag">{race["label"].upper()}</span>'
        f'<div class="nm">{race["name"]}</div>'
        f'<div class="dt">{race["when"]} &middot; {race["detail"]}</div></div>'
        for race in RACES if race["highlight"]
    )
    all_races = " &middot; ".join(race["name"] for race in RACES)
    milestones = (
        '<div class="milestones"><div class="mhead">RACE MILESTONES</div><div class="mrow">'
        f'<div class="mitem"><div class="m4"><span class="n">{len(RACES)}</span>'
        '<span class="t">races<br>this year</span></div></div>'
        f'{cards}</div>'
        f'<div class="mall"><b>All four:</b> {all_races}</div></div>'
    )

    body = f"""
<div class="poster">
  <div class="head">
    <h1>{HEADLINE}</h1>
    <div class="daterange">{span}<div class="rule"></div></div>
  </div>
  <div class="kicker"></div>
  <div class="sub">{SUBTITLE}</div>

  <div class="stats">{heroes}</div>

  <hr class="subrule">
  <div class="second">
    <div class="item"><span class="ic">{icon('clock', 32)}</span><div class="num">{tot['hr']:.0f}</div><div class="lab">total hours<br>of movement</div></div>
    <div class="item"><span class="ic">{icon('calendar', 32)}</span><div class="num">{tot['n']}</div><div class="lab">activities<br>logged</div></div>
    <div class="item"><span class="ic">{icon('mountain', 32)}</span><div class="num">{tot['elev']:.0f}<span style="font-size:20px"> m</span></div><div class="lab">elevation gain<br>across all activities</div></div>
  </div>

  {milestones}

  <div class="cols">
    <div class="col">
      <h2>TRAINING MIX</h2>
      <div class="note">By activity, share of all activities</div>
      {mix}
      <div class="foot-note">{icon('mountain', 22)} Plus {wa['n']} walks &amp; hikes ({wa['km']:.0f} km / {wa['hr']:.0f} hr) of easy mileage.</div>
    </div>
    <div class="col">
      <h2>WHAT STRENGTH COVERED</h2>
      <div class="note">Sessions touching each focus</div>
      {muscle}
    </div>
  </div>

  <div class="tagline">
    <span class="big-ic">{sneaker(168, 'var(--moss)', 1.4)}</span>
    <div class="txt">{TAGLINE}<div class="accent"></div></div>
  </div>
</div>
"""
    html = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<title>{PAGE_TITLE}</title><style>{_fonts()}{CSS}</style></head>"
            f"<body>{body}</body></html>")
    with open(OUTPUT, "w") as f:
        f.write(html)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
