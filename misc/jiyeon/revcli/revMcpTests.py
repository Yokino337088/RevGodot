"""End-to-end test using the MCP Python SDK as a separate stdio client."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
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
                    self.assertEqual({t.name for t in tools.tools}, {"rev_discover", "rev_call"})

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
                                         {"editor.status", "rev.session.mark", "rev.request.status"})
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
                        print("RevHub", catalog["capabilityVersion"], "actions", catalog["actionTotal"])
                    finally:
                        cli("stop", "--session", live["session"])
                    await invoke("rev_discover", {}, "SESSION_OFFLINE")

            cli("project.create")
            asyncio.run(verify())


if __name__ == "__main__":
    unittest.main()
