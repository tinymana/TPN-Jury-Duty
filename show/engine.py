"""Runs a Puppet Network show on the streaming PC, for ever. What's on, what's next, the recordings, the memory, the writers and the producer's dashboard are the same for every show. What the show is about lives in program.py.
It answers only to this PC, and asks for a password if you set one."""
import base64, collections, concurrent.futures, hmac, http.server, json, mimetypes, os, random, re, sys, threading, time, traceback, urllib.parse
from . import memory as M, script, settings, viewers, voice, writer
ROOT = settings.ROOT; SILENT = os.environ.get("SHOW_SILENT") == "1" or "--silent" in sys.argv
if "--demo" in sys.argv: os.environ["SHOW_DEMO"] = "1"
S, P, mem, booth, room = {}, None, None, None, None; LOCK = threading.RLock(); BORN = time.time(); QUEUE, DONE = [], collections.deque(maxlen=60); NOW = {"air": None, "at": 0, "seg": None, "block": 0}; PULSE = {"at": 0}; ERRORS = collections.deque(maxlen=30); JOBS = []
DESK = {"cam": None, "captions": False, "volume": 1.0, "cmd": 1, "act": "", "writing": True, "graphics": True}


class Slow(Exception): """A source asked us to wait."""
def oops(e): ERRORS.appendleft({"at": time.time(), "text": re.sub(r"https?://\S+", "", str(e))[:200]})
def spoken(l): return l["who"] != "do" and bool(l.get("say"))
def dur(l): return None if SILENT or not spoken(l) else voice.length(voice.best(l))
def ready(seg): return SILENT or all(voice.length(voice.best(l)) or (booth and booth.gave_up(l)) for l in all_lines(seg) if spoken(l))
def on_air(): return time.time() - PULSE["at"] < 25
def length(seg):
    """Seconds on screen."""
    k = seg["kind"]
    if k == "bumper": return 11.
    t = {"opening": 9.5, "welcome": 1.6}.get(k, P.LEAD.get(k, 2.9) + 1.2)
    for l in seg["lines"]: t += script.cue_len(l) if l["who"] == "do" else .34 + (dur(l) or len(l.get("say", "")) / 14.6)
    return t


def all_lines(seg): return seg["lines"] + seg.get("after", [])          # after: the verdict, which is recorded along with the case
def show_files():
    """Reads the episodes. A script with a mistake in it is reported and skipped; the rest carry on."""
    segs, bad = P.shelf(); seen = {s["id"] for s in segs}; [mem.add(s, "shelf") for s in segs]; [mem.say(f"Skipped a script. {b}") for b in bad]
    for r in mem.segments():                                                                # an old version of a script that has since been changed
        if r["origin"] == "shelf" and r["id"] not in seen: mem.do("DELETE FROM segments WHERE id=?", r["id"])
    return len(segs)


# ------------------------------------------------------------ the running order
def bumper(nxt=()): return {"id": "bumper", "kind": "bumper", "title": "Bumper", "lines": [], "panels": {}, "tag": random.choice(P.BUMP), "next": list(nxt)}
class Shelf:
    """Picks recorded parts for a block: new before old, then whatever has rested longest, and never two of a kind in a row."""
    def __init__(s, now=None): s.now = now or time.time(); s.rows = [r for r in mem.segments() if (SILENT or ready(r["body"]) or not r["aired"]) and P.fit(r["body"], s.now)]; s.used = set(); s.rest = S["rerun_rest_hours"] * 3600
    def take(s, *kinds, most=None, rested=True):
        for k in kinds or [None]:
            c = [r for r in s.rows if (r["kind"] == k if k else r["kind"] in P.FEATURES) and r["id"] not in s.used and (not most or length(r["body"]) <= most)]; new = [r for r in c if not r["aired"]]
            r = min(new, key=lambda r: (r["origin"] not in ("claude", "found", "mine"), r["made"])) if new else min((r for r in c if not rested or s.now - r["last"] > s.rest), key=lambda r: r["last"], default=None)
            if r: s.used.add(r["id"]); return r["body"]
    def any(s, most=None, avoid=()):
        kinds = collections.Counter(d["kind"] for d in list(DONE)[-14:]); kinds.update(avoid); c = [r for r in s.rows if r["kind"] in P.FEATURES and r["id"] not in s.used and (not most or length(r["body"]) <= most)]
        if not c: return None
        r = min(c, key=lambda r: (bool(r["aired"]) and s.now - r["last"] < s.rest, kinds[r["kind"]], bool(r["aired"]), r["last"], random.random())); s.used.add(r["id"]); return r["body"]


def fill(plan, shelf, minutes, close=None):
    """Tops a block up to its length with parts from the shelf, spread so that the kinds alternate."""
    goal = minutes * 60 - 11 - (length(close) if close else 0); n = 0
    while (left := goal - sum(map(length, plan))) > 50 and n < 40:
        n += 1; x = shelf.any(left + 60, [p["kind"] for p in plan])
        if not x: break
        gap = [i for i in range(1, len(plan) + 1) if plan[i - 1]["kind"] != x["kind"] and (i == len(plan) or plan[i]["kind"] != x["kind"])]; plan.insert(gap[-1] if gap else len(plan), x)
    return plan + ([close] if close else [])


def deal():
    """Adds the next half hour. It's built from what's true now, so nothing is planned too far ahead."""
    with LOCK:
        NOW["block"] += 1; k = f"{int(time.time())}-{NOW['block']}"; sh = Shelf(); B = P.block(sh) if S["mode"] != "emergency" else fill([x for x in (sh.take("opening", rested=False), sh.take("welcome", rested=False)) if x], sh, S["block_minutes"]); B = [b for b in B if b]
        if not B: return False
        names = [script.KINDS[s["kind"]] for s in B if s["kind"] in P.FEATURES]; B = B + [bumper(list(dict.fromkeys(names))[1:5])]
        QUEUE.extend({"air": f"{k}-{i}", "seg": s} for i, s in enumerate(B)); mem.say(f"{'Emergency programming' if S['mode'] == 'emergency' else 'A new half hour'}: {len(B)} parts, about {sum(map(length, B)) / 60:.0f} minutes"); want(); return True


def want():
    """What to record, in the order it's needed."""
    if SILENT: return
    segs = [q["seg"] for q in QUEUE] + P.ahead() + [r["body"] for r in sorted(mem.segments(), key=lambda r: (r["aired"], r["made"]))]; seen, L = set(), []
    for s in segs:
        for l in all_lines(s):
            if spoken(l) and (n := voice.best(l)) not in seen: seen.add(n); L.append(l)
    kept = {r["id"] for r in mem.segments()}; booth.want(L, {voice.name(l) for q in QUEUE if q["seg"].get("id") not in kept for l in all_lines(q["seg"]) if spoken(l)})


def moment(air, do):
    """The studio page says when the question goes up, when time is called and when the answer shows."""
    if NOW["air"] == air and NOW["seg"]: P.moment(NOW["seg"], do)


KEYS = ("set", "case", "label", "guilty", "innocent", "trial", "tally", "headline", "place", "live", "id", "kind", "title", "sub", "grave", "live", "marks", "next", "tag", "sources", "topic")
def give(item):
    s = item["seg"]; out = {k: s[k] for k in KEYS if k in s} | {"air": item["air"], "lines": [], "name": script.KINDS[s["kind"]]}; out["panels"] = {k: P.panel(p) for k, p in (s.get("panels") or {}).items()}
    for l in s["lines"]:
        x = dict(l)
        if spoken(l) and not SILENT and voice.length(voice.best(l)): x["voice"], x["dur"] = voice.best(l), voice.length(voice.best(l)); x["shut"] = voice.shut(x["voice"])
        out["lines"].append(x)
    return out


def after(air):
    """The next thing to play. Never waits: if the next part isn't recorded yet, something that is goes out instead."""
    with LOCK:
        if air and (k := next((i for i, q in enumerate(QUEUE) if q["air"] == air), None)) is not None: QUEUE[:k + 1] = [q for q in QUEUE[:k] if q["air"].startswith("cue-")]
        if not air and NOW["air"]:
            if PULSE["at"] and time.time() - PULSE["at"] > 600: QUEUE.clear()                 # back on the air after another show: start fresh
            elif QUEUE and QUEUE[0]["air"] == NOW["air"] and time.time() - NOW["at"] > 20: del QUEUE[0]
        for _ in range(30):
            if len(QUEUE) < 3: deal()
            if not QUEUE: return None
            s = P.honest(QUEUE[0]["seg"])
            if s is None: mem.say(f"Dropped '{QUEUE[0]['seg']['title']}' because it's out of date"); del QUEUE[0]; continue
            QUEUE[0]["seg"] = s
            if ready(s): return QUEUE[0]
            recent = {d["id"] for d in list(DONE)[-12:]} | {q["seg"]["id"] for q in QUEUE[:5]}; spare = [r for r in mem.segments() if r["kind"] in P.FEATURES and ready(r["body"]) and r["id"] not in recent and P.fit(r["body"], time.time())]
            j = next((i for i, q in enumerate(QUEUE[:8]) if ready(q["seg"]) and q["seg"]["kind"] != "bumper"), None)
            if j: QUEUE.insert(0, QUEUE.pop(j)); continue
            if spare: r = min(spare, key=lambda r: r["last"]); QUEUE.insert(0, {"air": f"sub-{int(time.time() * 10)}", "seg": r["body"]}); return QUEUE[0]
            # Everything recorded has been on lately. Go round again, longest ago first, rather than sit on a title card. A new part goes in as soon as it's recorded
            again = [r for r in mem.segments() if r["kind"] in P.FEATURES and ready(r["body"]) and P.honest(r["body"])]; now = [r for r in again if P.fit(r["body"], time.time())] or again; now = [r for r in now if r["id"] != (NOW["seg"] or {}).get("id")] or now
            if now: r = min(now, key=lambda r: r["last"]); QUEUE.insert(0, {"air": f"again-{int(time.time() * 10)}", "seg": P.honest(r["body"])}); return QUEUE[0]
            if DONE: return {"air": f"wait-{int(time.time() * 10)}", "seg": bumper()}           # never an empty studio
            return None


def aired(air):
    with LOCK:
        q = next((q for q in QUEUE if q["air"] == air), None)
        if not q or NOW["air"] == air: return
        s = q["seg"]; NOW.update(air=air, at=time.time(), seg=s); DONE.append({"id": s["id"], "title": s["title"], "kind": s["kind"], "at": time.time()})
        if s["kind"] != "bumper": mem.aired(s); P.aired(s)
        if s.get("question"): mem.do("UPDATE questions SET status='aired', done=? WHERE n=?", time.time(), s["question"])


def insert(seg, cut=False):
    """Puts a part right after the one that's on. cut: at the end of the line being said, not the end of the part."""
    with LOCK:
        k = next((i + 1 for i, q in enumerate(QUEUE) if q["air"] == NOW["air"]), 0); QUEUE.insert(k, {"air": f"cue-{int(time.time() * 100)}", "seg": seg})
        if not SILENT: booth.now([l for l in seg["lines"] if spoken(l)])
        command("break" if cut and ready(seg) else "replan")
        if cut and not ready(seg): threading.Thread(target=cut_in, args=(seg,), daemon=True).start()


def cut_in(seg):
    for _ in range(60):
        time.sleep(1)
        if ready(seg): command("replan"); time.sleep(3); command("break"); return


def command(a): DESK["cmd"] += 1; DESK["act"] = a


# ------------------------------------------------------------ what happens in the background
def job(name, every, fn, first=0): JOBS.append({"name": name, "every": every, "fn": fn, "due": time.time() + first, "busy": False, "ok": 0, "error": "", "n": 0})
def jobs_loop():
    """Asks each source only as often as it allows. One slow or broken source never holds up the rest."""
    pool = concurrent.futures.ThreadPoolExecutor(4)
    def run(j):
        j["n"] += 1
        try: j["fn"](); j.update(ok=time.time(), error="", due=time.time() + j["every"])
        except Slow: j["due"] = time.time() + random.uniform(20, 60)
        except Exception as e:
            j.update(error=re.sub(r"https?://\S+", "", str(e))[:140] or type(e).__name__, due=time.time() + max(60, min(1800, j["every"] / 3))); oops(f"{j['name']}: {e}")
            if not isinstance(e, (OSError, ValueError)): traceback.print_exc()
        finally: j["busy"] = False
    while True:
        for j in JOBS:
            if j["due"] <= time.time() and not j["busy"]: j["busy"] = True; pool.submit(run, j)
        time.sleep(1)


def unseen(): return sum(length(r["body"]) for r in mem.segments() if not r["aired"] and r["kind"] in P.FEATURES and ready(r["body"])) / 60
def writing_loop():
    """Claude's hours. First viewers' questions and anything the producer asked for, then new parts for the shelf."""
    wait = 5
    while True:
        time.sleep(wait); wait = 15
        try:
            on = S["writer"] != "off" and writer.have_key() and DESK["writing"]; writer.STATE.update(on=on, doing="")
            if not on:
                P.answer_plain(); continue
            q = room.next() if on_air() else None; req = mem.q("SELECT * FROM requests WHERE status='waiting' ORDER BY at LIMIT 1")
            if q:
                mem.do("UPDATE questions SET status='writing' WHERE n=?", q["n"]); seg = attempt(lambda: P.answer(dict(q)), "an answer")
                if seg: seg["question"] = q["n"]; mem.do("UPDATE questions SET status='made' WHERE n=?", q["n"]); insert(seg)
                else: mem.do("UPDATE questions SET status='rejected', why='no good answer could be checked' WHERE n=?", q["n"])
            elif req: r = dict(req[0]); seg = attempt(lambda: P.write(r["kind"], r["topic"]), script.KINDS[r["kind"]]); mem.do("UPDATE requests SET status=? WHERE n=?", "made" if seg else "failed", r["n"]); seg and (mem.add(seg, "claude"), insert(seg))
            elif mem.spent()[1] < S["new_segments_per_day"] and S["mode"] != "emergency" and (SILENT or len(booth.q) < 60) and unseen() + (0 if SILENT or not booth.q else 8) < S["buffer_minutes"]:
                k, t = P.choose(); seg = attempt(lambda: P.write(k, t), script.KINDS[k]); seg and (mem.add(seg, "claude"), want())
                if not seg: wait = 60
            writer.STATE["note"] = ""
        except writer.Broke as e: writer.STATE["note"] = str(e); wait = 600
        except Exception as e: writer.STATE["note"] = str(e)[:200]; oops(e); mem.say(f"The writers' room stopped for a minute. {str(e)[:160]}"); wait = 120
        finally: writer.STATE["doing"] = ""


def attempt(fn, what):
    writer.STATE["doing"] = f"Writing {what}"
    for _ in range(2):
        try:
            seg = fn()
            if seg: mem.spent(0, 1); mem.say(f"New script: {script.KINDS[seg['kind']]}, {seg['title']}"); return seg
        except (script.Bad, ValueError, KeyError, StopIteration, IndexError) as e: mem.say(f"Threw out a script for {what}. {e}")


# ------------------------------------------------------------ the dashboard
def memory_use():
    try:
        if os.name == "nt":
            import ctypes, ctypes.wintypes as w
            class C(ctypes.Structure): _fields_ = [("cb", w.DWORD), ("f", w.DWORD)] + [(x, ctypes.c_size_t) for x in "abcdefgh"]
            p = C(); p.cb = ctypes.sizeof(p); ctypes.windll.kernel32.GetCurrentProcess.restype = w.HANDLE; ctypes.windll.psapi.GetProcessMemoryInfo(w.HANDLE(ctypes.windll.kernel32.GetCurrentProcess()), ctypes.byref(p), p.cb); return round(p.b / 1e6)
        with open("/proc/self/statm") as f: return round(int(f.read().split()[1]) * 4096 / 1e6)
    except Exception: return None


def health():
    age = time.time() - PULSE["at"]; on = age < 8; p = PULSE if on else {}; warn = list(P.warn())
    if not on: warn.append("The studio page isn't open. Open it in OBS or a browser.")
    else:
        if (p.get("fps") or 30) < 20: warn.append(f"The picture is running at {p['fps']:.0f} frames a second. It should be near 30.")
        if p.get("audio") != "running": warn.append("The page has no sound yet. In OBS, turn on Control audio via OBS. In a browser, press Turn sound on.")
        elif time.time() - PULSE.get("heard", time.time()) > 25: warn.append("No sound for 25 seconds.")
        if p.get("err"): warn.append("The studio page reported a problem: " + p["err"][:160])
    if booth and "stopped" in booth.state: warn.append(booth.state)
    n = mem.q("SELECT COUNT(*) AS n FROM questions WHERE status='help'")[0]["n"]
    if n: warn.insert(0, f"{n} viewer message{'s' if n > 1 else ''} might be from someone in danger. Please read {'them' if n > 1 else 'it'} below. {'They' if n > 1 else 'It'} won't go on air.")
    if writer.STATE["note"]: warn.append(writer.STATE["note"])
    return on, warn


def state():
    on, warn = health(); now = time.time(); usd, made = mem.spent(); nw = NOW["seg"]
    return {"live": on, "warn": warn, "pulse": PULSE if on else None, "uptime": now - BORN, "memory": memory_use(), "silent": SILENT, "demo": S["demo"], "mode": S["mode"], "desk": DESK, "speed": S["speed"], "viewers": S["viewers"], "chat": viewers.CHAT, "web": {"status": ""}, "cams": P.CAMS, "keys": P.KEYS,
            "now": {"title": nw["title"], "kind": script.KINDS[nw["kind"]], "at": NOW["at"], "sources": nw.get("sources", []), "script": [{"who": l["who"], "text": l.get("text") or f"{l['do']} {l.get('arg', '')}", "std": l.get("std", "")} for l in nw["lines"]]} if nw else None,
            "queue": [{"air": q["air"], "kind": script.KINDS[q["seg"]["kind"]], "title": q["seg"]["title"], "len": round(length(q["seg"])), "ready": ready(q["seg"])} for q in QUEUE if q["air"] != NOW["air"]][:24],
            "questions": [dict(r) for r in mem.q("SELECT n, name, text, status, why, source, at FROM questions WHERE status IN ('ready','hold','care','help','writing','made') ORDER BY status='help' DESC, status='hold' DESC, at LIMIT 40")],
            "sources": [{k: j[k] for k in ("name", "ok", "error", "n", "busy")} | {"next": max(0, round(j["due"] - now))} for j in JOBS],
            "shelf": sorted(({"id": r["id"], "kind": script.KINDS[r["kind"]], "title": r["title"], "origin": r["origin"], "aired": r["aired"], "ready": ready(r["body"]), "sources": len(r["body"].get("sources", []))} for r in mem.segments()), key=lambda r: (r["kind"], r["title"])),
            "voice": "no voices in this mode" if SILENT else booth.state, "waiting": len(booth.q) if booth else 0, "unseen": round(unseen(), 1), "writer": {**writer.STATE, "key": writer.have_key(), "spent": round(usd, 3), "made": made, "daily_usd": S["daily_usd"], "max": S["new_segments_per_day"]}, "kinds": {k: script.KINDS[k] for k in P.WRITES},
            "boxes": P.boxes(), "memory_notes": [{"n": r["n"], "text": r["text"]} for r in mem.q("SELECT n, text FROM facts ORDER BY at DESC LIMIT 30")], "errors": list(ERRORS)[:12], "log": [dict(r) for r in mem.q("SELECT at, text FROM log ORDER BY n DESC LIMIT 25")]}


def save_setting(k, v):
    """Remembered through a restart."""
    S[k] = v; p = os.path.join(ROOT, "settings.json")
    try:
        with open(p, encoding="utf-8") as f: d = json.load(f)
    except (OSError, ValueError): d = {}
    d[k] = v
    with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, indent=2)
    os.replace(p + ".tmp", p)


def rebuild():
    with LOCK: QUEUE[:] = [q for q in QUEUE if q["air"] == NOW["air"]]
    command("replan")


def do(d):
    """The dashboard's buttons. Returns a message when something can't be done."""
    w = d.get("what"); one = lambda k, n=160: re.sub(r"\s+", " ", str(d.get(k, ""))).strip()[:n]
    if w == "cam": DESK["cam"] = d.get("cam") if d.get("cam") in dict(P.CAMS) else None
    elif w in ("captions", "graphics", "writing"): DESK[w] = bool(d.get("on")); w == "captions" and save_setting("captions", DESK[w])
    elif w == "volume": DESK["volume"] = min(1.5, max(0., float(d.get("to", 1))))
    elif w in ("skip", "reload"): command(w)
    elif w == "pause": DESK["paused"] = bool(d.get("on"))
    elif w == "speed": save_setting("speed", round(min(1.15, max(.85, float(d.get("to", 1)))), 2)); voice.SPEED[0] = S["speed"]; want()
    elif w == "mode": save_setting("mode", "emergency" if d.get("to") == "emergency" else "auto"); rebuild(); command("break")
    elif w == "viewers" and d.get("to") in ("auto", "approve", "off"): save_setting("viewers", d["to"])
    elif w == "bumper": insert(bumper(), cut=True)
    elif w == "play":
        r = next((r for r in mem.segments() if r["id"] == d.get("id")), None)
        if not r: return "That segment isn't there any more."
        insert(r["body"])
    elif w == "drop":
        with LOCK: QUEUE[:] = [q for q in QUEUE if q["air"] != d.get("air") or q["air"] == NOW["air"]]
        command("replan")
    elif w == "retire": mem.do("UPDATE segments SET off=1 WHERE id=?", d.get("id")); QUEUE[:] = [q for q in QUEUE if q["seg"]["id"] != d.get("id") or q["air"] == NOW["air"]]
    elif w == "question": return room.judge(int(d.get("n", 0)), d.get("to"))
    elif w == "ask":
        if not one("text"): return "Type a question first."
        st, why = P.court.file("producer", one("name", 40), one("text", 300), boss=True); P.court.seen["producer"] = 0; return "" if st == "ready" else f"Not added: {why}."
    elif w == "topic":
        if d.get("kind") not in P.WRITES: return "Pick a segment."
        if not writer.have_key(): return "Writing a new one needs a Claude key in the .env file."
        mem.do("INSERT INTO requests(kind, topic, status, at) VALUES(?,?,'waiting',?)", d["kind"], one("topic", 120), time.time())
    elif w == "key":
        k, v = d.get("name"), str(d.get("key", "")).strip()
        if k not in dict(P.KEYS) or not re.fullmatch(r"[\w.-]{3,200}", v): return "That doesn't look like a key."
        settings.keep(k, v); return "Saved on this PC."
    elif w == "forget": mem.do("DELETE FROM facts WHERE n=?", int(d.get("n", 0)))
    else:
        r = P.do(d); return "Unknown button." if r is None else r
    return ""


def pulse(d):
    keep = {k: d.get(k) for k in ("air", "id", "t", "dur", "fps", "level", "audio", "cam", "ready", "obs", "err", "heap")}; now = time.time()
    if (keep["level"] or 0) > .004 or "heard" not in PULSE: PULSE["heard"] = now
    if keep["err"] and keep["err"] != PULSE.get("err"): oops("Studio page: " + keep["err"])
    PULSE.update(keep, at=now); return {"cam": DESK["cam"], "captions": DESK["captions"] or SILENT, "volume": DESK["volume"], "cmd": DESK["cmd"], "act": DESK["act"], "graphics": DESK["graphics"], "paused": bool(DESK.get("paused")), "sample": S["demo"]}


TYPES = {".js": "text/javascript", ".glb": "model/gltf-binary", ".woff2": "font/woff2", ".webp": "image/webp", ".hdr": "application/octet-stream", ".mp3": "audio/mpeg", ".css": "text/css"}
class Page(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(s, *a): pass

    def send(s, code, body, kind="application/json; charset=utf-8", keep=False, extra=()):
        if isinstance(body, (dict, list)): body = json.dumps(body, ensure_ascii=False).encode()
        s.send_response(code); s.send_header("Content-Type", kind); s.send_header("Content-Length", str(len(body))); s.send_header("Cache-Control", "max-age=86400" if keep else "no-cache"); [s.send_header(*x) for x in extra]; s.end_headers()
        try: s.wfile.write(body)
        except OSError: s.close_connection = True

    def ours(s): return (s.headers.get("Host") or "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")
    def boss(s):
        """The dashboard wants the password, when there is one. The studio page never needs it."""
        pw = os.environ.get("PRODUCER_PASSWORD", "")
        if not pw: return True
        try: got = base64.b64decode((s.headers.get("Authorization") or "")[6:]).decode().partition(":")[2]
        except ValueError: got = ""
        if hmac.compare_digest(got.encode(), pw.encode()): return True
        s.send(401, {"error": "password"}, extra=[("WWW-Authenticate", f'Basic realm="{P.NAME}"')]); return False

    def do_GET(s):
        u = urllib.parse.urlsplit(s.path); p = urllib.parse.unquote(u.path)
        if not s.ours(): return s.send(403, {"error": "this page only answers on this computer"})
        try:
            if p == "/health": return s.send(200, {"ok": True, "show": P.ID, "ready": sum(ready(r["body"]) for r in mem.segments()), "now": NOW["seg"]["title"] if NOW["seg"] else "", "voice": booth.state if booth else "", "waiting": len(booth.q) if booth else 0, "writer": writer.STATE["on"]})
            if p == "/api/ticker": return s.send(200, {**P.ticker(), "sample": bool(S["demo"])})
            if p == "/api/state": return s.send(200, state()) if s.boss() else None
            if p == "/api/next":
                if DESK.get("paused"): return s.send(200, {"segment": give({"air": f"wait-{int(time.time() * 10)}", "seg": bumper()})})
                q = after(urllib.parse.parse_qs(u.query).get("after", [""])[0]); left = len(booth.q) if booth else 0; return s.send(200, {"segment": give(q)} if q else {"segment": None, "why": f"Recording the first lines ({left} to go)" if left else P.WAIT})
            if r := P.serve(p): return s.send(200, r[0], r[1], True)
        except Exception as e: oops(e); traceback.print_exc(); return s.send(500, {"error": str(e)[:200]})
        if m := re.fullmatch(r"/voice/([0-9a-f]{20})\.wav", p):
            try:
                with open(voice.path(m[1]), "rb") as f: return s.send(200, f.read(), "audio/wav", True)
            except OSError: return s.send(404, {"error": "not recorded"})
        if p == "/":
            if not s.boss(): return
            with open(os.path.join(ROOT, "show", "dashboard.html"), encoding="utf-8") as f: return s.send(200, f.read().replace("{{NAME}}", P.NAME).replace("{{HOST}}", P.HOST_NAME).replace("/*THEME*/", P.THEME).encode(), "text/html; charset=utf-8")
        f = os.path.realpath(os.path.join(ROOT, p.lstrip("/") + ("index.html" if p.endswith("/") else "")))
        if not f.startswith(os.path.realpath(os.path.join(ROOT, "studio")) + os.sep) or not os.path.isfile(f): return s.send(404, {"error": "not found"})
        with open(f, "rb") as h: s.send(200, h.read(), TYPES.get(os.path.splitext(f)[1]) or mimetypes.guess_type(f)[0] or "application/octet-stream")

    def do_POST(s):
        o = s.headers.get("Origin"); n = int(s.headers.get("Content-Length") or 0)
        if not s.ours() or (o and urllib.parse.urlsplit(o).hostname not in ("127.0.0.1", "localhost")) or "json" not in (s.headers.get("Content-Type") or "") or n > 20000: s.close_connection = True; return s.send(403, {"error": "no"})
        try:
            d = json.loads(s.rfile.read(n) or b"{}")
            if s.path == "/api/pulse": return s.send(200, pulse(d))
            if s.path == "/api/moment": moment(str(d.get("air", "")), str(d.get("do", ""))); return s.send(200, {"ok": True})
            if s.path == "/api/aired": aired(str(d.get("air", ""))); return s.send(200, {"ok": True})
            if s.path == "/api/do":
                if s.boss(): m = do(d); s.send(200, {"ok": not m or m.startswith("Saved"), "message": m})
                return
            s.send(404, {"error": "not found"})
        except Exception as e: oops(e); traceback.print_exc(); s.send(500, {"error": str(e)[:200]})


class Server(http.server.ThreadingHTTPServer): daemon_threads = True; allow_reuse_address = os.name != "nt"


def setup(program):
    """Everything but the web server and the loops. The tests use it too."""
    global P, mem, booth, room
    S.clear(); S.update(settings.load(program.SETTINGS)); DESK["captions"] = bool(S["captions"]); voice.SPEED[0] = S["speed"]; voice.setup(S); M.GAGS.update(program.GAGS); mem = M.Memory(os.path.join(settings.HOME, "demo.db") if S["demo"] else None); room = viewers.Room(mem, S); QUEUE.clear(); DONE.clear(); NOW.update(air=None, seg=None, at=0)
    P = program.Program(sys.modules[__name__]); booth = None if SILENT else voice.Booth(); n = show_files(); P.start(); want(); return n


class Plain:
    """What a show does when it doesn't say otherwise."""
    LEAD, KEYS, WAIT, GAGS, SETTINGS = {}, [("ANTHROPIC_API_KEY", "Claude (new scripts)"), ("YOUTUBE_KEY", "YouTube (reads the chat)")], "Getting the studio ready", {}, {}
    def __init__(s, engine): s.E = engine; s.S = engine.S; s.mem = engine.mem
    def start(s): pass
    def fit(s, seg, now): return True                    # whether a recorded part is right for today
    def honest(s, seg): return seg                       # the last check before air. None drops it
    def panel(s, p): return p                            # a graphic, brought up to date at the moment it airs
    def aired(s, seg): pass
    def ahead(s): return []                              # parts to record before anything else on the shelf
    def moment(s, seg, do): pass
    def warn(s): return []
    def ticker(s): return {"credit": ""}
    def boxes(s): return []                              # extra dashboard boxes: {title, rows: [[cells]], buttons}
    def do(s, d): return None
    def serve(s, path): return None
    def answer(s, q): return None
    def answer_plain(s): pass


def main(program, port):
    port = int(os.environ.get("SHOW_PORT", port))
    try: srv = Server(("127.0.0.1", port), Page)
    except OSError: print(f"{program.Program.NAME} is already running at http://127.0.0.1:{port}/"); return
    n = setup(program); mem.say(f"{P.NAME} is open with {n} scripts." + (" Demo mode: made-up data, labelled on screen." if S["demo"] and hasattr(P, "demo_data") else "") + (" Silent: captions, no voices." if SILENT else ""))
    for f in (jobs_loop, writing_loop, lambda: viewers.listen(P.game, S, on_air)): threading.Thread(target=f, daemon=True).start()
    def sweep():
        while True: time.sleep(6 * 3600); now = time.time(); room.tidy(); mem.do("DELETE FROM airings WHERE at<?", now - 60 * 86400); voice.tidy({voice.best(l) for r in [{"body": P.spare()}, *mem.segments()] for l in all_lines(r["body"]) if spoken(l)}, 2)
    threading.Thread(target=sweep, daemon=True).start()
    print(f"Dashboard: http://127.0.0.1:{port}/\nFor OBS, a Browser source, 1920 x 1080: http://127.0.0.1:{port}/studio/?obs", flush=True); srv.serve_forever()
