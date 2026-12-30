#!/usr/bin/env python3
"""Regenerate the profile Downloads cards (dark + light, transparent).

Pure Python 3 standard library. Reads GITHUB_USER (default Blank2007) and an
optional GITHUB_TOKEN, sums GitHub release asset download_count values for
cuktech-ultra-tray and DroidExtend (every asset, including .sig files), and
writes:

  assets/downloads-dark.svg
  assets/downloads-light.svg

fafu-campus-assistant is intentionally omitted. Total is the sum of the two
listed repositories only.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
USER = os.environ.get("GITHUB_USER") or "Blank2007"
TOKEN = os.environ.get("GITHUB_TOKEN") or ""
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.environ.get("OUTPUT_DIR") or os.path.join(ROOT, "assets")

REPOS = ["cuktech-ultra-tray", "DroidExtend"]

THEMES = {
    "dark": {
        "title": "#f0f6fc",
        "text": "#f0f6fc",
        "bar": "#f0f6fc",
        "stripe": "#6e7681",
        "panel": "#161b22",
        "panel_opacity": "0.92",
        "stroke": "#f0f6fc",
        "stroke_opacity": "0.12",
    },
    "light": {
        "title": "#1f2328",
        "text": "#24292f",
        "bar": "#24292f",
        "stripe": "#afb8c1",
        "panel": "#f6f8fa",
        "panel_opacity": "0.92",
        "stroke": "#d0d7de",
        "stroke_opacity": "1",
    },
}

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', monospace"


def api_get(url):
    req = urllib.request.Request(url)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", f"{USER}-profile-downloads")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8")), resp.headers.get("Link", "")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise SystemExit(f"GitHub API error {e.code} for {url}: {body}")


def next_link(link_header):
    for part in (link_header or "").split(","):
        section = part.strip()
        if section.endswith('rel="next"'):
            return section[section.find("<") + 1 : section.find(">")]
    return None


def paginate(url):
    items = []
    while url:
        data, link = api_get(url)
        if not isinstance(data, list):
            break
        items.extend(data)
        url = next_link(link)
    return items


def repo_download_count(repo):
    url = (
        f"{API}/repos/{urllib.parse.quote(USER)}/{urllib.parse.quote(repo)}"
        f"/releases?per_page=100"
    )
    total = 0
    assets = 0
    for release in paginate(url):
        for asset in release.get("assets") or []:
            total += int(asset.get("download_count") or 0)
            assets += 1
    return total, assets


def collect_counts():
    counts = {}
    asset_counts = {}
    for repo in REPOS:
        counts[repo], asset_counts[repo] = repo_download_count(repo)
    return counts, asset_counts


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def row_tops(n_rows):
    # Keep the same panel as the 4-row commit-share card and space the rows evenly.
    first, last = 148, 276
    if n_rows <= 1:
        return [first]
    step = (last - first) / (n_rows - 1)
    return [first + i * step for i in range(n_rows)]


def render_svg(theme_name, counts):
    t = THEMES[theme_name]
    total = sum(counts[repo] for repo in REPOS)
    rows = [(repo, counts[repo], False) for repo in REPOS]
    rows.append(("Total", total, True))

    W, H = 1200, 390
    panel = (38, 104, 1162, 356)
    row_h = 29
    bar_x0, track_w = 500, 500
    label_x = 62
    count_right = 1136
    tops = row_tops(len(rows))

    out = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="Downloads {total}">'
    )
    out.append(f"<title>Downloads {total}</title>")
    out.append(
        "<defs>"
        f'<pattern id="stripes-{theme_name}" patternUnits="userSpaceOnUse" width="9" height="9" '
        'patternTransform="rotate(45)">'
        f'<line x1="0" y1="0" x2="0" y2="9" stroke="{t["stripe"]}" stroke-width="1.6" stroke-opacity="0.85"/>'
        "</pattern>"
        "</defs>"
    )
    # No outer background rect: the canvas stays transparent for dark and light pages.
    out.append(
        f'<text x="40" y="68" font-family="{SANS}" font-size="36" font-weight="700" '
        f'fill="{t["title"]}">Downloads</text>'
    )
    out.append(
        f'<rect x="{panel[0]}" y="{panel[1]}" width="{panel[2] - panel[0]}" height="{panel[3] - panel[1]}" rx="16" '
        f'fill="{t["panel"]}" fill-opacity="{t["panel_opacity"]}" '
        f'stroke="{t["stroke"]}" stroke-opacity="{t["stroke_opacity"]}" stroke-width="1"/>'
    )
    for i, (name, n, is_total) in enumerate(rows):
        y = tops[i]
        baseline = y + row_h / 2
        weight = "700" if is_total else "500"
        fill_w = track_w if is_total else (track_w * n / total if total else 0)
        out.append(
            f'<text x="{label_x}" y="{baseline:.1f}" dominant-baseline="central" font-family="{MONO}" '
            f'font-size="28" font-weight="{weight}" fill="{t["text"]}">{esc(name)}</text>'
        )
        out.append(
            f'<rect x="{bar_x0}" y="{y:.1f}" width="{track_w}" height="{row_h}" fill="url(#stripes-{theme_name})"/>'
        )
        if fill_w > 0:
            out.append(
                f'<rect x="{bar_x0}" y="{y:.1f}" width="{fill_w:.2f}" height="{row_h}" fill="{t["bar"]}"/>'
            )
        out.append(
            f'<text x="{count_right}" y="{baseline:.1f}" dominant-baseline="central" text-anchor="end" '
            f'font-family="{MONO}" font-size="28" font-weight="{weight}" fill="{t["text"]}">{n}</text>'
        )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    counts, asset_counts = collect_counts()
    total = sum(counts[repo] for repo in REPOS)
    os.makedirs(ASSETS, exist_ok=True)
    for theme in ("dark", "light"):
        path = os.path.join(ASSETS, f"downloads-{theme}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(render_svg(theme, counts))
        print("wrote", path)
    summary = {
        "user": USER,
        "repos": {
            repo: {"downloads": counts[repo], "assets": asset_counts[repo]}
            for repo in REPOS
        },
        "total": total,
    }
    print(json.dumps(summary, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
