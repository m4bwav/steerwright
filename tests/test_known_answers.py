"""Commands run on input whose right answer is known beforehand."""
import json
import os
import re
import sys
import unittest
import unittest.mock
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sw import Env, item, quiet, write  # noqa: E402
import sw  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def own(n, created_days_ago, done_days_ago=None):
    """One of steerwright's own items as it lies in projects.json."""
    at = lambda days: (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")
    it = {"id": f"s{n:03d}", "title": f"item {n}", "created": at(created_days_ago), "state": "todo"}
    if done_days_ago is not None:
        it.update(done=at(done_days_ago), state="done")
    return it


def register(d, name="demo", items=(), **kw):
    data = sw.load()
    p = sw.new_project(name, [str(d / name)])
    p["items"] = list(items)
    p.update(kw)
    data["projects"][sw.slug(name)] = p
    sw.save(data)
    sw._CACHE.clear()
    return p


def days_until(iso):
    return (date.fromisoformat(iso) - date.today()).days


class Forecast(unittest.TestCase):
    def test_a_young_project_is_not_diluted_by_weeks_before_it_began(self):
        # 10 items a week for two weeks and 20 left: two more weeks, give or take a few days
        with Env() as d:
            per_day = [2, 1, 2, 1, 2, 1, 1] * 2
            items = [own(100 * k + j, 14, k + 1) for k, n in enumerate(per_day) for j in range(n)]
            items += [own(2000 + j, 14) for j in range(20)]
            register(d, items=items)
            mc = json.loads(quiet(["forecast", "demo", "--trials", "3000"]))
            self.assertEqual(mc["remaining"], 20)
            self.assertEqual(mc["sample"]["unit"], "day")
            self.assertTrue(11 <= days_until(mc["p50"]["date"]) <= 17, mc)
            self.assertTrue(12 <= days_until(mc["p95"]["date"]) <= 23, mc)

    def test_the_running_week_is_not_a_slow_week(self):
        # exactly 5 finished in every one of the last 12 weeks and 10 left: two weeks at every confidence level
        with Env() as d:
            items = [own(100 * k + j, 90, 7 * k + 1 + j) for k in range(12) for j in range(5)]
            items += [own(2000 + j, 90) for j in range(10)]
            register(d, items=items)
            mc = json.loads(quiet(["forecast", "demo", "--trials", "3000"]))
            self.assertEqual((mc["sample"]["unit"], mc["sample"]["n"]), ("week", 12))
            self.assertEqual([mc[k]["weeks"] for k in ("p50", "p85", "p95")], [2, 2, 2])
            self.assertEqual(days_until(mc["p85"]["date"]), 14)

    def test_idle_weeks_inside_the_project_still_count(self):
        # 4 finished every second week is 2 a week, so 20 left is about ten weeks, not five
        with Env() as d:
            items = [own(100 * k + j, 90, 7 * k + 1 + j) for k in range(0, 12, 2) for j in range(4)]
            items += [own(2000 + j, 90) for j in range(20)]
            register(d, items=items)
            mc = json.loads(quiet(["forecast", "demo", "--trials", "3000"]))
            self.assertTrue(8 <= mc["p50"]["weeks"] <= 12, mc)

    def test_too_little_history_gives_no_date(self):
        with Env() as d:
            register(d, items=[own(1, 3, 2), own(2, 3, 1), own(3, 3)])
            mc = json.loads(quiet(["forecast", "demo"]))
            self.assertNotIn("p50", mc)
            self.assertIn("3 full days", mc["note"])

    def test_page_and_review_use_the_same_forecast(self):
        with Env() as d:
            items = [own(100 * k + j, 90, 7 * k + 1 + j) for k in range(12) for j in range(5)] + [own(2000 + j, 90) for j in range(10)]
            due = (date.today() + timedelta(days=14)).isoformat()
            p = register(d, items=items, target=due, done_when="x")
            self.assertIn(f"{due} (85 %)", sw.project_page("demo", p))
            g = sw.gather(p)
            flags, _ = sw.review_findings(p, g, sw.flow(g["items"]), False)
            self.assertFalse([f for f in flags if "past the target" in f], flags)  # on time to the day is not late

    def test_percentiles_are_nearest_rank(self):
        # two finished items, 1 and 9 days: half of them took 1 day or less
        f = sw.flow([item(1, 11, 10), item(2, 12, 3)])
        self.assertEqual((f["cycle"]["p50"], f["cycle"]["p85"]), (1.0, 9.0))
        self.assertEqual(sw.nearest_rank(list(range(1, 101)), 85), 85)
        self.assertEqual(sw.nearest_rank([7], 50), 7)
        self.assertIsNone(sw.nearest_rank([], 50))


class OwnItems(unittest.TestCase):
    def test_finishing_an_item_is_activity(self):
        with Env() as d:
            register(d, done_when="x")
            quiet(["item", "demo", "add", "write the intro"])
            quiet(["item", "demo", "done", "s001"])
            row = json.loads(quiet(["status", "demo", "--json"]))["projects"][0]
            self.assertEqual(row["health"], "green", row)
            p = sw.load()["projects"]["demo"]
            g = sw.gather(p)
            self.assertEqual(sw.review_findings(p, g, sw.flow(g["items"]), False), ([], "keep"))

    def test_merge_keeps_ids_unique_and_loses_nothing(self):
        with Env() as d:
            register(d, "one", [own(1, 5), own(2, 5)], goal="ship it", target="2027-03-01",
                     milestones=[{"id": "m1", "title": "slice", "date": None, "state": "open"}],
                     risks=[{"id": "r1", "text": "printer", "likelihood": "low", "impact": "low", "plan": "", "state": "open"}],
                     next_actions=["call the printer"], agreed="2026-12-01")
            register(d, "two", [own(1, 5)], milestones=[{"id": "m1", "title": "beta", "date": None, "state": "open"}])
            quiet(["merge", "one", "--into", "two"])
            quiet(["item", "two", "add", "new"])
            p = sw.load()["projects"]["two"]
            for rows, n in ((p["items"], 4), (p["milestones"], 2), (p["risks"], 1)):
                self.assertEqual(len({r["id"] for r in rows}), n, rows)
            self.assertEqual((p["goal"], p["target"], p["next_actions"], p["agreed"]), ("ship it", "2027-03-01", ["call the printer"], "2026-12-01"))
            self.assertIn("one", p["sources"]["askwright"])  # question sets filed under the old name still match

    def test_rows_are_found_by_id_or_title(self):
        with Env() as d:
            register(d)
            quiet(["item", "demo", "add", "Write the intro"])
            quiet(["item", "demo", "add", "Record the voice"])
            quiet(["item", "demo", "done", "write the intro"])
            quiet(["item", "demo", "add", "Write the intro"])  # the same title again: the open one is meant
            quiet(["item", "demo", "drop", "Write the intro"])
            quiet(["risk", "demo", "add", "GPU busy"])
            quiet(["risk", "demo", "close", "GPU busy"])
            p = sw.load()["projects"]["demo"]
            self.assertEqual([i["state"] for i in p["items"]], ["done", "todo", "dropped"])
            self.assertEqual(p["risks"][0]["state"], "closed")
            with self.assertRaises(SystemExit) as e:
                quiet(["item", "demo", "done", "2"])
            self.assertIn("s002 Record the voice", str(e.exception))

    def test_ids_are_not_reused(self):
        self.assertEqual(sw.next_id([{"id": "s001"}, {"id": "s009"}], "s", 3), "s010")
        self.assertEqual(sw.next_id([], "m"), "m1")


class Asks(unittest.TestCase):
    def review_set(self, d, answers):
        proj = d / "demo"
        cond = lambda opt: {"show_if": {"question": "decision", "option": [opt]}}
        s = proj / "ask" / "weekly"
        sw.write_json(s / "questions.json", {"title": "Weekly", "questions": [
            {"id": "decision", "kind": "choice"}, dict({"id": "next", "kind": "text"}, **cond("keep")),
            dict({"id": "wake", "kind": "text"}, **cond("table")), dict({"id": "why", "kind": "text"}, **cond("abandon")),
            {"id": "old", "kind": "text", "status": "closed"}]})
        sw.write_json(s / "answers.json", {"answers": answers})
        sw.write_json(d / "ask" / "sessions" / "a1.json", {"path": str(s)})
        return register(d)

    def test_hidden_follow_ups_do_not_wait(self):
        with Env() as d:
            keep = {"decision": {"choice": "keep", "state": "answered"}}
            self.assertEqual(sw.gather(self.review_set(d, {}))["asks_open"], 1)  # only the question that can be seen
            self.assertEqual(sw.gather(self.review_set(d, keep))["asks_open"], 1)  # its follow-up "next" now shows
            self.assertEqual(sw.gather(self.review_set(d, dict(keep, next={"text": "x", "state": "answered"})))["asks_open"], 0)

    def test_an_answer_to_an_older_version_does_not_count(self):
        q = {"questions": [{"id": "a", "kind": "choice", "rev": 2}]}
        self.assertEqual(len(sw.open_questions(q, {"a": {"choice": "x", "state": "answered", "q_rev": 1}})), 1)
        self.assertEqual(sw.open_questions(q, {"a": {"choice": "x", "state": "answered", "q_rev": 2}}), [])


class Review(unittest.TestCase):
    def test_a_project_without_activity_is_the_quietest(self):
        with Env() as d:
            register(d, "silent")
            register(d, "busy", [own(1, 1, 0)])
            quiet(["wip", "1"])
            for name, named in (("silent", True), ("busy", False)):
                out = json.loads(quiet(["review", name, "--no-serve"]))
                self.assertEqual(any("quietest" in f for f in out["flags"]), named, out)

    def test_set_fills_what_the_review_asks_for(self):
        with Env() as d:
            register(d, items=[own(1, 1, 0)])
            self.assertIn("No definition of done recorded.", json.loads(quiet(["review", "demo", "--no-serve"]))["flags"])
            quiet(["set", "demo", "--done-when", "ten people played it", "--goal", "a demo", "--target", "2027-02-01", "--kind", "game"])
            p = sw.load()["projects"]["demo"]
            self.assertEqual((p["done_when"], p["goal"], p["target"], p["kind"]), ("ten people played it", "a demo", "2027-02-01", "game"))
            self.assertNotIn("No definition of done recorded.", json.loads(quiet(["review", "demo", "--no-serve"]))["flags"])
            quiet(["set", "demo", "--target", "none"])
            self.assertIsNone(sw.load()["projects"]["demo"]["target"])

    def test_a_target_must_be_a_date(self):
        with Env() as d:
            for argv in (["add", "x", "--path", str(d), "--target", "next spring"], ["add", "y", "--path", str(d), "--target", "2027-02-30"]):
                with self.assertRaises(SystemExit) as e:
                    quiet(argv)
                self.assertIn("YYYY-MM-DD", str(e.exception.code))
            self.assertEqual(sw.load()["projects"], {})


class FirstRun(unittest.TestCase):
    def test_discover_looks_in_the_current_folder(self):
        # an installed copy sits in a plugin cache: that is never where somebody's projects are
        with Env() as d:
            write(d / "code" / "novel" / "ai-docs" / "HANDOFF.md", "x")
            here = os.getcwd()
            os.chdir(d / "code")
            try:
                got = json.loads(quiet(["discover"]))
            finally:
                os.chdir(here)
            self.assertEqual([p["name"] for p in got["proposals"]], ["novel"])
            self.assertEqual([Path(r).name for r in got["roots"]], ["code"])
            sw.write_json(d / "steer" / "config.json", {"discover_roots": [str(d / "code")]})
            self.assertEqual([p["name"] for p in json.loads(quiet(["discover"]))["proposals"]], ["novel"])

    def test_the_empty_page_shows_a_command_that_works(self):
        with Env() as d:
            hint = re.search(r"<code>sw\.py (add [^<]+)</code>", sw.main_page(sw.load())).group(1)
            quiet(hint.replace("NAME", "x").replace("DIR", str(d)).split(" ", 3))
            self.assertIn("x", sw.load()["projects"])

    def test_a_missing_folder_is_reported(self):
        with Env() as d:
            self.assertIn("not found", quiet(["add", "typo", "--path", str(d / "no-such")]))

    def test_kinds_from_whole_words(self):
        for name, kind in (("chartwright", "software"), ("smart-lights", "other"), ("party planner", "other"), ("start page", "other"),
                           ("community site", "other"), ("Card deck game", "game"), ("gamedev-blog", "game"), ("My novel", "writing"),
                           ("pixel art pack", "art"), ("video diary", "film"), ("phoneApps", "software")):
            self.assertEqual(sw.guess_kind(name), kind, name)

    def test_temp_is_a_folder_not_a_prefix(self):
        with Env() as d:
            os.environ["TEMP"] = os.environ["TMPDIR"] = str(d / "tmp")
            self.assertTrue(sw.is_temp(d / "tmp" / "x"))
            self.assertFalse(sw.is_temp(d / "tmp-work" / "x"))

    def test_groups_come_from_config(self):
        with Env() as d:
            sw.write_json(d / "steer" / "config.json", {"groups": [
                {"name": "Films", "kind": "film", "under": [str(d / "video")]}, {"name": "Colony", "kind": "game", "contains": ["colony"]},
                "not a rule", {"kind": "film"}]})
            self.assertEqual(sw.group_of(str(d / "video" / "trailer")), ("Films", "film"))
            self.assertEqual(sw.group_of(str(d / "x" / "Colony-2")), ("Colony", "game"))
            self.assertEqual(sw.group_of(str(d / "x" / "notes")), (None, None))


class Shipped(unittest.TestCase):
    def test_script_and_manifest_carry_one_version(self):
        manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(sw.VERSION, manifest["version"])

    def test_scripts_hold_no_machine_paths(self):
        for f in sorted((ROOT / "skills" / "steerwright" / "scripts").glob("*.py")):
            self.assertIsNone(re.search(r"(?<![A-Za-z])[A-Z]:[\\/]", f.read_text(encoding="utf-8")), f.name)


if __name__ == "__main__":
    unittest.main()
