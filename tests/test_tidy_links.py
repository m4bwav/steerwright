"""`sw.py tidy --apply` on worktrees that hold links: what a link leads to is never touched."""
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sw import Env, write  # noqa: E402
import tidy  # noqa: E402

FILES = ["one.txt", "sub/two.txt"]


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(cwd), *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def files(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def fill(folder):
    for name in FILES:
        write(folder / name, name)
    return folder


def junction(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run('mklink /J "%s" "%s"' % (link, target), shell=True, check=True, capture_output=True)


class Case(unittest.TestCase):
    """One repository for the class; every test gets a merged worktree of its own and applies only that row."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp = Path(tmp.name)
        cls.root = cls.tmp / "Ai"
        cls.repo = cls.root / "proj"
        write(cls.repo / "lib" / "one.txt", "one.txt")
        write(cls.repo / ".gitignore", "ignored/\ntop\n")
        git(cls.repo, "init", "-q", "-b", "main")
        git(cls.repo, "config", "core.autocrlf", "false")
        git(cls.repo, "add", ".")
        git(cls.repo, "commit", "-q", "-m", "base")
        cls.land("HEAD")
        git(cls.repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")

    @classmethod
    def land(cls, commit):
        git(cls.repo, "update-ref", "refs/remotes/origin/main", commit)

    def setUp(self):
        env = Env()
        env.__enter__()
        self.addCleanup(env.__exit__)
        self.tree = self.root / ("proj-" + self._testMethodName[5:30])
        git(self.repo, "worktree", "add", "-q", str(self.tree), "-b", self.tree.name, "main")
        self.real = fill(self.tmp / ("real-" + self._testMethodName))
        self.cfg = {"roots": [str(self.root)], "days": 0, "scratch_days": 7, "keep_ports": []}

    def row(self):
        return next(i for i in tidy.scan_worktrees(self.cfg) if i["path"] and Path(i["path"]).name == self.tree.name)

    def apply(self):
        row = self.row()
        self.assertEqual(row["verdict"], "safe", row)
        done = tidy.apply_one(row, self.cfg)
        self.assertEqual(list(self.root.glob("*-links-*")), [])
        return done

    def removed(self):
        self.assertEqual(self.apply(), (True, "worktree removed; branch deleted"))
        self.assertEqual((self.tree.exists(), files(self.real)), (False, FILES))

    def kept(self, link, why):
        ok, what = self.apply()
        self.assertEqual((ok, self.tree.exists()), (False, True))
        self.assertIn(why, what)
        self.assertEqual((files(self.real), files(link)), (FILES, FILES))  # the link is there and works


@unittest.skipUnless(os.name == "nt", "junctions exist on Windows only")
class Junctions(Case):
    def test_in_an_ignored_folder(self):
        junction(self.tree / "ignored" / "linked", self.real)
        self.removed()

    def test_at_the_top(self):
        junction(self.tree / "top", self.real)
        self.removed()

    def test_nested(self):
        junction(self.tree / "ignored" / "x" / "y" / "linked", self.real)
        self.removed()

    def test_below_a_path_of_more_than_260_characters(self):
        git(self.repo, "config", "core.longpaths", "true")
        deep = tidy.long_path(self.tree / "ignored" / ("d" * 120) / ("e" * 120))
        os.makedirs(deep)
        junction(self.tmp / "short", self.real)
        os.rename(self.tmp / "short", os.path.join(deep, "linked"))
        self.removed()

    def test_target_with_its_own_junction(self):
        second = fill(self.tmp / "second")
        junction(self.real / "inner", second)
        junction(self.tree / "ignored" / "linked", self.real)
        self.assertTrue(self.apply()[0])
        self.assertFalse(self.tree.exists())
        self.assertTrue(all((self.real / f).exists() for f in FILES))
        self.assertEqual((files(second), files(self.real / "inner")), (FILES, FILES))

    def test_not_ignored_but_hidden_by_a_setting(self):
        git(self.repo, "config", "status.showUntrackedFiles", "no")
        self.addCleanup(git, self.repo, "config", "--unset", "status.showUntrackedFiles")
        junction(self.tree / "linked", self.real)
        self.removed()

    def test_not_ignored_counts_as_uncommitted(self):
        row, link = self.row(), self.tree / "linked"
        junction(link, self.real)
        self.assertEqual(self.row()["verdict"], "keep")
        self.assertFalse(tidy.apply_one(row, self.cfg)[0])
        ok, what = tidy.remove_tree(str(self.repo), str(self.tree))  # without the link the worktree would look clean
        self.assertEqual((ok, "changed" in what, files(link)), (False, True, FILES))

    def test_refused_after_the_links_are_out(self):
        link, real_git = self.tree / "ignored" / "linked", tidy.git
        junction(link, self.real)

        def late(cwd, *args, **more):
            if args[:2] == ("worktree", "remove"):
                self.assertFalse(os.path.lexists(link))
                self.assertIsNone(more["timeout"])  # a Git that ran out of time may still be deleting
                write(self.tree / "late.txt", "x")
            return real_git(cwd, *args, **more)
        with unittest.mock.patch.object(tidy, "git", late):
            self.kept(link, "never use --force")
        self.assertTrue((self.tree / "late.txt").exists())

    def test_in_the_place_of_a_tracked_folder(self):
        (self.real / "sub" / "two.txt").unlink()
        (self.tree / "lib" / "one.txt").unlink()
        (self.tree / "lib").rmdir()
        junction(self.tree / "lib", self.real)
        ok, what = self.apply()  # clean with the link, not without it: Git refuses
        self.assertEqual((ok, files(self.real), files(self.tree / "lib")), (False, ["one.txt"], ["one.txt"]), what)

    def test_locked_worktree_keeps_its_links_untouched(self):
        link = self.tree / "ignored" / "linked"
        junction(link, self.real)
        git(self.repo, "worktree", "lock", str(self.tree))
        with unittest.mock.patch.object(tidy.os, "rename", side_effect=AssertionError("a link was moved")):
            self.kept(link, "locked")

    def test_a_link_that_cannot_be_taken_out(self):
        import ctypes
        first, held = self.tree / "ignored" / "a", self.tree / "ignored" / "b"
        junction(first, self.real)
        junction(held, self.real)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = ctypes.c_void_p
        # The link itself (0x02200000), opened by a program that shares it for reading only (1).
        handle = k32.CreateFileW(str(held), 0x80000000, 1, None, 3, 0x02200000, None)
        self.assertNotEqual(handle, ctypes.c_void_p(-1).value)
        try:
            self.kept(first, "the link ignored\\b cannot be taken out")
        finally:
            k32.CloseHandle(ctypes.c_void_p(handle))
        self.removed()


class SymbolicLinks(Case):
    def test_ignored_and_tracked(self):
        try:
            os.symlink(self.real, self.tree / "tracked", target_is_directory=True)
        except OSError as e:
            self.skipTest("this system makes no symbolic links: %s" % e)
        git(self.repo, "config", "core.symlinks", "true")
        git(self.tree, "add", "tracked")
        git(self.tree, "commit", "-q", "-m", "tracked")
        self.land(self.tree.name)
        (self.tree / "ignored").mkdir()
        os.symlink(self.real, self.tree / "ignored" / "linked", target_is_directory=True)
        os.symlink(self.real / "one.txt", self.tree / "ignored" / "file.txt")
        self.assertEqual(len(tidy.links_in(self.tree)), 3)
        self.assertEqual(self.apply()[0], True)
        self.assertEqual((self.tree.exists(), files(self.real)), (False, FILES))


if __name__ == "__main__":
    unittest.main()
