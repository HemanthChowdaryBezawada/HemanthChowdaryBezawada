#!/usr/bin/env python3
"""Refresh the profile README activity block and its compact SVG chart.

Uses only public GitHub repository/event endpoints. No private repository data,
tokens beyond the Actions-provided read token, or third-party services are used.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
PROJECTS = ROOT / "profile" / "projects.json"
SVG = ROOT / "assets" / "activity.svg"
USERNAME = os.environ.get("GITHUB_USERNAME", "HemanthChowdaryBezawada")
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN")


def github_get(path: str):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "profile-readme-updater",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = urllib.request.Request(API + path, headers=headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_public_events():
    # Events API is bounded by GitHub's public API retention/window limits.
    events = github_get(f"/users/{USERNAME}/events/public?per_page=100")
    return events if isinstance(events, list) else []


def render_activity(events):
    now = datetime.now(timezone.utc)
    start = now.date() - timedelta(days=27)
    counts = Counter()
    recent_lines = []
    event_total = 0
    for event in events:
        created = event.get("created_at")
        if not created:
            continue
        try:
            day = datetime.fromisoformat(created.replace("Z", "+00:00")).date()
        except ValueError:
            continue
        if day >= start:
            counts[day.isoformat()] += 1
            event_total += 1
        if len(recent_lines) < 5:
            repo = event.get("repo", {}).get("name", "")
            event_type = event.get("type", "Activity").replace("Event", "")
            if repo:
                recent_lines.append(f"- **{event_type}** · [{repo}]"
                                    f"(https://github.com/{repo}) · {day.isoformat()}")
    days = [(start + timedelta(days=i)) for i in range(28)]
    values = [counts[d.isoformat()] for d in days]
    max_value = max(values, default=0)
    bars = []
    for i, value in enumerate(values):
        height = 5 if max_value == 0 else max(5, round(34 * value / max_value))
        x = 24 + i * 18
        y = 54 - height
        opacity = 0.22 if value == 0 else 0.35 + 0.65 * value / max_value
        bars.append(
            f'<rect x="{x}" y="{y}" width="11" height="{height}" rx="3" '
            f'fill="#5277a8" opacity="{opacity:.2f}">'
            f'<title>{days[i].isoformat()}: {value} public events</title></rect>'
        )
    label = f"{event_total} public events in the last 28 days"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="560" height="104" viewBox="0 0 560 104" role="img" aria-labelledby="title desc">
<title id="title">Recent public GitHub activity</title>
<desc id="desc">{escape(label)}. Daily event counts.</desc>
<rect x="0.5" y="0.5" width="559" height="103" rx="10" fill="#f8fafc" stroke="#e2e8f0"/>
<text x="20" y="22" fill="#334155" font-family="Arial, sans-serif" font-size="11" font-weight="600">LAST 28 DAYS</text>
<text x="540" y="22" text-anchor="end" fill="#64748b" font-family="Arial, sans-serif" font-size="10">{escape(label)}</text>
{''.join(bars)}
<text x="24" y="77" fill="#64748b" font-family="Arial, sans-serif" font-size="9">{days[0].strftime('%b %d')}</text>
<text x="540" y="77" text-anchor="end" fill="#64748b" font-family="Arial, sans-serif" font-size="9">{days[-1].strftime('%b %d')}</text>
<text x="20" y="93" fill="#94a3b8" font-family="Arial, sans-serif" font-size="8">Public GitHub events only · API window may be limited</text>
</svg>
"""
    SVG.parent.mkdir(parents=True, exist_ok=True)
    SVG.write_text(svg, encoding="utf-8")

    if not recent_lines:
        recent_lines = ["_No recent public events were returned by GitHub._"]
    return "\n".join(recent_lines)


def main():
    README.parent.mkdir(parents=True, exist_ok=True)
    if not README.exists() or not PROJECTS.exists():
        raise SystemExit("README.md or profile/projects.json is missing")

    events = fetch_public_events()
    recent = render_activity(events)
    text = README.read_text(encoding="utf-8")
    replacement = "<!-- ACTIVITY:START -->\n" + recent + "\n<!-- ACTIVITY:END -->"
    updated, count = re.subn(
        r"<!-- ACTIVITY:START -->.*?<!-- ACTIVITY:END -->",
        lambda _match: replacement,
        text,
        flags=re.DOTALL,
    )
    if count != 1:
        raise SystemExit("Expected exactly one activity marker block in README.md")
    README.write_text(updated, encoding="utf-8")
    print(f"Updated profile with {len(events)} public events from the API response.")


if __name__ == "__main__":
    main()
