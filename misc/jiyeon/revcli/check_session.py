"""Explicit Windows headless integration test for A02/A03."""
import json
import os
from pathlib import Path
import socket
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
            call("editor.status", error="SESSION_OFFLINE")
            source = root / "Main.cs"
            good = source.read_text(encoding="utf-8")
            source.write_text(good + "\n#error A03_INTENTIONAL_FAILURE\n", encoding="utf-8")
            current = call("connect")
            try:
                error = current["lastLaunchBuild"]
                self.assertFalse(error["success"])
                self.assertIn("A03_INTENTIONAL_FAILURE", error["message"])
                self.assertTrue(current["bridgeReady"])
                address = ("127.0.0.1", current["port"])
                with socket.create_connection(address, timeout=5) as slow:
                    slow.sendall(b"{")
                    status = call("editor.status")
                    self.assertTrue(status["mainThread"])
                    self.assertGreater(status["frame"], current["frame"])
                    self.assertEqual(status["pid"], current["pid"])
                    self.assertFalse(status["lastLaunchBuild"]["success"])
                with socket.create_connection(address, timeout=5) as wrong:
                    wrong.sendall(b'{"session":"bad","action":"editor.status"}\n')
                    self.assertEqual(wrong.recv(1), b"")
                with socket.create_connection(address, timeout=5) as other:
                    request = dict(session=current["session"], requestId="a"*32, action="unknown")
                    other.sendall(json.dumps(request).encode() + b"\n")
                    with other.makefile("rb") as stream:
                        self.assertEqual(json.loads(stream.readline())["error"], "UNSUPPORTED_ACTION")
                source.write_text(good, encoding="utf-8")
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
                self.assertTrue(call("editor.status")["lastLaunchBuild"]["success"])
                self.assertNotEqual(first, current["session"])
                call("stop", "--session", first, error="STALE_SESSION")
            finally:
                if current:
                    call("stop", "--session", current["session"])
            call("connect", "--no-launch", error="SESSION_OFFLINE")


if __name__ == "__main__":
    unittest.main()
