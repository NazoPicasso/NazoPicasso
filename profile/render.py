#!/usr/bin/env python3
"""
Animated GitHub profile cards.
    python profile/render.py            -> animated cards in profile/cards/ (+ README.md)
    STATIC=1 python profile/render.py   -> final frames only (no animation)
Needs: pip install fonttools pillow.   GITHUB_TOKEN enables live data; otherwise labelled sample data is used.
"""
import base64, datetime as dt, io, json, math, os, random, re, sys, tarfile, urllib.request
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CARDS = HERE / "cards"
STATIC = os.environ.get("STATIC") == "1"

# ───────────────────────────── EDIT ME ─────────────────────────────
CONFIG = {
    "username": "NazoPicasso",
    "name": "Nikunj Kaushik",
    "roles": ["Computer Engineering Student", "LLM & RAG Builder", "Chrome Extension Developer", "Sports Enthusiast"],
    "location": "Singapore",
    "college": "NTU Singapore · Computer Eng + Business",
    "years": "2024 – 2028",
    "learning": "Transformer internals · vector search · quant ML",
    "status": "open to collaborate",
    # shown on the three rings (slugs must exist in profile/icons.json, 12 each)
    "rings": [
        ("// languages & frontend", "#FF8A3D", ["python", "openjdk", "cplusplus", "javascript", "html5", "css", "react"]),
        ("// ai / ml", "#8FD694", ["pytorch", "numpy", "pandas", "scikitlearn"]),
        ("// database & tools", "#FFD45C", ["mysql", "postgresql", "sqlite", "git", "docker", "vscode"]),
    ],
    "orbit": ["python", "pytorch", "react", "javascript", "docker", "git", "postgresql", "openjdk"],
    # Empty placeholder cards. Fill these in later (name / description / language / tech slugs) and remove "empty": True.
    # your badges. Third value = tier (1 = no chip, 2 or 3 shows an x2 / x3 chip). Set it to the number shown on your GitHub profile.
    "achievements": [("quickdraw", "Quickdraw", 1), ("pull-shark", "Pull Shark", 1), ("yolo", "YOLO", 1), ("pair-extraordinaire", "Pair Extraordinaire", 1)],
    "empty_cards": True,   # trophy cabinet + achievements show as empty slots until you set this to False
    "projects": [
        {"repo": "PromptGuard", "url": "https://github.com/NazoPicasso/PromptGuard", "lang": "Python",
         "desc": "Detects prompt injection in LLM apps and scores defences.", "tech": ["python", "pytorch"]},
        {"repo": "Kiro_AWSBuild", "url": "https://github.com/NazoPicasso/Kiro_AWSBuild", "lang": "Python",
         "desc": "Trading signal dashboard that analyzes NASDAQ stocks with technical and fundamental indicators to give BUY/HOLD/SELL calls.",
         "tech": ["python", "javascript", "html5", "css"]},
        {"repo": "Object-Oriented-Prog", "url": "https://github.com/NazoPicasso/Object-Oriented-Prog", "lang": "Java",
         "desc": "Command-line internship placement system linking students, company reps and Career Center staff.", "tech": ["openjdk"]},
        {"repo": "KampongWatch", "url": "https://github.com/NazoPicasso/KampongWatch", "lang": "Python",
         "desc": "Singapore-focused scam-detection and civic fact-checking platform.", "tech": ["python", "html5"]},
    ],
    # handles are used for the links and for auto-fetching counts. Numbers live in profile/data.json (easy to edit); auto-fetch overrides them when it works.
    "platforms": [
        {"slug": "leetcode", "name": "LeetCode", "solved": 2, "goal": 60, "user": "Naaz_codes", "url": "https://leetcode.com/u/Naaz_codes/", "color": "#FF8A3D"},
        {"slug": "codechef", "name": "CodeChef", "solved": None, "goal": None, "user": "code_ramsay10", "url": "https://www.codechef.com/users/code_ramsay10", "color": "#FF9EB1"},
        {"slug": "geeksforgeeks", "name": "GeeksforGeeks", "solved": None, "goal": None, "user": "nikunjkau8z9l", "url": "https://www.geeksforgeeks.org/user/nikunjkau8z9l/", "color": "#8FD694"},
        {"slug": "hackerrank", "name": "HackerRank", "solved": None, "goal": None, "user": None, "url": "https://www.hackerrank.com/", "color": "#FFD45C"},
    ],
    "badge_reference_users": ["getify", "yyx990803", "kentcdodds", "tj", "mojombo"],  # public profiles only used to read GitHub's official badge image URLs
    "platforms_placeholder": True,
    # only the profiles that are in your README; add LeetCode / CodeChef / GfG / HackerRank here once you have handles
    "links": [
        ("Email", "gmail", "https://mail.google.com/mail/?view=cm&fs=1&to=nikunjkaushik211@gmail.com&su=Connecting%20with%20Nikunj", "#FF8A3D"),
        ("LinkedIn", "linkedin", "https://www.linkedin.com/in/nikunj-k1012", "#FF9EB1"),
        ("GitHub", "github", "https://github.com/NazoPicasso", "#8FD694"),
        ("LeetCode", "leetcode", "https://leetcode.com/u/Naaz_codes/", "#FFD45C"),
        ("CodeChef", "codechef", "https://www.codechef.com/users/code_ramsay10", "#FF8A3D"),
        ("GeeksforGeeks", "geeksforgeeks", "https://www.geeksforgeeks.org/user/nikunjkau8z9l/", "#FF9EB1"),
        ("HackerRank", "hackerrank", "https://www.hackerrank.com/", "#8FD694"),
    ],
    "footer": "Thanks for stopping by — let's build something that scales.",
}
# ───────────────────────────────────────────────────────────────────

BG, BORDER, TEXT, MUTED = "#0F1012", "#26292E", "#F3EEE6", "#A29C94"
TANG, BUTTER, SAGE, BLUSH = "#FF8A3D", "#FFD45C", "#8FD694", "#FF9EB1"
HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]
DARK = "#17120C"
FULL, HALF = 1280, 630
VER = "20261204b"   # bump this when you change cards, then re-run: forces browsers/GitHub to refetch the images

# ───────────────────────────── helpers ─────────────────────────────
def r(x, p=1):
    s = f"{x:.{p}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

def hex2rgb(h):
    h = h.lstrip("#")
    if len(h) == 3: h = "".join(ch * 2 for ch in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def rgb2hex(c):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(v)))) for v in c)

def mix(a, b, t):
    A, B = hex2rgb(a), hex2rgb(b); return rgb2hex([A[i] + (B[i] - A[i]) * t for i in range(3)])

def lum(h):
    R, G, B = hex2rgb(h); return (0.299 * R + 0.587 * G + 0.114 * B) / 255

def ball_color(h):
    """darken very light brand colours so they read on a cream ball"""
    return mix(h, "#000000", min(0.4, (lum(h) - 0.62) * 1.3)) if lum(h) > 0.62 else h

def kt(points, dur, linear=False):
    """[(seconds, value)] -> (keyTimes, values) strings for SMIL"""
    pts = sorted(points, key=lambda p: p[0])
    if pts[0][0] > 0: pts.insert(0, (0, pts[0][1]))
    if linear and pts[-1][0] < dur: pts.append((dur, pts[-1][1]))
    return ";".join(r(t / dur, 4) for t, _ in pts), ";".join(str(v) for _, v in pts)

def smooth(i, n, k=0.65):  # easing helper
    t = i / n; return t * t * (3 - 2 * t)

# ───────────────────────────── fonts ─────────────────────────────
FONT_DIR = HERE / "fonts"
FONT_FILES = {
    "b5": ("BG500", "bricolage-grotesque-latin-500-normal.woff", "@fontsource/bricolage-grotesque"),
    "b7": ("BG700", "bricolage-grotesque-latin-700-normal.woff", "@fontsource/bricolage-grotesque"),
    "b8": ("BG800", "bricolage-grotesque-latin-800-normal.woff", "@fontsource/bricolage-grotesque"),
    "m4": ("FM", "fragment-mono-latin-400-normal.woff", "@fontsource/fragment-mono"),
}

def ensure_fonts():
    need = {f for _, f, _ in FONT_FILES.values() if not (FONT_DIR / f).exists()}
    if not need: return
    FONT_DIR.mkdir(exist_ok=True)
    for pkg in {p for _, f, p in FONT_FILES.values() if f in need}:
        meta = json.load(urllib.request.urlopen(f"https://registry.npmjs.org/{pkg}/latest", timeout=30))
        data = urllib.request.urlopen(meta["dist"]["tarball"], timeout=60).read()
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            for m in tf.getmembers():
                if Path(m.name).name in need: (FONT_DIR / Path(m.name).name).write_bytes(tf.extractfile(m).read())

class Font:
    def __init__(self, key):
        fam, fn, _ = FONT_FILES[key]
        self.key, self.family, self.path = key, fam, FONT_DIR / fn
        self.tt = TTFont(self.path)
        self.cmap, self.hmtx, self.upm = self.tt.getBestCmap(), self.tt["hmtx"], self.tt["head"].unitsPerEm
        self.missing = set()

    def adv(self, ch):
        g = self.cmap.get(ord(ch))
        if g is None: self.missing.add(ch); return 0.55
        return self.hmtx[g][0] / self.upm

    def width(self, text, size, ls=0):
        return sum(self.adv(c) for c in text) * size + ls * len(text)

    def subset_b64(self, chars):
        o = subset.Options(); o.flavor = "woff"; o.layout_features = ["kern"]; o.name_IDs = []; o.hinting = False
        o.notdef_outline = False; o.drop_tables += ["DSIG"]
        f = subset.load_font(str(self.path), o); s = subset.Subsetter(o)
        s.populate(text="".join(sorted(chars)) or " "); s.subset(f)
        buf = io.BytesIO(); subset.save_font(f, buf, o)
        return base64.b64encode(buf.getvalue()).decode()

FONTS = {}
def load_fonts():
    ensure_fonts()
    for k in FONT_FILES: FONTS[k] = Font(k)

ICONS = json.loads((HERE / "icons.json").read_text())
# hand-drawn fallbacks for brands that are not in simple-icons any more
ICONS["linkedin"] = {"hex": "0A66C2", "d": "M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"}
ICONS["vscode"] = {"hex": "2F80ED", "d": "M17.6 2.3 9.9 9.4 4.7 5.5 2.9 6.4v11.2l1.8.9 5.2-3.9 7.7 7.1 3.5-1.7V4zM4.7 9.6 7.3 12l-2.6 2.4zm12.9-2.1v9L12 12z"}

def icon(slug, cx, cy, size, fill=None, extra=""):
    ic = ICONS[slug]; s = size / 24
    return (f'<path d="{ic["d"]}" fill="{fill or "#" + ic["hex"].lstrip("#")}" '
            f'transform="translate({r(cx - size / 2)} {r(cy - size / 2)}) scale({r(s, 4)})" {extra}/>')

# ───────────────────────────── card context ─────────────────────────────
class Ctx:
    def __init__(self, name, static, tag):
        self.name, self.static, self.p, self.n = name, static, tag, 0
        self.defs, self.css, self.body = [], [], []
        self.chars = {k: set() for k in FONT_FILES}
        self.w, self.h = FULL, 0
        self.tag = None

    def uid(self, k="i"):
        self.n += 1; return f"{self.p}{k}{self.n}"

    def add(self, *xs): self.body.extend(xs)

    def tw(self, t, f, size, ls=0): return FONTS[f].width(t, size, ls)

    def text(self, x, y, t, f, size, fill=TEXT, anchor="start", extra=""):
        self.chars[f].update(t)
        return (f'<text x="{r(x)}" y="{r(y)}" font-family="{FONT_FILES[f][0]},sans-serif" font-size="{size}" '
                f'fill="{fill}" text-anchor="{anchor}" {extra}>{esc(t)}</text>')

    def grad(self, stops, x1=0, y1=0, x2=0, y2=1, extra=""):
        i = self.uid("g")
        st = "".join(f'<stop offset="{o}" stop-color="{c}"' + (f' stop-opacity="{op}"' if op is not None else "") + "/>" for o, c, op in
                     [(s + (None,))[:3] if len(s) == 2 else s for s in stops])
        self.defs.append(f'<linearGradient id="{i}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" {extra}>{st}</linearGradient>')
        return i

    def rgrad(self, stops, cx=.5, cy=.5, rr=.5, fx=None, fy=None):
        i = self.uid("r")
        st = "".join(f'<stop offset="{o}" stop-color="{c}"' + (f' stop-opacity="{op}"' if op is not None else "") + "/>" for o, c, op in
                     [(s + (None,))[:3] if len(s) == 2 else s for s in stops])
        f = f' fx="{fx}" fy="{fy}"' if fx is not None else ""
        self.defs.append(f'<radialGradient id="{i}" cx="{cx}" cy="{cy}" r="{rr}"{f}>{st}</radialGradient>')
        return i

    def kf(self, body):
        i = self.uid("k"); self.css.append(f"@keyframes {i}{{{body}}}"); return i

    def rule(self, sel, decl): self.css.append(f"{sel}{{{decl}}}")

def compose(name, fn, data, kind="gh", animated=True):
    modes = [True] if (STATIC or not animated) else [False, True]
    ctxs = []
    for st in modes:
        c = Ctx(name, st, "s" if st else "a"); fn(c, data); ctxs.append(c)
    w, h = ctxs[0].w, ctxs[0].h
    sample = (kind == "gh" and data["sample"]) or (kind == "cfg" and CONFIG.get("_placeholder_" + name))
    tagtxt = ctxs[0].tag or ("placeholder" if kind == "cfg" else "sample data")
    if sample or ctxs[0].tag:
        for c in ctxs:
            if kind == "cfg": c.add(c.text(w - 20, h - 10, tagtxt, "m4", 11, DARK if name.startswith("project") else MUTED, "end", 'opacity=".6"'))
            else: c.add(c.text(w - 22, 30, tagtxt, "m4", 11, MUTED, "end", 'opacity=".75"'))
    chars = {k: set().union(*[c.chars[k] for c in ctxs]) for k in FONT_FILES}
    faces = ""
    for k, cs in chars.items():
        if cs:
            faces += (f"@font-face{{font-family:'{FONT_FILES[k][0]}';src:url(data:font/woff;base64,{FONTS[k].subset_b64(cs)}) format('woff');}}")
    css = "".join(x for c in ctxs for x in c.css)
    defs = "".join(x for c in ctxs for x in c.defs)
    groups = ""
    if len(ctxs) == 2:
        groups = f'<g class="anim">{"".join(ctxs[0].body)}</g><g class="still">{"".join(ctxs[1].body)}</g>'
    else:
        groups = f'<g>{"".join(ctxs[0].body)}</g>'
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" '
           f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(name)}">'
           f'<style>{faces}.still{{display:none}}@media (prefers-reduced-motion:reduce){{.anim{{display:none}}.still{{display:inline}}}}{css}</style>'
           f'<defs><clipPath id="cc"><rect width="{w}" height="{h}" rx="18"/></clipPath>{defs}</defs>'
           f'<g clip-path="url(#cc)"><rect width="{w}" height="{h}" fill="{BG}"/>{groups}</g>'
           f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="17.5" fill="none" stroke="{BORDER}"/></svg>')
    CARDS.mkdir(parents=True, exist_ok=True)
    (CARDS / f"{name}.svg").write_text(svg, encoding="utf-8")
    print(f"  {name}.svg  {len(svg) / 1024:.0f} KB")
    return svg

# ───────────────────────────── data ─────────────────────────────
UA = {"User-Agent": "Mozilla/5.0 (profile-cards)"}

def http(url, data=None, headers=None, timeout=25):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    return urllib.request.urlopen(req, timeout=timeout).read()

def gql(query, login, token):
    body = json.dumps({"query": query, "variables": {"login": login}}).encode()
    out = json.loads(http("https://api.github.com/graphql", body, {"Authorization": f"bearer {token}", "Content-Type": "application/json"}))
    if out.get("errors") and not out.get("data"): raise RuntimeError(out["errors"])
    return out["data"]

CAL = "contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday}}}"
Q_MAIN = ("query($login:String!){user(login:$login){name login createdAt avatarUrl followers{totalCount} "
          "repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){totalCount nodes{stargazerCount "
          "languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}} "
          "repositoriesContributedTo(first:1,contributionTypes:[COMMIT,PULL_REQUEST,ISSUE,REPOSITORY]){totalCount} "
          "pullRequests{totalCount} issues{totalCount} contributionsCollection{" + CAL + "}}}")

def heat_levels(days):
    nz = sorted(v for v in days.values() if v > 0)
    if not nz: return lambda v: 0
    q = [nz[min(len(nz) - 1, int(len(nz) * p))] for p in (.25, .5, .75, .92)]
    return lambda v: 0 if v <= 0 else 1 + sum(v > t for t in q)

def streaks(days, today):
    d0 = min(days); span = (today - d0).days + 1
    best = (0, None, None); run = 0; start = None
    for i in range(span):
        d = d0 + dt.timedelta(days=i)
        if days.get(d, 0) > 0:
            if run == 0: start = d
            run += 1
            if run > best[0]: best = (run, start, d)
        else: run = 0
    cur, end = 0, today
    if days.get(today, 0) == 0: end = today - dt.timedelta(days=1)
    d = end
    while days.get(d, 0) > 0: cur += 1; d -= dt.timedelta(days=1)
    cs = end - dt.timedelta(days=cur - 1) if cur else None
    return {"cur": cur, "cur_range": (cs, end if cur else None), "best": best[0], "best_range": (best[1], best[2])}

def weeks_from_days(days, today):
    start = today - dt.timedelta(days=364); start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    weeks, d = [], start
    while d <= today:
        wk = [(d + dt.timedelta(days=i)) for i in range(7)]
        weeks.append([(x, days.get(x, 0)) for x in wk if x <= today]); d += dt.timedelta(days=7)
    return weeks

def synthetic_avatar():
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (256, 256)); px = im.load()
    for y in range(256):
        for x in range(256):
            t = (x * .4 + y * .6) / 256; c = [255 - 0 * t, 138 + (158 - 138) * t, 61 + (177 - 61) * t]
            px[x, y] = tuple(int(v) for v in c)
    d = ImageDraw.Draw(im); d.ellipse((78, 52, 178, 152), fill="#17120C"); d.ellipse((28, 150, 228, 330), fill="#17120C")
    return im

def sample_data(user):
    rnd = random.Random(7); today = dt.date.today(); days = {}
    for i in range(1100):
        d = today - dt.timedelta(days=i)
        base = rnd.random()
        v = 0 if base < .34 else int(rnd.expovariate(1 / 3.2)) + 1
        if d.weekday() >= 5: v = int(v * .5)
        if (i // 17) % 5 == 0: v = int(v * 1.8) + (1 if v else 0)
        days[d] = v
    for i in range(0, 12): days[today - dt.timedelta(days=i)] = max(days[today - dt.timedelta(days=i)], 1 + i % 4)
    for i in range(190, 231): days[today - dt.timedelta(days=i)] = max(days[today - dt.timedelta(days=i)], 1 + i % 3)
    created = today - dt.timedelta(days=1100)
    langs = [("Python", 46.2e5), ("JavaScript", 24.1e5), ("Java", 11.5e5), ("C++", 8.3e5), ("HTML", 5.9e5), ("CSS", 4.0e5)]
    ach = [("pull-shark", "Pull Shark", 2), ("yolo", "YOLO", 1), ("quickdraw", "Quickdraw", 1), ("starstruck", "Starstruck", 1),
           ("pair-extraordinaire", "Pair Extraordinaire", 1), ("galaxy-brain", "Galaxy Brain", 1)]
    return dict(sample=True, login=user, name=CONFIG["name"], created=created, followers=29, repos=24, stars=37, commits=842, prs=64,
                issues=18, contributed=11, days=days, today=today, langs=langs, avatar=synthetic_avatar(), achievements=ach)

def scrape_achievements(login):
    html = http(f"https://github.com/{login}?tab=achievements").decode("utf8", "ignore")
    out, seen = [], set()
    for m in re.finditer(r"achievement=([a-z0-9-]+)", html):
        slug = m.group(1)
        if slug in seen: continue
        seen.add(slug); win = html[m.start(): m.start() + 3000]
        nm = re.search(r'alt="Achievement: ([^"]+)"', win) or re.search(r'>\s*([A-Z][A-Za-z0-9 ]{2,30})\s*<', win)
        tier = re.search(r"achievement-tier-label[^>]*>\s*x(\d+)", win)
        out.append((slug, nm.group(1) if nm else slug.replace("-", " ").title(), int(tier.group(1)) if tier else 1))
    return out

def live_data(user, token):
    from PIL import Image
    u = gql(Q_MAIN, user, token)["user"]
    created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00")).date()
    today = dt.date.today(); days = {}
    for wk in u["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for d in wk["contributionDays"]: days[dt.date.fromisoformat(d["date"])] = d["contributionCount"]
    years = range(created.year, today.year + 1)
    parts = [f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z"){{totalCommitContributions restrictedContributionsCount {CAL}}}' for y in years]
    yr = gql("query($login:String!){user(login:$login){" + " ".join(parts) + "}}", user, token)["user"]
    commits = 0
    for y in years:
        c = yr[f"y{y}"]; commits += c["totalCommitContributions"] + c["restrictedContributionsCount"]
        for wk in c["contributionCalendar"]["weeks"]:
            for d in wk["contributionDays"]: days[dt.date.fromisoformat(d["date"])] = d["contributionCount"]
    nodes = u["repositories"]["nodes"]; lang = {}
    for n in nodes:
        for e in n["languages"]["edges"]: lang[e["node"]["name"]] = lang.get(e["node"]["name"], 0) + e["size"]
    langs = sorted(lang.items(), key=lambda kv: -kv[1])
    try: ach = scrape_achievements(user) or None
    except Exception as e: print("  achievements scrape failed:", e); ach = None
    try: avatar = Image.open(io.BytesIO(http(u["avatarUrl"] + ("&" if "?" in u["avatarUrl"] else "?") + "s=460")))
    except Exception as e: print("  avatar fetch failed:", e); avatar = None
    d = dict(sample=False, login=u["login"], name=u["name"] or CONFIG["name"], created=created, followers=u["followers"]["totalCount"],
             repos=u["repositories"]["totalCount"], stars=sum(n["stargazerCount"] for n in nodes), commits=commits, prs=u["pullRequests"]["totalCount"],
             issues=u["issues"]["totalCount"], contributed=u["repositoriesContributedTo"]["totalCount"], days=days, today=today,
             langs=langs or sample_data(user)["langs"], avatar=avatar, achievements=ach)
    if avatar is None: d["avatar"] = synthetic_avatar()
    if ach is None: d["achievements"] = sample_data(user)["achievements"]; d["ach_sample"] = True
    return d

def load_data():
    user = os.environ.get("GITHUB_REPOSITORY_OWNER") or CONFIG["username"]
    token = os.environ.get("GITHUB_TOKEN")
    d = None
    if token:
        try: d = live_data(user, token)
        except Exception as e: print("  live data failed, using sample data:", e)
    if d is None: d = sample_data(user)
    days, today = d["days"], d["today"]
    d["weeks"] = weeks_from_days(days, today)
    d["level"] = heat_levels({k: v for k, v in days.items() if k >= today - dt.timedelta(days=364)})
    d["streak"] = streaks(days, today)
    d["year_total"] = sum(c for wk in d["weeks"] for _, c in wk)
    d["total"] = sum(days.values())
    d["since"] = min(days)
    return d

def rank_of(d):
    """github-readme-stats style rank -> S, A+, A, A-, B+, B"""
    ex = lambda x: 1 - 2 ** -x; ln = lambda x: x / (1 + x)
    s = (2 * ex(d["commits"] / 250) + 3 * ex(d["prs"] / 50) + ex(d["issues"] / 25) + 4 * ln(d["stars"] / 50) + ln(d["followers"] / 10) + ex(0)) / 11
    pct = (1 - s) * 100
    for lim, lab in ((1, "S"), (12.5, "A+"), (25, "A"), (37.5, "A-"), (50, "B+")):
        if pct <= lim: return lab, pct
    return "B", pct

def fmt(n):
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 10000 else f"{n:,}"

# ───────────────────────────── shared drawing bits ─────────────────────────────
ICON_PATHS = {
    "pin": 'M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11zM12 7.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z',
    "cap": 'M2 9l10-5 10 5-10 5zM6 11.5V16c0 1.5 3 3 6 3s6-1.5 6-3v-4.5',
    "bulb": 'M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.7.7 1 1.5 1 2.5h6c0-1 .3-1.8 1-2.5A6 6 0 0 0 12 3z',
}

def stroke_icon(c, name, x, y, size, color, anim=True):
    cls = ' class="draw"' if anim and not c.static else ""
    return (f'<g transform="translate({r(x)} {r(y)}) scale({r(size / 24, 3)})" fill="none" stroke="{color}" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round"><path d="{ICON_PATHS[name]}"{cls}/></g>')

def avatar_assets(img, n=24, size=320):
    from PIL import Image
    im = img.convert("RGB"); w, h = im.size; s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2))
    small = im.resize((n, n), Image.LANCZOS); px = small.load(); tiles = []
    for j in range(n):
        for i in range(n):
            if math.hypot(i + .5 - n / 2, j + .5 - n / 2) <= n / 2:
                tiles.append((i, j, rgb2hex(px[i, j])))
    buf = io.BytesIO(); im.resize((size, size), Image.LANCZOS).save(buf, "JPEG", quality=80, optimize=True)
    return tiles, "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

# ───────────────────────────── 1. header ─────────────────────────────
def card_header(c, d):
    c.h = 500; T = 14
    cx, cy = 262, 250; R_IMG, R_RING = 104, 112
    tiles, photo = avatar_assets(d["avatar"])
    cell = 2 * R_IMG / 24
    rnd = random.Random(11)

    # --- avatar block
    c.defs.append(f'<clipPath id="{c.p}av"><circle cx="{cx}" cy="{cy}" r="{R_IMG}"/></clipPath>')
    ring = c.grad([(0, TANG), (.35, BUTTER), (.7, SAGE), (1, TANG)], 0, 0, 1, 1)
    sweep = c.grad([(0, "#fff", 0), (.5, "#fff", .55), (1, "#fff", 0)], 0, 0, 1, 0)
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{R_IMG + 20}" fill="#14161A"/>')

    # halo: 52 radial bars = weekly contributions
    weeks = [sum(v for _, v in wk) for wk in d["weeks"]][-52:]
    while len(weeks) < 52: weeks.insert(0, 0)
    mx = max(weeks) or 1; halo = []
    for i, v in enumerate(weeks):
        L = 5 + 30 * (v / mx) ** .8; col = HEAT[max(1, min(5, 1 + int(v / mx * 4.99)))]
        ang = i * 360 / 52
        sty = f' style="--L:{r(L)};animation-delay:-{r(i * .03, 2)}s"' if not c.static else ""
        cls = ' class="hb"' if not c.static else ""
        halo.append(f'<g transform="rotate({r(ang, 2)})"><line x1="0" y1="-128" x2="0" y2="{r(-128 - L)}" stroke="{col}" stroke-width="3.6" '
                    f'stroke-linecap="round" stroke-dasharray="{r(L)}"{cls}{sty}/></g>')
    if not c.static:
        hbk = c.kf("0%,5%{stroke-dashoffset:var(--L)}18%,86%{stroke-dashoffset:0}96%,100%{stroke-dashoffset:var(--L)}")
        c.rule(".hb", f"animation:{hbk} {T}s ease-in-out infinite both")
    c.add(f'<g transform="translate({cx} {cy})">{"".join(halo)}</g>')

    # spinning gradient ring
    c.add(f'<g transform="translate({cx} {cy})"><g class="{"" if c.static else "spin8"}"><circle r="{R_RING}" fill="none" stroke="url(#{ring})" stroke-width="6"/></g></g>')

    # avatar: tiles assemble -> real photo -> scatter
    if c.static:
        c.add(f'<image href="{photo}" x="{cx - R_IMG}" y="{cy - R_IMG}" width="{2 * R_IMG}" height="{2 * R_IMG}" clip-path="url(#{c.p}av)" preserveAspectRatio="xMidYMid slice"/>')
    else:
        fly = c.kf("0%{transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.2);opacity:0}"
                   "9%{transform:none;opacity:1}14%{opacity:1}19%{opacity:0}74%{opacity:0}79%{opacity:1;transform:none}"
                   "89%{opacity:1;transform:none}100%{transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.2);opacity:0}")
        ph = c.kf("0%,11%{opacity:0}19%{opacity:1}74%{opacity:1}80%,100%{opacity:0}")
        sw = c.kf("0%,20%{transform:translateX(-250px)}35%,100%{transform:translateX(250px)}")
        c.rule(".tl", f"transform-box:fill-box;transform-origin:center;animation:{fly} {T}s ease-in-out infinite both")
        c.rule(".ph", f"animation:{ph} {T}s ease-in-out infinite both")
        c.rule(".sw", f"animation:{sw} {T}s ease-in-out infinite both")
        out = []
        for (i, j, col) in tiles:
            x = cx - R_IMG + i * cell; y = cy - R_IMG + j * cell
            a = rnd.uniform(0, 6.28); dist = rnd.uniform(140, 300)
            out.append(f'<rect class="tl" x="{r(x, 2)}" y="{r(y, 2)}" width="{r(cell + .35, 2)}" height="{r(cell + .35, 2)}" fill="{col}" '
                       f'style="--dx:{r(math.cos(a) * dist)}px;--dy:{r(math.sin(a) * dist)}px;--r:{int(rnd.uniform(-540, 540))}deg;animation-delay:-{r(rnd.uniform(0, 1.6), 2)}s"/>')
        c.add(f'<g clip-path="url(#{c.p}av)">{"".join(out)}</g>')
        c.add(f'<g clip-path="url(#{c.p}av)"><g class="ph"><image href="{photo}" x="{cx - R_IMG}" y="{cy - R_IMG}" width="{2 * R_IMG}" height="{2 * R_IMG}" preserveAspectRatio="xMidYMid slice"/>'
              f'<g class="sw"><polygon points="{cx - 30},{cy - R_IMG - 4} {cx + 10},{cy - R_IMG - 4} {cx + 30},{cy + R_IMG + 4} {cx - 10},{cy + R_IMG + 4}" fill="url(#{sweep})"/></g></g></g>')

    # orbit: 8 logos on a dashed circle
    OR = 192; orbit = CONFIG["orbit"]; chips = []
    for k, slug in enumerate(orbit):
        a = (k + .5) * 2 * math.pi / len(orbit); x, y = OR * math.cos(a), OR * math.sin(a)
        inner = (f'<circle r="20" fill="#17191D" stroke="#33373D" stroke-width="1.5"/>' + icon(slug, 0, 0, 22, ball_color("#" + ICONS[slug]["hex"].lstrip("#")) if lum(ICONS[slug]["hex"]) > .08 else TEXT))
        un = f'<g class="unspin">{inner}</g>' if not c.static else inner
        chips.append(f'<g transform="translate({r(x)} {r(y)})">{un}</g>')
    c.rule(".spin8", "animation:sp 8s linear infinite"); c.rule(".spin40", "animation:sp 44s linear infinite"); c.rule(".unspin", "animation:sp 44s linear infinite reverse")
    c.css.append("@keyframes sp{to{transform:rotate(360deg)}}")
    c.add(f'<g transform="translate({cx} {cy})"><circle r="{OR}" fill="none" stroke="#2F3238" stroke-width="1.5" stroke-dasharray="3 9"/>'
          f'<g class="{"" if c.static else "spin40"}">{"".join(chips)}</g></g>')

    # status bubble
    label = CONFIG["status"]; tw = c.tw(label, "m4", 13); pw = tw + 44; px0 = 24; py0 = 458
    c.rule(".dot", "animation:dp 1.8s ease-in-out infinite;transform-box:fill-box;transform-origin:center")
    c.css.append("@keyframes dp{50%{transform:scale(1.7);opacity:.35}}")
    c.add(f'<rect x="{r(px0)}" y="{py0}" width="{r(pw)}" height="30" rx="15" fill="#17191D" stroke="#33373D"/>'
          f'<circle class="{"" if c.static else "dot"}" cx="{r(px0 + 20)}" cy="{py0 + 15}" r="4.5" fill="{SAGE}"/>'
          + c.text(px0 + 33, py0 + 20, label, "m4", 13, TEXT))

    # --- right side
    X0 = 590
    parts = [("~/github", MUTED), ("$", TANG), ("whoami", TEXT)]; x = X0
    for t, col in parts:
        c.add(c.text(x, 76, t, "m4", 20, col)); x += c.tw(t + " ", "m4", 20)
    nm = CONFIG["name"]; size = 74
    while c.tw(nm, "b8", size) > 650: size -= 2
    c.add(c.text(X0 - 3, 162, nm, "b8", size, TEXT, extra='letter-spacing="-1.5"'))
    c.add(f'<rect x="{X0}" y="182" width="64" height="5" rx="2.5" fill="{TANG}"/>')

    # typewriter: CSS only. An opaque cover slides right to reveal the text (works in Safari, Chrome, Firefox)
    fs = 26; cw = FONTS["m4"].adv("a") * fs; ty = 246; tx = X0 + cw * 2
    c.add(c.text(X0, ty, ">", "m4", fs, TANG))
    roles = CONFIG["roles"]
    if c.static:
        c.add(c.text(tx, ty, roles[0], "m4", fs, TEXT))
        c.add(f'<rect x="{r(tx + cw * len(roles[0]) + 3)}" y="{ty - fs + 4}" width="{r(cw * .9)}" height="{fs}" fill="{TANG}"/>')
    else:
        ev, segs, t = [], [], 0.0
        for j, role in enumerate(roles):
            n = len(role); t0 = t
            for k in range(n + 1): ev.append((t + k * .075, j, k))
            t += n * .075 + 1.7
            for k in range(n - 1, -1, -1): ev.append((t + (n - k) * .035, j, k))
            t += n * .035 + .4; segs.append((t0, t))
        total = t; pc = lambda x: r(min(100, x / total * 100), 3)
        def frames(d_): return "".join(f"{k}%{{{v}}}" for k, v in d_.items())
        ST = "steps(1,end)"
        for j, role in enumerate(roles):
            cov = {"0": "transform:translateX(0)"}
            for (tt, jj, k) in ev:
                if jj == j: cov[pc(tt)] = f"transform:translateX({r(k * cw, 2)}px)"
            vis = {"0": "opacity:0"}; vis[pc(segs[j][0])] = "opacity:1"; vis[pc(segs[j][1])] = "opacity:0" if segs[j][1] < total else "opacity:1"
            if segs[j][1] >= total: vis.pop(pc(segs[j][1]), None)
            kc, kv = c.kf(frames(cov)), c.kf(frames(vis))
            c.rule(f".cv{j}", f"animation:{kc} {r(total, 2)}s {ST} infinite"); c.rule(f".vv{j}", f"animation:{kv} {r(total, 2)}s {ST} infinite")
            c.add(f'<g class="vv{j}" opacity="0">' + c.text(tx, ty, role, "m4", fs, TEXT)
                  + f'<rect class="cv{j}" x="{r(tx)}" y="{ty - fs - 4}" width="640" height="{fs + 18}" fill="{BG}"/></g>')
        cur = {"0": "transform:translateX(0)"}
        for (tt, jj, k) in ev: cur[pc(tt)] = f"transform:translateX({r(k * cw, 2)}px)"
        kcur = c.kf(frames(cur)); kbl = c.kf("0%{opacity:1}60%{opacity:0}")
        c.rule(".cur", f"animation:{kcur} {r(total, 2)}s {ST} infinite,{kbl} 1s {ST} infinite")
        c.add(f'<rect class="cur" x="{r(tx + 3)}" y="{ty - fs + 4}" width="{r(cw * .9)}" height="{fs}" fill="{TANG}"/>')

    # info lines
    info = [("pin", TANG, CONFIG["location"]), ("cap", BUTTER, f'{CONFIG["college"]} · {CONFIG["years"]}'), ("bulb", SAGE, "Learning: " + CONFIG["learning"])]
    for i, (ic, col, txt) in enumerate(info):
        y = 306 + i * 40
        c.add(stroke_icon(c, ic, X0 - 1, y - 18, 24, col))
        c.add(c.text(X0 + 38, y, txt, "m4", 17, TEXT))
    c.rule(".draw", "animation:dr 14s ease-in-out infinite both"); c.css.append("@keyframes dr{0%,6%{opacity:0}18%,90%{opacity:1}100%{opacity:0}}")

    # stats row
    c.add(f'<line x1="{X0}" y1="400" x2="{FULL - 50}" y2="400" stroke="{BORDER}"/>')
    stats = [("followers", d["followers"]), ("stars", d["stars"]), ("repos", d["repos"]), ("contributions (1y)", d["year_total"])]
    xs = [X0, X0 + 160, X0 + 300, X0 + 440]
    for (lab, v), x in zip(stats, xs):
        c.add(c.text(x, 448, fmt(v), "b8", 40, TANG if lab.startswith("contrib") else TEXT))
        c.add(c.text(x, 472, lab, "m4", 13, MUTED))


# ───────────────────────────── 2. about as a chat app ─────────────────────────────
CHAT = [
    ("q", "Who are you?"),
    ("a", "Nikunj. Computer Engineering at NTU Singapore with a second major in Business. Fun fact: I'm a sports enthusiast."),
    ("q", "What are you building right now?"),
    ("a", "LLMs from scratch and RAG systems."),
    ("q", "What are you learning?"),
    ("a", "Transformer internals, vector search and quantitative ML."),
    ("q", "Want to collaborate?"),
    ("a", "Yes! LLM, RAG and multimodal AI projects. Ask me about RAG pipelines, hackathons and Chrome extension development."),
]

def wrap(c, text, f, size, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if c.tw(t, f, size) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur]

def card_about(c, d):
    T = 22; FS, LH, PX, PY, GAP = 19, 28, 22, 15, 20
    lay = []; y = 118
    for who, txt in CHAT:
        lines = wrap(c, txt, "b5", FS, 600)
        w = max(c.tw(l, "b5", FS) for l in lines) + 2 * PX; h = len(lines) * LH + 2 * PY - 6
        lay.append((who, lines, w, h, y)); y += h + GAP
    c.h = int(y + 12)
    # chat header
    tiles, photo = avatar_assets(d["avatar"], 8, 120)
    c.defs.append(f'<clipPath id="{c.p}mav"><circle cx="76" cy="52" r="26"/></clipPath>')
    c.add(f'<rect width="{FULL}" height="96" fill="#131518"/><line x1="0" y1="96" x2="{FULL}" y2="96" stroke="{BORDER}"/>')
    c.add(f'<image href="{photo}" x="50" y="26" width="52" height="52" clip-path="url(#{c.p}mav)" preserveAspectRatio="xMidYMid slice"/>'
          f'<circle cx="76" cy="52" r="27" fill="none" stroke="{TANG}" stroke-width="2"/><circle cx="98" cy="74" r="7" fill="#131518"/>'
          f'<circle class="{"" if c.static else "dot"}" cx="98" cy="74" r="5" fill="{SAGE}"/>')
    c.rule(".dot", "animation:dp 1.8s ease-in-out infinite;transform-box:fill-box;transform-origin:center"); c.css.append("@keyframes dp{50%{transform:scale(1.6);opacity:.4}}")
    c.add(c.text(120, 46, CONFIG["name"].split()[0], "b7", 22), c.text(120, 70, "online · usually replies in a commit", "m4", 14, SAGE))
    c.rule(".bd", "animation:bn .9s ease-in-out infinite"); c.css.append("@keyframes bn{0%,60%,100%{transform:translateY(0)}30%{transform:translateY(-6px)}}")
    for i, (who, lines, w, h, y) in enumerate(lay):
        x = 50 if who == "q" else FULL - 50 - w
        fill, tcol = ("#23262B", TEXT) if who == "q" else (TANG, DARK)
        bub = f'<rect x="{r(x)}" y="{y}" width="{r(w)}" height="{h}" rx="20" fill="{fill}"/>'
        for k, l in enumerate(lines): bub += c.text(x + PX, y + PY + 14 + k * LH - 2, l, "b5", FS, tcol)
        if c.static: c.add(bub); continue
        s = .8 + i * 2.5; pop = s + 1.0
        a0, a1, a2, a3 = (v / T * 100 for v in (s, s + .35, pop - .1, pop + .15))
        k_ind = c.kf(f"0%,{r(a0, 2)}%{{opacity:0}}{r(a1, 2)}%,{r(a2, 2)}%{{opacity:1}}{r(a3, 2)}%,100%{{opacity:0}}")
        p0, p1, f0, f1 = pop / T * 100, (pop + .35) / T * 100, 21.0 / T * 100, 21.6 / T * 100
        k_bub = c.kf(f"0%,{r(p0, 2)}%{{opacity:0;transform:translateY(14px) scale(.94)}}{r(p1, 2)}%{{opacity:1;transform:none}}{r(f0, 2)}%{{opacity:1}}{r(f1, 2)}%,100%{{opacity:0}}")
        c.rule(f".bi{i}", f"animation:{k_ind} {T}s linear infinite"); c.rule(f".bb{i}", f"animation:{k_bub} {T}s ease-out infinite;transform-box:fill-box;transform-origin:{'left' if who == 'q' else 'right'} bottom")
        ix = x if who == "q" else FULL - 50 - 74
        dots = "".join(f'<circle class="bd" cx="{ix + 22 + n * 16}" cy="{y + 19}" r="4.5" fill="{MUTED}" style="animation-delay:{n * .15}s"/>' for n in range(3))
        c.add(f'<g class="bi{i}" opacity="0"><rect x="{ix}" y="{y}" width="74" height="38" rx="19" fill="{"#23262B" if who == "q" else "#3A2A1E"}"/>{dots}</g>')
        c.add(f'<g class="bb{i}" opacity="0">{bub}</g>')

# ───────────────────────────── 3. tech stack: three tilted 3D rings ─────────────────────────────
def ball_defs(c):
    """shared glossy cream 3D ball (radius 25)"""
    body = c.rgrad([(0, "#FFFFFF"), (.5, "#F3EEE6"), (1, "#B7AD9E")], .36, .3, .85)
    rim = c.rgrad([(.68, "#3B2A16", 0), (1, "#3B2A16", .38)], .5, .5, .5)
    sh = c.rgrad([(0, "#000", .5), (1, "#000", 0)], .5, .5, .5)
    spec = c.rgrad([(0, "#fff", .95), (1, "#fff", 0)], .5, .5, .5)
    bid = c.uid("ball")
    c.defs.append(f'<g id="{bid}"><ellipse cx="3" cy="29" rx="21" ry="5.5" fill="url(#{sh})"/><circle r="25" fill="url(#{body})"/>'
                  f'<circle r="25" fill="url(#{rim})"/><ellipse cx="-9" cy="-12" rx="10" ry="5.5" transform="rotate(-35 -9 -12)" fill="url(#{spec})"/></g>')
    return bid

def ball(bid, slug):
    hexc = "#" + ICONS[slug]["hex"].lstrip("#")
    return f'<use href="#{bid}"/>' + icon(slug, 0, 1, 27, ball_color(hexc))

def card_stack(c, d):
    c.h = 636; cx, cy = FULL / 2, 352; N = 48
    bid = ball_defs(c)
    rings = [  # (radius, y-squash, roll deg, seconds, direction, phase deg)
        (528, .36, -4, 96, 1, 0), (398, .35, 3, 72, -1, 15), (268, .34, -2, 54, 1, 8)]
    def proj(R, ky, roll, th):
        x3, z3 = R * math.cos(th), R * math.sin(th); sx, sy = x3, z3 * ky; a = math.radians(roll)
        return cx + sx * math.cos(a) - sy * math.sin(a), cy + sx * math.sin(a) + sy * math.cos(a), z3 / R
    c.add(c.text(52, 52, "Languages & Tools", "b7", 22), c.text(52, 76, f"{sum(len(r_[2]) for r_ in CONFIG['rings'])} tools on three rings", "m4", 13, MUTED))
    # ring guides + titles
    for (title, col, slugs), (R, ky, roll, sec, dr, ph) in zip(CONFIG["rings"], rings):
        pts = [proj(R, ky, roll, 2 * math.pi * i / 120) for i in range(120)]
        c.add(f'<polygon points="{" ".join(f"{r(x)},{r(y)}" for x, y, _ in pts)}" fill="none" stroke="{col}" stroke-opacity=".28" stroke-width="1.5" stroke-dasharray="2 7"/>')
        bx, by, _ = proj(R, ky, roll, -math.pi / 2)
        c.add(c.text(bx, by - 36, title, "m4", 13, col, "middle"))
    if c.static: c.add(c.text(cx, cy + 6, "my stack", "b8", 34, TEXT, "middle", 'opacity=".95"'), c.text(cx, cy + 30, "languages · ai/ml · tools", "m4", 12, MUTED, "middle"))
    items = []
    for ri, ((title, col, slugs), (R, ky, roll, sec, dr, ph)) in enumerate(zip(CONFIG["rings"], rings)):
        for k, slug in enumerate(slugs):
            items.append((ri, k, slug, R, ky, roll, sec, dr, math.radians(ph) + k * 2 * math.pi / len(slugs)))
    sc = lambda dp: .74 + .42 * (dp + 1) / 2
    op = lambda dp: .5 + .5 * (dp + 1) / 2
    if c.static:
        for it in sorted(items, key=lambda it: proj(it[3], it[4], it[5], it[8])[2]):
            x, y, dp = proj(it[3], it[4], it[5], it[8])
            c.add(f'<g transform="translate({r(x)} {r(y)}) scale({r(sc(dp), 3)})" opacity="{r(op(dp), 2)}">{ball(bid, it[2])}</g>')
        return
    back, front = [], []
    for ri, k, slug, R, ky, roll, sec, dr, th0 in items:
        tr, scs, ob, of = [], [], [], []
        for i in range(N + 1):
            th = th0 + dr * 2 * math.pi * (i % N) / N
            x, y, dp = proj(R, ky, roll, th)
            w = min(1, max(0, (dp + .14) / .28)); w = w * w * (3 - 2 * w)
            tr.append(f"{r(x)},{r(y)}"); scs.append(r(sc(dp), 3)); ob.append(r(op(dp) * (1 - w), 2)); of.append(r(op(dp) * w, 2))
        dur = f'dur="{sec}s" repeatCount="indefinite"'
        def wrap_item(vals_o):
            return (f'<g><animateTransform attributeName="transform" type="translate" values="{";".join(tr)}" {dur}/>'
                    f'<g><animateTransform attributeName="transform" type="scale" values="{";".join(scs)}" {dur}/>'
                    f'<g opacity="0"><animate attributeName="opacity" values="{";".join(vals_o)}" {dur}/>{ball(bid, slug)}</g></g></g>')
        back.append(wrap_item(ob)); front.append(wrap_item(of))
    # back items sit behind the core label, front items in front of it
    c.add("".join(back))
    c.add(f'<ellipse cx="{cx}" cy="{cy + 4}" rx="96" ry="38" fill="{BG}" opacity=".55"/>', c.text(cx, cy + 6, "my stack", "b8", 34, TEXT, "middle", 'opacity=".95"'),
          c.text(cx, cy + 30, "languages · ai/ml · tools", "m4", 12, MUTED, "middle"))
    c.add("".join(front))


# ───────────────────────────── 4a. GitHub stats: isometric bars + rank coin ─────────────────────────────
def iso_box(X, Y, h, wx=22, wy=12.7):
    top = [(X, Y - wy - h), (X + wx, Y - h), (X, Y + wy - h), (X - wx, Y - h)]
    left = [(X - wx, Y), (X, Y + wy), (X, Y + wy - h), (X - wx, Y - h)]
    right = [(X, Y + wy), (X + wx, Y), (X + wx, Y - h), (X, Y + wy - h)]
    f = lambda p: " ".join(f"{r(a, 2)},{r(b, 2)}" for a, b in p)
    return f(top), f(left), f(right)

def card_stats(c, d):
    c.h = 440; c.w = HALF; T = 12
    c.add(c.text(34, 50, "GitHub Stats", "b7", 22), c.text(34, 74, f"@{d['login']} · log-scaled", "m4", 13, MUTED))
    metrics = [("commits", d["commits"], TANG), ("PRs", d["prs"], BUTTER), ("issues", d["issues"], SAGE),
               ("stars", d["stars"], BLUSH), ("followers", d["followers"], TANG), ("repos", d["repos"], BUTTER)]
    vmax = max(1000, max(m[1] for m in metrics)); HMAX = 100
    X0, Y0, step = 60, 236, (54, 31)
    for i, (lab, v, col) in enumerate(metrics):
        X, Y = X0 + i * step[0], Y0 + i * step[1]
        h = 10 + (HMAX - 10) * math.log10(1 + v) / math.log10(1 + vmax)
        top, left, right = iso_box(X, Y, h); ftop, fleft, fright = iso_box(X, Y, .01)
        cl, cr = mix(col, "#000", .42), mix(col, "#000", .22)
        c.add(f'<ellipse cx="{X + 6}" cy="{Y + 12}" rx="30" ry="12" fill="#000" opacity=".35"/>')
        if c.static:
            c.add(f'<polygon points="{left}" fill="{cl}"/><polygon points="{right}" fill="{cr}"/><polygon points="{top}" fill="{col}"/>')
            c.add(c.text(X, Y - h - 20, fmt(v), "b8", 16, TEXT, "middle"))
        else:
            g = 1.3; dl = r(i * .16, 2)
            keyT = f"0;{r(g / T, 4)};{r((T - 1.6) / T, 4)};1"
            spl = 'calcMode="spline" keySplines=".2 .8 .2 1;0 0 1 1;.6 0 .8 .2"'
            base = f'dur="{T}s" begin="{dl}s" repeatCount="indefinite" keyTimes="{keyT}" {spl}'
            for pts, fpts, fill in ((left, fleft, cl), (right, fright, cr)):
                c.add(f'<polygon points="{pts}" fill="{fill}"><animate attributeName="points" values="{fpts};{pts};{pts};{fpts}" {base}/></polygon>')
            tv = f"0 {r(h)};0 0;0 0;0 {r(h)}"
            c.add(f'<g><animateTransform attributeName="transform" type="translate" values="{tv}" {base}/>'
                  f'<polygon points="{top}" fill="{col}"/>'
                  f'<g opacity="0"><animate attributeName="opacity" dur="{T}s" begin="{dl}s" repeatCount="indefinite" keyTimes="0;{r((g + .1) / T, 4)};{r((g + .5) / T, 4)};{r((T - 1.8) / T, 4)};{r((T - 1.4) / T, 4)};1" values="0;0;1;1;0;0"/>'
                  + c.text(X, Y - h - 20, fmt(v), "b8", 16, TEXT, "middle") + '</g></g>')
        c.add(c.text(X, Y + 34, lab, "m4", 12, MUTED, "middle"))
    # rank coin
    rk, pct = rank_of(d); CX, CY, RR = 506, 214, 66
    gold = c.rgrad([(0, "#FFF1B3"), (.45, "#FFD45C"), (.8, "#E0A526"), (1, "#B97F12")], .38, .32, .8)
    c.add(f'<ellipse cx="{CX}" cy="{CY + RR + 22}" rx="62" ry="11" fill="#000" opacity=".4"/>')
    def face(label, big, small, sz):
        return (f'<circle cy="9" r="{RR}" fill="#8A5A12"/><circle r="{RR}" fill="url(#{gold})" stroke="#FFF1B3" stroke-width="1.5"/>'
                f'<circle r="{RR - 11}" fill="none" stroke="#B97F12" stroke-width="2.5" stroke-dasharray="3 5"/>'
                + c.text(0, sz * .34 - 2, big, "b8", sz, DARK, "middle") + c.text(0, RR - 20, small, "m4", 12, "#6B430A", "middle")
                + c.text(0, -RR + 29, label, "m4", 11, "#6B430A", "middle"))
    front = face("RANK", rk, "overall", 64 if len(rk) < 2 else 56)
    back = face("SCORE", f"{100 - pct:.0f}", "out of 100", 56)
    if c.static: c.add(f'<g transform="translate({CX} {CY})">{front}</g>')
    else:
        fa = c.kf("0%,40%{transform:scaleX(1)}50%,94%{transform:scaleX(0)}100%{transform:scaleX(1)}")
        fb = c.kf("0%,50%{transform:scaleX(0)}60%,90%{transform:scaleX(1)}95%,100%{transform:scaleX(0)}")
        c.add(f'<g transform="translate({CX} {CY})"><g style="animation:{fa} 6s ease-in-out infinite">{front}</g><g style="animation:{fb} 6s ease-in-out infinite">{back}</g></g>')
    c.add(c.text(CX, CY + RR + 56, "overall rank", "m4", 12, MUTED, "middle"))


# ───────────────────────────── 4b. languages: tilted 3D donut ─────────────────────────────
LANG_COLS = [TANG, BUTTER, SAGE, BLUSH, "#E8B07E", "#6FA06A", "#6B6F76"]

def card_langs(c, d):
    c.h = 440; c.w = HALF; T = 12
    c.add(c.text(34, 50, "Most Used Languages", "b7", 22), c.text(34, 74, "by bytes · public repos", "m4", 13, MUTED))
    langs = d["langs"][:6]; tot = sum(v for _, v in d["langs"]) or 1
    shares = [v / tot for _, v in langs]; rest = 1 - sum(shares)
    items = [(n, s, LANG_COLS[i]) for i, ((n, _), s) in enumerate(zip(langs, shares))]
    if rest > .005: items.append(("Other", rest, LANG_COLS[6]))
    cx, cy, rx, ry, rxi, ryi, TH = 190, 232, 138, 64, 66, 30, 26
    P = lambda a, rr_x, rr_y, dy=0: (cx + rr_x * math.cos(a), cy + rr_y * math.sin(a) + dy)
    pt = lambda p: f"{r(p[0], 2)} {r(p[1], 2)}"
    def pieces(a1, a2):
        cuts = [a1] + [b for b in (0, math.pi) if a1 < b < a2] + [a2]
        return [(cuts[i], cuts[i + 1], math.sin((cuts[i] + cuts[i + 1]) / 2) > 0) for i in range(len(cuts) - 1)]
    c.add(f'<ellipse cx="{cx}" cy="{cy + TH + 8}" rx="{rx + 10}" ry="{ry + 8}" fill="#000" opacity=".35"/>')
    a = -math.pi / 2; slices = []
    for idx, (name, s, col) in enumerate(items):
        a2 = a + s * 2 * math.pi; mid = (a + a2) / 2; g = []
        pcs = pieces(a, a2)
        for (p1, p2, front) in pcs:
            if not front:  # inner wall visible through the hole
                s1, s2 = P(p1, rxi, ryi), P(p2, rxi, ryi); e1, e2 = P(p1, rxi, ryi, TH), P(p2, rxi, ryi, TH)
                g.append(f'<path d="M{pt(s1)} A{rxi} {ryi} 0 0 1 {pt(s2)} L{pt(e2)} A{rxi} {ryi} 0 0 0 {pt(e1)}Z" fill="{mix(col, "#000", .6)}"/>')
        o1, o2, i1, i2 = P(a, rx, ry), P(a2, rx, ry), P(a, rxi, ryi), P(a2, rxi, ryi); lg = 1 if (a2 - a) > math.pi else 0
        g.append(f'<path d="M{pt(o1)} A{rx} {ry} 0 {lg} 1 {pt(o2)} L{pt(i2)} A{rxi} {ryi} 0 {lg} 0 {pt(i1)}Z" fill="{col}" stroke="{BG}" stroke-width="1.4" stroke-linejoin="round"/>')
        for (p1, p2, front) in pcs:
            if front:
                s1, s2 = P(p1, rx, ry), P(p2, rx, ry); e1, e2 = P(p1, rx, ry, TH), P(p2, rx, ry, TH)
                g.append(f'<path d="M{pt(s1)} A{rx} {ry} 0 0 1 {pt(s2)} L{pt(e2)} A{rx} {ry} 0 0 0 {pt(e1)}Z" fill="{mix(col, "#000", .38)}"/>')
        slices.append((math.sin(mid), idx, "".join(g)))
        a = a2
    for sn, idx, g in sorted(slices):
        if c.static: c.add(f'<g>{g}</g>'); continue
        s0 = .35 + idx * .38; p0, p1 = s0 / T * 100, (s0 + .45) / T * 100
        lift = ""
        if idx == 0: lift = f"{r((5.5) / T * 100, 2)}%{{transform:translateY(0)}}{r(6.4 / T * 100, 2)}%,{r(8.8 / T * 100, 2)}%{{transform:translateY(-16px)}}{r(9.7 / T * 100, 2)}%{{transform:translateY(0)}}"
        k = c.kf(f"0%,{r(p0, 2)}%{{opacity:0;transform:translateY(-80px)}}{r(p1, 2)}%{{opacity:1;transform:translateY(5px)}}{r(p1 + 1.6, 2)}%{{transform:translateY(0)}}{lift}"
                 f"92%{{opacity:1;transform:translateY(0)}}99%,100%{{opacity:0;transform:translateY(-30px)}}")
        c.add(f'<g style="animation:{k} {T}s ease-in-out infinite both">{g}</g>')
    c.add(c.text(cx, cy + 5, f"{items[0][1] * 100:.0f}%", "b8", 26, TEXT, "middle"), c.text(cx, cy + 22, items[0][0], "m4", 11, MUTED, "middle"))
    # legend
    lx, ly = 384, 128
    for i, (name, s, col) in enumerate(items):
        y = ly + i * 41
        c.add(f'<circle cx="{lx}" cy="{y - 5}" r="6" fill="{col}"/>', c.text(lx + 18, y, name, "b7", 17, TEXT),
              c.text(lx + 226, y, f"{s * 100:.1f}%", "m4", 14, MUTED, "end"),
              f'<rect x="{lx + 18}" y="{y + 9}" width="208" height="4" rx="2" fill="{BORDER}"/><rect x="{lx + 18}" y="{y + 9}" width="{r(208 * s, 1)}" height="4" rx="2" fill="{col}"/>')

# ───────────────────────────── 5. streak ─────────────────────────────
def dfmt(d): return d.strftime("%b %-d, %Y") if d else "—"

def card_streak(c, d):
    c.h = 300; T = 10; st = d["streak"]
    cols = [213, 640, 1067]
    for x in (427, 853): c.add(f'<line x1="{x}" y1="52" x2="{x}" y2="248" stroke="{BORDER}"/>')
    # left: total
    c.add(c.text(cols[0], 52, "TOTAL CONTRIBUTIONS", "m4", 13, MUTED, "middle"),
          c.text(cols[0], 176, fmt(d["total"]), "b8", 76, TEXT, "middle"),
          c.text(cols[0], 226, f'{dfmt(d["since"])} – Present', "m4", 14, MUTED, "middle"))
    # right: longest
    br = st["best_range"]
    c.add(c.text(cols[2], 52, "LONGEST STREAK", "m4", 13, MUTED, "middle"),
          c.text(cols[2], 176, str(st["best"]), "b8", 76, BUTTER, "middle"),
          c.text(cols[2] + 0, 226, f'{dfmt(br[0])} – {dfmt(br[1])}', "m4", 14, MUTED, "middle"),
          c.text(cols[2], 200, "days", "m4", 14, MUTED, "middle"))
    # middle: current streak ring + flame
    RR = 82; cy = 150; circ = 2 * math.pi * RR; frac = min(1, st["cur"] / max(1, st["best"]))
    c.add(c.text(cols[1], 38, "CURRENT STREAK", "m4", 13, MUTED, "middle"),
          f'<g transform="translate({cols[1]} {cy}) rotate(-90)"><circle r="{RR}" fill="none" stroke="{BORDER}" stroke-width="9"/>')
    ringcls = "" if c.static else ' class="pr"'
    if not c.static:
        k = c.kf(f"0%,4%{{stroke-dashoffset:{r(circ, 1)}}}22%,86%{{stroke-dashoffset:{r(circ * (1 - frac), 1)}}}100%{{stroke-dashoffset:{r(circ, 1)}}}")
        c.rule(".pr", f"animation:{k} {T}s ease-in-out infinite both")
    c.add(f'<circle r="{RR}" fill="none" stroke="{TANG}" stroke-width="9" stroke-linecap="round" stroke-dasharray="{r(circ, 1)}" '
          f'stroke-dashoffset="{r(circ * (1 - frac), 1)}"{ringcls}/></g>')
    fl = c.grad([(0, BUTTER), (1, TANG)], 0, 0, 0, 1)
    flame = (f'<g transform="translate({cols[1] - 19} {cy - 66})"><g class="{"" if c.static else "fl"}"><path d="M19 0C23 12 37 17 37 33C37 44 29 51 19 51C9 51 1 44 1 33C1 26 5 21 9 17C9 25 13 27 15 27C13 17 13 8 19 0Z" fill="url(#{fl})"/>'
             f'<path d="M19 22C21 28 27 31 27 38C27 43 23 47 19 47C15 47 11 43 11 38C11 33 15 31 19 22Z" fill="{BUTTER}" opacity=".9"/></g></g>')
    c.rule(".fl", "transform-box:fill-box;transform-origin:50% 100%;animation:fk 1.3s ease-in-out infinite"); c.css.append("@keyframes fk{0%,100%{transform:scale(1,1) rotate(0)}30%{transform:scale(.94,1.07) rotate(-3deg)}65%{transform:scale(1.04,.95) rotate(2.5deg)}}")
    c.add(flame, c.text(cols[1], cy + 40, str(st["cur"]), "b8", 58, TEXT, "middle"), c.text(cols[1], cy + 62, "days", "m4", 14, MUTED, "middle"))
    cr = st["cur_range"]
    c.add(c.text(cols[1], 278, f'{dfmt(cr[0])} – {dfmt(cr[1])}' if cr[0] else "start a streak today", "m4", 14, MUTED, "middle"))


# ───────────────────────────── 6. contribution tetris ─────────────────────────────
def card_tetris(c, d):
    T = 16; weeks = d["weeks"]; NW = len(weeks); lvl = d["level"]
    PITCH, CELL, GX, GY = 21.6, 17.5, 62, 160
    c.h = 396
    c.add(c.text(34, 44, "Contribution Tetris", "b7", 22), c.text(34, 68, f'{fmt(d["year_total"])} contributions in the last year', "m4", 13, MUTED))
    gx = lambda w: GX + w * PITCH; gy = lambda rr: GY + rr * PITCH
    # month + weekday labels
    last = -9
    for w, wk in enumerate(weeks):
        dd = wk[0][0]
        if (dd.day <= 7 and (w - last) >= 4) or w == 0:
            if w == 0 and len(weeks) > 1 and weeks[1][0][0].day <= 7: continue
            c.add(c.text(gx(w), GY - 10, dd.strftime("%b"), "m4", 12, MUTED)); last = w
    for rr, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")): c.add(c.text(GX - 12, gy(rr) + 13, lab, "m4", 11, MUTED, "end"))
    # cells
    cells = []; best = (-1, None)
    for w, wk in enumerate(weeks):
        for (dd, v) in wk:
            rr = (dd.weekday() + 1) % 7; cells.append((w, rr, dd, v))
            if v > best[0]: best = (v, (w, rr, dd))
    CLAW_Y = 120
    if c.static:
        for (w, rr, dd, v) in cells: c.add(f'<rect x="{r(gx(w), 2)}" y="{r(gy(rr), 2)}" width="{CELL}" height="{CELL}" rx="4" fill="{HEAT[lvl(v)]}"/>')
    else:
        bycol = {}
        for (w, rr, dd, v) in cells: bycol.setdefault(w, []).append((rr, dd, v))
        out = []
        for w in range(NW):
            p = (1.0 + .2 * w) / T * 100
            k = c.kf(f"0%,{r(p, 2)}%{{opacity:0;transform:translateY(var(--f)) scale(.55)}}{r(p + .5, 2)}%{{opacity:1;transform:translateY(var(--f)) scale(1)}}"
                     f"{r(p + 2.4, 2)}%{{transform:translateY(0)}}{r(p + 3.4, 2)}%{{transform:translateY(-6px)}}{r(p + 4.4, 2)}%{{transform:translateY(0)}}"
                     f"86%{{transform:none;opacity:1}}89.5%{{transform:scale(1.5);opacity:1}}92.5%{{transform:scale(0);opacity:0}}100%{{transform:scale(0);opacity:0}}")
            c.rule(f".c{w}", f"animation:{k} {T}s linear infinite both")
            for (rr, dd, v) in bycol[w]:
                out.append(f'<rect class="t c{w}" x="{r(gx(w), 2)}" y="{r(gy(rr), 2)}" width="{CELL}" height="{CELL}" rx="4" fill="{HEAT[lvl(v)]}" '
                           f'style="--f:{r(CLAW_Y - gy(rr))}px;animation-delay:{r(rr * .035, 3)}s"/>')
        c.rule(".t", "transform-box:fill-box;transform-origin:center")
        c.add("".join(out))
        # light sweep through the squares via a mask
        mid = c.uid("m"); swg = c.grad([(0, "#fff", 0), (.5, "#fff", .75), (1, "#fff", 0)], 0, 0, 1, 0)
        c.defs.append(f'<mask id="{mid}" maskUnits="userSpaceOnUse" x="0" y="0" width="{FULL}" height="{c.h}">'
                      + "".join(f'<rect x="{r(gx(w), 2)}" y="{r(gy(rr), 2)}" width="{CELL}" height="{CELL}" rx="4" fill="#fff"/>' for (w, rr, dd, v) in cells) + "</mask>")
        ks = c.kf(f"0%,76%{{transform:translateX(-160px)}}88%,100%{{transform:translateX({FULL + 40}px)}}")
        c.rule(".swp", f"animation:{ks} {T}s ease-in-out infinite both")
        c.add(f'<g mask="url(#{mid})"><g class="swp"><polygon points="0,{GY - 4} 70,{GY - 4} 40,{GY + 7 * PITCH + 4} -30,{GY + 7 * PITCH + 4}" fill="url(#{swg})"/></g></g>')
    # today pulse + outline
    tw_, tr_, tdd, _ = cells[-1]; tx, ty = gx(tw_) + CELL / 2, gy(tr_) + CELL / 2
    c.add(f'<rect x="{r(gx(tw_) - 1.5, 2)}" y="{r(gy(tr_) - 1.5, 2)}" width="{CELL + 3}" height="{CELL + 3}" rx="5" fill="none" stroke="{TEXT}" stroke-width="1.4"/>')
    if not c.static:
        c.rule(".tp", "transform-box:fill-box;transform-origin:center;animation:tpk 2s ease-out infinite"); c.css.append("@keyframes tpk{0%{transform:scale(1);opacity:.9}100%{transform:scale(2.6);opacity:0}}")
        c.add(f'<rect class="tp" x="{r(gx(tw_), 2)}" y="{r(gy(tr_), 2)}" width="{CELL}" height="{CELL}" rx="4" fill="none" stroke="{TANG}" stroke-width="2"/>')
    # busiest-day tooltip
    bv, (bw, brr, bdd) = best; label = f'{bv} contributions · {bdd.strftime("%a, %b %-d")}'
    tw = c.tw(label, "m4", 12) + 24; bx = gx(bw) + CELL / 2
    bxl = min(max(bx - tw / 2, GX), FULL - 30 - tw)
    above = brr >= 2
    ty0 = gy(brr) - 38 if above else gy(brr) + CELL + 12
    tip = (f'<rect x="{r(bxl)}" y="{r(ty0)}" width="{r(tw)}" height="26" rx="8" fill="{TEXT}"/>'
           + (f'<polygon points="{r(bx - 6)},{r(ty0 + 26)} {r(bx + 6)},{r(ty0 + 26)} {r(bx)},{r(ty0 + 33)}" fill="{TEXT}"/>' if above else f'<polygon points="{r(bx - 6)},{r(ty0)} {r(bx + 6)},{r(ty0)} {r(bx)},{r(ty0 - 7)}" fill="{TEXT}"/>')
           + c.text(bxl + tw / 2, ty0 + 17, label, "m4", 12, DARK, "middle"))
    if c.static: c.add(tip)
    else:
        kt_ = c.kf("0%,74%{opacity:0;transform:translateY(6px)}77%,89%{opacity:1;transform:none}92%,100%{opacity:0}")
        c.add(f'<g style="animation:{kt_} {T}s ease-out infinite both">{tip}</g>')
    # legend
    lx = FULL - 34 - (6 * 22 + 90)
    c.add(c.text(lx, GY + 7 * PITCH + 34, "Less", "m4", 12, MUTED))
    for i, col in enumerate(HEAT): c.add(f'<rect x="{lx + 38 + i * 22}" y="{GY + 7 * PITCH + 22}" width="15" height="15" rx="4" fill="{col}"/>')
    c.add(c.text(lx + 38 + 6 * 22 + 4, GY + 7 * PITCH + 34, "More", "m4", 12, MUTED))
    # gantry crane
    RY = 98; rail = f'<rect x="{GX - 14}" y="{RY - 6}" width="{r(gx(NW - 1) + CELL - GX + 28)}" height="8" rx="4" fill="#2A2D33"/>'
    posts = "".join(f'<rect x="{px}" y="{RY - 6}" width="6" height="{GY - 22 - RY + 6}" rx="3" fill="#2A2D33"/>' for px in (GX - 14, r(gx(NW - 1) + CELL + 8)))
    c.add(rail, posts)
    x_first, x_last = gx(0) + CELL / 2, gx(NW - 1) + CELL / 2
    crane = (f'<rect x="-22" y="{RY - 8}" width="44" height="18" rx="5" fill="{BUTTER}"/><rect x="-10" y="{RY - 14}" width="20" height="8" rx="3" fill="#C9A236"/>'
             f'<line x1="0" y1="{RY + 10}" x2="0" y2="{CLAW_Y - 8}" stroke="#6B6F76" stroke-width="2"/>'
             f'<path d="M-12 {CLAW_Y - 10} h24 v6 h-24z" fill="{BUTTER}"/><path d="M-11 {CLAW_Y - 4} L-11 {CLAW_Y + 14} M11 {CLAW_Y - 4} L11 {CLAW_Y + 14}" stroke="#C9A236" stroke-width="3" stroke-linecap="round"/>')
    if c.static: c.add(f'<g transform="translate({r(x_first)} 0)">{crane}</g>')
    else:
        t0, t1 = 1.0 / T * 100, (1.0 + .2 * (NW - 1)) / T * 100
        kc = c.kf(f"0%,{r(t0, 2)}%{{transform:translateX({r(x_first)}px)}}{r(t1, 2)}%{{transform:translateX({r(x_last)}px)}}{r(t1 + 6.25, 2)}%{{transform:translateX({r(x_last)}px)}}{r(t1 + 18.75, 2)}%,100%{{transform:translateX({r(x_first)}px)}}")
        c.rule(".crane", f"animation:{kc} {T}s linear infinite both")
        colseq = []
        for w in range(NW):
            mxv = max(v for _, _, v in bycol[w]); colseq.append((1.0 + .2 * w, HEAT[lvl(mxv)]))
        kk, vv = kt(colseq, T)
        blk = (f'<rect x="-8.5" y="{CLAW_Y - 3}" width="17" height="17" rx="4" fill="{HEAT[3]}"><animate attributeName="fill" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kk}" values="{vv}"/>'
               f'<animate attributeName="opacity" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="0;{r((1.0 + .2 * NW + .1) / T, 4)}" values="1;0"/></rect>')
        c.add(f'<g class="crane">{crane}{blk}</g>')


# ───────────────────────────── 7. last 60 days as a 3D ribbon ─────────────────────────────
def card_activity(c, d):
    T = 14; days, today = d["days"], d["today"]
    seq = [(today - dt.timedelta(days=59 - i)) for i in range(60)]; vals = [days.get(x, 0) for x in seq]
    mx = max(vals) or 1; Y0, XL, XR, DX, DY, HM = 330, 88, 1118, 36, 22, 190
    c.h = 440
    c.add(c.text(34, 44, "Contribution Activity", "b7", 22), c.text(34, 68, f"last 60 days · {sum(vals)} contributions", "m4", 13, MUTED))
    xs = [XL + (XR - XL) * i / 59 for i in range(60)]; hs = [8 + HM * (v / mx) ** .85 for v in vals]
    # isometric floor
    t0, t1, xa, xb = -1.3, 2.6, XL - 36, XR + 36
    P = lambda x, t: f"{r(x + t * DX)},{r(Y0 - t * DY)}"
    c.add(f'<polygon points="{P(xa, t0)} {P(xb, t0)} {P(xb, t1)} {P(xa, t1)}" fill="#14161A" stroke="{BORDER}"/>')
    for i in range(0, 60, 5): c.add(f'<line x1="{P(xs[i], t0).split(",")[0]}" y1="{P(xs[i], t0).split(",")[1]}" x2="{P(xs[i], t1).split(",")[0]}" y2="{P(xs[i], t1).split(",")[1]}" stroke="#23262B"/>')
    for t in (-.65, 0, 1, 2): c.add(f'<line x1="{P(xa, t).split(",")[0]}" y1="{P(xa, t).split(",")[1]}" x2="{P(xb, t).split(",")[0]}" y2="{P(xb, t).split(",")[1]}" stroke="#23262B"/>')
    gfront = c.grad([(0, TANG), (.55, "#B8581E"), (1, "#3A1D0A")], 0, 0, 0, 1)
    roofs = []
    for i in range(59):
        h1, h2 = hs[i], hs[i + 1]; t = ((h1 + h2) / 2 - 8) / HM; col = mix(BUTTER, TANG, min(1, t * 1.15))
        roofs.append(f'<polygon points="{r(xs[i])},{r(Y0 - h1)} {r(xs[i + 1])},{r(Y0 - h2)} {r(xs[i + 1] + DX)},{r(Y0 - h2 - DY)} {r(xs[i] + DX)},{r(Y0 - h1 - DY)}" fill="{col}" stroke="{mix(col, "#000", .25)}" stroke-width=".4"/>')
    front = f'M{r(xs[0])} {Y0} ' + " ".join(f"L{r(x)} {r(Y0 - h)}" for x, h in zip(xs, hs)) + f" L{r(xs[-1])} {Y0}Z"
    ends = (f'<polygon points="{r(xs[0])},{Y0} {r(xs[0])},{r(Y0 - hs[0])} {r(xs[0] + DX)},{r(Y0 - hs[0] - DY)} {r(xs[0] + DX)},{r(Y0 - DY)}" fill="#7A3A12"/>'
            f'<polygon points="{r(xs[-1])},{Y0} {r(xs[-1])},{r(Y0 - hs[-1])} {r(xs[-1] + DX)},{r(Y0 - hs[-1] - DY)} {r(xs[-1] + DX)},{r(Y0 - DY)}" fill="#7A3A12"/>')
    body = f'{ends}{"".join(roofs)}<path d="{front}" fill="url(#{gfront})"/><polyline points="{" ".join(f"{r(x)},{r(Y0 - h)}" for x, h in zip(xs, hs))}" fill="none" stroke="{BUTTER}" stroke-width="2" stroke-linejoin="round"/>'
    if c.static: c.add(body)
    else:
        k = c.kf("0%{transform:scaleY(0)}17%,89%{transform:scaleY(1)}98%,100%{transform:scaleY(0)}")
        c.rule(".rise", f"transform-origin:0 {Y0}px;animation:{k} {T}s cubic-bezier(.2,.8,.2,1) infinite both")
        c.add(f'<g class="rise">{body}</g>')
    # x labels
    for i in range(0, 60, 10): c.add(c.text(xs[i], Y0 + 52, seq[i].strftime("%b %-d"), "m4", 12, MUTED, "middle"))
    c.add(c.text(xs[59], Y0 + 52, "today", "m4", 12, TANG, "middle"))
    # peak tag + riding dot
    pk = max(range(60), key=lambda i: vals[i]); px, py = xs[pk] + DX / 2, Y0 - hs[pk] - DY / 2
    lab = f"peak · {vals[pk]} on {seq[pk].strftime('%b %-d')}"; tw = c.tw(lab, "m4", 13) + 26
    tx = min(max(px - tw / 2, 20), FULL - 20 - tw)
    tag = (f'<rect x="{r(tx)}" y="{r(py - 56)}" width="{r(tw)}" height="28" rx="14" fill="{TEXT}"/><polygon points="{r(px - 6)},{r(py - 28)} {r(px + 6)},{r(py - 28)} {r(px)},{r(py - 18)}" fill="{TEXT}"/>'
           + c.text(tx + tw / 2, py - 37, lab, "m4", 13, DARK, "middle"))
    ridge = " ".join(("M" if i == 0 else "L") + f"{r(xs[i] + DX / 2)} {r(Y0 - hs[i] - DY / 2)}" for i in range(60))
    if c.static: c.add(tag, f'<circle cx="{r(px)}" cy="{r(py)}" r="6" fill="{TEXT}" stroke="{TANG}" stroke-width="3"/>')
    else:
        kg = c.kf("0%,18%{opacity:0;transform:translateY(8px)}22%,88%{opacity:1;transform:none}93%,100%{opacity:0}")
        kd = c.kf("0%,17%{opacity:0}19%,88%{opacity:1}92%,100%{opacity:0}")
        c.add(f'<g style="animation:{kg} {T}s ease-out infinite both">{tag}</g>')
        c.add(f'<g style="animation:{kd} {T}s linear infinite both"><circle r="11" fill="{TANG}" opacity=".3"/><circle r="6" fill="{TEXT}" stroke="{TANG}" stroke-width="3"/>'
              f'<animateMotion dur="{T}s" repeatCount="indefinite" path="{ridge}" keyPoints="0;0;1;1" keyTimes="0;.19;.74;1" calcMode="linear"/></g>')

# ───────────────────────────── live counts for competitive platforms (best effort) ─────────────────────────────
def lc_count(user):
    q = json.dumps({"query": "query u($u:String!){matchedUser(username:$u){submitStats{acSubmissionNum{difficulty count}}}}", "variables": {"u": user}}).encode()
    out = json.loads(http("https://leetcode.com/graphql", q, {"Content-Type": "application/json", "Referer": "https://leetcode.com/"}))
    for e in out["data"]["matchedUser"]["submitStats"]["acSubmissionNum"]:
        if e["difficulty"] == "All": return int(e["count"])

def cc_count(user):
    m = re.search(r"Total Problems Solved:\s*(\d+)", http(f"https://www.codechef.com/users/{user}").decode("utf8", "ignore"))
    return int(m.group(1)) if m else None

def gfg_count(user):
    h = http(f"https://www.geeksforgeeks.org/user/{user}/").decode("utf8", "ignore")
    m = re.search(r'"total_problems_solved"\s*:\s*(\d+)', h) or re.search(r"Problems Solved[^0-9]{0,120}?(\d+)", h)
    return int(m.group(1)) if m else None

FETCHERS = {"leetcode": lc_count, "codechef": cc_count, "geeksforgeeks": gfg_count}

def refresh_platforms():
    try: js = json.loads((HERE / "data.json").read_text())
    except Exception: js = {}
    for p in CONFIG["platforms"]:
        j = js.get(p["slug"], {})
        if "solved" in j: p["solved"] = j["solved"]
        if "goal" in j: p["goal"] = j["goal"]
        if p["user"] and p["slug"] in FETCHERS:
            try: v = FETCHERS[p["slug"]](p["user"])
            except Exception as e: v = None; print(f"  {p['slug']}: live fetch failed ({e}); using data.json")
            if v is not None: p["solved"] = v; print(f"  {p['slug']}: live count {v}")
    CONFIG["_placeholder_competitive"] = any(p["user"] is None for p in CONFIG["platforms"])

# ───────────────────────────── official GitHub badge art ─────────────────────────────
TIER_NAME = {1: "default", 2: "bronze", 3: "silver", 4: "gold"}
BADGE_RE = re.compile(r"https://github\.githubassets\.com/assets/([a-z0-9-]+?)-(default|bronze|silver|gold)-[a-f0-9]+\.png")
_BADGE_IDX, _BADGE_IMG = None, {}

def badge_image(slug, tier):
    """official badge PNG as a data URI (None if it cannot be fetched -> drawn badge is used)"""
    global _BADGE_IDX
    if _BADGE_IDX is None:
        _BADGE_IDX = {}
        for u in [CONFIG["username"]] + CONFIG.get("badge_reference_users", []):
            try: html = http(f"https://github.com/{u}?tab=achievements").decode("utf8", "ignore")
            except Exception: continue
            for m in BADGE_RE.finditer(html): _BADGE_IDX.setdefault((m.group(1), m.group(2)), m.group(0))
    url = _BADGE_IDX.get((slug, TIER_NAME.get(tier, "default"))) or next((_BADGE_IDX[(slug, t)] for t in TIER_NAME.values() if (slug, t) in _BADGE_IDX), None)
    if not url: return None
    if url not in _BADGE_IMG:
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(http(url))).convert("RGBA"); im.thumbnail((256, 256))
            buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
            _BADGE_IMG[url] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        except Exception as e: print("  badge download failed:", slug, e); _BADGE_IMG[url] = None
    return _BADGE_IMG[url]

# ───────────────────────────── 8. trophy cabinet ─────────────────────────────
METALS = {
    "gold": ["#7A4E0C", "#E0A526", "#FFF1B3", "#E0A526", "#7A4E0C"],
    "silver": ["#50545C", "#AEB4BD", "#FFFFFF", "#AEB4BD", "#50545C"],
    "bronze": ["#5A2F12", "#B5652E", "#F6BE8C", "#B5652E", "#5A2F12"],
}
TROPHY_COL = {"gold": BUTTER, "silver": "#D9DDE3", "bronze": "#D98A4E"}

def card_trophies(c, d):
    c.h = 488; empty = CONFIG.get("empty_cards", True)
    if empty: c.tag = "placeholder"
    age = max(1, round((d["today"] - d["created"]).days / 365))
    ms = [("Commits", d["commits"], (100, 500, 1000)), ("Stars", d["stars"], (5, 25, 100)), ("Pull Requests", d["prs"], (10, 50, 200)),
          ("Repositories", d["repos"], (5, 20, 50)), ("Followers", d["followers"], (10, 50, 200)), ("Issues", d["issues"], (5, 25, 100)),
          ("Years on GitHub", age, (1, 3, 5))]
    c.add(c.text(34, 44, "Trophy Cabinet", "b7", 22), c.text(34, 68, "empty for now · fills in later" if empty else "ranked by thresholds: bronze → silver → gold", "m4", 13, MUTED))
    grads = {}
    for m, stops in METALS.items():
        gid = c.uid("mt")
        anim = "" if c.static else '<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="84 0" dur="5s" repeatCount="indefinite"/>'
        st = "".join(f'<stop offset="{o}" stop-color="{col}"/>' for o, col in zip((0, .25, .5, .75, 1), stops))
        c.defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="-42" y1="0" x2="42" y2="0" spreadMethod="repeat">{st}{anim}</linearGradient>')
        grads[m] = gid
    spot = c.grad([(0, "#FFF4D6", .22), (1, "#FFF4D6", 0)], 0, 0, 0, 1)
    pool = c.rgrad([(0, "#FFF4D6", .35), (1, "#FFF4D6", 0)], .5, .5, .5)
    cw = FULL / 7
    fk = c.kf("0%,100%{transform:translateY(0)}50%{transform:translateY(-9px)}"); sk = c.kf("0%,100%{opacity:.75}50%{opacity:1}")
    for i, (lab, v, (b, s, g)) in enumerate(ms):
        cx = cw * i + cw / 2
        if empty:
            c.add(f'<polygon points="{r(cx - 8)},82 {r(cx + 8)},82 {r(cx + 78)},352 {r(cx - 78)},352" fill="url(#{spot})" opacity=".6"/>')
            PY, wx, wy, ph = 366, 56, 20, 44; top, left, right = iso_box(cx, PY, ph, wx, wy)
            c.add(f'<polygon points="{left}" fill="#1B1D21"/><polygon points="{right}" fill="#25282D"/><polygon points="{top}" fill="#2A2D33" stroke="#3A3D43"/>')
            c.add(f'<g transform="translate({r(cx)} {PY - ph - 6})"><g fill="none" stroke="#3A3D43" stroke-width="2" stroke-dasharray="5 5" stroke-linejoin="round" stroke-linecap="round">'
                  '<rect x="-26" y="-12" width="52" height="10" rx="3"/><rect x="-6" y="-38" width="12" height="28"/><ellipse cx="0" cy="-38" rx="12" ry="5"/>'
                  '<path d="M-35 -98C-58 -98 -58 -64 -28 -58M35 -98C58 -98 58 -64 28 -58"/><path d="M-35 -104H35C35 -66 24 -46 0 -42C-24 -46 -35 -66 -35 -104Z"/><ellipse cx="0" cy="-104" rx="35" ry="7"/></g>'
                  + c.text(0, -64, "?", "b8", 30, "#3A3D43", "middle") + '</g>')
            c.add(c.text(cx, 440, lab, "b7", 15, MUTED, "middle"), c.text(cx, 459, "—", "m4", 12, MUTED, "middle"),
                  f'<rect x="{r(cx - 50)}" y="468" width="100" height="5" rx="2.5" fill="{BORDER}"/>')
            continue
        tier = "gold" if v >= g else "silver" if v >= s else "bronze"
        nxt = None if tier == "gold" else (g if tier == "silver" else s)
        prev = 0 if tier == "bronze" else (s if tier == "silver" else g)
        prog = 1 if nxt is None else max(.04, min(1, (v - prev) / (nxt - prev)))
        fillm = f"url(#{grads[tier]})"; edge = mix(TROPHY_COL[tier], "#000", .45)
        sp_style = "" if c.static else f' style="animation:{sk} 5s ease-in-out infinite;animation-delay:{r(i * .4, 1)}s"'
        c.add(f'<polygon points="{r(cx - 8)},82 {r(cx + 8)},82 {r(cx + 78)},352 {r(cx - 78)},352" fill="url(#{spot})"{sp_style}/>')
        # pedestal
        PY, wx, wy, ph = 366, 56, 20, 44
        top, left, right = iso_box(cx, PY, ph, wx, wy)
        c.add(f'<polygon points="{left}" fill="#1B1D21"/><polygon points="{right}" fill="#25282D"/><polygon points="{top}" fill="#32363C" stroke="{TROPHY_COL[tier]}" stroke-opacity=".55"/>'
              f'<ellipse cx="{r(cx)}" cy="{PY - ph}" rx="42" ry="14" fill="url(#{pool})"/>')
        # trophy
        t_ = (f'<ellipse cx="0" cy="-2" rx="30" ry="7" fill="url(#{grads[tier]})" stroke="{edge}"/><rect x="-26" y="-12" width="52" height="10" rx="3" fill="{fillm}" stroke="{edge}" stroke-width=".8"/>'
              f'<rect x="-6" y="-38" width="12" height="28" fill="{fillm}"/><ellipse cx="0" cy="-38" rx="12" ry="5" fill="{fillm}" stroke="{edge}" stroke-width=".8"/>'
              f'<path d="M-35 -98C-58 -98 -58 -64 -28 -58M35 -98C58 -98 58 -64 28 -58" fill="none" stroke="{fillm}" stroke-width="6" stroke-linecap="round"/>'
              f'<path d="M-35 -104H35C35 -66 24 -46 0 -42C-24 -46 -35 -66 -35 -104Z" fill="{fillm}" stroke="{edge}" stroke-width=".8"/>'
              f'<ellipse cx="0" cy="-104" rx="35" ry="7" fill="{mix(TROPHY_COL[tier], "#000", .5)}" stroke="{edge}" stroke-width=".8"/>'
              + c.text(0, -64, {"gold": "1", "silver": "2", "bronze": "3"}[tier], "b8", 30, mix(TROPHY_COL[tier], "#000", .62), "middle", 'opacity=".85"'))
        fl = "" if c.static else f' style="animation:{fk} 4.4s ease-in-out infinite;animation-delay:{r(i * .35, 2)}s"'
        c.add(f'<g transform="translate({r(cx)} {PY - ph - 6})"><g{fl}>{t_}</g></g>')
        # labels + progress
        c.add(c.text(cx, 440, lab, "b7", 15, TEXT, "middle"),
              c.text(cx, 459, f"{fmt(v)}" + ("" if nxt is None else f" / {fmt(nxt)}"), "m4", 12, MUTED, "middle"),
              f'<rect x="{r(cx - 50)}" y="468" width="100" height="5" rx="2.5" fill="{BORDER}"/><rect x="{r(cx - 50)}" y="468" width="{r(100 * prog)}" height="5" rx="2.5" fill="{TROPHY_COL[tier]}"/>')


# ───────────────────────────── 9. achievements ─────────────────────────────
GLYPH = {
    "pull-shark": "M3 20C9 20 14 14 14 3 17 9 20 14 21 20z",
    "yolo": "M13 2 4 14h7l-1 8 9-12h-7z",
    "quickdraw": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3 2",
    "galaxy-brain": "M12 3a6 6 0 0 0-5 9 5 5 0 0 0 3 8h4a5 5 0 0 0 3-8 6 6 0 0 0-5-9zM12 9v6M9 12h6",
    "starstruck": "m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z",
    "pair-extraordinaire": "M9 15a5 5 0 1 1 0-10 5 5 0 0 1 0 10zM15 19a5 5 0 1 1 0-10 5 5 0 0 1 0 10z",
    "arctic-code-vault-contributor": "M12 2v20M4 7l16 10M4 17 20 7M9 3l3 3 3-3M9 21l3-3 3 3",
    "open-sourcerer": "M5 19 17 7M14 4l1 2 2 1-2 1-1 2-1-2-2-1 2-1zM18 12l.7 1.3L20 14l-1.3.7L18 16l-.7-1.3L16 14l1.3-.7z",
    "heart-on-your-sleeve": "M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.5A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z",
    "public-sponsor": "M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.5A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z",
}

def card_achievements(c, d):
    manual = CONFIG.get("achievements"); ghost = (not manual) and CONFIG.get("empty_cards", True)
    ach = list(manual) if manual else ([("?", "—", 1)] * 6 if ghost else d["achievements"][:8]); n = len(ach); c.h = 290; T = 12
    if ghost: c.tag = "placeholder"
    c.add(c.text(34, 44, "GitHub Achievements", "b7", 22))
    if ghost: c.add(c.text(34, 68, "empty for now · fills in later", "m4", 12, MUTED))
    elif d.get("ach_sample"): c.add(c.text(34, 68, "sample badges · live scrape failed", "m4", 12, MUTED))
    accents = [TANG, BUTTER, SAGE, BLUSH]; R = 52
    hexp = " ".join(f"{r(R * math.cos(math.radians(30 + 60 * k)), 2)},{r(R * math.sin(math.radians(30 + 60 * k)), 2)}" for k in range(6))
    hexi = " ".join(f"{r((R - 9) * math.cos(math.radians(30 + 60 * k)), 2)},{r((R - 9) * math.sin(math.radians(30 + 60 * k)), 2)}" for k in range(6))
    if not c.static:
        sp = c.kf("0%,2%{transform:rotate(-200deg) scale(0);opacity:0}12%{transform:rotate(0) scale(1.08);opacity:1}15%,88%{transform:none;opacity:1}96%,100%{transform:rotate(120deg) scale(0);opacity:0}")
        fp = c.kf("0%,40%{transform:scaleX(1)}46%{transform:scaleX(0)}52%,100%{transform:scaleX(1)}")
        c.rule(".bs", f"animation:{sp} {T}s cubic-bezier(.3,1.3,.5,1) infinite both"); c.rule(".bf", f"animation:{fp} 6s ease-in-out infinite")
    for i, (slug, name, tier) in enumerate(ach):
        cx = 64 + R + (FULL - 128 - 2 * R) * (i / max(1, n - 1)) if n > 1 else FULL / 2; cy = 148; col = "#3A3D43" if ghost else accents[i % 4]
        bg = c.grad([(0, "#22252A"), (1, "#15171A")], 0, 0, 0, 1)
        gl = GLYPH.get(slug, GLYPH["starstruck"])
        img = None if ghost else badge_image(slug, tier)
        hexg = (f'<polygon points="{hexp}" fill="url(#{bg})" stroke="{col}" stroke-width="3" stroke-linejoin="round"{' stroke-dasharray="7 6"' if ghost else ''}/><polygon points="{hexi}" fill="none" stroke="{col}" stroke-opacity=".35" stroke-width="1.2"/>')
        fcls = "" if c.static else ' class="bf"'
        glyph = (f'<g{fcls} style="transform-box:fill-box;transform-origin:center;{"" if c.static else f"animation-delay:{r(i * .7, 1)}s"}"><g transform="translate(-24 -24) scale(2)" fill="none" stroke="{col}" stroke-width="1.7" '
                 f'stroke-linecap="round" stroke-linejoin="round"><path d="{gl}"/></g></g>')
        if ghost: glyph = c.text(0, 14, "?", "b8", 44, col, "middle")
        if img: hexg = f'<image href="{img}" x="-60" y="-60" width="120" height="120"/>'; glyph = ""
        chip = ""
        if tier > 1 and not ghost:
            chip = f'<g transform="translate({R - 14} {R - 20})"><rect x="-18" y="-11" width="36" height="22" rx="11" fill="{'#2D333B' if img else col}" stroke="{BG}" stroke-width="3"/>' + c.text(0, 5, f"x{tier}", "b8", 13, TEXT if img else DARK, "middle") + "</g>"
        size = 16
        while c.tw(name, "b7", size) > 150 and size > 11: size -= 1
        lab = c.text(0, R + 38, name, "b7", size, TEXT, "middle")
        scls = "" if c.static else ' class="bs"'
        sty = "" if c.static else f' style="transform-box:fill-box;transform-origin:center;animation-delay:{r(i * .18, 2)}s"'
        c.add(f'<g transform="translate({r(cx)} {cy})"><g{scls}{sty}>{hexg}{glyph}{chip}{lab}</g></g>')


# ───────────────────────────── 10. competitive programming ─────────────────────────────
def card_cp(c, d):
    c.h = 270; T = 7
    c.add(c.text(34, 44, "Competitive Programming", "b7", 22))
    P = CONFIG["platforms"]; W, H, G = 290, 180, 18; x0 = (FULL - (4 * W + 3 * G)) / 2
    for i, p in enumerate(P):
        x = x0 + i * (W + G); y = 66; col = p["color"]
        shine = c.grad([(0, "#fff", 0), (.5, "#fff", .5), (1, "#fff", 0)], 0, 0, 1, 0)
        cid = f"{c.p}cp{i}"; c.defs.append(f'<clipPath id="{cid}"><rect x="{r(x)}" y="{y}" width="{W}" height="{H}" rx="18"/></clipPath>')
        fl = "" if c.static else f'<g style="animation:{c.kf("0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}")} {r(4 + i * .5, 1)}s ease-in-out infinite;animation-delay:{r(i * .3, 1)}s">'
        g = (f'<g clip-path="url(#{cid})"><rect x="{r(x)}" y="{y}" width="{W}" height="{H}" fill="{col}"/>' + icon(p["slug"], x + W - 60, y + H - 62, 150, DARK, 'opacity=".11"'))
        if not c.static:
            ks = c.kf("0%,55%{transform:translateX(-120px)}80%,100%{transform:translateX(480px)}")
            g += f'<g style="animation:{ks} {T}s ease-in-out infinite;animation-delay:{r(i * .9, 1)}s"><polygon points="{r(x)},{y - 4} {r(x + 70)},{y - 4} {r(x + 20)},{y + H + 4} {r(x - 50)},{y + H + 4}" fill="url(#{shine})"/></g>'
        g += '</g>'
        bw = W - 48; solved = p["solved"]; goal = p.get("goal"); prog = 0 if (solved is None or not goal) else min(1, solved / goal)
        sv = "—" if solved is None else str(solved)
        g += (c.text(x + 24, y + 48, p["name"], "b8", 26, DARK) + c.text(x + 24, y + 70, "@" + (p["user"] or "your-handle"), "m4", 13, DARK, extra='opacity=".7"')
              + c.text(x + 24, y + 134, sv, "b8", 58, DARK) + c.text(x + 24 + c.tw(sv, "b8", 58) + 10, y + 134, "solved", "m4", 14, DARK, extra='opacity=".75"')
              + f'<rect x="{r(x + 24)}" y="{y + H - 22}" width="{r(bw)}" height="8" rx="4" fill="{DARK}" opacity=".18"/><rect x="{r(x + 24)}" y="{y + H - 22}" width="{r(bw * prog)}" height="8" rx="4" fill="{DARK}" opacity=".85"/>')
        if goal: g += c.text(x + W - 24, y + H - 30, f"goal {goal}", "m4", 11, DARK, "end", 'opacity=".7"')
        c.add(f'<a href="{esc(p["url"])}">{fl}{g}{"</g>" if fl else ""}</a>')


# ───────────────────────────── 11. project cards ─────────────────────────────
def card_project(i):
    p = CONFIG["projects"][i]; col = [TANG, BLUSH, SAGE, BUTTER][i % 4]
    def fn(c, d):
        c.h = 232; W = HALF; c.w = W
        c.add(f'<rect width="{W}" height="{c.h}" fill="{col}"/>')
        if not c.static:
            sh = c.grad([(0, "#fff", 0), (.5, "#fff", .45), (1, "#fff", 0)], 0, 0, 1, 0)
            ks = c.kf("0%,60%{transform:translateX(-200px)}85%,100%{transform:translateX(800px)}")
            c.add(f'<g style="animation:{ks} 8s ease-in-out infinite"><polygon points="0,-4 90,-4 40,{c.h + 4} -50,{c.h + 4}" fill="url(#{sh})"/></g>')
        c.add(f'<path transform="translate(30 30) scale(1.1)" fill="none" stroke="{DARK}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5v14zM4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5"/>')
        c.add(c.text(68, 54, p["repo"], "b8", 28, DARK))
        pw = c.tw("Public", "m4", 12) + 22; c.add(f'<rect x="{W - 30 - pw}" y="34" width="{r(pw)}" height="24" rx="12" fill="none" stroke="{DARK}" stroke-opacity=".55" stroke-width="1.5"/>' + c.text(W - 30 - pw / 2, 51, "Public", "m4", 12, DARK, "middle"))
        lines = wrap(c, p["desc"], "b5", 16, W - 64)[:3]
        for k, l in enumerate(lines): c.add(c.text(30, 96 + k * 23, l, "b5", 16, DARK, extra='opacity=".88"'))
        lw = c.tw(p["lang"], "m4", 13) + 38
        c.add(f'<rect x="30" y="166" width="{r(lw)}" height="32" rx="16" fill="{DARK}" fill-opacity=".14"/><circle cx="48" cy="182" r="6" fill="{DARK}"/>' + c.text(62, 187, p["lang"], "m4", 13, DARK))
        for k in range(4):
            x = W - 30 - 18 - k * 42
            if k < len(p["tech"]):
                slug = list(reversed(p["tech"][:4]))[k - (4 - len(p["tech"][:4]))] if False else list(reversed(p["tech"][:4]))[k] if k < len(p["tech"][:4]) else None
                if slug: c.add(f'<circle cx="{x}" cy="182" r="18" fill="#F7F2EA"/>' + icon(slug, x, 182, 20, ball_color("#" + ICONS[slug]["hex"].lstrip("#"))))
            elif p.get("empty"):
                c.add(f'<circle cx="{x}" cy="182" r="17" fill="none" stroke="{DARK}" stroke-opacity=".35" stroke-width="1.5" stroke-dasharray="4 4"/>')
        # whole card is a link
        c.body = [f'<a href="{esc(p["url"])}">' + "".join(c.body) + "</a>"]
    return fn


# ───────────────────────────── 12. link buttons + footer ─────────────────────────────
def card_button(i):
    name, slug, url, col = CONFIG["links"][i]
    def fn(c, d):
        c.w, c.h = 172, 64
        hexc = "#" + ICONS[slug]["hex"].lstrip("#"); lc = TEXT if lum(hexc) < .22 else ball_color(hexc)
        c.add(f'<rect x=".5" y=".5" width="171" height="63" rx="14" fill="#14161A" stroke="#2E3238"/>')
        c.add(icon(slug, 30, 27, 22, lc)); fs = 15
        while c.tw(name, "b7", fs) > 172 - 62 - 12: fs -= 1
        c.add(c.text(54, 33, name, "b7", fs, TEXT))
        g = c.grad([(0, col, 0), (.5, col, 1), (1, col, 0)], 0, 0, 1, 0)
        fid = c.uid("f"); c.defs.append(f'<filter id="{fid}" x="-20%" y="-300%" width="140%" height="700%"><feGaussianBlur stdDeviation="3.5"/></filter>')
        glow = f'<rect x="22" y="48" width="128" height="3" rx="1.5" fill="url(#{g})"/>'
        if c.static: c.add(glow, f'<rect x="22" y="48" width="128" height="3" rx="1.5" fill="url(#{g})" filter="url(#{fid})"/>')
        else:
            k = c.kf("0%,100%{opacity:.55}50%{opacity:1}")
            c.add(f'<g style="animation:{k} 2.6s ease-in-out infinite;animation-delay:{r(i * .25, 2)}s">{glow}<rect x="22" y="48" width="128" height="3" rx="1.5" fill="url(#{g})" filter="url(#{fid})"/></g>')
        c.body = [f'<a href="{esc(url)}">' + "".join(c.body) + "</a>"]
    return fn

def card_footer(c, d):
    c.h = 96; t = CONFIG["footer"]; fs = 24; cw = FONTS["m4"].adv("a") * fs; n = len(t)
    x0 = (FULL - cw * (n + 2)) / 2; y = 58
    c.add(c.text(x0, y, "$", "m4", fs, TANG)); tx = x0 + cw * 2
    if c.static:
        c.add(c.text(tx, y, t, "m4", fs, TEXT), f'<rect x="{r(tx + n * cw + 3)}" y="{y - fs + 4}" width="{r(cw * .9)}" height="{fs}" fill="{TANG}"/>'); return
    T = 11; ev = [(0.5 + k * .07, k) for k in range(n + 1)]; pc = lambda x: r(min(100, x / T * 100), 3)
    cov = {"0": "transform:translateX(0)"}; cur = {"0": "transform:translateX(0)"}
    for tt, k in ev: cov[pc(tt)] = cur[pc(tt)] = f"transform:translateX({r(k * cw, 2)}px)"
    fr = lambda d_: "".join(f"{k}%{{{v}}}" for k, v in d_.items())
    kc, kcur, kbl = c.kf(fr(cov)), c.kf(fr(cur)), c.kf("0%{opacity:1}60%{opacity:0}")
    c.rule(".fcv", f"animation:{kc} {T}s steps(1,end) infinite"); c.rule(".fcur", f"animation:{kcur} {T}s steps(1,end) infinite,{kbl} 1s steps(1,end) infinite")
    c.add(c.text(tx, y, t, "m4", fs, TEXT), f'<rect class="fcv" x="{r(tx)}" y="{y - fs - 4}" width="{r(cw * n + 30)}" height="{fs + 18}" fill="{BG}"/>',
          f'<rect class="fcur" x="{r(tx + 3)}" y="{y - fs + 4}" width="{r(cw * .9)}" height="{fs}" fill="{TANG}"/>')


# ───────────────────────────── README + workflow + main ─────────────────────────────
def write_readme(user):
    img = lambda n, w="100%", alt="": f'<img src="profile/cards/{n}.svg?v={VER}" width="{w}" alt="{esc(alt or n)}"/>'
    links = "".join(f'<a href="{esc(u)}"><img src="profile/cards/link-{n.lower()}.svg?v={VER}" width="13.4%" alt="{n}"/></a>\n' for n, _, u, _ in CONFIG["links"])
    projects = "\n".join(
        f'<a href="{esc(p["url"])}"><img src="profile/cards/project-{i + 1}.svg?v={VER}" width="49%" alt="{esc(p["repo"])}"/></a>' + ("" if i % 2 == 0 else "\n<br/>")
        for i, p in enumerate(CONFIG["projects"]))
    cp = f'<p align="center">{img("competitive", alt="Competitive programming")}</p>'
    def pbtn(p): return f'<a href="{esc(p["url"])}"><img src="profile/cards/project-{CONFIG["projects"].index(p) + 1}.svg?v={VER}" width="49%" alt="{esc(p["repo"])}"/></a>'

    md = f'''<!-- Cards are generated into profile/cards/ by profile/render.py (GitHub Action). This file is regenerated too: edit write_readme() in render.py. -->
<h1 align="center">Hey, I'm Nikunj 👋</h1>

<p align="center">
  {img("header", alt="Nikunj Kaushik, GitHub profile")}
  <br/>
  <img src="https://komarev.com/ghpvc/?username={user}&label=Profile%20views&color=FF8A3D&style=for-the-badge&labelColor=0F1012" alt="profile views"/>
</p>

## 📌 About Me

- 🎓 Computer Engineering @ NTU Singapore 🇸🇬 (Second Major in Business)
- 🔭 Currently building LLMs from scratch and RAG systems
- 👯 Looking to collaborate on LLM, RAG and multimodal AI projects
- 🌱 Currently learning transformer internals, vector search and quantitative ML
- 💬 Ask me about RAG pipelines, hackathons and Chrome extension development
- ⚡ Fun fact: I'm a sports enthusiast

<p align="center">{img("about", alt="About me, as a chat")}</p>

## 🛠️ Languages & Tools

<p align="center">{img("stack", alt="Languages and tools: Python, Java, C++, JavaScript, PyTorch, NumPy, Pandas, scikit-learn, HTML5, CSS3, React, MySQL, PostgreSQL, SQLite, Git, Docker, VS Code")}</p>

## 📊 GitHub Activity

<p align="center">
  {img("stats", "49%", "GitHub stats")}
  {img("languages", "49%", "Most used languages")}
</p>

<p align="center">{img("streak", alt="Contribution streak")}</p>

<p align="center">{img("tetris", alt="Contribution Tetris")}</p>

<p align="center">{img("activity", alt="Contribution activity, last 60 days")}</p>

## 🏆 Trophy Cabinet

<p align="center">{img("trophies", alt="Trophy cabinet")}</p>

## 🎖️ GitHub Achievements

<p align="center">{img("achievements", alt="GitHub achievements")}</p>

## 💻 Competitive Programming

{cp}

## 🚀 Projects

<p align="center">
{projects}
</p>

## 🔗 Connect with Me

<p align="center">
{links}</p>

<p align="center">{img("footer", alt="Thanks for stopping by — let's build something that scales.")}</p>
'''
    (ROOT / "README.md").write_text(md, encoding="utf-8")

WORKFLOW = '''name: Profile cards
on:
  schedule:
    - cron: "17 2 * * *"
  workflow_dispatch:
  push:
    paths:
      - "profile/**"
permissions:
  contents: write
jobs:
  render:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install fonttools pillow
      - run: python profile/render.py
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
      - name: Commit changes
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add profile/cards README.md
          git diff --cached --quiet || (git commit -m "chore: refresh profile cards" && git push)
'''

def main():
    load_fonts()
    print("loading data…"); d = load_data()
    print(f"  {'SAMPLE' if d['sample'] else 'LIVE'} data for @{d['login']}")
    refresh_platforms()
    for i, p in enumerate(CONFIG["projects"]): CONFIG[f"_placeholder_project-{i + 1}"] = p.get("placeholder", False)
    print("rendering cards…")
    compose("header", card_header, d); compose("about", card_about, d, kind=None)
    compose("stack", card_stack, d, kind=None)
    compose("stats", card_stats, d); compose("languages", card_langs, d)
    compose("streak", card_streak, d); compose("tetris", card_tetris, d); compose("activity", card_activity, d)
    compose("trophies", card_trophies, d); compose("achievements", card_achievements, d, kind=None if CONFIG.get("achievements") else "gh")
    compose("competitive", card_cp, d, kind="cfg")
    for i in range(len(CONFIG["projects"])): compose(f"project-{i + 1}", card_project(i), d, kind="cfg")
    for i, (n, *_ ) in enumerate(CONFIG["links"]): compose(f"link-{n.lower()}", card_button(i), d, kind=None)
    compose("footer", card_footer, d, kind=None)
    if os.environ.get("WRITE_README") == "1": write_readme(d["login"])   # off by default: README.md is yours to edit
    wf = ROOT / ".github" / "workflows"; wf.mkdir(parents=True, exist_ok=True); (wf / "profile-cards.yml").write_text(WORKFLOW)
    miss = {k: sorted(f.missing) for k, f in FONTS.items() if f.missing}
    if miss: print("  ! glyphs missing from fonts:", miss)
    print("done.")

if __name__ == "__main__":
    main()
