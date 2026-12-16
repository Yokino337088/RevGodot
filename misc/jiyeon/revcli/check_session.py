"""Explicit Windows headless integration test for A02."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import psutil

CLI = Path(__file__).with_name("rev.py").resolve()


class SessionTest(unittest.TestCase):
    def test_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "测试 Room"
            root.mkdir()
            env = dict(os.environ, LOCALAPPDATA=tmp)

            def call(*args, error=None):
                result = subprocess.run([sys.executable, "-B", CLI, "--project", root, *args],
                                        env=env, capture_output=True, encoding="utf-8",
                                        creationflags=subprocess.CREATE_NO_WINDOW, timeout=260)
                self.assertEqual(result.returncode, int(bool(error)), result.stdout + result.stderr)
                data = json.loads(result.stdout)
                if error:
                    self.assertIn(error, data["issues"])
                else:
                    self.assertTrue(data["success"])
                return data

            call("project.create")
            call("project.create", error="TARGET_NOT_EMPTY")
            call("doctor")
            call("connect", "--no-launch", error="SESSION_OFFLINE")
            current = call("connect")
            try:
                first = current["session"]
                attached = call("connect", "--no-launch")
                self.assertTrue(attached["reused"])
                self.assertEqual((attached["session"], attached["pid"]), (first, current["pid"]))
                proc = psutil.Process(current["pid"])
                self.assertIn("--headless", proc.cmdline())
                self.assertIn("jiyeon-session=" + first, proc.cmdline())
                proc.terminate()
                proc.wait(10)
                current = None
                call("connect", "--no-launch", error="SESSION_OFFLINE")
                current = call("connect")
                self.assertTrue(current["recovered"])
                self.assertNotEqual(first, current["session"])
                call("stop", "--session", first, error="STALE_SESSION")
            finally:
                if current:
                    call("stop", "--session", current["session"])
            call("connect", "--no-launch", error="SESSION_OFFLINE")


if __name__ == "__main__":
    unittest.main()
