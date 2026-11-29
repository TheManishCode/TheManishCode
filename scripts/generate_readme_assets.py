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


def build_terminal():
    """Replica of terminal.manishp.dev for the About section -> assets/terminal.svg."""
    mono = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
    root = ET.Element(tag("svg"), {
        "width": "600", "height": "266", "viewBox": "0 0 600 266",
        "role": "img", "aria-label": "Terminal at terminal.manishp.dev: Connecting to Manish Mainframe, welcome GUEST, type help for commands",
    })
    ET.SubElement(root, tag("rect"), {"x": ".5", "y": ".5", "width": "599", "height": "265", "rx": "4", "fill": "#0d1117", "stroke": "#30363d"})
    ET.SubElement(root, tag("rect"), {"x": ".5", "y": "222.5", "width": "599", "height": "43", "fill": "#0a0e14", "stroke": "#30363d"})
    lines = [
        (46, "Connecting to Manish Mainframe...", "#58a6ff", 0.3),
        (67, "Connection established. Bypassing security protocols...", "#58a6ff", 1.2),
        (88, "Authentication successful. Welcome, GUEST.", "#2ea043", 2.1),
        (109, "-" * 52, "#c9d1d9", 2.6),
        (130, "Type 'help' to see a list of available commands.", "#c9d1d9", 3.0),
    ]
    for y, value, color, begin in lines:
        node = ET.SubElement(root, tag("text"), {
            "x": "20", "y": str(y), "fill": color, "font-family": mono, "font-size": "12.5",
            "xml:space": "preserve",
        })
        node.text = value
        t = begin / 3.6
        ET.SubElement(node, tag("animate"), {
            "attributeName": "opacity", "values": "0;0;1;1", "keyTimes": f"0;{t:.4f};{t+0.001:.4f};1",
            "dur": "3.6s", "begin": "0s", "fill": "freeze", "calcMode": "discrete",
        })
    prompt = ET.SubElement(root, tag("text"), {"x": "20", "y": "248", "fill": "#2ea043", "font-family": mono, "font-size": "13"})
    prompt.text = ">"
    cursor = ET.SubElement(root, tag("rect"), {"x": "36", "y": "237", "width": "7", "height": "14", "fill": "#2ea043"})
    ET.SubElement(cursor, tag("animate"), {"attributeName": "opacity", "values": "1;1;0;0", "keyTimes": "0;0.5;0.5;1", "dur": "1.1s", "begin": "3.4s", "repeatCount": "indefinite"})
    (ASSETS / "terminal.svg").write_text(ET.tostring(root, encoding="unicode", xml_declaration=True), encoding="utf-8")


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
    root = ET.Element(tag("svg"), {"width":"430", "height":"168", "viewBox":"0 0 430 168", "role":"img", "aria-label":"Other projects: AERIS and Career Engine"})
    ET.SubElement(root, tag("rect"), {"x":".5","y":".5","width":"429","height":"167","rx":"12","fill":"#151b23","stroke":"#262c36"})
    def text(x,y,value,size=12,color="#f0f6fc",weight="400",family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif",letter="0"):
        el=ET.SubElement(root,tag("text"),{"x":str(x),"y":str(y),"fill":color,"font-family":family,"font-size":str(size),"font-weight":str(weight),"letter-spacing":str(letter)})
        el.text=value
        return el
    text(22,30,"> ALSO EXPLORING",10,"#3fb950","700","ui-monospace,SFMono-Regular,Menlo,Consolas,monospace","1.2")
    ET.SubElement(root,tag("path"),{"d":"M22 42h386","stroke":"#303844"})
    data=[("01","AERIS","Wayland desktop panels that render files in place","Python","#3572A5"),("02","Career Engine","Local-first, explainable career-email signals","C++","#f34b7d")]
    for i,(num,name,desc,lang,color) in enumerate(data):
        y=75+i*62
        text(22,y,num,10,"#8b949e","600","ui-monospace,SFMono-Regular,Menlo,Consolas,monospace")
        ET.SubElement(root,tag("rect"),{"x":"52","y":str(y-17),"width":"22","height":"22","rx":"4","fill":color})
        badge=ET.SubElement(root,tag("text"),{"x":"63","y":str(y-2),"fill":"#ffffff","font-family":"ui-monospace,SFMono-Regular,Menlo,Consolas,monospace","font-size":"8","font-weight":"700","text-anchor":"middle"}); badge.text="PY" if lang=="Python" else "C+"
        text(88,y-3,name,14,"#f0f6fc","700")
        text(88,y+16,desc,11,"#9198a1")
        text(408,y-3,lang,9,"#8b949e","500","ui-monospace,SFMono-Regular,Menlo,Consolas,monospace").set("text-anchor","end")
    (ASSETS/"also-exploring.svg").write_text(ET.tostring(root,encoding="unicode",xml_declaration=True),encoding="utf-8")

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
    build_about(user, repos, total)
    build_exploring(repos)
    build_toolchain(repos)
    print(f"Updated profile, project, language, and About assets for @{USER}")

if __name__ == "__main__":
    main()
