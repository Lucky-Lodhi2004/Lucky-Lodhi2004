#!/usr/bin/env python3
"""
Generates animated neofetch-style GitHub profile SVGs (dark_mode.svg & light_mode.svg)
with a pure-CSS spinning 3D ASCII donut (donut.c math, zero JS).
"""

import math
import os
import time
from datetime import date
from xml.sax.saxutils import escape

import requests

# ---------------------------------------------------------------------------
# 1. PROFILE & ANIMATION CONFIG (Edit your details here)
# ---------------------------------------------------------------------------
CONFIG = {
    "username": "Lucky-Lodhi2004",
    "header": "lucky@github",
    "birthday": date(2004, 1, 1),  # <-- Update to your exact DOB (YYYY, M, D)
    "os": "Linux Mint, Ubuntu",
    "host": "Remote",
    "kernel": "AI Backend & MLOps Engineer",
    "ide": "VS Code, Antigravity IDE",
    "lang_prog": "Python, Go, C, C++, JS, TS, SQL",
    "lang_comp": "HTML, CSS, JSON, LaTeX, YAML",
    "lang_real": "English, Hindi",
    "hobby_sw": "LLMs, Inference Engines, OSS",
    "hobby_hw": "Cloud GPUs, Distributed Systems",
    "website": "luckyslodhi.me",
    "email": "contact@luckyslodhi.me",
    "twitter": "@luckyzz_here",
    "github": "Lucky-Lodhi2004",
}

# Animation controls (CSS keyframes update automatically from these)
NUM_FRAMES = 70
DURATION_S = 5.0

# Fallback stats used when running locally without ACCESS_TOKEN
FALLBACK_STATS = {
    "repos": 42,
    "contributed": 48,
    "stars": 1,
    "commits": 1659,
    "followers": 5,
    "loc_net": 0,
    "loc_add": 0,
    "loc_del": 0,
}

THEMES = {
    "dark_mode.svg": {
        "bg": "#161b22",
        "border": "#30363d",
        "donut": "#c9d1d9",
        "text": "#c9d1d9",
        "key": "#ffa657",
        "value": "#a5d6ff",
        "muted": "#484f58",
        "add": "#3fb950",
        "del": "#f85149",
    }
}

# ---------------------------------------------------------------------------
# 2. 3D SPINNING ASCII DONUT (Andy Sloane's donut.c math)
# ---------------------------------------------------------------------------
LUMINANCE = ".,-~:;=!*#$@"


def render_donut_frame(A: float, B: float, width: int = 42, height: int = 22) -> list[str]:
    """Render one frame of the 3D torus into a width x height ASCII grid."""
    buf = [" "] * (width * height)
    zbuf = [0.0] * (width * height)

    sinA, cosA = math.sin(A), math.cos(A)
    sinB, cosB = math.sin(B), math.cos(B)

    theta = 0.0
    while theta < 6.2831853:
        costheta = math.cos(theta)
        sintheta = math.sin(theta)
        h = costheta + 2.0  # R2 = 2, R1 = 1

        phi = 0.0
        while phi < 6.2831853:
            sinphi = math.sin(phi)
            cosphi = math.cos(phi)

            D = 1.0 / (sinphi * h * sinA + sintheta * cosA + 5.0)
            t = sinphi * h * cosA - sintheta * sinA

            x = int(width / 2 + 28.0 * D * (cosphi * h * cosB - t * sinB))
            y = int(height / 2 + 14.0 * D * (cosphi * h * sinB + t * cosB))
            idx = x + width * y

            lum = int(
                8.0
                * (
                    (sintheta * sinA - sinphi * costheta * cosA) * cosB
                    - sinphi * costheta * sinA
                    - sintheta * cosA
                    - cosphi * costheta * sinB
                )
            )

            if 0 <= y < height and 0 <= x < width and D > zbuf[idx]:
                zbuf[idx] = D
                buf[idx] = LUMINANCE[max(0, min(len(LUMINANCE) - 1, lum))]

            phi += 0.02
        theta += 0.07

    return ["".join(buf[r * width : (r + 1) * width]).rstrip() for r in range(height)]


def build_donut_svg_frames(
    num_frames: int = NUM_FRAMES,
    duration_s: float = DURATION_S,
    x_origin: int = 22,
    y_origin: float = 96.0,
    line_height: float = 15.6,
) -> str:
    """
    Generate N seamless frames using a 2:1 rotation ratio (A: 4pi, B: 2pi),
    matching donut.c's A+=0.04, B+=0.02 tumble with zero loop seam.
    """
    step_s = duration_s / num_frames
    groups = []

    for f in range(num_frames):
        A = 4.0 * math.pi * f / num_frames
        B = 2.0 * math.pi * f / num_frames
        lines = render_donut_frame(A, B)

        # Negative delay puts frame 0 on-screen immediately at t=0
        delay = 0.0 if f == 0 else -(duration_s - f * step_s)

        tspans = []
        for row_idx, line in enumerate(lines):
            if line:
                y_pos = y_origin + row_idx * line_height
                tspans.append(
                    f'<tspan x="{x_origin}" y="{y_pos:.1f}">{escape(line)}</tspan>'
                )

        groups.append(
            f'  <g class="donut-frame" style="animation-delay: {delay:.4f}s">\n'
            f'    <text class="donut" xml:space="preserve">{"".join(tspans)}</text>\n'
            f"  </g>"
        )

    return "\n".join(groups)


# ---------------------------------------------------------------------------
# 3. LIVE GITHUB STATS (GraphQL API)
# ---------------------------------------------------------------------------
def graphql(query: str, variables: dict, token: str, retries: int = 3) -> dict:
    for attempt in range(retries):
        resp = requests.post(
            "https://api.github.com/graphql",
            json={"query": query, "variables": variables},
            headers={"Authorization": f"bearer {token}"},
            timeout=30,
        )
        if resp.status_code in (502, 503, 504) and attempt < retries - 1:
            time.sleep(2 ** attempt)
            continue
        resp.raise_for_status()
        data = resp.json()
        if "errors" in data:
            raise RuntimeError(data["errors"])
        return data["data"]


def fetch_github_stats(username: str) -> dict:
    token = os.getenv("ACCESS_TOKEN") or os.getenv("GITHUB_TOKEN")
    if not token:
        print("No ACCESS_TOKEN set; using fallback stats.")
        return FALLBACK_STATS.copy()

    # 1) Profile basics, follower count, contributed repos, account creation year
    user_q = """
    query($login: String!) {
      user(login: $login) {
        id
        createdAt
        followers { totalCount }
        repositories(ownerAffiliations: OWNER) { totalCount }
        repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, REPOSITORY]) {
          totalCount
        }
      }
    }
    """
    user = graphql(user_q, {"login": username}, token)["user"]
    user_id = user["id"]
    start_year = int(user["createdAt"][:4])
    end_year = date.today().year

    # 2) Total commits across all active years
    commits_q = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          restrictedContributionsCount
        }
      }
    }
    """
    total_commits = 0
    for yr in range(start_year, end_year + 1):
        c = graphql(
            commits_q,
            {
                "login": username,
                "from": f"{yr}-01-01T00:00:00Z",
                "to": f"{yr}-12-31T23:59:59Z",
            },
            token,
        )["user"]["contributionsCollection"]
        total_commits += c["totalCommitContributions"] + c["restrictedContributionsCount"]

    # 3) Lightweight repo list (no commit history) to count stars & skip forks
    repos_meta_q = """
    query($login: String!, $cursor: String) {
      user(login: $login) {
        repositories(ownerAffiliations: OWNER, first: 100, after: $cursor) {
          pageInfo { hasNextPage endCursor }
          nodes {
            name
            stargazerCount
            isFork
          }
        }
      }
    }
    """
    stars = 0
    non_fork_repos = []
    cursor = None
    while True:
        page = graphql(
            repos_meta_q, {"login": username, "cursor": cursor}, token
        )["user"]["repositories"]
        for repo in page["nodes"]:
            stars += repo["stargazerCount"]
            if not repo["isFork"]:
                non_fork_repos.append(repo["name"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    # 4) Fetch LOC one non-fork repo at a time so GitHub never times out
    repo_loc_q = """
    query($login: String!, $name: String!, $authorId: ID!, $cursor: String) {
      repository(owner: $login, name: $name) {
        defaultBranchRef {
          target {
            ... on Commit {
              history(first: 100, author: {id: $authorId}, after: $cursor) {
                pageInfo { hasNextPage endCursor }
                nodes { additions deletions }
              }
            }
          }
        }
      }
    }
    """
    loc_add = 0
    loc_del = 0
    for repo_name in non_fork_repos:
        loc_cursor = None
        try:
            while True:
                repo_data = graphql(
                    repo_loc_q,
                    {
                        "login": username,
                        "name": repo_name,
                        "authorId": user_id,
                        "cursor": loc_cursor,
                    },
                    token,
                )["repository"]
                if not repo_data or not repo_data.get("defaultBranchRef"):
                    break
                target = repo_data["defaultBranchRef"].get("target")
                if not target or "history" not in target:
                    break
                history = target["history"]
                for commit in history["nodes"]:
                    loc_add += commit["additions"]
                    loc_del += commit["deletions"]
                if not history["pageInfo"]["hasNextPage"]:
                    break
                loc_cursor = history["pageInfo"]["endCursor"]
        except requests.exceptions.HTTPError as err:
            print(f"Skipping LOC for {repo_name} due to API error: {err}")

    owned_repos = user["repositories"]["totalCount"]
    contributed_repos = owned_repos + user["repositoriesContributedTo"]["totalCount"]

    return {
        "repos": owned_repos,
        "contributed": contributed_repos,
        "stars": stars,
        "commits": total_commits,
        "followers": user["followers"]["totalCount"],
        "loc_net": loc_add - loc_del,
        "loc_add": loc_add,
        "loc_del": loc_del,
    }


# ---------------------------------------------------------------------------
# 4. NEOFETCH ALIGNMENT & SVG RENDERING
# ---------------------------------------------------------------------------
PANEL_WIDTH = 62


def format_uptime(bday: date) -> str:
    today = date.today()
    years = today.year - bday.year
    months = today.month - bday.month
    days = today.day - bday.day
    if days < 0:
        prev_month = today.month - 1 or 12
        prev_year = today.year if today.month > 1 else today.year - 1
        days_in_prev = (date(today.year, today.month, 1) - date(prev_year, prev_month, 1)).days
        days += days_in_prev
        months -= 1
    if months < 0:
        months += 12
        years -= 1
    return f"{years} years, {months} months, {days} days"


def make_section_header(title: str, width: int = PANEL_WIDTH) -> str:
    prefix = f"{title} "
    dashes = "-" * max(2, width - len(prefix))
    return f'<tspan class="text">{escape(prefix)}</tspan><tspan class="muted">{dashes}</tspan>'


def make_kv_row(key: str, value: str, width: int = PANEL_WIDTH) -> str:
    dots_count = max(2, width - len(key) - len(value) - 4)
    dots = "." * dots_count
    return (
        f'<tspan class="muted">.</tspan>'
        f'<tspan class="key">{escape(key)}</tspan>'
        f'<tspan class="muted">: {dots} </tspan>'
        f'<tspan class="value">{escape(value)}</tspan>'
    )


def make_dual_stat_row(
    k1: str, v1: str, k2: str, v2: str, left_w: int = 37, right_w: int = 22
) -> str:
    d1 = "." * max(2, left_w - len(k1) - len(v1) - 4)
    d2 = "." * max(2, right_w - len(k2) - len(v2) - 3)
    return (
        f'<tspan class="muted">.</tspan>'
        f'<tspan class="key">{escape(k1)}</tspan>'
        f'<tspan class="muted">: {d1} </tspan>'
        f'<tspan class="value">{escape(v1)}</tspan>'
        f'<tspan class="muted"> | </tspan>'
        f'<tspan class="key">{escape(k2)}</tspan>'
        f'<tspan class="muted">: {d2} </tspan>'
        f'<tspan class="value">{escape(v2)}</tspan>'
    )


def make_loc_row(net: int, add: int, dele: int, width: int = PANEL_WIDTH) -> str:
    key = "Lines of Code on GitHub"
    net_s = f"{net:,}"
    add_s = f"{add:,}++"
    del_s = f"{dele:,}--"
    tail_len = len(f"{net_s} ( {add_s}, {del_s} )")
    dots = "." * max(2, width - len(key) - tail_len - 4)
    return (
        f'<tspan class="muted">.</tspan>'
        f'<tspan class="key">{key}</tspan>'
        f'<tspan class="muted">: {dots} </tspan>'
        f'<tspan class="value">{net_s}</tspan>'
        f'<tspan class="text"> ( </tspan>'
        f'<tspan class="add">{add_s}</tspan>'
        f'<tspan class="text">, </tspan>'
        f'<tspan class="del">{del_s}</tspan>'
        f'<tspan class="text"> )</tspan>'
    )


def build_info_panel(stats: dict, x: int = 385) -> str:
    rows = [
        ("line", make_section_header(CONFIG["header"])),
        ("line", make_kv_row("OS", CONFIG["os"])),
        ("line", make_kv_row("Uptime", format_uptime(CONFIG["birthday"]))),
        ("line", make_kv_row("Host", CONFIG["host"])),
        ("line", make_kv_row("Kernel", CONFIG["kernel"])),
        ("line", make_kv_row("IDE", CONFIG["ide"])),
        ("gap", ""),
        ("line", make_kv_row("Languages.Programming", CONFIG["lang_prog"])),
        ("line", make_kv_row("Languages.Computer", CONFIG["lang_comp"])),
        ("line", make_kv_row("Languages.Real", CONFIG["lang_real"])),
        ("gap", ""),
        ("line", make_kv_row("Hobbies.Software", CONFIG["hobby_sw"])),
        ("line", make_kv_row("Hobbies.Hardware", CONFIG["hobby_hw"])),
        ("gap", ""),
        ("line", make_section_header("- Contact")),
        ("line", make_kv_row("Website", CONFIG["website"])),
        ("line", make_kv_row("Email.Personal", CONFIG["email"])),
        ("line", make_kv_row("X.Twitter", CONFIG["twitter"])),
        ("line", make_kv_row("GitHub", CONFIG["github"])),
        ("gap", ""),
        ("line", make_section_header("- GitHub Stats")),
        (
            "line",
            make_dual_stat_row(
                "Repos",
                f'{stats["repos"]} {{Contributed: {stats["contributed"]}}}',
                "Stars",
                f'{stats["stars"]:,}',
            ),
        ),
        (
            "line",
            make_dual_stat_row(
                "Commits",
                f'{stats["commits"]:,}',
                "Followers",
                f'{stats["followers"]:,}',
            ),
        ),
        ("line", make_loc_row(stats["loc_net"], stats["loc_add"], stats["loc_del"])),
    ]

    y = 42.0
    out = []
    for kind, content in rows:
        if kind == "gap":
            y += 14.0
        else:
            out.append(
                f'    <text x="{x}" y="{y:.1f}" class="info" xml:space="preserve">{content}</text>'
            )
            y += 20.5
    return "\n".join(out)


def render_svg(
    theme: dict,
    donut_frames_svg: str,
    info_panel_svg: str,
    num_frames: int = NUM_FRAMES,
    duration_s: float = DURATION_S,
) -> str:
    frame_pct = 100.0 / num_frames
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="960" height="530" viewBox="0 0 960 530">
  <style>
    .bg {{ fill: {theme["bg"]}; stroke: {theme["border"]}; stroke-width: 1.5; }}
    .donut {{
      font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
      font-size: 13px;
      fill: {theme["donut"]};
      white-space: pre;
    }}
    .info {{
      font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
      font-size: 14.5px;
      white-space: pre;
    }}
    .text {{ fill: {theme["text"]}; }}
    .key {{ fill: {theme["key"]}; }}
    .value {{ fill: {theme["value"]}; }}
    .muted {{ fill: {theme["muted"]}; }}
    .add {{ fill: {theme["add"]}; }}
    .del {{ fill: {theme["del"]}; }}

    .donut-frame {{
      opacity: 0;
      animation: donut-spin {duration_s}s steps(1, end) infinite;
    }}
    @keyframes donut-spin {{
      0% {{ opacity: 1; }}
      {frame_pct:.4f}% {{ opacity: 0; }}
      100% {{ opacity: 0; }}
    }}
  </style>

  <rect x="1" y="1" width="958" height="528" rx="15" class="bg" />

  <!-- Animated 3D ASCII Donut -->
{donut_frames_svg}

  <!-- Neofetch Profile Info -->
  <g>
{info_panel_svg}
  </g>
</svg>
"""


def main() -> None:
    stats = fetch_github_stats(CONFIG["username"])
    donut_svg = build_donut_svg_frames(num_frames=NUM_FRAMES, duration_s=DURATION_S)
    info_svg = build_info_panel(stats)

    for filename, theme in THEMES.items():
        svg = render_svg(theme, donut_svg, info_svg, NUM_FRAMES, DURATION_S)
        with open(filename, "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"Wrote {filename} ({len(svg) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
