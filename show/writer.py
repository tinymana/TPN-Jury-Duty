"""The writers' room. With a Claude key, the show gets new parts every day. Without one, the scripts in the episodes folder and the ones the show makes from its sources carry the channel.

The facts are fixed before anything here runs. Claude gets them, and only them. A script is then checked twice: by code, which throws it out if it holds a number or a name that isn't in the facts, and by a second model that reads it cold."""
import json, os, random, re, time, urllib.error, urllib.request
from . import memory as M, script
PRICE = {"claude-haiku-5-5": (.10, .50), "claude-sonnet-5-5": (2., 10.), "claude-opus-5-5": (4., 20.)}                 # dollars per million tokens, in and out
HERE = os.path.dirname(os.path.abspath(__file__)); STATE = {"doing": "", "note": "", "on": False, "calls": 0}; SEND = [None]          # SEND: the tests put a stand-in for Claude here
def read(*p):
    with open(os.path.join(HERE, *p), encoding="utf-8") as f: return f.read()
def have_key(): return bool(os.environ.get("ANTHROPIC_API_KEY")) or SEND[0] is not None


class Broke(Exception): pass


def ask(S, mem, model, system, text, schema, most):
    a, b = PRICE.get(model, (10., 50.)); worst = ((len(system) + len(text)) / 2.8 * a + most * b) / 1e6
    if mem.spent()[0] + worst > S["daily_usd"]: raise Broke("Today's writing budget is used up. The show carries on with what's on the shelf.")
    body = {"model": model, "max_tokens": most, "system": system, "messages": [{"role": "user", "content": text}], "output_config": {"format": {"type": "json_schema", "schema": schema}}}; STATE["calls"] += 1
    if SEND[0]: d = SEND[0](body)
    else:
        r = urllib.request.Request(os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com") + "/v1/messages", json.dumps(body).encode(), {"content-type": "application/json", "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2026-10-21"})
        for n in range(3):
            try:
                with urllib.request.urlopen(r, timeout=180) as f: d = json.load(f); break
            except urllib.error.HTTPError as e:
                if e.code not in (408, 429, 500, 502, 503, 504, 529) or n == 2: raise RuntimeError(f"Claude said {e.code}: {e.read().decode('utf-8', 'replace')[:200]}")
            except (urllib.error.URLError, TimeoutError):
                if n == 2: raise
            time.sleep(4 * 3 ** n)
    u = d.get("usage", {}); mem.spent((sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")) * a + (u.get("output_tokens") or 0) * b) / 1e6)
    if d.get("stop_reason") != "end_turn": raise ValueError("the script was cut short")
    return json.loads(next(c["text"] for c in d["content"] if c["type"] == "text"))


obj = lambda **p: {"type": "object", "properties": p, "required": list(p), "additionalProperties": False}
arr = lambda x: {"type": "array", "items": x}; STR, BOOL, NUM = {"type": "string"}, {"type": "boolean"}, {"type": "number"}; one = lambda *x: {"type": "string", "enum": list(x)}
WORDS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
SMALL = {"0", "1", "2", "3", "4", "5", "10"}; OWN = set(); _vocab = set()
BASE = "a about above absolutely across actually after again against all almost alone already also although always an ancient and another any anybody anyway apparently are around as ask at away back be because become before behind being below beneath besides best better between beyond both brace bring brilliant built but by call can careful certainly clean clever come consider could course dear did dig do does done down each early either elsewhere enough even eventually ever every everybody everyone everything exactly explorers extraordinary few finally find first five for forget four from full good got great had half hand has have he hear here her hers hidden him his historians history hold how however i if imagine in inside instead into is it it's its join just keep last late later leave less let let's like listen long look lost lovely luckily made make many marvellous may maybe meanwhile mind modern more most much must my naturally nearly never nevertheless next nice no nobody none nor not nothing now odd of off often oh on once one only onto open or other others otherwise our out over people perhaps picture plenty please poor possibly probably proof quite rather read real really remember right same say scholars see seriously seven several she should since six small so some somebody someone something sometimes somewhere soon still strange such suddenly surely take talk tell ten than thank that that's the their them then there there's these they think third this those though thousands three through thus time to today together tomorrow tonight too two under underneath unfortunately unless until up upon us usually very wait was watch we well went were what what's when where whether which while who whoever whole why will wise with within without wonderful word would yes yet you you'd you'll you're your yours".split()


def vocab():
    """Ordinary words, so a name hiding at the start of a sentence still stands out."""
    if not _vocab:
        t = ""; d = os.path.join(HERE, "..", "episodes")
        for r, _, F in [*os.walk(d), *os.walk(os.path.join(HERE, "bible"))]:
            for f in F:
                if f.endswith((".txt", ".md")):
                    with open(os.path.join(r, f), encoding="utf-8") as h: t += h.read()
        _vocab.update(BASE); _vocab.update(re.findall(r"(?<![.?!:] )\b[a-z][a-z']+", t))
    return _vocab


def unsourced(text, facts):
    """Every number and every name in a script has to be in the facts too."""
    dig = lambda t: {x.replace(",", "").lstrip("0") or "0" for x in re.findall(r"\d[\d,]*(?:\.\d+)?", t)} | {WORDS[w] for w in re.findall(r"[a-z]+", t.lower()) if w in WORDS}; low, have, out = facts.lower(), dig(facts), []
    bare = lambda w: re.sub(r"['’](?:s|d|ve|ll|m|re|t)$", "", w).lower()
    for s in re.split(r"(?<=[.?!:,])\s+", text):
        for m in re.finditer(r"\b[A-Z][\w'’-]+", s):
            w = bare(m[0])
            if w in low or w.rstrip("s") in low or w in OWN or m[0].lower() in OWN or m.start() < 2 and (w in vocab() or m[0].lower().replace("’", "'") in vocab()): continue
            out.append(m[0])
    return [n for n in dig(text) if n not in have and n not in SMALL] + out


def tidy(t): return re.sub(r"\s+", " ", re.sub(r"[*_\[\]#]", "", str(t))).strip()
def safe(t): return str(t).replace("</", "< /")


def cues(raw, host, panels, sounds, extra=lambda d, a: None):
    """Claude's lines as the studio's lines. Anything that isn't allowed is quietly left out."""
    L = []
    for l in raw:
        if l["who"] == "do":
            d, a = l["do"], str(l["arg"]).strip()
            if d == "beat":
                try: a = str(min(2.2, max(.4, float(a))))
                except ValueError: a = "1"
            elif d == "show":
                if a.split(" ")[0] not in panels: continue
            elif d == "sfx":
                if a not in sounds: continue
            elif d != "hide":
                if not extra(d, a): continue
            L.append(script.cue(d, a)); continue
        t = tidy(l["text"])
        if t: L.append(script.line(host, t, l["mood"], l["look"], l["act"], **({"std": l["std"]} if l.get("std") else {})))
    while L and L[0].get("do") == "hide": L.pop(0)
    if any(l.get("do") == "show" for l in L) and L[-1].get("do") != "hide" and not any(l.get("do") == "hide" for l in L[max(i for i, l in enumerate(L) if l.get("do") == "show"):]): L.append(script.cue("hide"))
    return L


def size(L, host, lo, hi):
    w = len(" ".join(l["text"] for l in L if l["who"] == host).split())
    if not lo * .5 <= w <= hi * 1.6: raise script.Bad(f"it's {w} words, and this should be {lo} to {hi}")
    if any(len(l.get("text", "").split()) > 70 for l in L): raise script.Bad("one of the lines is a speech")


def fresh(mem, seg):
    again = M.repeats(seg, [s["body"] for s in mem.segments()])
    if len(again) > 1 or again and len(again[0].split()) > 14: raise script.Bad(f"it repeats old lines, such as '{again[0][:60]}'")


def check(S, mem, rules, flags, facts, seg, host):
    """The last reader. It hasn't seen the instructions, only the facts and the script."""
    v = ask(S, mem, S["checker_model"], rules, f"<FACTS>\n{safe(facts)}\n</FACTS>\n<SCRIPT>\n" + "\n".join((f"[{l['std']}] " if l.get("std") else "") + l["text"] for l in seg["lines"] if l["who"] == host).replace("</", "< /") + "\n</SCRIPT>", obj(**{f: BOOL for f in flags}, reason=STR), 2000)
    if bad := [k.replace("_", " ") for k in flags if v[k]]: raise script.Bad(f"{', '.join(bad)}: {v['reason'][:200]}")


def past(mem, kind, n=14):
    """What a writer should know about the show so far."""
    p = mem.recall(); b = lambda t, x: f"\n{t}\n" + "\n".join("- " + i for i in x) if x else ""; ex = [s["body"] for s in mem.segments() if s["origin"] in ("pilot", "shelf") and s["kind"] == kind]
    return b("Running jokes that have rested. Use at most one, lightly:", [f"{k}: {v}" for k, v in p["gags"].items()]) + b("What the show remembers:", p["happened"][:8]) + b("Already made, so do something different:", p["recent"][:n]) + ("\n\nOne from the show, for the voice only. Don't reuse its jokes or lines:\n<EXAMPLE>\n" + "\n".join(l.get("text") or f"[{l['do']} {l['arg']}]" for l in random.choice(ex)["lines"]) + "\n</EXAMPLE>" if ex else "")
