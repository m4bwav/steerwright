import contextlib
import io
import json
import os
import subprocess
import urllib.parse
import sys
import tempfile
import unittest
import unittest.mock
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "steerwright" / "scripts"))
import sw  # noqa: E402


def item(i, created_days_ago, done_days_ago=None):
    now = datetime.now()
    return {"id": str(i), "title": f"t{i}", "lane": "x", "created": now - timedelta(days=created_days_ago),
            "started": None, "done": now - timedelta(days=done_days_ago) if done_days_ago is not None else None,
            "state": "done" if done_days_ago is not None else "todo"}


class Flow(unittest.TestCase):
    def test_counts(self):
        f = sw.flow([item(1, 30, 10), item(2, 20, 3), item(3, 5), item(4, 50, 40)])
        self.assertEqual(f["done"], 3)
        self.assertEqual(f["remaining"], 1)
        self.assertEqual(f["cycle"]["n"], 3)
        self.assertEqual(len(f["weeks"]), 12)

    def test_monte_carlo(self):
        self.assertEqual(sw.monte_carlo([1, 2], 0)["remaining"], 0)
        self.assertIn("no throughput", sw.monte_carlo([0, 0], 5)["note"])
        mc = sw.monte_carlo([2, 2, 2], 6, seed=1)
        self.assertNotIn("note", {k for k in mc if mc.get(k) == "no throughput"})


class Health(unittest.TestCase):
    def test_bands(self):
        p = {"status": "active"}
        self.assertEqual(sw.health(p, {"idle_days": None})[0], "red")
        self.assertEqual(sw.health(p, {"idle_days": 2})[0], "green")
        self.assertEqual(sw.health(p, {"idle_days": 14})[0], "amber")
        self.assertEqual(sw.health(p, {"idle_days": 40})[0], "red")
        self.assertEqual(sw.health({"status": "tabled", "revisit": "2000-01-01"}, {})[0], "wake")


class Grouping(unittest.TestCase):
    def test_plugins_fold(self):
        with tempfile.TemporaryDirectory() as d:
            a, b, c = Path(d, "a"), Path(d, "b"), Path(d, "c")
            (a / ".claude-plugin").mkdir(parents=True)
            (b / "skills" / "x").mkdir(parents=True)
            (b / "skills" / "x" / "SKILL.md").write_text("x")
            c.mkdir()
            props = [{"name": n, "path": str(p), "kind": "other", "sources": {"handoff": [n]}, "last": "2026-11-0" + str(i + 1)}
                     for i, (n, p) in enumerate((("a", a), ("b", b), ("c", c)))]
            out = sw.group_proposals(props)
            self.assertEqual(sorted(o["name"] for o in out), ["Plugins", "c"])
            g = next(o for o in out if o["name"] == "Plugins")
            self.assertEqual(len(g["paths"]), 2)
            self.assertEqual(g["last"], "2026-11-02")


class Registry(unittest.TestCase):
    def test_defaults_and_merge(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["STEERWRIGHT_HOME"] = d
            try:
                data = sw.load()
                self.assertEqual((data["wip_limit"], data["stall_weeks"]), (8, 8))
                data["projects"]["x"] = sw.new_project("x", [d + "/x"])
                data["projects"]["y"] = sw.new_project("y", [d + "/y"])
                sw.save(data)
                sw.main(["merge", "y", "--into", "x"])
                data = sw.load()
                self.assertEqual(list(data["projects"]), ["x"])
                self.assertEqual(len(data["projects"]["x"]["paths"]), 2)
            finally:
                del os.environ["STEERWRIGHT_HOME"]


class Env:
    """Scratch steerwright and sibling homes; TEMP pointed away so is_temp does not hide the fixtures."""
    def __enter__(self):
        self.td = tempfile.TemporaryDirectory()
        self.d = Path(self.td.name)
        self.old = {k: os.environ.get(k) for k in ("STEERWRIGHT_HOME", "ASKWRIGHT_HOME", "CHAINWRIGHT_HOME", "GRINDWRIGHT_HOME", "TEMP", "TMPDIR")}
        for k, sub in (("STEERWRIGHT_HOME", "steer"), ("ASKWRIGHT_HOME", "ask"), ("CHAINWRIGHT_HOME", "chain"), ("GRINDWRIGHT_HOME", "grind")):
            os.environ[k] = str(self.d / sub)
        os.environ["TEMP"] = os.environ["TMPDIR"] = str(self.d / "nowhere")
        sw._CACHE.clear()
        return self.d

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        sw._CACHE.clear()
        self.td.cleanup()


def write(path, text):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8")


def quiet(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sw.main(argv)
    return buf.getvalue()


class Commands(unittest.TestCase):
    def test_rename_keeps_alias(self):
        with Env() as d:
            data = sw.load()
            data["projects"]["little-town"] = sw.new_project("Little Town", [str(d / "town")])
            sw.save(data)
            quiet(["rename", "Little Town", "Deck Builder"])
            data = sw.load()
            self.assertEqual(list(data["projects"]), ["deck-builder"])
            p = data["projects"]["deck-builder"]
            self.assertIn("Little Town", p["sources"]["askwright"])
            self.assertEqual(p["history"][-1]["event"], "renamed")

    def test_park_lot_page(self):
        with Env() as d:
            data = sw.load()
            data["projects"]["crash"] = sw.new_project("Harbour Film", [str(d / "c")], "film")
            sw.save(data)
            quiet(["park", "Harbour Film", "--lot", "Video projects", "--note", "best cut h"])
            data = sw.load()
            self.assertEqual(data["projects"]["crash"]["status"], "parked")
            self.assertNotIn("Harbour Film", sw.main_page(data))
            html = sw.parking_page(data)
            self.assertIn("Video projects (1)", html)
            self.assertIn("best cut h", html)

    def test_review_then_apply(self):
        with Env() as d:
            proj = d / "proj"
            write(proj / "ai-docs" / "log.md", "# log\n\n## " + datetime.now().strftime("%Y-%m-%d") + "\n- x\n")
            data = sw.load()
            data["projects"]["proj"] = sw.new_project("proj", [str(proj)])
            data["projects"]["other"] = sw.new_project("other", [str(d / "other")])
            sw.save(data)
            quiet(["review", "proj", "--no-serve"])
            sets = list((d / "steer" / "reviews").glob("steer-proj-*"))
            self.assertEqual(len(sets), 1)
            q = sw.read_json(sets[0] / "questions.json")
            self.assertEqual([x["id"] for x in q["questions"]], ["decision", "next", "wake", "postmortem"])
            quiet(["apply-review"])  # unanswered: nothing happens
            self.assertEqual(sw.load()["projects"]["proj"]["status"], "active")
            sw.write_json(sets[0] / "answers.json", {"answers": {
                "decision": {"choice": "table", "state": "answered", "note": ""},
                "wake": {"text": "2027-01-15; when the demo ships", "state": "answered"}}})
            quiet(["apply-review", "proj"])
            p = sw.load()["projects"]["proj"]
            self.assertEqual((p["status"], p["revisit"], p["wake"]), ("tabled", "2027-01-15", "when the demo ships"))
            self.assertTrue((sets[0] / "applied.json").exists())
            quiet(["activate", "proj"])
            quiet(["apply-review"])  # already applied: no change
            self.assertEqual(sw.load()["projects"]["proj"]["status"], "active")

    def test_keep_sets_next_actions(self):
        with Env() as d:
            data = sw.load()
            data["projects"]["k"] = sw.new_project("k", [str(d / "k")])
            sw.save(data)
            s = d / "steer" / "reviews" / "steer-k-2026-11-09"
            sw.write_json(s / "questions.json", {"questions": []})
            sw.write_json(s / "answers.json", {"answers": {"decision": {"choice": "keep", "state": "answered"},
                                                            "next": {"text": "a; b\nc; d", "state": "answered"}}})
            quiet(["apply-review"])
            p = sw.load()["projects"]["k"]
            self.assertEqual(p["next_actions"], ["a", "b", "c"])
            self.assertEqual(sw.next_actions({"items": [], "asks_open": 0, "prompts": []}, 3, p), ["a", "b", "c"])

    def test_review_looks_back_at_what_was_agreed(self):
        item = lambda t, s, done=None: {"title": t, "state": s, "done": done, "created": None}
        then, later, before = datetime(2026, 12, 20), datetime(2026, 12, 20, 9), datetime(2026, 12, 1)
        g = {"items": [item("Paint the door", "done", later), item("Sand it", "doing"), item("Oil the hinge", "done", before),
                       item("Hang a lamp", "dropped"), item("call", "done", later), item("Buy wood", "done", later), item("Buy wood", "todo"),
                       item(None, "todo")],
             "asks_open": 2, "prompts": []}
        acts = ["paint the DOOR.", "Sand it", "Oil the hinge", "s004: Hang a lamp", "call the printer", "buy wood",
                "Answer 5 open askwright question(s)", "!"]
        p = {"next_actions": acts, "agreed": then.date().isoformat()}
        self.assertEqual([s for _, s in sw.agreed_actions(g, p)], ["done", "open", "unknown", "dropped", "unknown", "open", "unknown"])
        self.assertEqual(sw.next_actions(g, 9, p), ["Answer 2 open askwright question(s)", "Sand it", "Oil the hinge", "call the printer", "buy wood", "!"])
        text = sw.agreed_doc(g, p)[0]["text"]
        self.assertIn("Agreed last time (2026-12-20), 1 of 7 known to be done:\n- done: paint the DOOR.\n- open: Sand it\n- done or not? no item", text)
        for act, title, want in (("Paint the door frame", "Paint the door", "unknown"), ("Write the intro and record the voice", "Write the intro", "unknown"),
                                 ("Don't ship the beta yet", "ship the beta", "unknown"), ("Fix the login bug (s004)", "Fix the login bug", "done"),
                                 ("#12 Fix the login bug", "Fix the login bug", "done"), ("C++ port", "C port", "unknown"), ("cafe\u0301 menu", "caf\u00e9 menu", "done"),
                                 ("\u0915\u093f", "\u0915\u093e", "unknown"), ("Stra\u00dfe", "STRASSE", "done")):
            self.assertEqual(sw.agreed_actions({"items": [item(title, "done", later)]}, {"next_actions": [act]}), [(act, want)])
        self.assertEqual(sw.agreed_actions({"items": [item("Paint the door", "doing")]}, {"next_actions": "Paint the door frame"}), [("Paint the door frame", "open")])
        del p["agreed"]  # a registry from before 0.14.0
        self.assertEqual(sw.agreed_actions(g, p)[2][1], "done")
        for none in ({}, {"next_actions": None}, {"next_actions": []}, {"next_actions": 5}):
            self.assertEqual((sw.agreed_doc(g, none), sw.agreed_actions(g, none)), ([], []))

    def test_askwright_takes_the_review_page(self):
        ask = sw.ask_script()  # the real one, before Env hides it
        with Env() as d:
            quiet(["add", "k", "--path", str(d / "k")])
            quiet(["review", "k", "--no-serve"])
            s = d / "steer" / "reviews" / f"steer-k-{sw.today().isoformat()}"
            for q in sw.read_json(s / "questions.json")["questions"]:
                self.assertIn("weekly review of k, a project that is active", q["background"])
            if ask:
                r = subprocess.run([sys.executable, str(ask), "lint", str(s)], capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(r.returncode, 0, r.stdout)

    def test_done_action_leaves_the_next_review(self):
        with Env() as d:
            quiet(["add", "k", "--path", str(d / "k")])
            quiet(["item", "k", "add", "Write the intro"])
            quiet(["item", "k", "add", "Record the voice"])
            s = d / "steer" / "reviews" / "steer-k-2026-11-09"
            sw.write_json(s / "questions.json", {"questions": []})
            sw.write_json(s / "answers.json", {"answers": {"decision": {"choice": "keep", "state": "answered"},
                                                            "next": {"text": "Write the intro; Record the voice", "state": "answered"}}})
            quiet(["apply-review"])
            self.assertEqual(sw.load()["projects"]["k"]["agreed"], sw.today().isoformat())
            quiet(["item", "k", "done", "Write the intro"])
            quiet(["review", "k", "--no-serve"])
            q = sw.read_json(d / "steer" / "reviews" / f"steer-k-{sw.today().isoformat()}" / "questions.json")["questions"]
            self.assertIn("1 of 2 known to be done:\n- done: Write the intro\n- open: Record the voice", json.dumps(q[0]["one_pager"]).replace("\\n", "\n"))
            self.assertEqual(q[1]["guess"]["text"], "Record the voice")

    def test_apply_review_marks_set_consumed_in_askwright(self):
        with Env() as d:
            data = sw.load()
            data["projects"]["c"] = sw.new_project("c", [str(d / "c")])
            sw.save(data)
            s = d / "steer" / "reviews" / "steer-c-2026-11-09"
            sw.write_json(s / "questions.json", {"questions": []})
            sw.write_json(s / "answers.json", {"answers": {"decision": {"choice": "keep", "state": "answered"}}})
            log = d / "consumed.txt"
            fake = d / "ask.py"
            fake.write_text("import sys\nopen(%r, 'a').write(' '.join(sys.argv[1:]))\n" % str(log), encoding="utf-8")
            orig = sw.ask_script
            sw.ask_script = lambda: str(fake)
            try:
                quiet(["apply-review"])
            finally:
                sw.ask_script = orig
            text = log.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("consume " + str(s)))
            self.assertIn("apply-review: keep", text)

    def test_table_without_date_is_indefinite(self):
        with Env() as d:
            data = sw.load()
            data["projects"]["t"] = sw.new_project("t", [str(d / "t")])
            data["projects"]["u"] = sw.new_project("u", [str(d / "u")])
            sw.save(data)
            s = d / "steer" / "reviews" / "steer-t-2026-11-09"
            sw.write_json(s / "questions.json", {"questions": []})
            sw.write_json(s / "answers.json", {"answers": {"decision": {"choice": "table", "state": "answered"},
                                                            "wake": {"text": "when I decide", "state": "answered"}}})
            quiet(["apply-review"])
            quiet(["table", "u"])
            data = sw.load()
            for k in ("t", "u"):
                p = data["projects"][k]
                self.assertEqual((p["status"], p["revisit"]), ("tabled", None))
                self.assertEqual(sw.health(p, {"idle_days": 400}), ("tabled", "parked indefinitely"))
            self.assertEqual(data["projects"]["t"]["wake"], "when I decide")

    def test_main_page_hides_inactive_and_has_favicon(self):
        with Env() as d:
            data = sw.load()
            data["projects"]["live"] = sw.new_project("Live one", [str(d / "a")])
            data["projects"]["gone"] = sw.new_project("Gone one", [str(d / "b")])
            data["projects"]["gone"]["status"] = "done"
            sw.save(data)
            html_ = sw.main_page(sw.load())
            self.assertIn("favicon.svg", html_)
            self.assertIn("Live one", html_)
            self.assertIn("1 tabled, done or abandoned (hidden)", html_)
            self.assertNotIn("<td>done<", html_)
            self.assertIn("<td>done<", sw.main_page(sw.load(), show_all=True))

    def test_traffic_setting_and_route(self):
        with Env() as d:
            f = d / "rt" / "data" / "dashboard.html"
            write(f, "<html><body><h1>traffic</h1></body></html>")
            quiet(["traffic", str(d / "rt")])
            self.assertEqual(sw.traffic_file(), f)
            self.assertIn("/traffic", sw.sibling_links())
            quiet(["traffic", "--off"])
            self.assertIsNone(sw.traffic_file())

    def test_milestone_and_risk(self):
        with Env() as d:
            data = sw.load()
            data["projects"]["m"] = sw.new_project("m", [str(d / "m")])
            sw.save(data)
            quiet(["milestone", "m", "add", "Vertical slice", "--date", "2026-12-01"])
            quiet(["milestone", "m", "done", "m1"])
            quiet(["risk", "m", "add", "GPU busy", "--likelihood", "high", "--impact", "low"])
            p = sw.load()["projects"]["m"]
            self.assertEqual(p["milestones"][0]["state"], "done")
            self.assertEqual(p["risks"][0]["likelihood"], "high")
            page = sw.project_page("m", p)
            self.assertIn("Vertical slice", page)
            self.assertIn("GPU busy", page)


class Discover(unittest.TestCase):
    def test_askwright_and_handoff_sources(self):
        with Env() as d:
            today = datetime.now().strftime("%Y-%m-%d")
            game, film = d / "work" / "game", d / "work" / "film"
            write(game / "ai-docs" / "HANDOFF.md", "x")
            write(game / "ai-docs" / "log.md", f"## {today}\n- did\n")
            write(film / "ai-docs" / "HANDOFF.md", "x")
            write(film / "ai-docs" / "log.md", "## 2001-01-01\n- old\n")
            os.utime(film / "ai-docs" / "HANDOFF.md", (978307200, 978307200))  # HANDOFF mtime counts as activity
            sw.write_json(d / "ask" / "projects" / "g.json", {"name": "Game One", "dirs": [str(game)]})
            props = json.loads(quiet(["discover", "--root", str(d / "work"), "--no-group"]))["proposals"]
            self.assertEqual([p["name"] for p in props], ["Game One"])  # film is older than --since 30
            self.assertEqual(set(props[0]["sources"]), {"askwright", "handoff"})
            quiet(["discover", "--root", str(d / "work"), "--no-group", "--since", "100000", "--apply"])
            self.assertEqual(sorted(sw.load()["projects"]), ["film", "game-one"])

    def test_links_to_askwright_and_grind_pages_and_who_is_running(self):
        with Env() as d:
            game = d / "work" / "game"
            write(game / "ai-docs" / "grind" / "profile.json", "{}")
            sw.write_json(d / "ask" / "projects" / "game-one.json", {"name": "Game One", "dirs": [str(game)]})
            p = {"name": "game", "paths": [str(game / "sub")]}
            self.assertEqual(sw.askwright_project(p)[0], "game-one")  # slug from the file name
            self.assertEqual(sw.askwright_page_links(p), "")  # hub not running: no dead link
            port = 47999
            sw.write_json(d / "ask" / "dashboard" / "server.json", {"url": f"http://127.0.0.1:{port}/?t=x", "port": port})
            with unittest.mock.patch.object(sw, "port_open", return_value=True):
                links = sw.askwright_page_links(p)
            self.assertIn(f"http://127.0.0.1:{port}/projects/game-one", links)
            self.assertIn("/grind/game-one/", links)
            with unittest.mock.patch.object(sw, "ask_script", return_value=None):
                self.assertIn("Do not assume nobody is", sw.who_is_running(p))


class OneServer(unittest.TestCase):
    """0.5.0: pages render without a server, so askwright's shared server can carry them at /steer/."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.env = {k: os.environ.get(k) for k in ("STEERWRIGHT_HOME", "ASKWRIGHT_HOME")}
        os.environ["STEERWRIGHT_HOME"] = str(Path(self.td.name, "sh"))
        os.environ["ASKWRIGHT_HOME"] = str(Path(self.td.name, "ah"))

    def tearDown(self):
        for k, v in self.env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.td.cleanup()

    def test_render_moves_root_links_under_the_mount(self):
        code, body, ctype = sw.render("/", "", "/steer")
        self.assertEqual((code, ctype.split(";")[0]), (200, "text/html"))
        self.assertIn("href='/steer/parking'", body)
        self.assertNotIn("href='/parking'", body)
        self.assertIn("href='/parking'", sw.render("/")[1])
        self.assertEqual(sw.render("/nope", "", "/steer")[0], 404)
        self.assertIn('"steerwright"', sw.render("/ping")[1])

    def test_loading_shell_while_cold_then_full_page(self):
        sw.WARM.update(started=True, done=False)
        try:
            body = sw.render("/", "", "/steer")[1]
            self.assertIn("aria-busy='true'", body)
            self.assertIn("role='status'", body)
            self.assertIn("full=1", body)          # the shell fetches the real page
            self.assertIn("Retry", body)           # error state with retry
            self.assertIn("sw.py up", body)        # server-down text
            full = sw.render("/", "full=1", "/steer")[1]
            self.assertNotIn("aria-busy='true'", full)
            self.assertIn("<h2>Projects</h2>", full)
            self.assertNotIn("aria-busy", sw.render("/ping")[1])
        finally:
            sw.WARM.update(started=False, done=False)

    def test_empty_state_stamp_and_table_helper(self):
        body = sw.render("/")[1]
        self.assertIn("No live projects", body)
        self.assertIn("sw.py discover", body)
        self.assertIn("Generated ", body)
        self.assertIn("aria-sort", body)            # sortable headers
        self.assertIn("showing ", body)             # paging text
        self.assertIn("var PAGE=25", body)
        self.assertIn("prefers-reduced-motion", body)

    def test_rows_get_dates_numbers_and_clips(self):
        from datetime import datetime
        data = sw.load()
        for i in range(30):
            data["projects"][f"p{i}"] = sw.new_project(f"P{i}", [self.td.name])
        sw.save(data)
        body = sw.render("/")[1]
        self.assertEqual(body.count("<tr>") - 1, 30)  # all rows sent; the helper pages them client-side
        self.assertIn("class='num'", body)
        self.assertIn("class='clip'", body)
        self.assertIn(sw.when(datetime(2026, 1, 2)), "<time datetime='2026-01-02'>2026-01-02</time>")

    def test_error_page_has_retry(self):
        orig = sw.main_page
        sw.main_page = lambda *a, **k: 1 / 0
        try:
            code, body, _ = sw.render("/")
        finally:
            sw.main_page = orig
        self.assertEqual(code, 500)
        self.assertIn("Retry", body)

    def test_taken_port_falls_back_to_a_free_one(self):
        first = sw.bind(0)
        try:
            taken = first.server_address[1]
            second = sw.bind(taken)
            try:
                self.assertNotEqual(second.server_address[1], taken)
            finally:
                second.server_close()
        finally:
            first.server_close()

    def test_without_askwright_it_serves_itself(self):
        with unittest.mock.patch.object(sw, "ask_script", return_value=None):
            self.assertIsNone(sw.serve_in_askwright())


if __name__ == "__main__":
    unittest.main()


class SibFileLinks(unittest.TestCase):
    def test_file_links_served_or_greyed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            rep = Path(d, "r.html"); rep.write_text("<p>run</p>", encoding="utf-8")
            doc = (f"<a href='{rep.as_uri()}'>report</a> <a href='{Path(d, 'gone.html').as_uri()}'>old</a>"
                   f" <a href='{Path(d, 'x.jsonl').as_uri()}'>sess</a>")
            out = sw.serve_file_links(doc)
            self.assertNotIn("file:///", out)
            self.assertIn("href='/sib/file?p=", out)
            self.assertEqual(out.count("not available"), 2)
            p = urllib.parse.quote(str(rep.resolve()))
            self.assertEqual(sw.render("/sib/file", "p=" + p)[0], 200)
            self.assertEqual(sw.render("/sib/file", "p=" + urllib.parse.quote(str(Path(d, "other.html"))))[0], 404)
