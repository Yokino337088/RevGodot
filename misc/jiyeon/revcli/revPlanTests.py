"""Offline coverage for RevGodot plan guards, cleanup and first failure."""
import io
import json
import threading
import unittest
from unittest.mock import patch

import revMcp
import session
from revPlan import revRun, revMatches


READ = dict(target="editor", action="editor.status")
WRITE = dict(target="editor", action="rev.session.mark", arguments={"baseline": 1})
CATALOG = dict(success=True, planProtocol=1, session="one", capabilityVersion="v1", actions=[
    dict(target="editor", id=READ["action"], readOnly=True, inputSchema=dict(required=[], properties={})),
    dict(target="editor", id=WRITE["action"], readOnly=False, inputSchema=dict(
        required=["baseline"], properties={"baseline": dict(type="integer", minimum=0, maximum=4096)})),
])


class RevPlanTests(unittest.TestCase):
    def test_preflight_before_any_mutation(self):
        for invalid in (dict(WRITE, until=dict(path="/success", equals=True)),
                        dict(READ, action="missing"), dict(READ, expect=[dict(path="bad", exists=True)]),
                        dict(WRITE, arguments={"baseline": {"$ref": "later#/revision"}}),
                        dict(READ, until=dict(path="/n", equals=1, timeoutSeconds=float("inf"))),
                        dict(WRITE, arguments={"baseline": True}), dict(READ, id="dup")):
            calls = []
            plan = {"steps": [dict(WRITE, id="dup")], "finally": [invalid]}
            result = revRun(plan, CATALOG, lambda *args: calls.append(args))
            self.assertEqual(result["issues"], ["INVALID_PLAN"])
            self.assertEqual(calls, [])

    def test_pointer_and_types(self):
        data = {"a/b": [{"~n": None}], "flag": True}
        self.assertTrue(revMatches(data, dict(path="/a~1b/0/~0n", exists=True)))
        self.assertTrue(revMatches(data, dict(path="/missing", exists=False)))
        self.assertFalse(revMatches(data, dict(path="/flag", equals=1)))

    def test_read_only_poll_then_typed_write(self):
        calls = []

        def run(args, guard):
            calls.append((args, guard))
            return dict(success=True, revision=len(calls))

        steps = [dict(READ, id="read", until=dict(path="/revision", equals=2, intervalSeconds=.05)),
                 dict(WRITE, arguments={"baseline": {"$ref": "read#/revision"}})]
        report = revRun({"steps": steps}, CATALOG, run)
        self.assertTrue(report["success"])
        self.assertEqual(calls[-1][0]["arguments"]["baseline"], 2)
        self.assertEqual([guard["polling"] for _, guard in calls], [True, True, False])

    def test_first_failure_survives_cleanup(self):
        def run(args, guard):
            raise OSError("offline")

        plan = {"steps": [READ, READ], "finally": [READ, READ]}
        result = revRun(plan, CATALOG, run)
        self.assertEqual(result["error"], "STEP_ERROR")
        self.assertEqual(result["failedPhase"], "steps")
        self.assertEqual(len(result["steps"]), 1)
        self.assertEqual(len(result["cleanup"]), 2)

    def test_cleanup_failure_alone_fails_plan(self):
        plan = {"steps": [READ], "finally": [dict(READ, expect=[dict(path="/missing", exists=True)])]}
        result = revRun(plan, CATALOG, lambda *_: {"success": True})
        self.assertEqual(result["failedPhase"], "finally")
        self.assertEqual(result["error"], "AssertionFailed")

    def test_cancel_runs_cleanup_without_cancel_token(self):
        token = threading.Event()

        def run(*_):
            token.set()
            return {"success": True}

        result = revRun({"steps": [READ, WRITE], "finally": [READ]}, CATALOG, run, token)
        self.assertTrue(result["cancelled"])
        self.assertTrue(result["cleanup"][0]["response"]["success"])
        self.assertEqual(len(result["steps"]), 1)

    def test_session_change_blocks_even_cleanup_writes(self):
        def run(args, guard):
            return session.editor_status(dict(session="two", port=1, key="0"*64), plan=guard)

        with patch("session.socket.create_connection") as connect:
            result = revRun({"steps": [READ], "finally": [WRITE]}, CATALOG, run)
            self.assertEqual(result["error"], "STALE_SESSION")
            self.assertEqual(result["cleanup"][0]["error"], "STALE_SESSION")
            connect.assert_not_called()

    def test_mcp_cancel_notification_reaches_worker(self):
        entered = threading.Event()
        finished = threading.Event()

        def rpc(method, params, **kwargs):
            return json.dumps(dict(jsonrpc="2.0", method=method, params=params, **kwargs)).encode()

        def stream():
            yield rpc("initialize", {}, id=1)
            yield rpc("tools/call", {"name": "rev_run", "arguments": {}}, id=2)
            self.assertTrue(entered.wait(2))
            yield rpc("notifications/cancelled", {"requestId": 2})
            self.assertTrue(finished.wait(2))

        def run(*args, cancel):
            entered.set()
            cancelled = cancel.wait(3)
            finished.set()
            return dict(success=False, cancelled=cancelled)

        with patch("revMcp.sys.stdin") as stdin, patch("revMcp.sys.stdout", new=io.StringIO()) as output, \
                patch("revMcp.revInvoke", side_effect=run):
            stdin.buffer = stream()
            revMcp.revServe(None, None)
            final = json.loads(output.getvalue().splitlines()[-1])
            self.assertTrue(final["result"]["structuredContent"]["cancelled"])


if __name__ == "__main__":
    unittest.main()
