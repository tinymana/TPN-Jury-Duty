"""Keeps every line of the show recorded. Lines are named by their words, so nothing is ever recorded twice."""
import base64, collections, hashlib, json, os, subprocess, sys, threading, time, urllib.error, urllib.request, wave
from . import settings
DIR = os.path.join(settings.HOME, "voice"); HERE = os.path.dirname(os.path.abspath(__file__)); IDLE = 240; QUIET = {"creationflags": 0x08000000} if os.name == "nt" else {}


# Two ways to record him. ElevenLabs, when there's a key: better acting, exact lip-sync, and no load on the graphics card. Otherwise Chatterbox, free, on this PC, copying the same voice.
CFG, NOTE, USED = {}, [""], {"month": "", "chars": 0}; COUNT = os.path.join(settings.HOME, "elevenlabs.json"); API = "https://api.elevenlabs.io/v1/text-to-speech/"
def setup(S):
    CFG.update({k: S.get(k) for k in ("voice", "eleven_voice", "eleven_model", "eleven_live_model", "eleven_chars_per_month")}); NOTE[0] = ""
    try:
        with open(COUNT, encoding="utf-8") as f: USED.update(json.load(f))
    except (OSError, ValueError): pass
def eleven(): return CFG.get("voice") != "chatterbox" and bool(CFG.get("eleven_voice") and os.environ.get("ELEVENLABS_API_KEY"))
def left():
    m = time.strftime("%Y-%m")
    if USED["month"] != m: USED.update(month=m, chars=0)
    return (CFG.get("eleven_chars_per_month") or 0) - USED["chars"]
MOOD = {"dry": (.62, .10), "plain": (.50, .22), "stern": (.42, .45), "grand": (.34, .60), "disbelief": (.32, .60), "laugh": (.30, .62), "whisper": (.60, .20), "tender": (.60, .18)}          # steadiness, style


def speak(text, mood, out, live=False):
    """One line from ElevenLabs, with the moment every letter is said."""
    a, b = MOOD.get(mood, (.5, .25)); body = {"text": text, "model_id": CFG["eleven_live_model"] if live else CFG["eleven_model"], "voice_settings": {"stability": a, "similarity_boost": .85, "style": 0. if live else b, "use_speaker_boost": True, "speed": max(.7, min(1.2, SPEED[0]))}}; url = os.environ.get("SHOW_ELEVEN", API) + CFG["eleven_voice"] + "/with-timestamps?output_format=pcm_24000"
    for n in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"content-type": "application/json", "xi-api-key": os.environ["ELEVENLABS_API_KEY"]}), timeout=60) as r: d = json.load(r); break
        except urllib.error.HTTPError as e:
            if e.code in (401, 402, 403): raise PermissionError(f"ElevenLabs said no ({e.code}). Check the key and the credits")
            if e.code not in (408, 409, 429, 500, 502, 503, 504) or n == 2: raise RuntimeError(f"ElevenLabs error {e.code}")
        except (urllib.error.URLError, TimeoutError):
            if n == 2: raise
        time.sleep(2 * 3 ** n)
    import array; pcm = base64.b64decode(d["audio_base64"]); s = array.array("h", pcm[:len(pcm) // 2 * 2]); pk = max(1, max(map(abs, s), default=1)); k = min(3., 26000 / pk); s = array.array("h", (max(-32767, min(32767, int(x * k))) for x in s))
    with wave.open(out + ".tmp", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(s.tobytes())
    A = d.get("normalized_alignment") or d.get("alignment") or {}; C, T0, T1 = A.get("characters", []), A.get("character_start_times_seconds", []), A.get("character_end_times_seconds", [])
    with open(out[:-4] + ".json", "w") as f: json.dump({"shut": closed(C, T0, T1)}, f)
    os.replace(out + ".tmp", out); left(); USED["chars"] += len(text) // (2 if live else 1)
    with open(COUNT, "w") as f: json.dump(USED, f)


def closed(C, T0, T1):
    """When his lips meet: on m, b and p, lightly on f and v, and in the gaps between sentences."""
    out = []
    for ch, a, b in zip(C, T0, T1):
        k = 1. if ch.lower() in "mbp" else .55 if ch.lower() in "fv" else .9 if ch in ".!?" else 0
        if k and b > a: out.append([round(a, 3), round(min(b, a + .16) if ch.lower() in "mbpfv" else b, 3), k])
    return out
def shut(n):
    try:
        with open(path(n)[:-4] + ".json", encoding="utf-8") as f: return json.load(f).get("shut") or []
    except (OSError, ValueError): return []


def version(who):
    return "el:" + CFG["eleven_voice"] if eleven() else made_here(who)
def made_here(who):
    p = os.path.join(HERE, "voices", who + "_ref.wav")
    try: return f"{os.path.getsize(p)}"
    except OSError: return "stand-in"


SPEED = [1.0]                      # set by the server from settings.json
def name(l, home=False):
    """The file a line is kept in. home: the one made by the voice maker on this PC."""
    return hashlib.sha1(f"{made_here(l['who']) if home else version(l['who'])}|{l['who']}|{l['mood']}|{l['say']}{'' if SPEED[0] == 1 else SPEED[0]}".encode()).hexdigest()[:20]
def best(l):
    """The recording to play: the one we want if it's there, otherwise the one this PC made."""
    n = name(l); return name(l, True) if length(n) is None and eleven() and length(name(l, True)) is not None else n
def path(n): p = os.path.join(HERE, "voices", "lines", n + ".wav"); return p if os.path.exists(p) else os.path.join(DIR, n + ".wav")


_len = {}
def length(n):
    """Seconds, or None when it isn't recorded."""
    if n not in _len:
        try:
            with wave.open(path(n), "rb") as w: _len[n] = round(w.getnframes() / w.getframerate(), 3)
        except (OSError, EOFError, wave.Error): return None
    return _len[n]


HOLD = os.environ.get("TPN_HOLD", "")
def held():
    """The TPN Control Center keeps this file fresh while the stream needs the graphics card to draw the show that's on.
    Until it stops, only lines that can't wait are recorded, such as a score that has just come in. Everything else waits for a break."""
    try: return bool(HOLD) and time.time() - os.path.getmtime(HOLD) < 30
    except OSError: return False


class Booth:
    """One worker at a time. It starts when there is something to record and leaves when there isn't."""
    def __init__(s): s.hot, s.rush = set(), set(); s.q, s.bad, s.state, s.proc, s.lock = collections.OrderedDict(), collections.Counter(), "idle", None, threading.Lock(); threading.Thread(target=s.run, daemon=True).start()

    def want(s, lines, hot=()):
        """hot: the names of lines that were written just now and air soon."""
        with s.lock:
            s.hot = set(hot)
            s.q = collections.OrderedDict((name(l), l) for l in lines if length(name(l)) is None and s.bad[name(l)] < 3)
    def now(s, lines):
        """Straight to the front: something has just happened."""
        with s.lock:
            s.rush.update(map(name, lines))
            for l in reversed([l for l in lines if length(name(l)) is None]): s.q[name(l)] = {**l, "live": True}; s.q.move_to_end(name(l), last=False)

    def gave_up(s, l): return s.bad[name(l)] >= 3

    def next(s):
        """The next line to record, or (None, None)."""
        with s.lock:
            for n, l in s.q.items():
                if n in s.rush or n in s.hot or not held(): return n, l
            return None, None

    def run(s):
        while True:
            try:
                if s.q and eleven() and left() > 0: s.online()
                elif s.next()[0]: s.work()
                elif s.q: s.state = f"waiting for a break in the stream, {len(s.q)} lines to go"
            except Exception as e: s.state = f"The voices stopped: {e}"; print("voice:", e, flush=True); time.sleep(60)
            time.sleep(1)

    def online(s):
        """ElevenLabs. If it stops working, the voice maker on this PC takes over the same line, so he never goes quiet."""
        os.makedirs(DIR, exist_ok=True); miss = 0
        while s.q and left() > 0:
            with s.lock: n, l = next(iter(s.q.items()))
            s.state = f"recording with ElevenLabs, {len(s.q)} lines to go"
            try: speak(l["say"], l["mood"], path(n), bool(l.get("live"))); NOTE[0] = ""; miss = 0
            except PermissionError as e: NOTE[0] = f"{e}. Using the voice maker on this PC for now."; s.work(); return
            except Exception as e:
                NOTE[0] = f"ElevenLabs had trouble: {str(e)[:100]}"
                miss += 1
                if miss < 3: time.sleep(2); continue
                NOTE[0] += ". Using the voice maker on this PC for now."; s.work(); return
            with s.lock: s.q.pop(n, None)
        if s.q: NOTE[0] = "This month's ElevenLabs allowance is used up. The voice maker on this PC is recording new lines."
        s.state = "all recorded"

    def work(s):
        os.makedirs(DIR, exist_ok=True); s.state = "loading the voices"; log = open(os.path.join(settings.HOME, "voice.txt"), "ab")
        p = s.proc = subprocess.Popen([sys.executable, "-u", os.path.join(HERE, "voice_worker.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf-8", **QUIET)
        def hear():
            for x in p.stdout:
                if x.startswith("TPN:"): return json.loads(x[4:])
            raise RuntimeError("the voice maker closed. See voice.txt in showdata")
        try:
            hear(); idle, rushed = time.time(), False
            while time.time() - idle < IDLE:
                n, l = s.next()
                if not n and held() and time.time() - idle > (IDLE if rushed else 3): break          # on hold: leave, and free the graphics card
                rushed = rushed or n in s.rush
                if not n: s.state = f"waiting for a break in the stream, {len(s.q)} lines to go" if s.q else "all recorded"; time.sleep(1); continue
                if length(name(l, True)) is not None:                                        # it's already been made here
                    with s.lock: s.q.pop(n, None)
                    continue
                s.state = f"recording, {len(s.q)} lines to go"; p.stdin.write(json.dumps({"who": l["who"], "text": l["say"], "mood": l["mood"], "speed": SPEED[0], "out": path(name(l, True))}) + "\n"); p.stdin.flush(); r = hear()
                with s.lock:
                    if not r["ok"]: s.bad[n] += 1; print("voice: took another run at", l["say"][:60], r.get("why"), flush=True)
                    if r["ok"] or s.bad[n] >= 3: s.q.pop(n, None)
                idle = time.time()
            s.state = "resting"
        finally: p.kill(); p.wait(); log.close(); s.proc = None


def tidy(keep, days=14):
    """Old recordings clear themselves out."""
    try:
        for f in os.listdir(DIR):
            p = os.path.join(DIR, f)
            if f.rsplit('.', 1)[0] not in keep and time.time() - os.path.getmtime(p) > days * 86400: os.remove(p); _len.pop(f.rsplit('.', 1)[0], None)
    except OSError: pass
