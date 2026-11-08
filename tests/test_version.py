"""A version_info.py, a build-információ és a Névjegy tesztjei."""
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import version_info  # noqa: E402
from sugo import build_info as bi  # noqa: E402
from sugo import config  # noqa: E402
from sugo.about import about_html  # noqa: E402


class TestVersionInfoFile(unittest.TestCase):
    def test_version_is_semver(self):
        self.assertRegex(version_info.APP_VERSION, r"^\d+\.\d+\.\d+$")

    def test_channel_value_is_valid(self):
        self.assertIn(version_info.BUILD_CHANNEL, ("auto", "dev", "preview", "stable"))

    def test_config_reexports_the_same_values(self):
        self.assertEqual(config.APP_VERSION, version_info.APP_VERSION)
        self.assertEqual(config.BUILD_CHANNEL, version_info.BUILD_CHANNEL)

    def test_version_defined_only_in_version_info(self):
        """Máshol nem lehet kézzel beírt verziószám (a .deb csomagolás is innen olvas)."""
        offenders = []
        for path in list((ROOT / "sugo").rglob("*.py")) + [ROOT / "debian-sugo.py"]:
            for line in path.read_text(encoding="utf-8").splitlines():
                if re.match(r'\s*APP_VERSION\s*=\s*["\']', line):
                    offenders.append(f"{path.name}: {line.strip()}")
        self.assertEqual(offenders, [])

    def test_version_can_be_read_by_a_packaging_script_without_importing_the_app(self):
        out = subprocess.run([sys.executable, "-c",
                              "import version_info; print(version_info.APP_VERSION)"],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, version_info.APP_VERSION)

    def test_docstring_explains_how_to_bump(self):
        for word in ("major", "minor", "patch", "BUILD_CHANNEL", "auto"):
            self.assertIn(word, version_info.__doc__)


class TestChannelResolution(unittest.TestCase):
    def test_fixed_values_win_over_the_branch(self):
        self.assertEqual(bi.resolve_channel("stable", "dev"), "stable")
        self.assertEqual(bi.resolve_channel("preview", "main"), "preview")
        self.assertEqual(bi.resolve_channel("dev", "main"), "dev")

    def test_auto_follows_the_branch(self):
        self.assertEqual(bi.resolve_channel("auto", "main"), "stable")
        self.assertEqual(bi.resolve_channel("auto", "preview"), "preview")
        self.assertEqual(bi.resolve_channel("auto", "dev"), "dev")
        self.assertEqual(bi.resolve_channel("auto", "qt6"), "dev")             # ismeretlen/feature ág: dev
        self.assertEqual(bi.resolve_channel("auto", None), "stable")           # nincs git: stabil (telepített)

    def test_invalid_configured_value_behaves_like_auto(self):
        self.assertEqual(bi.resolve_channel("valami", "preview"), "preview")


class TestGitInfo(unittest.TestCase):
    def make_repo(self, branch):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t"}
        run = lambda *a: subprocess.run(a, cwd=tmp.name, env=env, check=True, capture_output=True)  # noqa: E731
        run("git", "init", "-q", "-b", branch)
        (Path(tmp.name) / "f.txt").write_text("x")
        run("git", "add", "f.txt")
        run("git", "commit", "-q", "-m", "elso")
        return Path(tmp.name)

    def test_reads_branch_commit_and_date(self):
        info = bi.git_info(self.make_repo("preview"))
        self.assertEqual(info["branch"], "preview")
        self.assertRegex(info["commit"], r"^[0-9a-f]{7,}$")
        self.assertRegex(info["date"], r"^\d{4}-\d\d-\d\d$")

    def test_no_git_repository_gives_empty_fields(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(bi.git_info(d), {"branch": None, "commit": None, "date": None})

    def test_missing_git_binary_is_handled(self):
        with mock.patch("subprocess.run", side_effect=FileNotFoundError):
            self.assertEqual(bi.git_info(ROOT), {"branch": None, "commit": None, "date": None})

    def test_timeout_is_handled(self):
        with mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired("git", 2)):
            self.assertEqual(bi.git_info(ROOT)["commit"], None)

    def test_detached_head_has_no_branch(self):
        repo = self.make_repo("dev")
        subprocess.run(["git", "checkout", "-q", "--detach"], cwd=repo, check=True, capture_output=True)
        self.assertIsNone(bi.git_info(repo)["branch"])


class TestBuildInfo(unittest.TestCase):
    def setUp(self):
        bi.build_info.cache_clear()
        self.addCleanup(bi.build_info.cache_clear)

    def test_uses_live_git_without_stamp(self):
        with mock.patch.object(bi, "baked_stamp", return_value=None), \
                mock.patch.object(bi, "git_info", return_value={"branch": "preview", "commit": "abc1234", "date": "2026-01-02"}), \
                mock.patch.object(bi, "resolve_channel", wraps=bi.resolve_channel):
            info = bi.build_info()
        self.assertEqual((info["branch"], info["commit"], info["date"]), ("preview", "abc1234", "2026-01-02"))
        self.assertEqual(info["version"], version_info.APP_VERSION)
        self.assertIn(info["channel"], ("preview", "dev", "stable"))

    def test_baked_stamp_from_packaging_takes_precedence_over_git(self):
        stamp = types.ModuleType("sugo._build_stamp")
        stamp.BRANCH, stamp.COMMIT, stamp.DATE, stamp.CHANNEL = "main", "deb1234", "2026-03-04", "stable"
        with mock.patch.dict(sys.modules, {"sugo._build_stamp": stamp}), \
                mock.patch.object(bi, "git_info", side_effect=AssertionError("a gitet nem kell olvasni")):
            info = bi.build_info()
        self.assertEqual((info["branch"], info["commit"], info["date"], info["channel"]),
                         ("main", "deb1234", "2026-03-04", "stable"))

    def test_partial_stamp_falls_back_to_channel_resolution(self):
        stamp = types.ModuleType("sugo._build_stamp")
        stamp.BRANCH, stamp.COMMIT, stamp.DATE = "preview", "p123456", "2026-05-06"     # nincs CHANNEL
        with mock.patch.dict(sys.modules, {"sugo._build_stamp": stamp}):
            info = bi.build_info()
        self.assertEqual(info["commit"], "p123456")
        self.assertEqual(info["channel"], bi.resolve_channel(version_info.BUILD_CHANNEL, "preview"))

    def test_result_is_cached(self):
        with mock.patch.object(bi, "git_info", return_value={"branch": "dev", "commit": "c1", "date": "d1"}) as git, \
                mock.patch.object(bi, "baked_stamp", return_value=None):
            bi.build_info()
            bi.build_info()
        self.assertEqual(git.call_count, 1)


class TestAboutText(unittest.TestCase):
    INFO = {"version": "1.2.3", "channel": "stable", "branch": "main", "commit": "abc1234", "date": "2026-02-03"}

    def test_contains_version_build_and_environment(self):
        html = about_html(self.INFO)
        self.assertIn("<b>1.2.3</b>", html)
        self.assertIn("abc1234 · 2026-02-03", html)
        self.assertIn("ág: main", html)
        self.assertIn("Python " + sys.version.split()[0], html)
        self.assertIn("Qt ", html)
        self.assertIn("adatbázis-séma v", html)
        self.assertIn("Szabó Gergely", html)

    def test_channel_only_shown_when_not_stable(self):
        self.assertNotIn("(stable)", about_html(self.INFO))
        self.assertIn("<b>1.2.3</b> (dev)", about_html({**self.INFO, "channel": "dev"}))
        self.assertIn("<b>1.2.3</b> (preview)", about_html({**self.INFO, "channel": "preview"}))

    def test_without_git_data_no_build_line(self):
        html = about_html({"version": "1.2.3", "channel": "stable", "branch": None, "commit": None, "date": None})
        self.assertNotIn("Build:", html)
        self.assertIn("<b>1.2.3</b>", html)

    def test_branch_missing_but_commit_known(self):
        html = about_html({**self.INFO, "branch": None})
        self.assertIn("abc1234", html)
        self.assertNotIn("ág:", html)

    def test_html_is_escaped(self):
        html = about_html({**self.INFO, "branch": "<b>rossz</b>"})
        self.assertNotIn("<b>rossz</b>", html)
        self.assertIn("&lt;b&gt;rossz&lt;/b&gt;", html)

    def test_default_uses_real_version(self):
        bi.build_info.cache_clear()
        self.assertIn(version_info.APP_VERSION, about_html())


if __name__ == "__main__":
    unittest.main()
