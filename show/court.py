"""The court: who's filed a case, who's voted, and the live hearing with a real viewer. Everything is kept in the show's own small database on this PC.

A viewer is known by their YouTube channel id. Their words are cleaned before anybody reads them, names and places are taken out, and nothing they typed is kept longer than the show needs it."""
import json, re, time
from . import viewers, writer
SCHEMA = """
CREATE TABLE IF NOT EXISTS votes(trial TEXT, who TEXT, side TEXT, at REAL, PRIMARY KEY(trial, who));
CREATE TABLE IF NOT EXISTS trials(trial TEXT PRIMARY KEY, item TEXT, kind TEXT, title TEXT, at REAL, g INTEGER DEFAULT 0, i INTEGER DEFAULT 0, verdict TEXT DEFAULT '', overruled INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS cases(n INTEGER PRIMARY KEY AUTOINCREMENT, who TEXT, name TEXT, text TEXT, status TEXT, why TEXT, at REAL, done REAL DEFAULT 0, title TEXT DEFAULT '');
"""
WAITING = "('ready')"
G = re.compile(r"!?\s*(?:guilty|guil?ty|gulity)[\s!.]*|!\s*g\b.*|!\s*guilty\b.*", re.I); I = re.compile(r"!?\s*(?:innocent|inocent|not guilty)[\s!.]*|!\s*i\b.*|!\s*(?:innocent|not\s*guilty)\b.*", re.I)
MONTHS = "january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday sunday christmas thanksgiving halloween easter".split()
KNOWN = set("i i'm i've i'll i'd tv ok usb gps dvd bbq pb netflix hulu disney uber lyft monopoly uno scrabble xbox playstation nintendo mario kart costco target walmart ikea starbucks mcdonald's mcdonalds pepsi coke oreo oreos doritos cheetos pizza venmo spotify alexa siri roomba lego legos god mom dad grandma grandpa aunt uncle".split()) | set(MONTHS)
PLACE = re.compile(r"\b(?:in|from|near|at) (?:the )?([A-Z][\w']+(?: [A-Z][\w']+)*)"); KIN = re.compile(r"\b([Mm]y (?:\w+ )?(?:roommate|wife|husband|boyfriend|girlfriend|partner|brother|sister|mother|father|mom|dad|son|daughter|cousin|friend|boss|coworker|neighbor|aunt|uncle|grandma|grandpa|ex|dog|cat)),? (?:named |called )?[A-Z][a-z]+\b(?! [a-z]+ing)")
# things a joke court has no business hearing
GRAVE = re.compile(r"\b(?:custody|divorc\w*|restraining|lawsuit|suing|sued|attorney|lawyer|police|arrest\w*|assault\w*|abus\w*|hit me|hits me|hurt me|threaten\w*|stalk\w*|weapon|gun|knife|drug\w*|overdos\w*|pregnan\w*|miscarr\w*|cancer|diagnos\w*|suicid\w*|died|death|funeral|evict\w*|immigra\w*|deport\w*|harass\w*|discriminat\w*|cheated on|cheating on|affair|naked|nudes?)\b", re.I)


def scrub(t):
    """Takes out what could point to a real person: names, handles, workplaces and towns. Rough on purpose."""
    t = re.sub(r"@\w[\w.\-]*", "somebody", t); t = re.sub(r"\b\d{5}(?:-\d{4})?\b", "", t); t = re.sub(r"\b(?:Mr|Mrs|Ms|Dr|Miss|Prof|Coach|Officer)\.? [A-Z][\w'-]+", "somebody", t); t = KIN.sub(r"\1", t)
    def place(m): return m[0][:m.start(1) - m.start()] + "a certain place" if not all(w.lower() in KNOWN for w in m[1].split()) else m[0]
    t = PLACE.sub(place, t); out = []
    for s in re.split(r"(?<=[.?!])\s+", t):
        w = s.split(" ")
        for k in range(len(w)):
            b = re.sub(r"[^\w']", "", w[k]); c = re.sub(r"'s$", "", b)
            if k == 0 and (b.lower() in writer.vocab() or c.lower() in writer.vocab()): continue
            if c[:1].isupper() and not c.isupper() and c.lower() not in KNOWN and b.lower() not in KNOWN: w[k] = re.sub(r"[\w']+", "somebody's" if b.endswith("'s") else "somebody", w[k], count=1)
        out.append(" ".join(w))
    return re.sub(r"\bsomebody(?: somebody)+\b", "somebody", re.sub(r"\s+", " ", " ".join(out))).strip()


class Court:
    def __init__(s, mem, S):
        s.mem, s.S, s.now, s.heard, s.live, s.notes, s.seen, s.reply = mem, S, None, 0., None, [], {}, None
        with mem.db: mem.db.executescript(SCHEMA)
    def clock(s): return time.time()

    # ---- the vote
    def begin(s, trial, seg):
        s.now = {"id": trial, "open": None, "time": None, "lock": None, "guilty": seg.get("guilty", ""), "innocent": seg.get("innocent", "")}; s.mem.do("INSERT OR IGNORE INTO trials(trial, item, kind, title, at) VALUES(?,?,?,?,?)", trial, seg["id"], seg["kind"], seg["title"], s.clock())
    def moment(s, do):
        n = s.now
        if not n: return
        if do == "vote" and not n["open"]: n["open"] = s.clock()
        if do == "close" and not n["time"]: n["time"] = s.clock()
    def voting(s): return bool(s.now and s.now["open"] and not s.now["lock"])
    def open(s): return s.voting() or bool(s.live and s.live.get("asking"))          # when the chat is read quickly
    def count(s, trial): c = {r["side"]: r["n"] for r in s.mem.q("SELECT side, COUNT(*) AS n FROM votes WHERE trial=? GROUP BY side", trial)}; return c.get("g", 0), c.get("i", 0)
    def lock(s):
        """No more votes. Returns how it went: (guilty, innocent, which bank of lines fits)."""
        n = s.now
        if not n: return 0, 0, "nobody"
        n["lock"] = n["lock"] or s.clock(); g, i = s.count(n["id"]); s.mem.do("UPDATE trials SET g=?, i=? WHERE trial=?", g, i, n["id"]); t = g + i
        return g, i, "nobody" if not t else "tie" if g == i else ("guilty" if g > i else "innocent") + ("_all" if max(g, i) / t >= .8 and t > 2 else "")
    def ruled(s, trial, verdict, over): s.mem.do("UPDATE trials SET verdict=?, overruled=? WHERE trial=?", verdict, int(over), trial)

    # ---- what the chat says
    def hear(s, who, name, text, at):
        """Every chat message comes through here with the moment it was sent."""
        t = viewers.clean(text, 400); s.seen[who] = s.clock(); s.seen = dict(list(s.seen.items())[-4000:]) if len(s.seen) > 5000 else s.seen
        side = "g" if G.fullmatch(t) else "i" if I.fullmatch(t) else None
        if side:
            n = s.now
            if n and n["open"] and at >= n["open"] - 1 and (not n["lock"] or at < n["lock"]) and not n["lock"]: s.mem.do("INSERT INTO votes(trial, who, side, at) VALUES(?,?,?,?) ON CONFLICT(trial, who) DO UPDATE SET side=excluded.side, at=excluded.at WHERE excluded.at>=votes.at", n["id"], who, side, at); return "vote"
            return None
        m = re.match(r"!\s?(case|reply|queue)\b[\s,:]*(.*)", t, re.I)
        if not m: return None
        k, rest = m[1].lower(), m[2].strip(); nm = viewers.speak_name(name) or ""
        if k == "queue": s.note(nm, s.where(who)); return "queue"
        if k == "case": st, why = s.file(who, name, rest); s.note(nm, {"ready": s.where(who), "hold": "The clerk's having a look at it", "short": "The clerk needs a sentence or two", "full": "The docket's full. Try again later", "already": "You've got one in already. " + s.where(who), "cooldown": "One case every half hour", "grave": "That one's for a real court, not this one", "closed": "The court isn't taking cases right now"}.get(st, "")); return st
        L = s.live
        if k == "reply" and L and L.get("asking") and L["who"] == who and at >= L["asking"] - 1 and len(rest) > 1:
            v, why = viewers.screen(rest)
            if v == "help": s.file(who, name, rest); return "help"
            if v == "reject" or GRAVE.search(rest): s.note(nm, "The court can't read that one out. Try it again, nicely"); return "rejected"
            L["asking"] = None; s.reply = scrub(rest)[:240]; return "reply"
        return None
    def note(s, name, text):
        """The clerk's strip at the bottom of the screen."""
        if text: s.notes = ([x for x in s.notes if s.clock() - x["at"] < 25] + [{"name": name or "You", "text": text[:70], "at": s.clock()}])[-4:]

    # ---- filing a case
    def file(s, who, name, text, boss=False):
        now = s.clock(); t = text.strip()
        if not boss and s.S["viewers"] == "off": return "closed", "cases are off"
        v, why = viewers.screen(t)
        if v == "help": s.mem.do("INSERT INTO questions(who, name, text, ask, spread, topic, sign, source, status, why, at) VALUES(?,?,?,?,?,?,?,?,?,?,?)", who[:80], viewers.speak_name(name) or "", t[:300], "case", "case", "", "", "chat", "help", why, now); s.mem.say("A viewer's message needs a person to look at it now. It's on the dashboard, and it won't go on air."); return "help", why
        if v == "reject": return "reject", why
        if len(re.sub(r"\W", "", t)) < 18 or len(t.split()) < 4: return "short", "too short"
        if GRAVE.search(t) or v == "care": return "grave", "a serious matter"
        if not boss:
            if s.mem.q(f"SELECT 1 FROM cases WHERE who=? AND status IN {WAITING}", who): return "already", "one at a time"
            if s.mem.q("SELECT 1 FROM cases WHERE who=? AND at>? AND status!='short'", who, now - s.S["cooldown_minutes"] * 60): return "cooldown", "asked a little while ago"
            if s.mem.q("SELECT COUNT(*) AS n FROM cases WHERE status='ready'")[0]["n"] >= s.S["queue_limit"]: return "full", "the docket is full"
        st = "hold" if not boss and (s.S["viewers"] == "approve" or v == "hold" and why != "might name a real person") else "ready"; c = scrub(t)[:300]; s.mem.do("INSERT INTO cases(who, name, text, status, why, at) VALUES(?,?,?,?,?,?)", who[:80], viewers.speak_name(name) or "", c, st, why, now); s.mem.say("A viewer filed a case" + ("" if st == "ready" else f" ({why or 'waiting for you'})")); return st, why
    def line_(s): return s.mem.q("SELECT * FROM cases WHERE status='ready' ORDER BY at")
    def where(s, who):
        if s.live and s.live["who"] == who: return "You're on right now!"
        for k, r in enumerate(s.line_()):
            if r["who"] == who: return "You're up next" if k == 0 else f"You're number {k + 1} in line"
        return "You're not on the docket. Type !case and your story" if not s.mem.q("SELECT 1 FROM cases WHERE who=? AND status='hold'", who) else "The clerk's having a look at it"
    def next(s):
        """The case to hear now: somebody who's still in the room if there is one, otherwise whoever's waited longest, on the papers."""
        L = s.line_(); now = s.clock(); here = [r for r in L if now - s.seen.get(r["who"], 0) < 15 * 60]; r = here[0] if here else L[0] if L and now - L[0]["at"] > 20 * 60 else None
        return (dict(r), bool(here)) if r else (None, False)
    def mark(s, n, status, why="", title=""): s.mem.do("UPDATE cases SET status=?, why=?, done=?, title=? WHERE n=?", status, why[:120], s.clock(), title[:80], n)
    def judge(s, n, to):
        if not s.mem.q("SELECT 1 FROM cases WHERE n=?", n): return "That case isn't there any more."
        s.mark(n, "ready" if to in ("approved", "first", "care") else "rejected")
        if to == "first": s.mem.do("UPDATE cases SET at=(SELECT MIN(at) FROM cases)-1 WHERE n=?", n)
        return ""
    def tidy(s): now = s.clock(); s.mem.do("UPDATE cases SET status='expired' WHERE status IN ('ready','hold') AND at<?", now - 12 * 3600); s.mem.do("UPDATE cases SET text='', name='', who='' WHERE status NOT IN ('ready','hold') AND at<? AND who!=''", now - 86400); s.mem.do("DELETE FROM votes WHERE at<?", now - 2 * 86400)

    # ---- for the screen
    def ticker(s):
        n = s.now; now = s.clock(); out = {"line": len(s.line_()), "notes": [{"name": x["name"], "text": x["text"], "at": x["at"]} for x in s.notes if now - x["at"] < 12]}
        if n and n["open"]: g, i = s.count(n["id"]); out["vote"] = {"id": n["id"], "g": g, "i": i, "locked": bool(n["lock"])}
        return out
