"""Reads the docket and the lounge scripts in episodes/. docs/WRITING.md shows how to add to them.

    = The Last Slice | petty
    caption: Two Roommates v. One Pizza Box
    exhibit: Exhibit A | One pizza box | One bite out of it | pizza
    verdict: guilty
    [dry screen] What he says, with how he says it, where he looks and what he does
    * exhibit
    --- verdict
    [grand gavel] Guilty."""
import hashlib, os, re
from . import script
KINDS = {"petty": "Petty Claims", "confess": "Am I Guilty?", "real": "You Be the Jury", "law": "Weird Laws", "brief": "Legal Briefs", "story": "A Tall Tale", "letter": "Letters"}; TRIALS = ("petty", "confess", "real"); REAL = ("real", "law", "brief")
LABEL = {"petty": "FICTION. WRITTEN FOR THE SHOW", "confess": "FICTION. WRITTEN FOR THE SHOW", "letter": "A LETTER WRITTEN FOR THE SHOW", "story": "A TALL TALE. IT NEVER HAPPENED", "real": "A REAL CASE", "law": "A REAL LAW", "brief": "GENERAL EDUCATION. NOT LEGAL ADVICE"}
def line(tok, text, at=""):
    k = {"mood": "plain", "look": "cam", "act": ""}
    for t in tok.split():
        for n, L in (("mood", script.MOODS), ("look", script.LOOKS), ("act", script.ACTS)):
            if t in L: k[n] = t; break
        else: raise script.Bad(f"{at}: '{t}' isn't a mood, a look or an action")
    return script.line("grudge", text.strip(), k["mood"], k["look"], k["act"])


def parse(text, where):
    out, it, part = [], None, "open"
    for no, raw in enumerate(text.splitlines(), 1):
        s = raw.strip(); at = f"{where}, line {no}"
        if not s or s[0] == "#": continue
        if m := re.fullmatch(r"= (.+?) \| (\w+)", s):
            if m[2] not in KINDS: raise script.Bad(f"{at}: unknown kind '{m[2]}'")
            it = {"title": m[1], "kind": m[2], "open": [], "after": [], "source": []}; part = "open"; out.append(it)
        elif it is None: raise script.Bad(f"{at}: start with '= Title | kind'")
        elif s == "--- verdict": part = "after"
        elif m := re.fullmatch(r"\[([a-z ]*)\] (.+)", s): it[part].append(line(m[1], m[2], at))
        elif m := re.fullmatch(r"\* (\w+)\s*(.*)", s): it[part].append(script.cue("show", "e") if m[1] == "exhibit" else script.cue(m[1], m[2]))
        elif m := re.fullmatch(r"(\w+): (.+)", s):
            if m[1] == "source": n, _, u = m[2].partition(" | "); it["source"].append({"name": n.strip(), "url": u.strip()})
            elif m[1] == "exhibit":
                r = [x.strip() for x in m[2].split(" | ")]
                if len(r) != 4: raise script.Bad(f"{at}: an exhibit has four parts: label | big words | small words | picture")
                it["exhibit"] = dict(zip(("label", "big", "sub", "icon"), r))
            else: it[m[1]] = m[2].strip()
        else: raise script.Bad(f"{at}: can't read '{s[:50]}'")
    for i in out: check(i, where)
    return out


def check(i, where):
    no = lambda m: (_ for _ in ()).throw(script.Bad(f"{where}, '{i['title']}': {m}"))
    if i["kind"] in TRIALS:
        for k in ("caption", "guilty", "innocent", "verdict", "sentence", "exhibit"): i.get(k) or no(f"it needs a '{k}' line")
        if i["verdict"] not in ("guilty", "innocent", "split"): no("the verdict is guilty, innocent or split")
        if not i["open"] or not i["after"]: no("it needs a case and a verdict")
        if i["kind"] == "real" and not i.get("ask"): no("a real case has to say what each vote means")
        for k in ("guilty", "innocent"): len(i[k]) < 34 or no(f"the {k} label is too long for the board")
        (i["open"] + i["after"]).count(script.cue("show", "e")) or no("the exhibit is never shown")
    if i["kind"] in REAL and not (i["source"] and all(s["url"].startswith("https://") for s in i["source"])): no("anything real needs a source with a web address")
    if len(" ".join(l.get("text", "") for l in i["open"]).split()) < 24: no("it's too short")
    i["id"] = f"{i['kind']}-" + hashlib.sha1((i["title"] + "|" + "|".join(l.get("text", "") for l in i["open"] + i["after"])).encode()).hexdigest()[:10]


def load(folder):
    """Everything on the docket, and a list of what couldn't be read."""
    out, bad = [], []
    for sub in ("docket", "lounge", "mine"):
        d = os.path.join(folder, sub)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if not f.endswith(".txt"): continue
            try:
                with open(os.path.join(d, f), encoding="utf-8-sig") as h: out += [{**i, "origin": "mine" if sub == "mine" else "shelf"} for i in parse(h.read(), f)]
            except (script.Bad, OSError, UnicodeDecodeError) as e: bad.append(str(e))
    n = {}
    for i in out: n[i["kind"]] = n.get(i["kind"], 0) + 1; i["no"] = {"petty": "PC", "confess": "CF"}.get(i["kind"], "") + (f"-{n[i['kind']]:02d}" if i["kind"] in ("petty", "confess") else "")
    return out, bad
