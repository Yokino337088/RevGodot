"""Explicit Windows headless integration test for A02–A06."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
import time
import session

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
                initial = call("rev_call", "editor.compilation")
                self.assertEqual(initial["state"], "failed")
                self.assertTrue(any(e["file"].endswith("Main.cs") and "A03_INTENTIONAL_FAILURE" in e["message"]
                                    for e in initial["diagnostics"]), initial)
                self.assertEqual(call("rev_call", "rev.runtime.identity")["identity"]["pid"], current["pid"])
                console = call("rev_call", "editor.console")
                self.assertIn("A03_INTENTIONAL_FAILURE", console["buildTail"])
                self.assertIn("loading_editor_layout", console["editorTail"])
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
                record = json.loads(next(Path(tmp).rglob("session.json")).read_text(encoding="utf-8"))
                self.assertNotIn(record["key"], json.dumps([current, status]))
                self.assertNotIn(record["key"], Path(current["log"]).read_text(encoding="utf-8"))
                self.assertEqual(session.editor_status(record, "unknown")["error"], "UNSUPPORTED_ACTION")
                first_id = "a" * 32
                write = ["--session", current["session"], "--request-id", first_id]
                packet = dict(session=current["session"], requestId=first_id, action="rev.session.mark",
                              baseline="0", nonce="f"*32, expires=str(int(time.time()*1000)-1000))
                key = bytes.fromhex(record["key"])
                with socket.create_connection(address, timeout=5) as other:
                    other.sendall(session.revPacket(key, packet))
                    with other.makefile("rb") as stream:
                        reply = json.loads(stream.readline().partition(b" ")[2])
                        self.assertEqual(reply["error"], "DEADLINE_EXCEEDED")
                packet["expires"] = str(int(time.time()*1000)+5000)
                with socket.create_connection(address, timeout=5) as wrong_key:
                    wrong_key.sendall(session.revPacket(bytes(32), packet))
                    self.assertEqual(wrong_key.recv(1), b"")
                self.assertFalse(call("rev.request.status", *write)["found"])
                # Deliberately lose the reply. Query the receipt before retrying.
                with socket.create_connection(address, timeout=5) as lost:
                    lost.sendall(session.revPacket(key, packet))
                    self.assertTrue(lost.recv(1))
                receipt = call("rev.request.status", *write)
                self.assertEqual(receipt["appliedRevision"], 1)
                retry = call("rev.session.mark", *write, "--baseline", "0")
                self.assertTrue(retry["replayed"])
                self.assertEqual(retry["revision"], 1)
                call("rev.session.mark", *write, "--baseline", "1", error="REQUEST_CONFLICT")
                fresh = write[:-1] + ["b" * 32]
                call("rev.session.mark", *fresh, "--baseline", "0", error="STALE_BASELINE")
                self.assertEqual(call("rev.session.mark", *fresh, "--baseline", "1")["revision"], 2)
                self.assertEqual(call("rev.session.mark", *write, "--baseline", "0")["appliedRevision"], 1)
                self.assertEqual(call("editor.status")["revision"], 2)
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
                call("rev.session.mark", *write, "--baseline", "0", error="STALE_SESSION")
                self.assertEqual(call("editor.status")["revision"], 0)
                call("stop", "--session", first, error="STALE_SESSION")
            finally:
                if current:
                    call("stop", "--session", current["session"])
            call("connect", "--no-launch", error="SESSION_OFFLINE")


if __name__ == "__main__":
    unittest.main()
