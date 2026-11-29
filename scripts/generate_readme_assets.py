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
    """Self-playing replica of terminal.manishp.dev (real command text) -> assets/terminal.svg.

    READMEs cannot run scripts or iframes, so this loops through the site's commands instead."""
    W, H, CH, STEP = 600, 380, 7.5, 18.5
    boot = [
        ("Connecting to Manish Mainframe...", "#58a6ff", 0.4),
        ("Connection established. Bypassing security protocols...", "#58a6ff", 1.3),
        ("Authentication successful. Welcome, GUEST.", "#2ea043", 2.3),
        ("-" * 50, "#c9d1d9", 2.7),
        ("Type 'help' to see a list of available commands.", "#c9d1d9", 3.1),
    ]
    out = {
        "help": ["Available commands:", "  whoami     - User introduction", "  skills     - Technical capabilities",
                 "  projects   - GitHub repositories", "  socials    - Connect links", "  contact    - Communication channels",
                 "  ls         - List directory contents", "  quote      - Display a random quote", "  clear      - Clear terminal output"],
        "whoami": ["User: Manish", "Role: CS Undergrad (Final Year)", "Focus: AI/ML & Security", "Status: Online",
                   "-" * 36, "Passionate about cybersecurity, tool development,", "and exploring the depths of the web."],
        "skills": ["[Languages]  Python, JavaScript, C, C++, Bash", "[Tools]      Git, Docker, BurpSuite, Metasploit",
                   "[Focus]      Automation, Web Security, OSINT"],
        "quote": ['"Talk is cheap. Show me the code." - Linus Torvalds'],
        "ls": ["drwxr-xr-x  guest  guest  4096  Nov 25 12:00  .", "drwxr-xr-x  root   root   4096  Nov 25 00:00  ..",
               "-rwxr-xr-x  guest  guest   512  Nov 25 12:01  whoami", "-rw-r--r--  guest  guest  1024  Nov 25 12:02  skills.md",
               "-rw-r--r--  guest  guest  2048  Nov 25 12:03  projects.txt", "-rw-r--r--  guest  guest   128  Nov 25 12:04  contact.info",
               "-r--------  admin  admin    64  Nov 25 00:00  secret_key.pem"],
    }
    order = ["help", "whoami", "skills", "quote", "ls"]

    # ---- timeline (seconds) ----
    type_dt, hold = 0.09, 5.0
    events = []   # (cmd, type_start, enter_time, clear_start)
    t = 4.2
    for i, cmd in enumerate(order):
        ts = t; te = ts + len(cmd) * type_dt + 0.35
        shown_until = te + hold + len(out[cmd]) * 0.15
        cs = shown_until; ce = cs + 5 * type_dt + 0.35
        events.append((cmd, ts, te, cs, ce))
        t = ce + 0.5
    TOTAL = round(t + 0.6, 2)

    root = ET.Element(tag("svg"), {
        "width": str(W), "height": str(H), "viewBox": f"0 0 {W} {H}", "role": "img",
        "aria-label": "Terminal replica of terminal.manishp.dev cycling through help, whoami, skills, quote and ls",
    })
    ET.SubElement(root, tag("rect"), {"x": ".5", "y": ".5", "width": str(W-1), "height": str(H-1), "rx": "4", "fill": "#0d1117", "stroke": "#30363d"})
    bar_y = H - 46
    ET.SubElement(root, tag("rect"), {"x": ".5", "y": str(bar_y+.5), "width": str(W-1), "height": "45", "fill": "#0a0e14", "stroke": "#30363d"})
    defs = ET.SubElement(root, tag("defs"))

    def line(parent, x, y, value, color):
        n = ET.SubElement(parent, tag("text"), {"x": str(x), "y": f"{y:.1f}", "fill": color, "font-family": MONO, "font-size": "12.5", "xml:space": "preserve"})
        n.text = value
        return n

    # boot lines: visible from their reveal time until the first `clear` is entered
    first_clear = events[0][4]
    y = 34
    boot_group = ET.SubElement(root, tag("g"))
    _anim(boot_group, "opacity", [(0, 1), (first_clear, 0), (TOTAL - 0.01, 0), (TOTAL, 1)], TOTAL)
    # (boot group is hidden after the first clear; reset to visible at loop restart)
    boot_group.set("opacity", "1")
    for k, (value, color, reveal) in enumerate(boot):
        n = line(boot_group, 20, y + k*STEP, value, color)
        _anim(n, "opacity", [(0, 0), (reveal, 1), (TOTAL - 0.01, 1)], TOTAL)
    boot_end_y = y + len(boot)*STEP

    # command groups
    for idx, (cmd, ts, te, cs, ce) in enumerate(events):
        g = ET.SubElement(root, tag("g"), {"opacity": "1"})
        base = boot_end_y if idx == 0 else y
        vis_end = ce if True else 0
        _anim(g, "opacity", [(0, 0), (te, 1), (ce, 0)], TOTAL)
        yy = base
        n = ET.SubElement(g, tag("text"), {"x": "20", "y": f"{yy:.1f}", "font-family": MONO, "font-size": "12.5", "fill": "#c9d1d9", "xml:space": "preserve"})
        pr = ET.SubElement(n, tag("tspan"), {"fill": "#2ea043"}); pr.text = ">"
        pr.tail = f" {cmd}"
        for k, value in enumerate(out[cmd], start=1):
            line(g, 20, yy + k*STEP, value, "#c9d1d9")

    # typed text in the input bar (clip-reveal per character) + cursor
    ET.SubElement(root, tag("text"), {"x": "20", "y": f"{bar_y+28}", "fill": "#2ea043", "font-family": MONO, "font-size": "13"}).text = ">"
    cursor = ET.SubElement(root, tag("rect"), {"x": "36", "y": f"{bar_y+15}", "width": "7", "height": "14", "fill": "#2ea043"})
    cur_pts = [(0, 36)]
    for ci, (cmd, ts, te, cs, ce) in enumerate(events):
        for typed, st, en in ((cmd, ts, te), ("clear", cs, ce)):
            cid = f"c{ci}{typed}"
            clip = ET.SubElement(defs, tag("clipPath"), {"id": cid})
            rect = ET.SubElement(clip, tag("rect"), {"x": "36", "y": f"{bar_y}", "width": "0", "height": "46"})
            pts = [(0, 0)] + [(st + j*type_dt, j*CH) for j in range(len(typed)+1)] + [(en, 0)]
            _anim(rect, "width", pts, TOTAL)
            txt = ET.SubElement(root, tag("text"), {"x": "36", "y": f"{bar_y+28}", "fill": "#c9d1d9", "font-family": MONO, "font-size": "12.5", "clip-path": f"url(#{cid})", "xml:space": "preserve"})
            txt.text = typed
            cur_pts += [(st + j*type_dt, 36 + j*CH) for j in range(len(typed)+1)] + [(en, 36)]
    _anim(cursor, "x", cur_pts, TOTAL)
    (ASSETS / "terminal.svg").write_text(ET.tostring(root, encoding="unicode", xml_declaration=True), encoding="utf-8")


def build_status():
    """Clean animated status strip -> assets/status.svg."""
    W, H = 880, 150
    root = ET.Element(tag("svg"), {"width": str(W), "height": str(H), "viewBox": f"0 0 {W} {H}", "role": "img",
        "aria-label": "System status: CS undergrad, final year. Focus AI/ML and security. Status online."})
    ET.SubElement(root, tag("rect"), {"x": ".5", "y": ".5", "width": str(W-1), "height": str(H-1), "rx": "12", "fill": "#0d1117", "stroke": "#30363d"})
    def t(x, y, v, size=12, color="#c9d1d9", weight="400", anchor=None, letter="0"):
        a = {"x": str(x), "y": str(y), "fill": color, "font-family": MONO, "font-size": str(size), "font-weight": weight, "letter-spacing": letter}
        if anchor: a["text-anchor"] = anchor
        n = ET.SubElement(root, tag("text"), a); n.text = v; return n
    t(28, 34, "> SYSTEM.STATUS", 11, "#3fb950", "700", letter="1.4")
    dot = ET.SubElement(root, tag("circle"), {"cx": "846", "cy": "30", "r": "4", "fill": "#3fb950"})
    ET.SubElement(dot, tag("animate"), {"attributeName": "opacity", "values": "1;.25;1", "dur": "2s", "repeatCount": "indefinite"})
    t(834, 34, "ONLINE", 10, "#3fb950", "700", "end", "1.2")
    ET.SubElement(root, tag("path"), {"d": "M28 46h824", "stroke": "#262c36"})
    cols = [("ROLE", "CS Undergrad", "Final Year"), ("FOCUS", "AI/ML & Security", "tool development"),
            ("STACK", "Python · JS · C · C++", "Bash"), ("TOOLKIT", "Git · Docker", "BurpSuite · Metasploit")]
    for i, (k, v1, v2) in enumerate(cols):
        x = 28 + i*206
        t(x, 72, k, 9, "#8b949e", "600", letter="1.4")
        t(x, 94, v1, 13, "#f0f6fc", "700")
        t(x, 112, v2, 11, "#9198a1")
        if i < 3: ET.SubElement(root, tag("path"), {"d": f"M{x+190} 62v58", "stroke": "#262c36"})
    # scanning line along the bottom edge
    ET.SubElement(root, tag("path"), {"d": "M28 134h824", "stroke": "#262c36"})
    scan = ET.SubElement(root, tag("rect"), {"x": "28", "y": "133", "width": "90", "height": "2", "rx": "1", "fill": "#3fb950"})
    ET.SubElement(scan, tag("animate"), {"attributeName": "x", "values": "28;762;28", "dur": "6s", "repeatCount": "indefinite"})
    (ASSETS / "status.svg").write_text(ET.tostring(root, encoding="unicode", xml_declaration=True), encoding="utf-8")


def build_about(user, repos, total):
    display = user.get("name") or USER
    root = ET.Element(tag("svg"), {
        "width": "260", "height": "266", "viewBox": "0 0 260 266",
        "role": "img", "aria-label": f"{display}: scannable QR code linking to manishp.dev",
    })
    style = ET.SubElement(root, tag("style"))
    style.text = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"

    # Use the live, full-color GitHub avatar as the QR artwork, with opaque QR modules on top.
    avatar_png = None
    avatar_url = user.get("avatar_url")
    if avatar_url:
        try:
            request = urllib.request.Request(avatar_url, headers={"User-Agent": "profile-readme-assets"})
            with urllib.request.urlopen(request, timeout=25) as response:
                avatar = Image.open(BytesIO(response.read())).convert("RGB")
            avatar = ImageOps.fit(avatar, (256, 256), method=Image.Resampling.LANCZOS)
            # Lift shadows while preserving the avatar's actual hue and saturation for the QR artwork.
            tone_curve = [round(255 * (value / 255) ** 0.5) for value in range(256)]
            avatar = avatar.point(tone_curve * 3)
            buffer = BytesIO()
            avatar.save(buffer, format="PNG", optimize=True)
            avatar_png = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
        except Exception as exc:
            print(f"Could not refresh portfolio QR avatar: {exc}")

    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, border=4, box_size=1)
    qr.add_data("https://manishp.dev")
    qr.make(fit=True)
    matrix = qr.get_matrix()
    n = len(matrix)
    qr_x, qr_y, qr_size = 5.0, 8.0, 250.0
    pitch = qr_size / n
    link = ET.SubElement(root, tag("a"), {"href": "https://manishp.dev", "aria-label": "Scan or select to open manishp.dev"})
    if avatar_png:
        ET.SubElement(link, tag("image"), {
            "x": f"{qr_x+4*pitch:.3f}", "y": f"{qr_y+4*pitch:.3f}",
            "width": f"{(n-8)*pitch:.3f}", "height": f"{(n-8)*pitch:.3f}",
            "href": avatar_png, "preserveAspectRatio": "xMidYMid slice",
        })

    # Keep the three finder patterns and their separator modules crisp and high contrast.
    finder_origins = ((4, 4), (n-11, 4), (4, n-11))
    for row0, col0 in finder_origins:
        ET.SubElement(link, tag("rect"), {
            "x": f"{qr_x+col0*pitch:.3f}", "y": f"{qr_y+row0*pitch:.3f}",
            "width": f"{7*pitch:.3f}", "height": f"{7*pitch:.3f}", "fill": "#f2f6f1",
        })

    def in_finder(row, col):
        return any(r0 <= row < r0+7 and c0 <= col < c0+7 for r0, c0 in finder_origins)

    for row, values in enumerate(matrix):
        for col, dark in enumerate(values):
            if not dark:
                continue
            color = "#111a1c"
            if not in_finder(row, col) and (row * 13 + col * 7) % 5 < 2:
                color = "#00a6a0"
            inset = 0.08 if row >= 4 and col >= 4 and row < n-4 and col < n-4 else 0
            ET.SubElement(link, tag("rect"), {
                "x": f"{qr_x + col*pitch + inset:.3f}", "y": f"{qr_y + row*pitch + inset:.3f}",
                "width": f"{pitch - inset*2:.3f}", "height": f"{pitch - inset*2:.3f}",
                "rx": "0", "fill": color,
            })
    (ASSETS / "about-panel.svg").write_text(ET.tostring(root, encoding="unicode", xml_declaration=True), encoding="utf-8")

def build_exploring(repos):
    """Two separate cards so each one can be wrapped in its own link in the README."""
    sans = "-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif"
    def card(name_file, height, label, header, row):
        root = ET.Element(tag("svg"), {"width": "430", "height": str(height), "viewBox": f"0 0 430 {height}", "role": "img", "aria-label": label})
        ET.SubElement(root, tag("rect"), {"x": ".5", "y": ".5", "width": "429", "height": str(height-1), "rx": "12", "fill": "#151b23", "stroke": "#262c36"})
        def text(x, y, value, size=12, color="#f0f6fc", weight="400", family=sans, letter="0", **extra):
            el = ET.SubElement(root, tag("text"), {"x": str(x), "y": str(y), "fill": color, "font-family": family, "font-size": str(size), "font-weight": str(weight), "letter-spacing": str(letter), **extra})
            el.text = value
        y = 75 if header else 38
        if header:
            text(22, 30, "> ALSO EXPLORING", 10, "#3fb950", "700", MONO, "1.2")
            ET.SubElement(root, tag("path"), {"d": "M22 42h386", "stroke": "#303844"})
        num, name, desc, lang, color = row
        text(22, y, num, 10, "#8b949e", "600", MONO)
        ET.SubElement(root, tag("rect"), {"x": "52", "y": str(y-17), "width": "22", "height": "22", "rx": "4", "fill": color})
        text(63, y-2, "PY" if lang == "Python" else "C+", 8, "#ffffff", "700", MONO, **{"text-anchor": "middle"})
        text(88, y-3, name, 14, "#f0f6fc", "700")
        text(88, y+16, desc, 11, "#9198a1")
        text(408, y-3, lang, 9, "#8b949e", "500", MONO, **{"text-anchor": "end"})
        (ASSETS / name_file).write_text(ET.tostring(root, encoding="unicode", xml_declaration=True), encoding="utf-8")
    card("explore-aeris.svg", 106, "AERIS: Wayland desktop panels that render files in place", True, ("01", "AERIS", "Wayland desktop panels that render files in place", "Python", "#3572A5"))
    card("explore-career-engine.svg", 66, "Career Engine: local-first, explainable career-email signals", False, ("02", "Career Engine", "Local-first, explainable career-email signals", "C++", "#f34b7d"))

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
    build_status()
    build_about(user, repos, total)
    build_exploring(repos)
    build_toolchain(repos)
    print(f"Updated profile, project, language, and About assets for @{USER}")

if __name__ == "__main__":
    main()
