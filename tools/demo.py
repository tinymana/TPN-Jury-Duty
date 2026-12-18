"""Makes the sample half hour that plays when the studio page is opened without the show running, such as on the website.
   python tools/demo.py"""
import json, os, random, shutil, sys, tempfile
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, ROOT); H = tempfile.mkdtemp(); os.environ.update(SHOW_SILENT="1", SHOW_HOME=H, SHOW_DEMO="1"); random.seed(11)
from show import engine as E, program as PR
E.setup(PR); hasattr(PR, "demo") and PR.demo(E); E.P.stock() if hasattr(E.P, "stock") else 0; E.deal(); L = []
for q in E.QUEUE:
    g = E.give(q); g.pop("air"); [l.pop("voice", None) for l in g["lines"]]; L.append(g)
if hasattr(PR, "web_panels"): PR.web_panels(L)
os.makedirs(os.path.join(ROOT, "studio", "demo"), exist_ok=True)
with open(os.path.join(ROOT, "studio", "demo", "show.json"), "w", encoding="utf-8") as f: json.dump({"segments": L, "ticker": getattr(E.P, "ticker", lambda: {"groups": []})()}, f, ensure_ascii=False, separators=(",", ":"))
print(len(L), "parts,", round(sum(E.length(q["seg"]) for q in E.QUEUE) / 60, 1), "minutes"); E.mem.db.close(); shutil.rmtree(H, ignore_errors=True)
words = lambda L: [l["text"] for l in L if l.get("text")]
with open(os.path.join(ROOT, "site", "cases.json"), "w", encoding="utf-8") as f:
    json.dump({"cases": [{"title": i["title"], "caption": i["caption"], "no": i["no"], "open": words(i["open"]), "guilty": i["guilty"], "innocent": i["innocent"], "verdict": i["verdict"], "after": words(i["after"]), "sentence": i["sentence"]} for i in E.P.items if i["kind"] in ("petty", "confess")],
               "real": [{"title": i["title"], "kind": "myth" if "label" in i else i["kind"], "source": i["source"]} for i in E.P.items if i["kind"] in ("real", "law", "brief")]}, f, ensure_ascii=False, separators=(",", ":"))
