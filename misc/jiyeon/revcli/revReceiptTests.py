"""Offline protocol tests for lost and mismatched replies."""
import hmac
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import session


class RevReceiptTests(unittest.TestCase):
    def setUp(self):
        self.record = dict(session="a" * 32, key="b" * 64, pid=1, project=str(Path.cwd()), port=12345)

    @patch("session.socket.create_connection")
    def test_timeout_never_resends(self, connect):
        conn = connect.return_value.__enter__.return_value
        conn.recv.side_effect = TimeoutError()
        result = session.editor_status(self.record, "rev.session.mark", "e" * 32, 0)
        self.assertEqual(result["issues"], ["OUTCOME_UNKNOWN"])
        self.assertEqual(result["requestId"], "e" * 32)
        conn.sendall.assert_called_once()

    @patch("session.socket.create_connection")
    def test_compile_timeout_keeps_business_id(self, connect):
        conn = connect.return_value.__enter__.return_value
        conn.recv.side_effect = TimeoutError()
        args = dict(session=self.record["session"], requestId="d" * 32, baseline=0)
        params = dict(target="editor", action="editor.recompile", arguments=args)
        result = session.editor_status(self.record, "rev_call", params=params)
        self.assertEqual(result["issues"], ["OUTCOME_UNKNOWN"])
        self.assertEqual(result["requestId"], args["requestId"])
        conn.sendall.assert_called_once()

    @patch("session.socket.create_connection")
    def test_reply_cannot_be_reused(self, connect):
        conn = connect.return_value.__enter__.return_value
        saved = []

        def read(size):
            if not saved:
                packet = conn.sendall.call_args.args[0]
                data = dict(success=True, session=self.record["session"], requestId="c" * 32, pid=1,
                            project=self.record["project"], mainThread=True, frame=12,
                            bridgeReady=True, protocol=2, engine="godot")
                body = json.dumps(data).encode()
                mac = hmac.digest(bytes.fromhex(self.record["key"]), b"reply:" + packet[:64] + body, "sha256")
                saved.append(mac.hex().encode() + b" " + body + b"\n")
            return saved[0]

        conn.recv.side_effect = read
        with patch("session.time.time", return_value=1234567890):
            first = session.editor_status(self.record, "rev.request.status", "c" * 32)
            second = session.editor_status(self.record, "rev.request.status", "c" * 32)
        self.assertTrue(first["success"])
        self.assertEqual(second["issues"], ["BRIDGE_MISMATCH"])


if __name__ == "__main__":
    unittest.main()
