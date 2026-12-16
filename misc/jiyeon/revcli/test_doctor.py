"""Offline tests. No game process or project builds."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from argparse import Namespace
from subprocess import CompletedProcess

import rev


class DoctorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.args = Namespace(project=self.root, engine="auto", editor=self.root / "missing.exe")

    def unity(self):
        (self.root / "Assets").mkdir()
        (self.root / "ProjectSettings").mkdir()
        (self.root / "ProjectSettings/ProjectVersion.txt").touch()

    def test_mixed_root(self):
        self.unity()
        (self.root / "project.godot").touch()
        self.assertEqual(rev.doctor(self.args)["issues"], ["AMBIGUOUS_ENGINE"])
        self.assertEqual(rev.identify(self.root, "godot", []), self.root.resolve())

    def test_nested(self):
        self.unity()
        game = self.root / "房间"
        (game / "art").mkdir(parents=True)
        (game / "project.godot").touch()
        self.assertEqual(rev.identify(game / "art", "auto", []), game.resolve())
        self.assertEqual(rev.identify(game / "project.godot", "auto", []), game.resolve())
        self.assertEqual(rev.doctor(self.args)["issues"], ["GODOT_PROJECT_NOT_FOUND"])

    @patch("rev.shutil.which", return_value=None)
    def test_missing(self, _):
        (self.root / "project.godot").write_text("config_version=5")
        report = rev.doctor(self.args)
        self.assertFalse(report["success"])
        self.assertEqual(report["issues"], ["EDITOR_OR_BINDINGS_MISSING", "DOTNET_NOT_FOUND", "CSPROJ_MISSING"])

    @patch("rev.shutil.which", return_value="dotnet")
    @patch("rev.revDotnet.revCheckSdk")
    def test_sdk(self, _, check):
        for versions, expected in [(["8.0.426 [sdk]"], "DOTNET_10_SDK_MISSING"),
                                   (["10.0.402 [sdk]", "10.0.401"], "CHECK_GLOBAL_JSON")]:
            with patch("rev.subprocess.run", side_effect=[CompletedProcess([], 0, v) for v in versions]):
                issues = []
                rev.sdk_info(self.root, issues)
                self.assertEqual(issues, [expected])


if __name__ == "__main__":
    unittest.main()
