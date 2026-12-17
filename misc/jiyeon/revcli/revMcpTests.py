"""End-to-end test using the MCP Python SDK as a separate stdio client."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import time
import session
import uuid

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent


class RevMcpTests(unittest.TestCase):
    def test_native_hub(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, LOCALAPPDATA=tmp)
            project = Path(tmp) / "中文 Room"
            common = ["--project", str(project)]

            def cli(*args):
                output = subprocess.check_output(
                    [sys.executable, "-B", HERE / "rev.py", *common, *args],
                    env=env, timeout=240, creationflags=subprocess.CREATE_NO_WINDOW)
                return json.loads(output)

            async def verify():
                server = StdioServerParameters(command=sys.executable, env=env,
                                               args=["-B", str(HERE / "revMcp.py"), *common, "serve"])
                async with stdio_client(server) as (reader, writer), ClientSession(reader, writer) as client:
                    await client.initialize()
                    tools = await client.list_tools()
                    self.assertEqual({t.name for t in tools.tools}, {"rev_discover", "rev_call", "rev_run"})

                    async def invoke(tool, params, error=None):
                        result = await asyncio.wait_for(client.call_tool(tool, params), 12)
                        data = json.loads(result.content[0].text)
                        self.assertEqual(result.isError, bool(error), data)
                        if error:
                            self.assertIn(error, data["issues"])
                        if result.structuredContent is not None:
                            self.assertEqual(result.structuredContent, data)
                        return data

                    await invoke("rev_discover", {}, "SESSION_OFFLINE")
                    live = await asyncio.to_thread(cli, "connect")
                    try:
                        catalog = await invoke("rev_discover", {})
                        other = cli("rev_discover")
                        for key in ("project", "pid", "session", "actions", "capabilityVersion", "protocol"):
                            self.assertEqual(catalog[key], other[key])
                        self.assertEqual(catalog["session"], live["session"])
                        self.assertNotIn("key", catalog)
                        self.assertNotIn("lastLaunchBuild", catalog)
                        self.assertEqual({s["id"] for s in catalog["actions"]},
                                         {"editor.status", "rev.session.mark", "rev.request.status",
                                          "editor.compilation", "editor.console", "editor.recompile", "rev.runtime.identity"})
                        page = await invoke("rev_discover", dict(query="editor.status", limit=1))
                        self.assertEqual(page["actionTotal"], 1)
                        self.assertEqual(page["capabilityVersion"], catalog["capabilityVersion"])
                        status = await invoke("rev_call", dict(target="editor", action="editor.status"))
                        self.assertTrue(status["mainThread"])
                        self.assertEqual(status["capabilityVersion"], catalog["capabilityVersion"])
                        self.assertEqual(cli("rev_call", "editor.status")["pid"], status["pid"])
                        await invoke("rev_call", dict(target="editor", action="bogus"), "UNSUPPORTED_ACTION")
                        ticket = dict(session=live["session"], requestId=uuid.uuid4().hex, baseline=0)

                        async def mark(args, error=None):
                            return await invoke("rev_call", dict(target="editor", action="rev.session.mark",
                                                                 arguments=args), error)

                        await mark(dict(ticket, session="0" * 32), "STALE_SESSION")
                        await mark(dict(ticket, baseline=False), "INVALID_ARGUMENTS")
                        self.assertFalse((await mark(ticket))["replayed"])
                        replay = cli("rev.session.mark", "--session", live["session"], "--request-id",
                                     ticket["requestId"], "--baseline", "0")
                        self.assertTrue(replay["replayed"])
                        self.assertEqual(replay["revision"], 1)
                        lookup = dict(session=live["session"], requestId=ticket["requestId"])
                        receipt = await invoke("rev_call", dict(target="editor", action="rev.request.status",
                                                               arguments=lookup))
                        self.assertTrue(receipt["found"])
                        self.assertEqual(receipt["appliedRevision"], 1)
                        await invoke("rev_call", dict(target="editor", action="rev.session.mark",
                                                      arguments=dict(ticket, extra="invalid")), "INVALID_ARGUMENTS")
                        await mark(dict(ticket, baseline=1), "REQUEST_CONFLICT")
                        self.assertEqual(cli("editor.status")["revision"], 1)
                        async def read(action):
                            return await invoke("rev_call", dict(target="editor", action=action))

                        identity = (await read("rev.runtime.identity"))["identity"]
                        self.assertEqual(identity["pid"], live["pid"])
                        self.assertTrue(identity["verified"])
                        self.assertEqual(identity["runtime"], "CoreCLR")
                        self.assertEqual((await read("editor.compilation"))["state"], "succeeded")

                        async def compileProject(revision):
                            operation = dict(session=live["session"], requestId=uuid.uuid4().hex, baseline=revision)
                            args = dict(target="editor", action="editor.recompile", arguments=operation)
                            job = await invoke("rev_call", args)
                            self.assertEqual(job["jobId"], operation["requestId"])
                            self.assertTrue((await invoke("rev_call", args))["replayed"])
                            await mark(operation, "REQUEST_CONFLICT")
                            for _ in range(120):
                                state = await read("editor.compilation")
                                self.assertEqual(state["jobId"], job["jobId"])
                                if state["state"] != "running":
                                    return state
                                await asyncio.sleep(.25)
                            self.fail("Build did not finish")

                        source = project / "Main.cs"
                        good = source.read_text(encoding="utf-8")
                        source.write_text("#error REV_A06_FAILURE\n" + good, encoding="utf-8")
                        failed = await compileProject(1)
                        self.assertEqual(failed["state"], "failed", failed)
                        self.assertIn("REV_A06_FAILURE", (await read("editor.console"))["buildTail"])
                        diagnostic = failed["diagnostics"][0]
                        self.assertEqual(diagnostic["line"], 1)
                        self.assertEqual(diagnostic["column"], 8)
                        self.assertEqual(diagnostic["code"], "CS1029")
                        self.assertTrue(diagnostic["file"].endswith("Main.cs"))
                        source.write_text(good, encoding="utf-8")
                        fixed = await compileProject(2)
                        self.assertEqual(fixed["state"], "succeeded", fixed)
                        self.assertFalse(fixed["diagnostics"])
                        self.assertNotIn("REV_A06_FAILURE", (await read("editor.console"))["buildTail"])
                        refreshed = await invoke("rev_discover", {})
                        self.assertEqual(refreshed["session"], live["session"])
                        self.assertEqual(refreshed["revision"], 3)
                        self.assertEqual(refreshed["capabilityVersion"], cli("rev_discover")["capabilityVersion"])
                        record = json.loads(next(Path(tmp).rglob("session.json")).read_text(encoding="utf-8"))
                        guard = dict(session=live["session"], deadline=time.monotonic()+5,
                                     version=catalog["capabilityVersion"], polling=True)
                        params = dict(target="editor", action="rev.session.mark",
                                      arguments=dict(session=live["session"], requestId=uuid.uuid4().hex, baseline=3))
                        refused = session.editor_status(record, "rev_call", params=params, plan=guard)
                        self.assertEqual(refused["error"], "WRITE_POLL_FORBIDDEN")
                        refused = session.editor_status(record, "rev_call", params=params,
                                                        plan=dict(guard, version="stale", polling=False))
                        self.assertEqual(refused["error"], "CAPABILITIES_CHANGED")
                        self.assertEqual(cli("editor.status")["revision"], 3)
                        read_step = dict(target="editor", action="editor.status")
                        plan = {"steps": [dict(read_step, id="before"), dict(
                            target="editor", action="rev.session.mark",
                            arguments={"session": {"$ref": "before#/session"}, "requestId": uuid.uuid4().hex,
                                       "baseline": {"$ref": "before#/revision"}}),
                            dict(read_step, id="wait", until=dict(path="/revision", equals=999,
                                                                  timeoutSeconds=.45, intervalSeconds=.08)),
                            dict(read_step, id="skip")],
                            "finally": [dict(read_step, expect=[dict(path="/revision", equals=0)]),
                                        dict(target="editor", action="rev.session.mark", arguments=dict(
                                            session=live["session"], requestId=uuid.uuid4().hex, baseline=4),
                                            expect=[dict(path="/revision", equals=5)])]}
                        result = await invoke("rev_run", dict(plan=plan), "ConditionTimeout")
                        self.assertEqual(result["failedStep"], "wait")
                        self.assertEqual(len(result["steps"]), 3)
                        self.assertGreater(result["steps"][-1]["polls"], 1)
                        self.assertEqual(result["cleanup"][0]["error"], "AssertionFailed")
                        self.assertTrue(result["cleanup"][1]["response"]["success"])
                        success = {"steps": [dict(read_step, expect=[dict(path="/revision", equals=5)])]}
                        file = Path(tmp) / "plan.json"
                        file.write_text(json.dumps(success), encoding="utf-8")
                        self.assertTrue(cli("rev_run", str(file))["success"])
                        self.assertTrue((await invoke("rev_run", dict(plan=success)))["success"])
                        print("A07", result["error"], "polls", result["steps"][-1]["polls"], "cleanup", len(result["cleanup"]))
                        print("A06", diagnostic, fixed["state"])
                        print("RevHub", catalog["capabilityVersion"], "actions", catalog["actionTotal"])
                    finally:
                        cli("stop", "--session", live["session"])
                    await invoke("rev_discover", {}, "SESSION_OFFLINE")

            cli("project.create")
            asyncio.run(verify())


if __name__ == "__main__":
    unittest.main()
