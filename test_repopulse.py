"""Integration tests use disposable real Git repositories, not mocked Git output."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from repopulse import analyze, demo_data, main, render


class RepoPulseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.run_git("init", "-b", "main")
        self.run_git("config", "user.name", "Test Author")
        self.run_git("config", "user.email", "test@example.invalid")
        self.run_git("config", "commit.gpgsign", "false")
        self.run_git("config", "core.autocrlf", "false")

    def run_git(self, *args, stamp=None):
        env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1")
        if stamp:
            env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        return subprocess.run(["git", "-C", str(self.repo), *args], env=env,
                              check=True, capture_output=True).stdout

    def commit(self, message, stamp="2026-12-01T12:00:00+00:00"):
        self.run_git("add", "--all")
        self.run_git("commit", "-m", message, stamp=stamp)

    def report(self, days=30):
        return analyze(self.repo, days, date(2026, 12, 1))

    def test_empty_repository(self):
        report = self.report()
        self.assertEqual(report["commits"], [])
        self.assertEqual(report["branch"], "main")

    def test_history_numstat_unicode_and_binary(self):
        (self.repo / "ข้อมูล test.py").write_text("a\nb\n", encoding="utf-8")
        (self.repo / "asset.bin").write_bytes(b"\0binary\0")
        self.commit("feat: Unicode <script> & paths")
        c = self.report()["commits"][0]
        self.assertEqual(c["subject"], "feat: Unicode <script> & paths")
        self.assertEqual(c["added"], 2)
        self.assertEqual(c["deleted"], 0)
        files = {f["path"]: f for f in c["files"]}
        self.assertTrue(files["asset.bin"]["binary"])
        self.assertIn("ข้อมูล test.py", files)

    def test_date_boundaries_and_timezone(self):
        (self.repo / "a").write_text("old")
        self.commit("old", "2026-11-01T00:00:00+00:00")
        (self.repo / "a").write_text("included")
        self.commit("included", "2026-11-02T00:00:00+00:00")
        (self.repo / "a").write_text("UTC previous day")
        self.commit("UTC previous day", "2026-12-02T01:00:00+07:00")
        (self.repo / "a").write_text("future")
        self.commit("future", "2026-12-02T00:00:00+00:00")
        self.assertEqual({c["subject"] for c in self.report()["commits"]},
                         {"included", "UTC previous day"})

    def test_renames_and_deletions(self):
        (self.repo / "old.txt").write_text("one\ntwo\n")
        self.commit("initial")
        self.run_git("mv", "old.txt", "new.txt")
        self.commit("rename")
        c = self.report()["commits"][0]
        self.assertEqual({f["path"] for f in c["files"]}, {"old.txt", "new.txt"})
        self.assertEqual((c["added"], c["deleted"]), (2, 2))

    def test_date_filter_keeps_recent_ancestors_behind_old_commits(self):
        for content, subject, stamp in [
            ("ancestor\n", "recent ancestor", "2026-11-10T12:00:00+00:00"),
            ("old bridge\n", "old bridge", "2026-11-01T12:00:00+00:00"),
            ("tip\n", "recent tip", "2026-12-01T12:00:00+00:00"),
        ]:
            (self.repo / "a").write_text(content)
            self.commit(subject, stamp)
        commits = self.report()["commits"]
        self.assertEqual({c["subject"] for c in commits}, {"recent ancestor", "recent tip"})
        self.assertEqual({c["subject"]: c["deleted"] for c in commits},
                         {"recent ancestor": 0, "recent tip": 1})

    def test_date_filter_includes_last_utc_second_and_future_parent(self):
        for content, subject, stamp in [
            ("future\n", "future parent", "2026-12-02T00:00:00+00:00"),
            ("last second\n", "last second", "2026-12-01T23:59:59+00:00"),
            ("after midnight\n", "future tip", "2026-12-02T00:00:01+00:00"),
        ]:
            (self.repo / "a").write_text(content)
            self.commit(subject, stamp)
        commits = self.report()["commits"]
        self.assertEqual([c["subject"] for c in commits], ["last second"])
        self.assertEqual((commits[0]["added"], commits[0]["deleted"]), (1, 1))

    def test_merge_commit_excluded_and_detached_head(self):
        (self.repo / "a").write_text("base")
        self.commit("base")
        self.run_git("checkout", "-b", "feature")
        (self.repo / "b").write_text("feature")
        self.commit("feature")
        self.run_git("checkout", "main")
        self.run_git("merge", "--no-ff", "feature", "-m", "merge feature")
        self.run_git("checkout", "--detach")
        report = self.report()
        self.assertEqual(report["branch"], "HEAD")
        self.assertEqual(len(report["commits"]), 2)

    def test_repository_text_cannot_escape_script(self):
        data = demo_data()
        data["name"] = '</script><script>alert("x")</script>'
        html = render(data)
        payload = html.split('<script type="application/json" id="report-data">')[1].split('</script>')[0]
        self.assertNotIn("<", payload)
        self.assertEqual(json.loads(payload)["name"], data["name"])
        self.assertNotIn("__REPOPULSE_DATA__", html)

    def test_cli_json_and_overwrite_protection(self):
        out = self.repo / "report.json"
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--demo", "--json", "-o", str(out)]), 0)
            original = out.read_text(encoding="utf-8")
            self.assertEqual(main(["--demo", "-o", str(out)]), 1)
            self.assertEqual(out.read_text(encoding="utf-8"), original)
            self.assertEqual(main(["--demo", "--force", "-o", str(out)]), 0)
        self.assertTrue(json.loads(original)["demo"])
        self.assertTrue(out.read_text(encoding="utf-8").startswith("<!doctype html>"))

    def test_invalid_path_and_days(self):
        with self.assertRaises(ValueError):
            analyze(self.repo / "missing")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["--days", "0"])


if __name__ == "__main__":
    unittest.main()
