#!/usr/bin/env python3
"""Refresh profile stats and featured-project pixel cards from public GitHub data."""
import copy
import base64
import html
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from io import BytesIO
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageOps
import qrcode

from generate_mixtape import SVG, USER, contributions, fetch

ET.register_namespace("", SVG)
TEMPLATE = Path(__file__).parent / "templates" / "pixel-card.svg"
ASSETS = Path("assets")

PROJECTS = [
    {
        "repo": "MemoryLab",
        "file": "featured-memorylab.svg",
        "title": "MemoryLab",
        "description": [
            "A security-first lab for LLM memory.",
            "Compare agent runs, change one",
            "memory variable, replay the result.",
        ],
        "palette": ("#203c55", "#66c7f2", "#3f8fb9"),
    },
    {
        "repo": "PromptWars_Challenge5_todoh",
        "file": "featured-todoh.svg",
        "title": "to;doh · event planner",
        "description": [
            "AI helps plan real-world events.",
            "A solver builds the schedule;",
            "validators check the facts.",
        ],
        "palette": ("#472843", "#f58bd1", "#a75291"),
    },
    {
        "repo": "vtu-diary-extension",
        "file": "featured-vtu-diary.svg",
        "title": "vtu-diary-extension",
        "description": [
            "A VTU internship diary assistant.",
            "Bulk JSON uploads, PDF/DOC exports,",
            "and logs that survive popup close.",
        ],
        "palette": ("#6c6528", "#f1e05a", "#9d923b"),
    },
]

def tag(name):
    return f"{{{SVG}}}{name}"

def set_text(node, value):
    node.text = value
    for child in list(node):
        node.remove(child)

def build_card(project, repo):
    root = ET.parse(TEMPLATE).getroot()
    title = project["title"]
    language = repo.get("language") or "Other"
    stars = int(repo.get("stargazers_count", 0))
    dark, bright, mid = project["palette"]
    root.set("aria-label", f"{title}: {' '.join(project['description'])}")
    for node in root.iter():
        for key, value in list(node.attrib.items()):
            if value == "#6c6528": node.set(key, dark)
            elif value == "#f1e05a": node.set(key, bright)
            elif value == "#9d923b": node.set(key, mid)
            elif value == "#3fb950": node.set(key, bright)
    for node in list(root.iter(tag("text"))):
        x, y = node.get("x"), node.get("y")
        if x == "132" and y == "44": set_text(node, title)
        elif x == "132" and y in ("70", "89", "108"):
            set_text(node, project["description"][(int(y)-70)//19])
        elif x == "408" and y == "150": set_text(node, language)
    for node in list(root):
        if node.tag == tag("g") and any(child.get("x") == "132" for child in node if child.tag == tag("rect")):
            root.remove(node)
            star = ET.Element(tag("text"), {"x":"132", "y":"150", "font-family":"ui-monospace,SFMono-Regular,Menlo,Consolas,monospace", "font-size":"13", "font-weight":"700", "fill":bright})
            star.text = f"★ {stars}"
            root.insert(9, star)
            break
    language_icon = {"Python": ("lg-python", "#3572A5"), "JavaScript": ("lg-javascript", "#f1e05a"), "TypeScript": ("lg-typescript", "#3178c6")}.get(language)
    use = next((node for node in root.iter(tag("use")) if node.get("x") == "315"), None)
    if use is not None and language_icon:
        use.set("href", "#" + language_icon[0])
        use.set("fill", language_icon[1])
    elif use is not None:
        parent = next((node for node in root if use in list(node)), None)
        if parent is not None: parent.remove(use)
    output = ET.tostring(root, encoding="unicode", xml_declaration=True)
    (ASSETS / project["file"]).write_text(output, encoding="utf-8")

def build_hud(user, repos, total):
    originals = [r for r in repos if not r.get("fork")]
    languages = sorted({r.get("language") for r in originals if r.get("language")})
    top_language = max(languages, key=lambda lang: sum(r.get("language") == lang for r in originals)) if languages else "—"
    year = datetime.fromisoformat(user["created_at"].replace("Z", "+00:00")).year
    stats = [
        (str(len(originals)), "ORIGINAL REPOS"),
        (str(len(languages)), "LANGUAGES DETECTED"),
        (f"{total:,}" if total is not None else "—", "CONTRIBUTIONS · 52 WEEKS"),
        (str(year), "ON GITHUB SINCE"),
    ]
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="84" viewBox="0 0 880 84" role="img" aria-label="GitHub profile stats">''',
           '<rect x=".5" y=".5" width="879" height="83" rx="11" fill="#151b23" stroke="#262c36"/>']
    for i, (value, label) in enumerate(stats):
        x = 26 + i*214
        svg.append(f'<text x="{x}" y="39" fill="#f0f6fc" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="27" font-weight="700" letter-spacing="1">{html.escape(value)}</text>')
        svg.append(f'<text x="{x}" y="62" fill="#8b949e" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="9" letter-spacing="1">{html.escape(label)}</text>')
        if i < 3:
            svg.append(f'<path d="M{x+182} 18v48" stroke="#303844"/>')
    svg.append(f'<title>GitHub stats for {html.escape(user.get("name") or USER)}</title></svg>')
    (ASSETS / "profile-hud.svg").write_text("".join(svg), encoding="utf-8")


def build_ascii():
    """Standalone animated ASCII wordmark -> assets/ascii.svg (placed independently in the README)."""
    wordmark = ET.parse(Path(__file__).parent / "templates" / "wordmark.svg").getroot()
    art_group = next(node for node in wordmark if node.tag == tag("g") and node.get("clip-path"))
    art = copy.deepcopy(art_group)
    first_frame = next((node for node in art if node.tag == tag("g")), None)
    if first_frame is not None:
        first_frame.set("opacity", "1")
    root = ET.Element(tag("svg"), {
        "width": "1307", "height": "265", "viewBox": "18 41 1307 265",
        "role": "img", "aria-label": "Animated ASCII wordmark",
    })
    style = ET.SubElement(root, tag("style"))
    style.text = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
    defs = wordmark.find(tag("defs"))
    wipe = next((n for n in defs if n.tag == tag("clipPath") and n.get("id") == "wm-themanishcode-aurora-wipe"), None) if defs is not None else None
    if wipe is not None:
        clip_rect = next((n for n in wipe if n.tag == tag("rect")), None)
        if clip_rect is not None:
            clip_rect.set("width", "1306.4")
        ET.SubElement(root, tag("defs")).append(copy.deepcopy(wipe))
    root.append(art)
    (ASSETS / "ascii.svg").write_text(ET.tostring(root, encoding="unicode", xml_declaration=True), encoding="utf-8")


MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

def _anim(parent, attr, points, total, mode="discrete"):
    """points: [(time_seconds, value)] -> looping SMIL animation over `total` seconds."""
    times, values = [], []
    for t, v in points:
        k = min(max(t / total, 0), 1)
        if times and k < times[-1]:
            k = times[-1]
        times.append(k); values.append(str(v))
    if times[0] > 0:
        times.insert(0, 0); values.insert(0, values[0])
    if times[-1] < 1:
        times.append(1); values.append(values[-1])
    ET.SubElement(parent, tag("animate"), {
        "attributeName": attr, "values": ";".join(values),
        "keyTimes": ";".join(f"{k:.5f}" for k in times),
        "dur": f"{total}s", "begin": "0s", "repeatCount": "indefinite", "calcMode": mode,
    })


def build_terminal():
    """Terminal window (boot sequence of terminal.manishp.dev) -> assets/terminal.svg.

    Commands are run by the visitor via the <details> blocks in the README."""
    W, H, STEP = 500, 320, 18.5
    boot = [
        ("Connecting to Manish Mainframe...", "#58a6ff", 0.4),
        ("Connection established. Bypassing security protocols...", "#58a6ff", 1.3),
        ("Authentication successful. Welcome, GUEST.", "#2ea043", 2.3),
        ("-" * 50, "#c9d1d9", 2.7),
        ("Type 'help' to see a list of available commands.", "#c9d1d9", 3.1),
    ]
    root = ET.Element(tag("svg"), {"width": str(W), "height": str(H), "viewBox": f"0 0 {W} {H}", "role": "img",
        "aria-label": "Terminal: Connecting to Manish Mainframe. Welcome, GUEST. Type 'help' to see a list of available commands."})
    ET.SubElement(root, tag("rect"), {"x": ".5", "y": ".5", "width": str(W-1), "height": str(H-1), "rx": "4", "fill": "#0d1117", "stroke": "#30363d"})
    bar_y = H - 46
    ET.SubElement(root, tag("rect"), {"x": ".5", "y": str(bar_y+.5), "width": str(W-1), "height": "45", "fill": "#0a0e14", "stroke": "#30363d"})
    for k, (value, color, reveal) in enumerate(boot):
        n = ET.SubElement(root, tag("text"), {"x": "20", "y": f"{34 + k*STEP:.1f}", "fill": color, "font-family": MONO, "font-size": "12.5", "xml:space": "preserve"})
        n.text = value
        _anim_once(n, reveal)
    ET.SubElement(root, tag("text"), {"x": "20", "y": f"{bar_y+28}", "fill": "#2ea043", "font-family": MONO, "font-size": "13"}).text = ">"
    hint = ET.SubElement(root, tag("text"), {"x": "52", "y": f"{bar_y+28}", "fill": "#6e7681", "font-family": MONO, "font-size": "12"})
    hint.text = "run a command below  ↓"
    cursor = ET.SubElement(root, tag("rect"), {"x": "36", "y": f"{bar_y+15}", "width": "7", "height": "14", "fill": "#2ea043"})
    ET.SubElement(cursor, tag("animate"), {"attributeName": "opacity", "values": "1;1;0;0", "keyTimes": "0;0.5;0.5;1", "dur": "1.1s", "repeatCount": "indefinite"})
    (ASSETS / "terminal.svg").write_text(ET.tostring(root, encoding="unicode", xml_declaration=True), encoding="utf-8")


def _anim_once(node, reveal, total=None):
    total = total or 4.0
    t = min(reveal / total, 0.99)
    ET.SubElement(node, tag("animate"), {"attributeName": "opacity", "values": "0;0;1;1", "keyTimes": f"0;{t:.4f};{t+0.001:.4f};1",
        "dur": f"{total}s", "begin": "0s", "fill": "freeze", "calcMode": "discrete"})


def build_icons():
    """Outlined circular link icons -> assets/icon-*.svg."""
    def icon(name, body, label):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="56" height="56" viewBox="0 0 56 56" role="img" aria-label="{label}">'
               f'<circle cx="28" cy="28" r="26" fill="none" stroke="#8b949e" stroke-width="2"/>{body}</svg>')
        (ASSETS / f"icon-{name}.svg").write_text(svg, encoding="utf-8")
    g = 'fill="none" stroke="#c9d1d9" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
    icon("portfolio", f'<g {g}><circle cx="28" cy="28" r="11"/><ellipse cx="28" cy="28" rx="4.5" ry="11"/><path d="M17 28h22M19 22h18M19 34h18"/></g>', "Portfolio")
    icon("linkedin", '<g fill="#c9d1d9"><rect x="17" y="24" width="4.5" height="14" rx="1"/><circle cx="19.25" cy="19.5" r="2.7"/>'
         '<path d="M25 24h4.3v2c.8-1.4 2.4-2.4 4.6-2.4 4 0 5.1 2.6 5.1 6.3V38h-4.5v-7c0-1.7-.5-2.8-2.1-2.8-1.7 0-2.4 1.2-2.4 2.9V38H25z"/></g>', "LinkedIn")
    icon("email", f'<g {g}><rect x="16" y="20" width="24" height="17" rx="3"/><path d="M17 22l11 8 11-8"/></g>', "Email")
    icon("x", '<path transform="translate(16 16) scale(.9)" fill="#c9d1d9" d="M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.638 7.584H.474l8.6-9.83L0 1.154h7.594l5.243 6.932ZM17.61 20.644h2.039L6.486 3.24H4.298Z"/>', "X")
    icon("github", '<path transform="translate(15 15) scale(1.1)" fill="#c9d1d9" d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.1.79-.25.79-.56v-2c-3.2.7-3.87-1.37-3.87-1.37-.52-1.33-1.28-1.69-1.28-1.69-1.05-.71.08-.7.08-.7 1.15.08 1.76 1.19 1.76 1.19 1.03 1.76 2.7 1.25 3.36.96.1-.75.4-1.25.73-1.54-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.42-2.69 5.39-5.25 5.68.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z"/>', "GitHub")


def build_about(user, repos, total):
    display = user.get("name") or USER
    root = ET.Element(tag("svg"), {
        "width": "300", "height": "320", "viewBox": "0 0 300 320",
        "role": "img", "aria-label": f"{display}: scannable QR code linking to manishp.dev",
    })
    style = ET.SubElement(root, tag("style"))
    style.text = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"

    # Scannable QR: dark modules on a light field with a quiet zone, centred vertically in a 300x320 canvas.
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, border=0, box_size=1)
    qr.add_data("https://manishp.dev")
    qr.make(fit=True)
    matrix = qr.get_matrix()
    n = len(matrix)
    card = 290.0
    quiet = 3
    pitch = (card - 2*quiet*(card/(n+2*quiet))) / n
    pitch = card / (n + 2*quiet)
    cx, cy = 5.0, (320 - card) / 2
    ET.SubElement(root, tag("rect"), {"x": f"{cx}", "y": f"{cy}", "width": f"{card}", "height": f"{card}", "rx": "14", "fill": "#ffffff"})
    ox, oy = cx + quiet*pitch, cy + quiet*pitch
    path = []
    for row, values in enumerate(matrix):
        for col, dark in enumerate(values):
            if dark:
                path.append(f"M{ox+col*pitch:.3f} {oy+row*pitch:.3f}h{pitch+0.02:.3f}v{pitch+0.02:.3f}h-{pitch+0.02:.3f}z")
    ET.SubElement(root, tag("path"), {"d": "".join(path), "fill": "#0d1117"})
    (ASSETS / "about-panel.svg").write_text(ET.tostring(root, encoding="unicode", xml_declaration=True), encoding="utf-8")

def build_exploring(repos):
    """Two compact, equal-size cards (each linked separately in the README)."""
    sans = "-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif"
    def card(name_file, label, row):
        root = ET.Element(tag("svg"), {"width": "430", "height": "96", "viewBox": "0 0 430 96", "role": "img", "aria-label": label})
        ET.SubElement(root, tag("rect"), {"x": ".5", "y": ".5", "width": "429", "height": "95", "rx": "12", "fill": "#151b23", "stroke": "#262c36"})
        def text(x, y, value, size=12, color="#f0f6fc", weight="400", family=sans, **extra):
            el = ET.SubElement(root, tag("text"), {"x": str(x), "y": str(y), "fill": color, "font-family": family, "font-size": str(size), "font-weight": str(weight), **extra})
            el.text = value
        num, name, desc, lang, color = row
        text(22, 36, "> ALSO EXPLORING " + num, 9, "#3fb950", "700", MONO, **{"letter-spacing": "1.2"})
        ET.SubElement(root, tag("rect"), {"x": "22", "y": "50", "width": "26", "height": "26", "rx": "5", "fill": color})
        text(35, 67, "PY" if lang == "Python" else "C+", 9, "#ffffff", "700", MONO, **{"text-anchor": "middle"})
        text(62, 60, name, 14, "#f0f6fc", "700")
        text(62, 77, desc, 11, "#9198a1")
        text(408, 60, lang, 9, "#8b949e", "500", MONO, **{"text-anchor": "end"})
        (ASSETS / name_file).write_text(ET.tostring(root, encoding="unicode", xml_declaration=True), encoding="utf-8")
    card("explore-aeris.svg", "AERIS: Wayland desktop panels that render files in place", ("01", "AERIS", "Wayland desktop panels that render files in place", "Python", "#3572A5"))
    card("explore-career-engine.svg", "Career Engine: local-first, explainable career-email signals", ("02", "Career Engine", "Local-first, explainable career-email signals", "C++", "#f34b7d"))

def build_toolchain(repos):
    source=Path(__file__).parent/"templates"/"stock-list.svg"
    defs=ET.parse(source).getroot().find(tag("defs"))
    original=[r for r in repos if not r.get("fork") and r.get("language")]
    counts={}
    for repo in original: counts[repo["language"]]=counts.get(repo["language"],0)+1
    languages=sorted(counts.items(),key=lambda pair:(-pair[1],pair[0]))[:6]
    root=ET.Element(tag("svg"),{"width":"880","height":str(82+46*len(languages)),"viewBox":f"0 0 880 {82+46*len(languages)}","role":"img","aria-label":"Languages used across public original repositories"})
    if defs is not None: root.append(defs)
    height=82+46*len(languages)
    ET.SubElement(root,tag("rect"),{"x":".5","y":".5","width":"879","height":str(height-1),"rx":"12","fill":"#0d1117","stroke":"#30363d"})
    h=ET.SubElement(root,tag("text"),{"x":"36","y":"46","fill":"#3fb950","font-family":"ui-monospace,SFMono-Regular,Menlo,Consolas,monospace","font-size":"12","font-weight":"700","letter-spacing":"1.4"}); h.text="▲ LANGUAGE STACK"
    sub=ET.SubElement(root,tag("text"),{"x":"844","y":"46","text-anchor":"end","fill":"#8b949e","font-family":"ui-monospace,SFMono-Regular,Menlo,Consolas,monospace","font-size":"9","letter-spacing":".5"}); sub.text="PUBLIC ORIGINAL REPOS"
    ET.SubElement(root,tag("path"),{"d":"M36 64h808","stroke":"#30363d"})
    icons={"Python":("lg-python","#3572A5","PY"),"JavaScript":("lg-javascript","#f1e05a","JS"),"TypeScript":("lg-typescript","#3178c6","TS")}
    for i,(language,count) in enumerate(languages):
        y=110+i*46
        abbr={"Python":"PY","JavaScript":"JS","TypeScript":"TS","C++":"C++","EJS":"EJS","CSS":"CSS"}.get(language,language[:4].upper())
        t=ET.SubElement(root,tag("text"),{"x":"36","y":str(y),"fill":"#f0f6fc","font-family":"ui-monospace,SFMono-Regular,Menlo,Consolas,monospace","font-size":"12","font-weight":"700"});t.text=abbr
        icon=icons.get(language)
        if icon:
            ET.SubElement(root,tag("rect"),{"x":"112","y":str(y-17),"width":"20","height":"20","rx":"4","fill":icon[1]})
            if defs is not None and any(x.get("id")==icon[0] for x in defs):
                ET.SubElement(root,tag("use"),{"x":"114","y":str(y-15),"width":"16","height":"16","fill":"#ffffff","href":"#"+icon[0],"{http://www.w3.org/1999/xlink}href":"#"+icon[0]})
            else:
                letter=ET.SubElement(root,tag("text"),{"x":"122","y":str(y-3),"fill":"#ffffff","font-family":"sans-serif","font-size":"7","font-weight":"700","text-anchor":"middle"}); letter.text=icon[2]
        else:
            color={"C++":"#f34b7d","EJS":"#a91e50","CSS":"#563d7c"}.get(language,"#6e7681")
            ET.SubElement(root,tag("rect"),{"x":"112","y":str(y-17),"width":"20","height":"20","rx":"4","fill":color})
            letter=ET.SubElement(root,tag("text"),{"x":"122","y":str(y-3),"fill":"#ffffff","font-family":"sans-serif","font-size":"7","font-weight":"700","text-anchor":"middle"}); letter.text=abbr[:2]
        name=ET.SubElement(root,tag("text"),{"x":"151","y":str(y),"fill":"#9198a1","font-family":"-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif","font-size":"14"});name.text=language
        num=ET.SubElement(root,tag("text"),{"x":"650","y":str(y),"fill":"#8b949e","font-family":"ui-monospace,SFMono-Regular,Menlo,Consolas,monospace","font-size":"11"});num.text=f"repos {count}"
        state=ET.SubElement(root,tag("text"),{"x":"844","y":str(y),"text-anchor":"end","fill":"#3fb950","font-family":"ui-monospace,SFMono-Regular,Menlo,Consolas,monospace","font-size":"10","font-weight":"700"});state.text="▲ core" if i==0 else "▲ active"
        if i<len(languages)-1: ET.SubElement(root,tag("path"),{"d":f"M36 {y+18}h808","stroke":"#30363d"})
    (ASSETS/"toolchain.svg").write_text(ET.tostring(root,encoding="unicode",xml_declaration=True),encoding="utf-8")

def main():
    encoded = urllib.parse.quote(USER)
    user = fetch(f"https://api.github.com/users/{encoded}")
    repos = fetch(f"https://api.github.com/users/{encoded}/repos?per_page=100&type=owner&sort=updated")
    by_name = {repo["name"].lower(): repo for repo in repos}
    for project in PROJECTS:
        repo = by_name.get(project["repo"].lower())
        if repo:
            build_card(project, repo)
    total, _ = contributions()
    build_hud(user, repos, total)
    build_ascii()
    build_terminal()
    build_icons()
    build_about(user, repos, total)
    build_exploring(repos)
    build_toolchain(repos)
    print(f"Updated profile, project, language, and About assets for @{USER}")

if __name__ == "__main__":
    main()
