"""Run with: npm test. Costs nothing and needs no connection."""
import base64, collections, http.server, json, os, re, sys, tempfile, threading, time, unittest, wave
os.environ.update(SHOW_SILENT="1", SHOW_HOME=tempfile.mkdtemp(), TPN_NO_SHARED_KEYS="1"); [os.environ.pop(k, None) for k in ("SHOW_DEMO", "ELEVENLABS_API_KEY", "ANTHROPIC_API_KEY")]; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from show import court as C, docket, engine as E, lines as B, program as PR, script, viewers, voice, writer as W


class Show(unittest.TestCase):
    @classmethod
    def setUpClass(c): E.setup(PR); c.P = E.P; c.K = c.P.court
    def setUp(s): s.T = [1.8e9]; s.K.clock = lambda: s.T[0]; s.K.now = s.K.live = None; s.K.notes = []; s.K.seen = {}; s.K.heard = 0; [s.P.mem.do("DELETE FROM " + t) for t in ("votes", "trials", "cases")]; E.QUEUE.clear(); E.NOW.update(air=None, seg=None); s.P.busy = False; s.P.ended = 0.; W.SEND[0] = None
    def seg(s, kind): return next(r["body"] for r in s.P.mem.segments() if r["kind"] == kind)
    def hold(s, seg, votes):
        s.K.begin("t1", seg); s.K.moment("vote"); [s.K.hear(f"u{i}", "V", v, s.T[0] + 1) for i, v in enumerate(votes)]; s.K.moment("close")

    # ---- the scripts
    def test_every_script_loads(s): L, bad = docket.load(os.path.join(E.ROOT, "episodes")); s.assertEqual(bad, []); s.assertGreater(len(L), 55)
    def test_every_bank_line_reads(s): s.assertGreater(len(s.P.spare()["lines"]), 100)
    def test_the_real_ones_have_sources_and_the_rest_say_theyre_written(s):
        for i in s.P.items:
            if i["kind"] in docket.REAL: s.assertTrue(i["source"], i["title"])
            else: s.assertRegex(docket.LABEL[i["kind"]], "FICTION|WRITTEN|NEVER HAPPENED")
    def test_every_part_carries_its_label(s):
        for r in s.P.mem.segments(): s.assertIn(r["body"]["label"], (docket.LABEL[r["kind"]], "A LEGAL MYTH, CHECKED"))
    def test_the_opening_line_is_exact(s): E.deal(); s.assertEqual(E.QUEUE[0]["seg"]["lines"][0]["text"], "All rise! The honorable Judge Grudge is presiding. Unfortunately, so are the rest of you.")
    def test_no_dashes_or_semicolons_in_what_he_says(s):
        for r in s.P.mem.segments():
            for l in E.all_lines(r["body"]): s.assertNotRegex(l.get("text", ""), "[—–;]")
    def test_every_icon_exists(s):
        have = __import__("pathlib").Path(E.ROOT, "studio", "src", "icons.js").read_text()
        for i in s.P.items:
            if i.get("exhibit"): s.assertIn(f'"{i["exhibit"]["icon"]}":', have, i["title"])

    # ---- the hour
    def test_an_hour_mixes_both_rooms_and_says_the_disclaimer(s):
        E.deal(); G = [q["seg"] for q in E.QUEUE]; s.assertEqual({g.get("set") for g in G if g["kind"] != "bumper"}, {"court", "lounge"}); T = " ".join(l.get("text", "") for g in G for l in g["lines"]); s.assertTrue(any(x in T for x in [m for t in PR.walk(B.DISCLAIM) for m in [PR.L_(t)["text"]]]))
    def test_three_days_with_nobody_in_the_chat(s):
        seen = collections.Counter(); gaps = []
        for _ in range(140):
            E.deal(); s.assertGreater(len(E.QUEUE), 5); ids = [q["seg"]["id"] for q in E.QUEUE if q["seg"]["kind"] in s.P.FEATURES]; s.assertEqual(len(ids), len(set(ids)))
            for q in list(E.QUEUE): s.P.mem.aired(q["seg"]); seen[q["seg"]["id"]] += 1
            E.QUEUE.clear()
        n = [seen[r["id"]] for r in s.P.mem.segments()]; s.assertGreater(min(n), 0)
    def test_a_trial_has_one_vote_and_the_verdict_ready(s):
        for k in docket.TRIALS: g = s.seg(k); d = [l.get("do") for l in g["lines"]]; s.assertEqual((d.count("vote"), d.count("close")), (1, 1)); s.assertTrue(g["after"])

    # ---- the vote
    def test_votes(s):
        s.hold(s.seg("petty"), ["!guilty", "guilty!", "!innocent", "not guilty", "Innocent.", "he's guilty I think", "hello"]); s.assertEqual(s.K.lock(), (2, 3, "innocent"))
    def test_one_vote_each_and_you_can_change_your_mind(s): s.K.begin("t", s.seg("petty")); s.K.moment("vote"); [s.K.hear("a", "A", t, s.T[0] + i) for i, t in enumerate(("!guilty", "!guilty", "!innocent"))]; s.assertEqual(s.K.lock()[:2], (0, 1))
    def test_no_votes_before_it_opens_or_after_it_locks(s): s.K.begin("t", s.seg("petty")); s.K.hear("a", "A", "!guilty", s.T[0]); s.K.moment("vote"); s.K.lock(); s.K.hear("b", "B", "!guilty", s.T[0] + 1); s.assertEqual(s.K.lock(), (0, 0, "nobody"))
    def test_he_overrules_them_and_says_so(s):
        i = next(i for i in s.P.items if i["kind"] == "petty" and i["verdict"] == "guilty"); g = next(r["body"] for r in s.P.mem.segments() if r["id"] == i["id"]); s.hold(g, ["!innocent"] * 3); v = s.P.verdict(i, "t1"); s.assertIn("over", [l.get("do") for l in v["lines"]]); s.assertEqual(v["tally"]["i"], 3); s.assertEqual(s.P.mem.q("SELECT overruled FROM trials")[0]["overruled"], 1)
        s.P.mem.do("DELETE FROM votes"); s.hold(g, ["!guilty"]); s.assertNotIn("over", [l.get("do") for l in s.P.verdict(i, "t1")["lines"]])
    def test_he_never_overrules_a_real_court(s):
        for i in [i for i in s.P.items if i["kind"] == "real"]: s.hold(next(r["body"] for r in s.P.mem.segments() if r["id"] == i["id"]), ["!guilty" if i["verdict"] == "innocent" else "!innocent"]); s.assertNotIn("over", [l.get("do") for l in s.P.verdict(i, "t1")["lines"]]); s.P.mem.do("DELETE FROM votes")

    # ---- cases
    def test_filing_and_the_line(s):
        s.K.hear("a", "Maria", "!case My roommate eats ice cream out of the tub and puts it back", s.T[0]); s.K.hear("b", "Bo", "!case My brother borrows my car and returns it with no gas at all", s.T[0] + 1); s.K.hear("b", "Bo", "!queue", s.T[0] + 2); s.assertEqual(s.K.notes[-1]["text"], "You're number 2 in line")
    def test_names_and_places_come_out(s):
        for t, gone in (("My roommate Kevin Parker eats my food at home", ("Kevin", "Parker")), ("My boss Mr. Davis stole my lunch. He works in Toledo", ("Davis", "Toledo")), ("Tell @jenny_k to stop humming in class please", ("jenny",)), ("Everybody says Samantha started it at the party", ("Samantha",))): [s.assertNotIn(g, C.scrub(t)) for g in gone]
    def test_ordinary_words_stay(s): s.assertEqual(C.scrub("The dog ate my Oreos. Is he guilty?"), "The dog ate my Oreos. Is he guilty?")
    def test_serious_things_are_turned_away_kindly(s):
        for t in ("My husband hit me last night and I want him guilty", "We are fighting over custody of our son right now", "My landlord is trying to evict me from my apartment"): s.assertIn(s.K.file("x" + t[:9], "Al", t)[0], ("grave", "help")); s.assertEqual(s.K.line_(), [])
    def test_links_and_slurs_never_get_in(s): s.assertEqual(s.K.file("x", "Al", "My friend won't stop sending me http://spam.example all day long")[0], "reject")
    def test_one_at_a_time(s): s.K.hear("a", "M", "!case My roommate eats ice cream out of the tub", s.T[0]); s.K.hear("a", "M", "!case My other roommate never washes the dishes", s.T[0]); s.assertEqual(len(s.K.line_()), 1)
    def test_only_the_person_who_filed_can_answer(s):
        s.K.live = {"n": 1, "who": "a", "asking": s.T[0], "name": "M"}; s.K.hear("b", "B", "!reply me me me", s.T[0] + 1); s.assertIsNone(s.K.reply); s.K.hear("a", "M", "!reply he did it twice", s.T[0] + 2); s.assertEqual(s.K.reply, "he did it twice")

    # ---- a live hearing from end to end
    def hearing(s):
        E.NOW.update(air="x", seg=s.seg("law")); E.PULSE.update(at=time.time()) if hasattr(E, "PULSE") else 0; on = E.on_air; E.on_air = lambda: True; out = []
        def air():
            q = E.QUEUE.pop(0); E.NOW.update(air=q["air"], at=time.time(), seg=q["seg"]); s.P.aired(q["seg"]); out.append(q["seg"]); return q["seg"]
        def wait(f):
            for _ in range(200):
                if f(): return
                time.sleep(.02)
            s.fail("it never came")
        try:
            s.K.hear("a", "Maria", "!case My roommate eats ice cream out of the tub and puts it back", s.T[0]); s.P.tend(); wait(lambda: E.QUEUE); g = air(); s.assertEqual(g["kind"], "hearing"); s.P.moment(g, "ask"); s.K.hear("a", "Maria", "!reply it was mine, I bought it", s.T[0] + 5); wait(lambda: not s.P.busy); s.P.tend(); wait(lambda: E.QUEUE); g = air()
            if g["kind"] == "cross": wait(lambda: not s.P.busy); s.P.moment(g, "ask"); s.P.moment(g, "rest"); s.P.tend(); wait(lambda: E.QUEUE); g = air()
            s.assertEqual(g["kind"], "jury"); s.P.moment(g, "vote"); s.K.hear("b", "B", "!guilty", s.T[0] + 6); s.P.moment(g, "close"); wait(lambda: any(q["seg"]["kind"] == "verdict" for q in E.QUEUE)); g = air(); s.assertEqual(g["kind"], "verdict"); s.assertIsNone(s.K.live); s.assertEqual(s.P.mem.q("SELECT status FROM cases")[0]["status"], "heard"); return out
        finally: E.on_air = on
    def test_without_a_key(s): o = s.hearing(); s.assertTrue(any("Maria" in l.get("text", "") for l in o[0]["lines"])); s.assertTrue(all(g["label"].startswith("A REAL VIEWER") for g in o))
    def test_the_verdict_matches_what_he_said(s):
        for t in B.PLAIN.values():
            for v, sets in t.items():
                for x in sets: s.assertIn(v, " ".join(x).lower())
    def test_claude_turns_a_case_down(s):
        s.P.ai = lambda *a, **k: {"ok": False, "reason": "it names somebody", "title": "", "caption": "", "summary": "", "guilty": "", "innocent": "", "lines": [], "question": ""}; s.P.smart = lambda: True; on = E.on_air; E.on_air = lambda: True
        try: E.NOW.update(air="x", seg=s.seg("law")); s.K.hear("a", "M", "!case My roommate eats ice cream out of the tub", s.T[0]); s.P.tend(); time.sleep(.2); s.assertEqual(E.QUEUE, []); s.assertIsNone(s.K.live); s.assertEqual(s.P.mem.q("SELECT status FROM cases")[0]["status"], "rejected")
        finally: del s.P.ai, s.P.smart; E.on_air = on
    def test_nothing_rude_gets_through_from_claude(s):
        with s.assertRaises(script.Bad): s.P.vet([{"text": "Go and see http://x.example", "mood": "dry", "act": "none"}])


class Voice(unittest.TestCase):
    """ElevenLabs, with a pretend one on this computer."""
    def setUp(s):
        s.code = [200]; t = s
        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(h):
                b = json.loads(h.rfile.read(int(h.headers["content-length"]))); t.got = (h.path, h.headers["xi-api-key"], b)
                if t.code[0] != 200: h.send_response(t.code[0]); h.end_headers(); return
                n = len(b["text"]); d = json.dumps({"audio_base64": base64.b64encode(b"\x00\x10\x00\xf0" * 12000).decode(), "alignment": {"characters": list(b["text"]), "character_start_times_seconds": [i / n for i in range(n)], "character_end_times_seconds": [(i + 1) / n for i in range(n)]}}).encode(); h.send_response(200); h.end_headers(); h.wfile.write(d)
            def log_message(*a): pass
        s.srv = http.server.HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.srv.serve_forever, daemon=True).start(); os.environ.update(SHOW_ELEVEN=f"http://127.0.0.1:{s.srv.server_port}/", ELEVENLABS_API_KEY="pretend"); voice.setup({"voice": "auto", "eleven_voice": "judge", "eleven_model": "m", "eleven_live_model": "f", "eleven_chars_per_month": 1000}); os.makedirs(voice.DIR, exist_ok=True)
    def tearDown(s): s.srv.shutdown(); s.srv.server_close(); os.environ.pop("ELEVENLABS_API_KEY"); os.environ.pop("SHOW_ELEVEN"); voice.setup({}); voice.USED.update(month="", chars=0)
    L = {"who": "grudge", "mood": "grand", "say": "Bob! Pay up."}
    def test_a_line_and_where_his_lips_meet(s):
        n = voice.name(s.L); voice.speak(s.L["say"], "grand", voice.path(n)); s.assertEqual(voice.length(n), 1.0); s.assertEqual(s.got[0], "/judge/with-timestamps?output_format=pcm_24000"); s.assertGreaterEqual(len(voice.shut(n)), 5); s.assertEqual(voice.best(s.L), n); s.assertEqual(voice.USED["chars"], len(s.L["say"]))
    def test_a_refusal_isnt_tried_again(s):
        s.code[0] = 401
        with s.assertRaises(PermissionError): voice.speak("No.", "dry", voice.path("x"))
    def test_it_falls_back_to_the_recording_made_here(s):
        l = {**s.L, "say": "Something else."}; h = voice.name(l, True)
        with wave.open(voice.path(h), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\0\0" * 2400)
        s.assertEqual(voice.best(l), h)
    def test_the_monthly_cap(s): voice.left(); voice.USED["chars"] = 1001; s.assertLess(voice.left(), 0)


if __name__ == "__main__": unittest.main()
