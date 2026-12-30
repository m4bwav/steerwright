"""State files that something damaged: a power cut, an editor, another program. Nothing may be written over them."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "steerwright" / "scripts"))
import inbox  # noqa: E402
import sw  # noqa: E402


class Damaged(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.home = Path(td.name, "sh")
        self.home.mkdir()
        homes = {k + "WRIGHT_HOME": str(Path(td.name, k)) for k in ("ASK", "CHAIN", "GRIND")}
        env = mock.patch.dict(os.environ, dict(homes, STEERWRIGHT_HOME=str(self.home)))
        env.start()
        self.addCleanup(env.stop)
        self.reg = self.home / "projects.json"
        self.run_sw("add", "Alpha", "--path", str(self.home))
        self.good = self.reg.read_bytes()

    def run_sw(self, *args):
        """What the command says when it stops, or None when it ends well"""
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                sw.main(list(args))
            except SystemExit as e:
                return str(e.code)

    def names(self):
        return set(json.loads(self.reg.read_text(encoding="utf-8"))["projects"])

    def test_a_registry_nobody_can_read_stops_every_command(self):
        for bad in (self.good[:len(self.good) // 2], b"", b"\0" * 300, b"\x80\xff\x01", b"[]", b"null", b'{"projects": [1]}', b'{"projects": {"alpha": 5}}'):
            self.reg.write_bytes(bad)
            for args in (("add", "Beta", "--path", str(self.home)), ("wip", "4"), ("status",), ("inbox",)):
                said = self.run_sw(*args)
                self.assertIn("projects.json", said or "", (bad[:20], args))
                self.assertIn("Nothing was changed", said)
            self.assertEqual(self.reg.read_bytes(), bad)

    def test_a_locked_registry_is_not_an_empty_one(self):
        with mock.patch.object(sw, "read_text", side_effect=PermissionError(13, "Permission denied")):
            self.assertIn("Permission denied", self.run_sw("add", "Beta", "--path", str(self.home)))
        self.assertEqual(self.reg.read_bytes(), self.good)

    def test_the_same_content_in_another_encoding_is_read(self):
        for other in (b"\xef\xbb\xbf" + self.good, self.good.decode().encode("utf-16"), b"\xfe\xff" + self.good.decode().encode("utf-16-be")):
            self.reg.write_bytes(other)
            self.assertIsNone(self.run_sw("add", "Beta", "--path", str(self.home)))
            self.assertEqual(self.names(), {"alpha", "beta"})

    def test_no_registry_is_an_empty_one(self):
        self.reg.unlink()
        self.assertIsNone(self.run_sw("add", "Beta", "--path", str(self.home)))
        self.assertEqual(self.names(), {"beta"})

    def test_the_server_stays_up_and_says_it(self):
        self.reg.write_bytes(self.good[:50])
        self.assertEqual(sw.render("/ping")[0], 200)
        code, body, _ = sw.render("/")
        self.assertEqual(code, 500)
        self.assertIn("projects.json", body)

    def test_the_inbox_history_keeps_what_it_cannot_read(self):
        h = self.home / "inbox-history.jsonl"
        out = {"items": [], "count": 0, "minutes": 0}
        old = b'{"date": "2020-01-06", "count": 1}\n{"date": "2020-01-1\n\x80\xfe odd\n7\n'
        h.write_bytes(old)
        inbox.record_history(out)
        inbox.record_history(out)
        self.assertTrue(h.read_bytes().replace(b"\r\n", b"\n").startswith(old))
        self.assertEqual(len(h.read_bytes().splitlines()), 5)
        before = h.read_bytes()
        with mock.patch.object(sw, "read_text", side_effect=PermissionError(13, "Permission denied")):
            inbox.record_history(out)
        self.assertEqual(h.read_bytes(), before)
        cut = '{"date": "2020-01-06"}\n'.encode("utf-16") + b"a"
        h.write_bytes(cut)
        inbox.record_history(out)
        self.assertEqual(h.read_bytes(), cut)
        h.unlink()
        inbox.record_history(out)
        self.assertEqual(len(h.read_bytes().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
