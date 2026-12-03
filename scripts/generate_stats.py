#!/usr/bin/env python3
"""Generate a GitHub stats SVG card (Tokyo Night theme) from the GitHub GraphQL API.

Usage: python scripts/generate_stats.py <output.svg>
Env:   GITHUB_TOKEN (required), GH_USER (required)
Standard library only: no pip install needed on the runner.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape

API_URL = "https://api.github.com/graphql"

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    name
    login
    contributionsCollection { totalCommitContributions }
    pullRequests { totalCount }
    issues { totalCount }
    repositoriesContributedTo(
      first: 1
      contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]
    ) { totalCount }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false) {
      nodes { stargazerCount }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""

# Tokyo Night palette (same as github-readme-stats "tokyonight" theme)
THEME = {
    "bg": "#1a1b27",
    "title": "#70a5fd",
    "icon": "#bf91f3",
    "text": "#38bdae",
    "muted": "#565f89",
}


def graphql(token: str, variables: dict) -> dict:
    """Run the GraphQL query and return the 'user' object."""
    payload = json.dumps({"query": QUERY, "variables": variables}).encode()
    req = urllib.request.Request(
        API_URL,
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-stats-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if "errors" in body:
        raise RuntimeError(json.dumps(body["errors"], indent=2))
    return body["data"]["user"]


def fetch_stats(token: str, login: str) -> dict:
    """Collect all stats, paging through owned repositories to sum stars."""
    stars = 0
    cursor = None
    first_page = None
    while True:
        user = graphql(token, {"login": login, "cursor": cursor})
        first_page = first_page or user
        repos = user["repositories"]
        stars += sum(node["stargazerCount"] for node in repos["nodes"])
        if not repos["pageInfo"]["hasNextPage"]:
            break
        cursor = repos["pageInfo"]["endCursor"]

    return {
        "name": first_page["name"] or first_page["login"],
        "Total stars": stars,
        "Commits (last 12 months)": first_page["contributionsCollection"]["totalCommitContributions"],
        "Pull requests": first_page["pullRequests"]["totalCount"],
        "Issues": first_page["issues"]["totalCount"],
        "Contributed to (last year)": first_page["repositoriesContributedTo"]["totalCount"],
    }


def render_svg(stats: dict) -> str:
    """Build the SVG card as a string."""
    rows = [(k, v) for k, v in stats.items() if k != "name"]
    width, row_h, top = 420, 28, 70
    height = top + row_h * len(rows) + 30
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    title = escape(f"{stats['name']}'s GitHub Stats")

    lines = []
    for i, (label, value) in enumerate(rows):
        y = top + i * row_h
        lines.append(
            f'<circle cx="32" cy="{y - 5}" r="5" fill="{THEME["icon"]}"/>'
            f'<text x="48" y="{y}" class="label">{escape(label)}:</text>'
            f'<text x="{width - 30}" y="{y}" class="value" text-anchor="end">{value:,}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{title}">
  <style>
    .title {{ font: 600 18px 'Segoe UI', Ubuntu, sans-serif; fill: {THEME["title"]}; }}
    .label {{ font: 600 14px 'Segoe UI', Ubuntu, sans-serif; fill: {THEME["text"]}; }}
    .value {{ font: 700 14px 'Segoe UI', Ubuntu, sans-serif; fill: {THEME["text"]}; }}
    .foot  {{ font: 400 10px 'Segoe UI', Ubuntu, sans-serif; fill: {THEME["muted"]}; }}
  </style>
  <rect x="0.5" y="0.5" rx="6" width="{width - 1}" height="{height - 1}" fill="{THEME["bg"]}" stroke="#2a2e3f"/>
  <text x="25" y="38" class="title">{title}</text>
  {''.join(lines)}
  <text x="{width - 20}" y="{height - 12}" class="foot" text-anchor="end">Updated {updated}</text>
</svg>
"""


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage: generate_stats.py <output.svg>")
    token = os.environ.get("GITHUB_TOKEN")
    login = os.environ.get("GH_USER")
    if not token or not login:
        sys.exit("GITHUB_TOKEN and GH_USER must be set")

    svg = render_svg(fetch_stats(token, login))
    out = sys.argv[1]
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
