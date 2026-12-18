"""Reads the show's script files, checks them, and turns them into what the studio plays. A script is a plain text file, so anybody can write one. docs/WRITING_SCRIPTS.md shows how.

    kind: artifact
    title: The Antikythera mechanism
    source: National Archaeological Museum, Athens | https://www.namuseum.gr/
    panel p = picture | wiki:Antikythera mechanism | The Antikythera mechanism | About 100 BC

    ZARA (warm; look=wall; act=gesture; std=established): In 1901 it was a lump.
    * show p full
    * beat 1.2
    * hide"""
import hashlib, os, re
KINDS, WHO = {"bumper": "Bumper"}, ("do",)                                              # program.py fills these in, and the lists below
MOODS = ("plain", "warm", "grand", "excited", "dry", "stern", "disbelief", "laugh", "tender", "disappointed", "grave", "whisper"); LOOKS = ("cam",); ACTS = ("lean", "gesture", "point", "shrug", "shake", "nod", "laugh", "chop", "count", "papers", "wave", "glance", "sigh"); SFX = (); PROPS = ("none",); CAMS = (); STD = ("established", "debated", "theory", "legend")
CUES = {"beat": 1., "show": .35, "hide": .3, "sfx": 0., "prop": 0., "cam": 0.}; PANELS = {}; SAY = []                         # panel name -> reader(list of parts) -> dict


class Bad(ValueError): pass
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(); TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
def spell(n):
    n = int(n)
    if n < 20: return ONES[n]
    if n < 100: return TENS[n // 10 - 2] + ("" if n % 10 == 0 else "-" + ONES[n % 10])
    if n < 1000: return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " and " + spell(n % 100))
    for v, w in ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= v: return spell(n // v) + " " + w + ("" if n % v == 0 else (" and " if n % v < 100 else " ") + spell(n % v))
def year(n):
    """1901 is nineteen oh one, 1066 is ten sixty-six, 2004 is two thousand and four."""
    n = int(n)
    if n < 1000 or n % 1000 < 10: return spell(n)
    a, b = divmod(n, 100); return spell(a) + (" hundred" if b == 0 else " oh " + ONES[b] if b < 10 else " " + spell(b)) if not 2000 <= n < 2010 else spell(n)


COMMON = [(r"\bTPN\b", "T P N"), (r"\b(\d{1,2}):(\d\d)\b", lambda m: f"{spell(m[1])} {'' if m[2] == '00' else ('oh ' if m[2][0] == '0' else '') + spell(m[2])}".strip()), (r"(?:US)?\$(\d[\d,]*(?:\.\d+)?)(?:\s(thousand|million|billion|trillion))?", lambda m: f"{num(m[1])} {m[2] + ' ' if m[2] else ''}dollars"), (r"£(\d[\d,]*(?:\.\d+)?)(?:\s(million|billion))?", lambda m: f"{num(m[1])} {m[2] + ' ' if m[2] else ''}pounds"), (r"€(\d[\d,]*(?:\.\d+)?)(?:\s(million|billion))?", lambda m: f"{num(m[1])} {m[2] + ' ' if m[2] else ''}euros"), (r"(\d)\s?%", r"\1 percent"),
          (r"\b([1-9])00s\b", lambda m: ONES[int(m[1])] + " hundreds"), (r"\b(1\d|20)(\d\d)s\b", lambda m: {"00": spell(m[1]) + " hundreds"}.get(m[2], spell(m[1]) + " " + (spell(m[2])[:-1] + "ies" if m[2][1] == "0" and m[2] != "10" else "tens"))), (r"(?<![\d,.])(1[0-9]\d\d|20\d\d)(?!\d|,\d{3}|\.\d| (?:people|men|women|miles|kilomet|met|feet|years|days|ships|soldiers|tons|tonnes|grams|calories))", lambda m: year(m[1])), (r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?![\w])", lambda m: num(m[0])),
          (r"\b(\d+)(st|nd|rd|th)\b", lambda m: ordinal(m[1])), (r"\bBCE?\b", "B C"), (r"\bAD\b", "A D"), (r"\bCE\b", "C E"), (r"\bDr\.", "Doctor"), (r"\bSt\.(?= [A-Z])", "Saint"), (r"\bkm\b", "kilometres"), (r"\s*\.\.\.\s*", "... "), (r"[“”\"*_]", ""), (r"\s*[–—]\s*", ", "), (r"\s+", " ")]
def num(t): a, _, d = t.replace(",", "").partition("."); return spell(a) + (" point " + " ".join(ONES[int(c)] for c in d) if d else "")
def ordinal(n):
    w = spell(n); h, s, l = w.rpartition("-" if "-" in w.rsplit(" ", 1)[-1] else " "); O = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}; return h + s + (O.get(l) or (l[:-1] + "ieth" if l.endswith("y") else l + "th"))
def say(t):
    for a, b in [*SAY, *COMMON]: t = re.sub(a, b, t)
    return t.strip()


def line(who, text, mood="plain", look="cam", act="", **k): return {"who": who, "text": text, "mood": mood, "look": look, **({"act": act} if act else {}), **k}
def cue(do, arg=""): return {"who": "do", "do": do, "arg": str(arg)}
def cue_len(l): k, a = l["do"], l.get("arg") or ""; return float(a or 1) if k == "beat" else CUES[k]          # clock, opt, close and reveal mark moments and take no time


def finish(seg, where="script"):
    """Checks a segment and fills in what the studio needs. Raises Bad with a plain reason."""
    def no(m): raise Bad(f"{where}: {m}")
    if seg.get("kind") not in KINDS: no(f"unknown kind '{seg.get('kind')}'")
    seg["title"] = (seg.get("title") or KINDS[seg["kind"]]).strip(); P = seg.setdefault("panels", {}); n = 0
    for k, p in P.items():
        if p.get("type") not in PANELS: no(f"unknown panel '{p.get('type')}'")
    for l in seg["lines"]:
        if l["who"] == "do":
            if l["do"] not in CUES: no(f"unknown cue '{l['do']}'")
            a = l["arg"].split()
            if l["do"] == "show" and (not a or a[0] not in P or a[1:] not in ([], ["wall"], ["full"])): no(f"there is no panel called '{l['arg']}'")
            if l["do"] == "sfx" and l["arg"] not in SFX: no(f"unknown sound '{l['arg']}'")
            if l["do"] == "prop" and (not a or a[0] not in PROPS): no(f"unknown prop '{l['arg']}'")
            if l["do"] == "cam" and l["arg"] not in CAMS: no(f"unknown camera '{l['arg']}'")
            continue
        n += 1
        if l["who"] not in WHO: no(f"unknown speaker '{l['who']}'")
        l.setdefault("mood", "plain"); l.setdefault("look", "cam")
        for k, ok in (("mood", MOODS), ("look", LOOKS), ("act", ACTS), ("std", STD)):
            if l.get(k) and l[k] not in ok: no(f"unknown {k} '{l[k]}' at '{l['text'][:40]}'")
        if not l["text"].strip(): no("an empty line")
        l["say"] = say(l.get("say") or l["text"])
    if not n and seg["kind"] != "bumper": no("nobody says anything")
    for k in ("memory", "gag", "sources"): seg.setdefault(k, [])
    seg.setdefault("topic", "")
    if not seg.get("id"): seg["id"] = seg["kind"] + "-" + hashlib.sha1("|".join(l.get("text", l.get("arg", "")) for l in seg["lines"]).encode()).hexdigest()[:10]
    return seg


def panel(v, where):
    """panel lines: kind | first part | second part ..."""
    k, *r = [x.strip() for x in v.split("|")]
    if k not in PANELS: raise Bad(f"{where}: unknown panel '{k}'")
    try: return {"type": k, **PANELS[k](r)}
    except (IndexError, ValueError) as e: raise Bad(f"{where}: this {k} panel can't be read ({e})")


def parse(text, where="script"):
    seg = {"lines": [], "panels": {}}
    for no, raw in enumerate(text.splitlines(), 1):
        s = raw.strip(); at = f"{where}, line {no}"
        if not s or s.startswith("#"): continue
        if m := re.match(r"\* (\w+)\s*(.*)", s): seg["lines"].append(cue(m[1], m[2]))
        elif m := re.match(r"([A-Z]+) \(([^)]*)\): (.*)", s):
            l = {"who": m[1].lower(), "text": m[3]}
            for i, p in enumerate(x.strip() for x in m[2].split(";")):
                if i == 0: l["mood"] = p
                elif "=" in p: k, _, v = p.partition("="); l[k] = v
                else: raise Bad(f"{at}: can't read '{p}'")
            seg["lines"].append(l)
        elif not seg["lines"] and (m := re.match(r"panel (\w+) = (.*)", s)): seg["panels"][m[1]] = panel(m[2], at)
        elif not seg["lines"] and (m := re.match(r"(\w+):\s*(.*)", s)):
            k, v = m[1], m[2]
            if k == "memory": seg.setdefault(k, []).append(v)
            elif k == "source": n, _, u = v.partition("|"); seg.setdefault("sources", []).append({"name": n.strip(), "url": u.strip()})
            elif k in ("gag", "tags"): seg[k] = [x.strip() for x in v.split(",")]
            else: seg[k] = v
        else: raise Bad(f"{at}: can't read '{s[:50]}'")
    return finish(seg, where)


def load(path):
    with open(path, encoding="utf-8") as f: seg = parse(f.read(), os.path.basename(path))
    seg["file"] = os.path.basename(path); return seg


# ---- readers for the panels every show has
def rows(r): L = [x.split(":", 1) for x in r]; assert_(all(len(x) == 2 for x in L), "each part needs 'Label: value'"); return [[a.strip(), b.strip()] for a, b in L]
def assert_(ok, m):
    if not ok: raise ValueError(m)
def pins(r):
    out = []
    for x in r: a, b = x.rsplit("@", 1); la, lo = b.split(","); out.append({"label": a.strip(), "lat": float(la), "lon": float(lo)})
    return out
def p_map(r):
    """map | title | view lon,lat,span | Place @ lat,lon | route: lat,lon > lat,lon | area: Label @ lat,lon,radius"""
    p = {"title": r[0], "pins": [], "routes": [], "areas": []}
    if "~" in p["title"]: p["title"], p["sub"] = [x.strip() for x in p["title"].split("~", 1)]
    for x in r[1:]:
        if x.startswith("view"): p["view"] = [float(v) for v in x[4:].split(",")]
        elif x.startswith("route:"): p["routes"].append({"pts": [[float(v) for v in q.split(",")] for q in x[6:].split(">")]})
        elif x.startswith("area:"): a, b = x[5:].rsplit("@", 1); la, lo, q = b.split(","); p["areas"].append({"label": a.strip(), "lat": float(la), "lon": float(lo), "r": float(q)})
        else: p["pins"] += pins([x])
    return p
def p_pic(r):
    """picture | where to find it | title | line under it. Where: wiki:Article, commons:File name, met:12345, cma:1953.424, or file:name.webp"""
    return {"find": r[0], "title": r[1], **({"sub": r[2]} if len(r) > 2 else {})}
def titled(r, key, fn): t, _, s = r[0].partition("~"); return {"title": t.strip(), **({"sub": s.strip()} if s else {}), key: fn(r[1:])}
PANELS.update(picture=p_pic, map=p_map, card=lambda r: titled(r, "rows", rows), number=lambda r: {"value": r[0], "label": r[1], **({"source": r[2]} if len(r) > 2 else {})}, quote=lambda r: {"text": r[0], "by": r[1], **({"where": r[2]} if len(r) > 2 and r[2] else {}), **({"find": r[3]} if len(r) > 3 else {})}, list=lambda r: titled(r, "items", list), timeline=lambda r: titled(r, "items", rows), headline=lambda r: {"kicker": r[0], "text": r[1], "source": r[2] if len(r) > 2 else ""},
              compare=lambda r: {"a": r[0].split(" v ")[0].strip(), "b": r[0].split(" v ")[1].strip(), "rows": [[a, *[z.strip() for z in b.split("/")]] for a, b in rows(r[1:])]}, verdict=lambda r: titled(r, "rows", lambda q: [[a.lower(), b] for a, b in rows(q)]))
