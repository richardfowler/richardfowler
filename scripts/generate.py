"""Generate the SVG assets for the GitHub profile README.

Pulls data from the GitHub GraphQL API and draws everything in code:
animated header, stats card, languages card and a 3D (isometric)
contribution graph. Runs daily via GitHub Actions.

Env:
  GH_TOKEN   token used for the API. With a personal access token that can
             read private repositories, private work is included.
  GH_USER    GitHub login (default: richardfowler)
  DEMO=1     render with fake data, without calling the API (local preview)
"""

import datetime as dt
import json
import os
import random
import urllib.request
from html import escape
from pathlib import Path

USER = os.environ.get("GH_USER", "richardfowler")
OUT = Path(__file__).resolve().parent.parent / "assets"

# Imediato palette + GitHub dark surfaces
NAVY = "#001F40"
GREEN = "#008D60"
TEAL = "#00A9AC"
LIGHT = "#FAFAFA"
BG = "#0d1117"
CARD = "#161b22"
BORDER = "#30363d"
MUTED = "#8b949e"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    name
    createdAt
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        isPrivate
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


# ---------------------------------------------------------------- data

def gql(variables):
    token = os.environ["GH_TOKEN"]
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise RuntimeError(payload["errors"])
    return payload["data"]["user"]


def fetch():
    user, repos, cursor = None, [], None
    while True:
        page = gql({"login": USER, "cursor": cursor})
        user = user or page
        repos += page["repositories"]["nodes"]
        info = page["repositories"]["pageInfo"]
        if not info["hasNextPage"]:
            break
        cursor = info["endCursor"]
    cc = user["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    langs = {}
    for repo in repos:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            size, color = langs.get(name, (0, e["node"]["color"] or MUTED))
            langs[name] = (size + e["size"], color)
    return {
        "name": user["name"] or USER,
        "total": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "repos": len(repos),
        "private": sum(r["isPrivate"] for r in repos),
        "stars": sum(r["stargazerCount"] for r in repos),
        "followers": user["followers"]["totalCount"],
        "days": days,
        "langs": langs,
    }


def demo():
    random.seed(7)
    today = dt.date.today()
    start = today - dt.timedelta(days=364 + (today.weekday() + 1) % 7)
    days = []
    for i in range((today - start).days + 1):
        d = start + dt.timedelta(days=i)
        n = 0 if random.random() < 0.35 else int(random.expovariate(0.25))
        days.append({"date": d.isoformat(), "contributionCount": n})
    return {
        "name": "Richard Benetti Fowler", "total": sum(d["contributionCount"] for d in days),
        "commits": 312, "prs": 41, "issues": 3, "repos": 7, "private": 2, "stars": 2,
        "followers": 5, "days": days,
        "langs": {"TypeScript": (460000, "#3178c6"), "JavaScript": (370000, "#f1e05a"),
                  "CSS": (167000, "#663399"), "Python": (40000, "#3572A5"),
                  "C": (21000, "#555555"), "HTML": (1300, "#e34c26")},
    }


def streaks(days):
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    tail = counts[:-1] if counts and counts[-1] == 0 else counts  # today may be empty yet
    for c in reversed(tail):
        if not c:
            break
        current += 1
    return current, longest


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


# ---------------------------------------------------------------- svgs

def header(data):
    roles = [
        "Building internal tools at Imediato",
        "AI &amp; Automation",
        "Software Engineering Student",
        "Self-taught builder · JavaScript, TypeScript, Python",
    ]
    n = len(roles)
    per = 3.0
    total = per * n
    texts, css = [], []
    for i, role in enumerate(roles):
        a, b = i / n * 100, (i + 1) / n * 100
        css.append(
            f"@keyframes r{i}{{0%,{a:.2f}%{{opacity:0;transform:translateY(8px)}}"
            f"{a + 2:.2f}%,{b - 3:.2f}%{{opacity:1;transform:translateY(0)}}"
            f"{b - 1:.2f}%,100%{{opacity:0;transform:translateY(-8px)}}}}"
            f".r{i}{{animation:r{i} {total}s infinite;opacity:0}}"
        )
        texts.append(f'<text class="role r{i}" x="50%" y="152" text-anchor="middle">{role}</text>')
    # drifting "data packets" across a route line (logistics nod)
    dots = "".join(
        f'<circle r="3" fill="{c}"><animateMotion dur="{d}s" begin="{b}s" repeatCount="indefinite" '
        f'path="M-20 205 C 300 175, 600 235, 1220 200"/></circle>'
        for c, d, b in [(TEAL, 9, 0), (GREEN, 11, 2.5), (LIGHT, 13, 5), (TEAL, 10, 7)]
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="240" viewBox="0 0 1200 240">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{NAVY}"/><stop offset="1" stop-color="#00142b"/>
  </linearGradient>
  <linearGradient id="txt" x1="0" x2="1">
    <stop offset="0" stop-color="{TEAL}"><animate attributeName="stop-color" values="{TEAL};{GREEN};{TEAL}" dur="6s" repeatCount="indefinite"/></stop>
    <stop offset="1" stop-color="{LIGHT}"/>
  </linearGradient>
  <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
    <path d="M32 0H0V32" fill="none" stroke="#ffffff" stroke-opacity=".05"/>
  </pattern>
</defs>
<style>
  .name{{font:700 54px {FONT};fill:url(#txt)}}
  .role{{font:500 24px {FONT};fill:{LIGHT}}}
  .hello{{font:500 18px {FONT};fill:{TEAL};letter-spacing:4px}}
  {''.join(css)}
  @media (prefers-reduced-motion: reduce){{.role{{animation:none}}.r0{{opacity:1}}}}
</style>
<rect width="1200" height="240" rx="18" fill="url(#bg)"/>
<rect width="1200" height="240" rx="18" fill="url(#grid)"/>
<path d="M-20 205 C 300 175, 600 235, 1220 200" fill="none" stroke="{TEAL}" stroke-opacity=".35" stroke-width="2" stroke-dasharray="6 8">
  <animate attributeName="stroke-dashoffset" from="0" to="-28" dur="1.5s" repeatCount="indefinite"/>
</path>
{dots}
<text class="hello" x="50%" y="62" text-anchor="middle">HI, I'M</text>
<text class="name" x="50%" y="118" text-anchor="middle">{escape(data["name"])}</text>
{''.join(texts)}
</svg>"""


def card(title, width, height, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<style>
  .t{{font:600 18px {FONT};fill:{TEAL}}}
  .l{{font:400 14px {FONT};fill:{MUTED}}}
  .v{{font:700 26px {FONT};fill:{LIGHT}}}
  .s{{font:600 13px {FONT};fill:{LIGHT}}}
  .f{{animation:f .8s ease-out both}}
  @keyframes f{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
</style>
<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="12" fill="{CARD}" stroke="{BORDER}"/>
<text class="t" x="24" y="38">{title}</text>
{body}
</svg>"""


def stats_card(data):
    current, longest = streaks(data["days"])
    items = [
        ("Contributions (last year)", data["total"]),
        ("Commits (last year)", data["commits"]),
        ("Pull requests", data["prs"]),
        ("Repositories", f'{data["repos"]} ({data["private"]} private)' if data["private"] else data["repos"]),
        ("Current streak", plural(current, "day")),
        ("Longest streak", plural(longest, "day")),
    ]
    body = []
    for i, (label, value) in enumerate(items):
        col, row = i % 2, i // 2
        x, y = 24 + col * 230, 80 + row * 62
        body.append(
            f'<g class="f" style="animation-delay:{i * 0.12:.2f}s">'
            f'<text class="v" x="{x}" y="{y}">{escape(str(value))}</text>'
            f'<text class="l" x="{x}" y="{y + 20}">{label}</text></g>'
        )
    return card("GitHub at a glance", 480, 270, "".join(body))


def langs_card(data):
    langs = sorted(data["langs"].items(), key=lambda kv: kv[1][0], reverse=True)[:6]
    total = sum(v[0] for _, v in langs) or 1
    x, bar = 24, []
    for name, (size, color) in langs:
        w = max(size / total * 432, 2)
        bar.append(f'<rect x="{x:.1f}" y="58" width="{w:.1f}" height="10" fill="{color}"/>')
        x += w
    rows = []
    for i, (name, (size, color)) in enumerate(langs):
        col, row = i % 2, i // 2
        cx, cy = 30 + col * 220, 108 + row * 34
        rows.append(
            f'<g class="f" style="animation-delay:{i * 0.1:.2f}s">'
            f'<circle cx="{cx}" cy="{cy - 5}" r="6" fill="{color}"/>'
            f'<text class="s" x="{cx + 14}" y="{cy}">{escape(name)}</text>'
            f'<text class="l" x="{cx + 150}" y="{cy}" text-anchor="end">{size / total * 100:.1f}%</text></g>'
        )
    body = (
        f'<clipPath id="c"><rect x="24" y="58" width="432" height="10" rx="5"/></clipPath>'
        f'<g clip-path="url(#c)">{"".join(bar)}</g>{"".join(rows)}'
        f'<text class="l" x="24" y="250">By code size across my own repositories'
        f'{" (private included)" if data["private"] else ""}</text>'
    )
    return card("Most used languages", 480, 270, body)


def contrib_3d(data):
    days = data["days"]
    max_c = max((d["contributionCount"] for d in days), default=1) or 1
    first = dt.date.fromisoformat(days[0]["date"])
    offset = (first.weekday() + 1) % 7  # Sunday = row 0
    cw, ch = 12.0, 6.0  # half-width and half-height of an isometric tile
    ox, oy = 100, 70
    levels = ["#1b2430", "#0a4d3c", GREEN, "#00b07c", TEAL]
    cells = []
    for i, d in enumerate(days):
        idx = i + offset
        week, dow = idx // 7, idx % 7
        c = d["contributionCount"]
        lvl = 0 if c == 0 else min(4, 1 + int(c / max_c * 3.999))
        h = 2 + (c / max_c) ** 0.7 * 70 if c else 2
        x = ox + (week - dow) * cw
        y = oy + (week + dow) * ch
        cells.append((week + dow, week, x, y, h, levels[lvl], c, d["date"]))
    cells.sort(key=lambda t: (t[0], t[1]))
    parts = []
    for _, week, x, y, h, color, c, date in cells:
        top = f"{x},{y - h} {x + cw},{y - h + ch} {x},{y - h + 2 * ch} {x - cw},{y - h + ch}"
        left = f"{x - cw},{y - h + ch} {x},{y - h + 2 * ch} {x},{y + 2 * ch} {x - cw},{y + ch}"
        right = f"{x + cw},{y - h + ch} {x},{y - h + 2 * ch} {x},{y + 2 * ch} {x + cw},{y + ch}"
        delay = week * 0.025
        parts.append(
            f'<g class="b" style="animation-delay:{delay:.3f}s"><title>{date}: {c} contributions</title>'
            f'<polygon points="{left}" fill="{color}" filter="url(#dk1)"/>'
            f'<polygon points="{right}" fill="{color}" filter="url(#dk2)"/>'
            f'<polygon points="{top}" fill="{color}"/></g>'
        )
    current, longest = streaks(days)
    best = max(days, key=lambda d: d["contributionCount"])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="510" viewBox="0 0 1000 510">
<defs>
  <filter id="dk1"><feComponentTransfer><feFuncR type="linear" slope=".72"/><feFuncG type="linear" slope=".72"/><feFuncB type="linear" slope=".72"/></feComponentTransfer></filter>
  <filter id="dk2"><feComponentTransfer><feFuncR type="linear" slope=".5"/><feFuncG type="linear" slope=".5"/><feFuncB type="linear" slope=".5"/></feComponentTransfer></filter>
</defs>
<style>
  .t{{font:600 20px {FONT};fill:{TEAL}}}
  .l{{font:400 14px {FONT};fill:{MUTED}}}
  .v{{font:700 30px {FONT};fill:{LIGHT}}}
  .b{{animation:g .6s ease-out both}}
  @keyframes g{{from{{opacity:0;transform:translateY(-14px)}}to{{opacity:1;transform:none}}}}
  @media (prefers-reduced-motion: reduce){{.b{{animation:none}}}}
</style>
<rect x=".5" y=".5" width="999" height="509" rx="14" fill="{CARD}" stroke="{BORDER}"/>
<text class="t" x="30" y="44">Contributions in 3D · last 12 months</text>
<g transform="translate(0,40)">{''.join(parts)}</g>
<g transform="translate(680,130)">
  <text class="v" x="0" y="0">{data["total"]}</text><text class="l" x="0" y="22">contributions</text>
  <text class="v" x="140" y="0">{longest}</text><text class="l" x="140" y="22">longest streak</text>
  <text class="v" x="0" y="80">{current}</text><text class="l" x="0" y="102">current streak</text>
  <text class="v" x="140" y="80">{best["contributionCount"]}</text><text class="l" x="140" y="102">best day</text>
</g>
</svg>"""


def main():
    data = demo() if os.environ.get("DEMO") else fetch()
    OUT.mkdir(exist_ok=True)
    files = {
        "header.svg": header(data),
        "stats.svg": stats_card(data),
        "languages.svg": langs_card(data),
        "contributions-3d.svg": contrib_3d(data),
    }
    for name, svg in files.items():
        (OUT / name).write_text(svg, encoding="utf-8")
        print("wrote", OUT / name)


if __name__ == "__main__":
    main()
