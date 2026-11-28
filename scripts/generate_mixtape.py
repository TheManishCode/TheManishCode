#!/usr/bin/env python3
"""Refresh the cassette mixtape SVGs from a GitHub user's public profile."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", XLINK)
USER = os.environ.get("GITHUB_USERNAME", "themanishcode")
TEMPLATES = Path(__file__).parent / "templates"
ASSETS = Path("assets")

LANGUAGES = {
    "python": ("lg-python", "#3572A5"),
    "javascript": ("lg-javascript", "#f1e05a"),
    "typescript": ("lg-typescript", "#3178c6"),
}

def fetch(url):
    headers = {"User-Agent": "github-readme-mixtape", "Accept": "application/vnd.github+json"}
    if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)

def contributions():
    url = f"https://github-contributions-api.jogruber.de/v4/{urllib.parse.quote(USER)}?y=last"
    try:
        data = fetch(url)
        daily = data.get("contributions", [])
        weekly = Counter()
        for item in daily:
            d = date.fromisoformat(item["date"])
            weekly[d.isocalendar().week + 54 * (d.year % 2)] += int(item.get("count", 0))
        last = date.today() - timedelta(days=363)
        bins = []
        for n in range(52):
            start = last + timedelta(days=7*n)
            bins.append(sum(int(item.get("count", 0)) for item in daily
                            if start <= date.fromisoformat(item["date"]) < start + timedelta(days=7)))
        return int(data.get("total", {}).get("lastYear", sum(bins))), bins
    except (urllib.error.URLError, ValueError, TypeError, KeyError):
        return None, []

def local(tag):
    return f"{{{SVG}}}{tag}"

def text_value(node):
    return "".join(node.itertext())

def set_text(node, value):
    node.text = value
    for child in list(node):
        node.remove(child)

def shorten(value, limit=28):
    return value if len(value) <= limit else value[:limit-1] + "…"

def icon_for(language):
    return LANGUAGES.get((language or "").lower())

def update_template(mode, person, repos, total, weekly):
    root = ET.parse(TEMPLATES / f"{mode}.svg").getroot()
    ns = "{" + SVG + "}"
    children = list(root)

    # Strip the preview layer and service branding from the source artwork.
    for child in children:
        if child.tag == ns + "g" and child.attrib.get("aria-label", "").startswith("Pro preview"):
            root.remove(child)
        elif child.tag == ns + "rect" and child.attrib.get("x") == "0" and child.attrib.get("y") == "0" and child.attrib.get("opacity") == ".58":
            root.remove(child)
        elif child.tag == ns + "text" and text_value(child).lower() == "gitskins.com":
            root.remove(child)

    display_name = person.get("name") or person.get("login") or USER
    primary = repos[0]
    primary_language = primary.get("language") or "Code"
    primary_name = primary["name"]
    year = datetime.now().year
    root.set("aria-label", f"{display_name}'s repositories as a mixtape")

    by_y_name = {96 + 30*i: repos[i] if i < len(repos) else None for i in range(8)}
    by_y_star = dict(by_y_name)
    for node in list(root.iter(ns + "text")):
        val = text_value(node)
        x, y = node.attrib.get("x"), node.attrib.get("y")
        if val == "Manish P": set_text(node, shorten(display_name, 24))
        elif val == "Greatest hits, 2026": set_text(node, f"Greatest hits, {year}")
        elif val == "SIDE A · PYTHON": set_text(node, f"SIDE A · {primary_language.upper()}")
        elif val == "vtu-diary-extension" and x == "70": set_text(node, shorten(primary_name, 34))
        elif val == "★ 1 · JavaScript" and x == "420":
            set_text(node, f"★ {primary.get('stargazers_count', 0)} · {primary_language}")
        elif x == "555" and y and int(float(y)) in by_y_name:
            repo = by_y_name[int(float(y))]
            if repo: set_text(node, shorten(repo["name"]))
        elif x == "530" and y and int(float(y)) in by_y_name:
            repo = by_y_name[int(float(y))]
            if repo: set_text(node, shorten(repo["name"]))
        elif x == "860" and y and int(float(y)) in by_y_star:
            repo = by_y_star[int(float(y))]
            if repo: set_text(node, f"★ {repo.get('stargazers_count', 0)}")
        elif val.startswith("equalizer: 52 weeks of contributions"):
            set_text(node, f"equalizer: 52 weeks of contributions · {total:,} total" if total is not None else "equalizer: 52 weeks of contributions")

    # Keep the reference's badge layout, but make each badge match live language data.
    rows_by_y = {96 + 30*i: repos[i] for i in range(min(8, len(repos)))}
    for i, child in enumerate(list(root)):
        if child.tag != ns + "rect" or child.attrib.get("x") != "530":
            continue
        row_y = int(float(child.attrib.get("y", "0"))) + 13
        repo = rows_by_y.get(row_y)
        if not repo:
            continue
        language = repo.get("language")
        icon = icon_for(language)
        child.attrib["fill"] = icon[1] if icon else "#6e7681"
        child.attrib["width"] = "17"
        if i + 1 < len(list(root)) and list(root)[i+1].tag == ns + "use":
            use = list(root)[i+1]
            if icon:
                use.set("href", "#" + icon[0]); use.set("{" + XLINK + "}href", "#" + icon[0])
            else:
                root.remove(use)
        else:
            # Add a compact monogram badge for languages without a bundled icon.
            badge = ET.Element(ns + "text", {"x":"538.5", "y":str(row_y+5), "fill":"#ffffff", "text-anchor":"middle", "font-size":"8", "font-weight":"700", "font-family":"sans-serif"})
            badge.text = (language or "?")[:1].upper()
            root.insert(list(root).index(child)+1, badge)

    # The reference's third track has no badge; add one so its live repository language is represented too.
    for node in list(root.iter(ns + "text")):
        y = node.attrib.get("y")
        x = node.attrib.get("x")
        if x != "530" or not y:
            continue
        row_y = int(float(y))
        repo = rows_by_y.get(row_y)
        if not repo:
            continue
        icon = icon_for(repo.get("language"))
        badge = ET.Element(ns + "rect", {"x":"530", "y":str(row_y-13), "width":"17", "height":"17", "rx":"3.7", "fill":icon[1] if icon else "#6e7681"})
        position = list(root).index(node)
        root.insert(position, badge)
        if icon:
            use = ET.Element(ns + "use", {"x":"532.9", "y":str(row_y-10.1), "width":"11.2", "height":"11.2", "fill":"#ffffff", "href":"#"+icon[0], "{"+XLINK+"}href":"#"+icon[0]})
            root.insert(position+1, use)
        else:
            monogram = ET.Element(ns + "text", {"x":"538.5", "y":str(row_y+5), "fill":"#ffffff", "text-anchor":"middle", "font-size":"8", "font-weight":"700", "font-family":"sans-serif"})
            monogram.text = (repo.get("language") or "?")[:1].upper()
            root.insert(position+1, monogram)
        node.set("x", "555")

    # Update cassette's Python mark when the main project uses another bundled language.
    primary_icon = icon_for(primary_language)
    if primary_icon:
        for node in root.iter(ns + "use"):
            if node.attrib.get("x") == "74" and node.attrib.get("y") == "72":
                node.set("href", "#" + primary_icon[0]); node.set("{" + XLINK + "}href", "#" + primary_icon[0])

    # Map the 52 live weekly counts onto the existing full-width contribution graph.
    bars = [node for node in root.iter(ns + "rect") if 30 <= float(node.attrib.get("x", "-1")) <= 850 and node.attrib.get("width") == "12.8" and float(node.attrib.get("y", "999")) >= 340]
    if weekly and bars:
        maximum = max(weekly) or 1
        bars.sort(key=lambda n: float(n.attrib["x"]))
        for bar, count in zip(bars, weekly):
            height = 6 + round(90 * count / maximum)
            bar.set("height", str(height)); bar.set("y", str(440-height))
            bar.set("opacity", f"{0.45 + 0.55*count/maximum:.2f}")

    return ET.tostring(root, encoding="unicode", xml_declaration=True)

def main():
    encoded = urllib.parse.quote(USER)
    person = fetch(f"https://api.github.com/users/{encoded}")
    repos = fetch(f"https://api.github.com/users/{encoded}/repos?per_page=100&type=owner&sort=updated")
    repos = [r for r in repos if not r.get("fork") and not r.get("archived")]
    repos.sort(key=lambda r: (r.get("stargazers_count", 0), r.get("updated_at", "")), reverse=True)
    if not repos:
        raise SystemExit(f"No public repositories found for {USER}")
    total, weekly = contributions()
    ASSETS.mkdir(parents=True, exist_ok=True)
    for mode, filename in (("dark", "mixtape.svg"), ("light", "mixtape-light.svg")):
        (ASSETS / filename).write_text(update_template(mode, person, repos[:8], total, weekly), encoding="utf-8")
    print(f"Updated assets/mixtape.svg and assets/mixtape-light.svg from @{USER}: {len(repos)} repositories")

if __name__ == "__main__":
    main()
