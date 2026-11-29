#!/usr/bin/env python3
"""Refresh the profile's public GitHub activity overview.

The visualization uses GitHub's public Events API. Its percentages describe the
mix of public events returned by that API, not GitHub's complete contribution
statistics. Private repositories and private activity are never queried.
"""
from __future__ import annotations

import json
import os
import re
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

EVENT_CATEGORY = {
    "PullRequestReviewEvent": "code_review",
    "PullRequestReviewCommentEvent": "code_review",
    "CommitCommentEvent": "code_review",
    "PushEvent": "commits",
    "IssuesEvent": "issues",
    "IssueCommentEvent": "issues",
    "PullRequestEvent": "pull_requests",
}
CATEGORY_LABELS = {
    "code_review": "Code review",
    "commits": "Commits",
    "issues": "Issues",
    "pull_requests": "Pull requests",
}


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
    # Public Events API is a recent, bounded activity feed (up to 100 events).
    events = github_get(f"/users/{USERNAME}/events/public?per_page=100")
    return events if isinstance(events, list) else []


def percentage_mix(counts: Counter) -> dict[str, int]:
    total = sum(counts.values())
    if not total:
        return {key: 0 for key in CATEGORY_LABELS}
    exact = {key: counts[key] * 100 / total for key in CATEGORY_LABELS}
    result = {key: int(value) for key, value in exact.items()}
    remaining = 100 - sum(result.values())
    order = sorted(exact, key=lambda key: exact[key] - result[key], reverse=True)
    for key in order[:remaining]:
        result[key] += 1
    return result


def short_repo_name(full_name: str, limit: int = 34) -> str:
    if len(full_name) <= limit:
        return full_name
    return full_name[: limit - 1] + "…"


def build_activity_svg(events):
    now = datetime.now(timezone.utc)
    start_date = now.date() - timedelta(days=27)
    counts = Counter()
    repositories = []
    recent_lines = []
    seen_repositories = set()

    for event in events:
        event_type = event.get("type", "")
        category = EVENT_CATEGORY.get(event_type)
        created = event.get("created_at", "")
        if not category or not created:
            continue
        try:
            event_date = datetime.fromisoformat(created.replace("Z", "+00:00")).date()
        except ValueError:
            continue
        if event_date < start_date:
            continue

        repo = event.get("repo", {}).get("name", "")
        # Do not let profile README maintenance appear as a contribution.
        if repo.lower() == f"{USERNAME}/{USERNAME}".lower():
            continue

        counts[category] += 1
        if repo and repo not in seen_repositories:
            seen_repositories.add(repo)
            repositories.append(repo)

        if repo and len(recent_lines) < 5:
            label = CATEGORY_LABELS[category]
            recent_lines.append(
                f"- **{label}** · [{repo}](https://github.com/{repo}) · {event_date.isoformat()}"
            )

    mix = percentage_mix(counts)
    repo_rows = []
    if repositories:
        for index, repo in enumerate(repositories[:4]):
            y = 153 + index * 58
            name = escape(short_repo_name(repo))
            repo_rows.append(
                f'<text x="66" y="{y}" fill="#79baff" font-family="Arial, sans-serif" '
                f'font-size="23" font-weight="600">{name}</text>'
            )
    else:
        repo_rows.append(
            '<text x="66" y="157" fill="#aeb7c5" font-family="Arial, sans-serif" '
            'font-size="17">No recent public contribution activity found.</text>'
        )

    # Four-axis radar. The percentages are intentionally the event mix, not
    # normalized ranks or lifetime contribution totals.
    cx, cy, radius = 890, 222, 132
    points = {
        "code_review": (cx, cy - radius * mix["code_review"] / 100),
        "issues": (cx + radius * mix["issues"] / 100, cy),
        "pull_requests": (cx, cy + radius * mix["pull_requests"] / 100),
        "commits": (cx - radius * mix["commits"] / 100, cy),
    }
    point_list = " ".join(f"{x:.1f},{y:.1f}" for x, y in points.values())
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#f8fafc" stroke="#35db72" stroke-width="4"/>'
        for x, y in points.values()
    )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="430" viewBox="0 0 1200 430" role="img" aria-labelledby="title desc">
<title id="title">Activity overview</title>
<desc id="desc">Repositories with recent public contributions and event mix: {mix['code_review']} percent code review, {mix['commits']} percent commits, {mix['issues']} percent issues, and {mix['pull_requests']} percent pull requests.</desc>
<rect x="1" y="1" width="1198" height="428" rx="10" fill="#05070d" stroke="#b7c0cd" stroke-width="1.7"/>
<text x="34" y="55" fill="#f3f4f6" font-family="Arial, sans-serif" font-size="24" font-weight="600">Activity overview</text>
<line x1="600" y1="28" x2="600" y2="402" stroke="#b7c0cd" stroke-width="1.5"/>
<g>
  <rect x="37" y="103" width="25" height="25" rx="3" fill="none" stroke="#aeb7c5" stroke-width="2"/>
  <path d="M42 109h15M42 115h15M42 121h9M44 128v7l5-3 5 3v-7" fill="none" stroke="#aeb7c5" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="78" y="123" fill="#f3f4f6" font-family="Arial, sans-serif" font-size="23" font-weight="600">Contributed to</text>
  {''.join(repo_rows)}
  <text x="42" y="380" fill="#8994a5" font-family="Arial, sans-serif" font-size="12">Recent 28-day window · Public repositories only</text>
</g>
<g>
  <line x1="748" y1="{cy}" x2="1032" y2="{cy}" stroke="#35db72" stroke-width="3.5" stroke-linecap="round"/>
  <line x1="{cx}" y1="82" x2="{cx}" y2="362" stroke="#35db72" stroke-width="3.5" stroke-linecap="round"/>
  <polygon points="{point_list}" fill="#35db72" fill-opacity=".45" stroke="#35db72" stroke-width="2"/>
  {dots}
  <text x="{cx}" y="34" text-anchor="middle" fill="#b9c1ce" font-family="Arial, sans-serif" font-size="21">{mix['code_review']}%</text>
  <text x="{cx}" y="59" text-anchor="middle" fill="#b9c1ce" font-family="Arial, sans-serif" font-size="21">Code review</text>
  <text x="726" y="210" text-anchor="end" fill="#b9c1ce" font-family="Arial, sans-serif" font-size="21">{mix['commits']}%</text>
  <text x="726" y="236" text-anchor="end" fill="#b9c1ce" font-family="Arial, sans-serif" font-size="21">Commits</text>
  <text x="1050" y="210" fill="#b9c1ce" font-family="Arial, sans-serif" font-size="21">{mix['issues']}%</text>
  <text x="1050" y="236" fill="#b9c1ce" font-family="Arial, sans-serif" font-size="21">Issues</text>
  <text x="{cx}" y="390" text-anchor="middle" fill="#b9c1ce" font-family="Arial, sans-serif" font-size="21">{mix['pull_requests']}%</text>
  <text x="{cx}" y="415" text-anchor="middle" fill="#b9c1ce" font-family="Arial, sans-serif" font-size="21">Pull requests</text>
</g>
</svg>
"""
    SVG.parent.mkdir(parents=True, exist_ok=True)
    SVG.write_text(svg, encoding="utf-8")

    if not recent_lines:
        recent_lines = ["_No recent public contribution events were returned by GitHub._"]
    return "\n".join(recent_lines), mix, repositories


def main():
    if not README.exists() or not PROJECTS.exists():
        raise SystemExit("README.md or profile/projects.json is missing")

    events = fetch_public_events()
    recent, mix, repositories = build_activity_svg(events)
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
    print(
        f"Updated activity overview: {len(repositories)} repositories; "
        f"event mix {mix}; {len(events)} events fetched."
    )


if __name__ == "__main__":
    main()
