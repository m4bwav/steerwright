import contextlib
import io
import json
import os
import subprocess
import sys
import time
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sw import Env, quiet, write  # noqa: E402
import sw  # noqa: E402
import tidy  # noqa: E402


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout.strip()


def old(path, days=10):
    """Make a folder, or a worktree with git's record of its last commit, look untouched for so many days."""
    t = time.time() - days * 86400
    os.utime(path, (t, t))
    if (Path(path) / ".git").is_file():
        gd = Path(git(path, "rev-parse", "--absolute-git-dir"))
        for f in (gd / "HEAD", gd / "logs" / "HEAD"):
            os.utime(f, (t, t))


class Locks(unittest.TestCase):
    def test_git_calls_take_no_optional_lock(self):
        """A `git status` killed by a time limit leaves an empty index.lock, which blocks every later commit."""
        env = {k: v for k, v in os.environ.items() if k != "GIT_OPTIONAL_LOCKS"}
        code = "import os, sys; sys.path.insert(0, sys.argv[1]); import tidy; print(os.environ['GIT_OPTIONAL_LOCKS'])"
        r = subprocess.run([sys.executable, "-c", code, os.path.dirname(tidy.__file__)], capture_output=True, text=True, env=env)
        self.assertEqual(r.stdout.strip(), "0", r.stderr)


class Tidy(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.d = self.env.__enter__()
        root = self.d / "Ai"
        remote = self.d / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
        self.repo = root / "proj"
        subprocess.run(["git", "clone", "-q", str(remote), str(self.repo)], check=True, capture_output=True)
        for k, v in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")):
            git(self.repo, "config", k, v)
        write(self.repo / "a.txt", "a\n")
        git(self.repo, "add", "-A"); git(self.repo, "commit", "-q", "-m", "a"); git(self.repo, "push", "-q", "-u", "origin", "main")
        git(self.repo, "remote", "set-head", "origin", "main")
        # merged worktree, dirty worktree, unmerged worktree
        git(self.repo, "worktree", "add", "-q", str(root / "proj-done"), "-b", "done", "origin/main")
        git(self.repo, "worktree", "add", "-q", str(root / "proj-dirty"), "-b", "dirty", "origin/main")
        write(root / "proj-dirty" / "wip.txt", "unsaved\n")
        git(self.repo, "worktree", "add", "-q", str(root / "proj-wip"), "-b", "wip", "origin/main")
        write(root / "proj-wip" / "b.txt", "b\n")
        git(root / "proj-wip", "add", "-A"); git(root / "proj-wip", "commit", "-q", "-m", "b")
        git(self.repo, "branch", "merged-branch", "origin/main")
        # leftover folders of removed worktrees
        (root / "proj-wt-empty" / "__pycache__").mkdir(parents=True)
        write(root / "proj-wt-files" / "notes.md", "x\n")
        for p in ("proj-done", "proj-dirty", "proj-wip", "proj-wt-empty", "proj-wt-files"):
            old(root / p)
        write(self.d / "steer" / "config.json", json.dumps({"tidy_roots": [str(root)], "tidy_days": 3}))
        self.root = root

    def tearDown(self):
        self.env.__exit__()

    def by_path(self, items):
        return {Path(i["path"]).name if i["kind"] in ("worktree", "folder", "scratch") else i["title"]: i for i in items}

    def test_worktrees_safe_only_when_merged_clean_and_old(self):
        got = self.by_path(tidy.scan_worktrees(tidy.config()))
        self.assertEqual(got["proj-done"]["verdict"], "safe")
        self.assertIn("merged", got["proj-done"]["why"])
        self.assertIn(got["proj-done"]["sha"], got["proj-done"]["undo"])  # undo note keeps the SHA
        self.assertEqual(got["proj-dirty"]["verdict"], "keep")
        self.assertIn("uncommitted", got["proj-dirty"]["why"])
        self.assertEqual(got["proj-wip"]["verdict"], "keep")
        self.assertNotIn("proj", got)  # the main clone is never a candidate
        self.assertEqual(got["proj-wt-empty"]["verdict"], "safe")
        self.assertEqual(got["proj-wt-files"]["verdict"], "ask")

    def test_young_worktree_is_kept(self):
        git(self.repo, "worktree", "add", "-q", str(self.root / "proj-new"), "-b", "new", "origin/main")
        got = self.by_path(tidy.scan_worktrees(tidy.config()))
        self.assertEqual(got["proj-new"]["verdict"], "keep")
        self.assertIn("young", got["proj-new"]["why"])

    def test_branches(self):
        got = {i["title"].split()[0]: i for i in tidy.scan_branches(tidy.config())}
        self.assertEqual(got["merged-branch"]["verdict"], "safe")
        self.assertNotIn("main", got)  # default branch
        self.assertNotIn("done", got)  # checked out in a worktree: that worktree's row covers it

    def test_servers_keepers_and_stale_record(self):
        netstat = ("  TCP    127.0.0.1:8199    0.0.0.0:0    LISTENING    100\n"
                   "  TCP    127.0.0.1:8765    0.0.0.0:0    LISTENING    200\n"
                   "  TCP    127.0.0.1:9999    0.0.0.0:0    LISTENING    300\n")
        procs = {100: {"pid": 100, "name": "python.exe", "start": "2026-11-01T00:00:00", "cmd": "comfy"},
                 200: {"pid": 200, "name": "python.exe", "start": "2026-11-01T00:00:00", "cmd": "python -m http.server 8765"}}
        write(self.d / "steer" / "server.json", json.dumps({"pid": 999999, "port": 47630}))
        write(self.d / "steer" / "config.json", json.dumps({"tidy_keep_ports": [8199]}))
        got = self.by_path(tidy.scan_servers(tidy.config(), netstat=netstat, procs=procs))
        self.assertEqual(got["port 8199"]["verdict"], "keep")
        self.assertEqual(got["port 8765"]["verdict"], "ask")  # a server not left by this chain waits for a yes
        self.assertEqual(got["port 8765"]["pid"], 200)
        self.assertNotIn("port 9999", got)  # not python or node
        stale = got["steerwright server.json"]
        self.assertEqual(stale["verdict"], "safe")

    def test_scratch_old_only(self):
        t = self.d / "nowhere" / "claude" / "slug"
        (t / "old-session").mkdir(parents=True); old(t / "old-session")
        (t / "new-session").mkdir(parents=True)
        got = self.by_path(tidy.scan_scratch(tidy.config()))
        self.assertEqual(got["claude"]["verdict"], "safe")  # one row for the whole temp folder
        self.assertEqual([Path(f).name for f in got["claude"]["folders"]], ["old-session"])

    def test_scratch_with_a_fresh_file_deep_inside_is_in_use(self):
        t = self.d / "nowhere" / "claude" / "slug"
        for name in ("idle", "idle2", "busy"):
            write(t / name / "scratchpad" / "deep" / "a.txt", "x")
            for p in (t / name / "scratchpad" / "deep" / "a.txt", t / name / "scratchpad" / "deep", t / name / "scratchpad", t / name):
                old(p)
        old(t / "busy" / "scratchpad" / "deep" / "a.txt", 1)  # the folder itself still looks ten days old
        write(self.d / "steer" / "config.json", json.dumps({"tidy_apply_ok": True}))
        out = tidy.scan(only=["scratch"])
        self.assertEqual([Path(f).name for f in out["items"][0]["folders"]], ["idle", "idle2"])
        self.assertEqual((out["counts"]["safe"], out["removes"]), (1, 2))  # one row, two folders
        self.assertIn("2 session folders, 0.0 MB", out["items"][0]["title"])
        self.assertIn("1 safe (--apply would remove 2)", quiet(["tidy", "--only", "scratch"]))
        tidy.apply(only=["scratch"])
        self.assertEqual([p.name for p in t.iterdir()], ["busy"])

    def test_a_commit_deep_in_a_worktree_keeps_it(self):
        wt = self.root / "proj-done"
        write(wt / "sub" / "c.txt", "c\n")
        git(wt, "add", "-A"); git(wt, "commit", "-q", "-m", "c"); git(wt, "push", "-q", "origin", "HEAD:main"); git(self.repo, "fetch", "-q")
        t = time.time() - 10 * 86400
        os.utime(wt, (t, t))  # clean, merged, and the folder looks old, but the commit is seconds old
        got = self.by_path(tidy.scan_worktrees(tidy.config()))["proj-done"]
        self.assertEqual((got["verdict"], "young" in got["why"]), ("keep", True), got)

    def gone_branch(self, name):
        """A branch with its own commit whose remote branch was deleted, as after a squash merge. Returns its commit."""
        git(self.repo, "checkout", "-q", "-b", name)
        write(self.repo / (name + ".txt"), "x\n")
        git(self.repo, "add", "-A"); git(self.repo, "commit", "-q", "-m", name); git(self.repo, "push", "-q", "-u", "origin", name)
        sha = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "push", "-q", "origin", "--delete", name); git(self.repo, "checkout", "-q", "main")
        return sha

    def test_commits_after_the_merged_pr_are_not_leftovers(self):
        first, reused = self.gone_branch("squashed"), self.gone_branch("reused")
        git(self.repo, "checkout", "-q", "reused")
        write(self.repo / "later.txt", "never pushed\n")
        git(self.repo, "add", "-A"); git(self.repo, "commit", "-q", "-m", "later"); git(self.repo, "checkout", "-q", "main")
        with unittest.mock.patch.object(tidy, "merged_heads", lambda cwd, b: {"squashed": [first], "reused": [reused]}.get(b, [])):
            got = {i["branch"]: i["verdict"] for i in tidy.scan_branches(tidy.config())}
            self.assertEqual((got["squashed"], got["reused"]), ("safe", "ask"))
            tidy.apply(only=["branches"])
        self.assertEqual(git(self.repo, "branch", "--format=%(refname:short)").split().count("reused"), 1)
        self.assertNotIn("squashed", git(self.repo, "branch"))

    def test_a_branch_that_moved_since_the_scan_is_left_alone(self):
        sha = self.gone_branch("squashed")
        with unittest.mock.patch.object(tidy, "merged_heads", lambda cwd, b: [sha]):
            row = next(i for i in tidy.scan_branches(tidy.config()) if i["branch"] == "squashed")
        git(self.repo, "branch", "-f", "squashed", git(self.repo, "commit-tree", "-p", sha, "-m", "more", sha + "^{tree}"))
        self.assertEqual(tidy.apply_one(row, tidy.config()), (False, "new commits since the scan"))
        git(self.repo, "branch", "-D", "squashed")
        self.assertEqual(tidy.apply_one(row, tidy.config()), (True, "branch already gone"))  # done, not a refusal

    def test_two_applies_never_overlap(self):
        lock = self.d / "steer" / "tidy.lock"
        write(lock, str(os.getpid()))
        with self.assertRaises(SystemExit):
            tidy.apply(only=["branches"])
        self.assertIn("merged-branch", git(self.repo, "branch"))
        write(lock, "999999")  # left by a killed apply
        tidy.apply(only=["branches"])
        self.assertNotIn("merged-branch", git(self.repo, "branch"))
        self.assertFalse(lock.exists())

    def test_roots_from_the_command_line_or_a_note(self):
        write(self.d / "steer" / "config.json", "{}")
        self.assertIn("--root DIR", tidy.scan(only=["branches"])["notes"][0])
        self.assertIn("merged-branch", quiet(["tidy", "--only", "branches", "--root", str(self.root)]))

    def test_an_unknown_scanner_is_refused(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            quiet(["tidy", "--only", "worktree"])

    def test_servers_are_only_read_on_windows(self):
        with unittest.mock.patch.object(tidy.os, "name", "posix"), self.assertRaisesRegex(RuntimeError, "Windows"):
            tidy.scan_servers({"keep_ports": []})

    def test_apply_needs_a_yes(self):
        import argparse
        a = argparse.Namespace(apply=True, only=None, json=False, all=False)
        with self.assertRaises(SystemExit):
            tidy.cmd_tidy(a)
        self.assertTrue((self.root / "proj-done").exists())

    def test_apply_removes_only_safe(self):
        write(self.d / "steer" / "config.json", json.dumps({"tidy_roots": [str(self.root)], "tidy_days": 3, "tidy_apply_ok": True}))
        sha = git(self.repo, "rev-parse", "--short=12", "merged-branch")
        res = tidy.apply(only=["worktrees", "branches"])
        self.assertTrue(all(r["ok"] for r in res["applied"]), res)
        names = sorted(p.name for p in self.root.iterdir())
        self.assertNotIn("proj-done", names)
        self.assertNotIn("proj-wt-empty", names)
        for kept in ("proj-dirty", "proj-wip", "proj-wt-files", "proj"):
            self.assertIn(kept, names)
        self.assertTrue((self.root / "proj-dirty" / "wip.txt").exists())
        branches = git(self.repo, "branch")
        self.assertNotIn("merged-branch", branches)
        self.assertNotIn(" done", branches)
        self.assertIn("wip", branches)
        log = (self.d / "steer" / "tidy-log.jsonl").read_text(encoding="utf-8")
        self.assertIn(sha, log)  # undo note keeps the SHA
        self.assertIn("origin/main", git(self.repo, "branch", "-r"))  # remote untouched

    def test_apply_rechecks_before_removing(self):
        cfg = tidy.config()
        row = self.by_path(tidy.scan_worktrees(cfg))["proj-done"]
        write(self.root / "proj-done" / "late.txt", "new work\n")
        ok, what = tidy.apply_one(row, cfg)
        self.assertFalse(ok)
        self.assertTrue((self.root / "proj-done" / "late.txt").exists())

    def test_dry_run_changes_nothing(self):
        before = sorted(p.name for p in self.root.iterdir())
        out = tidy.scan(only=["worktrees", "branches"])
        self.assertTrue(out["items"])
        self.assertEqual(before, sorted(p.name for p in self.root.iterdir()))
        self.assertIn("merged-branch", git(self.repo, "branch"))

    def test_full_scan_leaves_summary_for_review(self):
        f = sw.home() / "tidy-summary.json"
        tidy.scan(only=["worktrees"])
        self.assertFalse(f.exists())  # a partial scan says nothing about the whole
        out = tidy.scan()
        self.assertEqual(sw.read_json(f, {})["counts"], out["counts"])


if __name__ == "__main__":
    unittest.main()
