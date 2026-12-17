"""Offline scaffolding and project-scoped Windows headless editor sessions."""
import hashlib
import hmac
import secrets
import json
import os
import re
import socket
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from xml.sax.saxutils import quoteattr

import revDotnet

HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def failure(code, message):
    return {"success": False, "issues": [code], "message": message}


def create(args):
    root = args.project.resolve()
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        return failure("TARGET_NOT_EMPTY", "Select a new or empty directory.")
    editor = args.editor.resolve()
    feed = editor.parent / "GodotSharp/Tools/nupkgs"
    packages = list(feed.glob("Godot.NET.Sdk.*.nupkg"))
    if len(packages) != 1:
        return failure("LOCAL_SDK_UNRESOLVED", str(feed))
    version = packages[0].stem.removeprefix("Godot.NET.Sdk.")
    if not re.fullmatch(r"[\w.+-]+", version):
        return failure("INVALID_SDK_VERSION", version)
    name = args.name
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", name) or name.upper() in {
        "CON", "AUX", "NUL", "PRN", "MAIN", *(f"{p}{n}" for p in ("COM", "LPT") for n in range(1, 10))
    }:
        return failure("INVALID_ASSEMBLY_NAME", "Use a short ASCII assembly identifier, e.g. RoomDemo.")
    files = {
        "global.json": (revDotnet.MONO / "global.json").read_text(encoding="utf-8"),
        "project.godot": f'''config_version=5
[application]
config/name="{name}"
config/features=PackedStringArray("4.9", "C#")
run/main_scene="res://Main.tscn"
[dotnet]
project/assembly_name="{name}"
[rendering]
renderer/rendering_method="gl_compatibility"
''',
        "Main.tscn": '''[gd_scene format=3]

[ext_resource type="Script" path="res://Main.cs" id="1"]

[node name="Main" type="Node2D"]
script = ExtResource("1")
''',
        "Main.cs": '''using Godot;

public partial class Main : Node2D
{
    public override void _Ready()
    {
        GD.Print("JiYeon 2D ready");
    }
}
''',
        f"{name}.csproj": f'''<Project Sdk="Godot.NET.Sdk/{version}">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <EnableDynamicLoading>true</EnableDynamicLoading>
    <RuntimeFrameworkVersion>{revDotnet.RUNTIME}</RuntimeFrameworkVersion>
    <RollForward>Disable</RollForward>
  </PropertyGroup>
</Project>
''',
        "NuGet.Config": f'''<configuration>
  <packageSources>
    <clear />
    <add key="JiYeon" value={quoteattr(str(feed))} />
  </packageSources>
</configuration>
''',
        ".gitignore": ".godot/\nbin/\nobj/\n",
    }
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent, prefix=".jiyeon-") as temp:
        stage = Path(temp) / "project"
        stage.mkdir()
        for path, content in files.items():
            (stage / path).write_text(content, encoding="utf-8")
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", NUGET_PACKAGES=str(Path(temp) / "packages"))
        revDotnet.revCheckSdk(stage)
        for command in (["new", "sln", "--format", "sln", "-n", name],
                        ["sln", name + ".sln", "add", name + ".csproj"],
                        ["build", name + ".csproj", "--configfile", "NuGet.Config"]):
            result = subprocess.run(["dotnet", *command], cwd=stage, env=env, capture_output=True,
                                    creationflags=HIDDEN, timeout=120, text=True, errors="replace")
            if result.returncode:
                return failure("PROJECT_BUILD_FAILED", (result.stdout + result.stderr)[-1800:])
        # Publish with exclusive writes. Keep unrelated files intact on a concurrent create.
        root.mkdir(exist_ok=True)
        if any(root.iterdir()):
            return failure("TARGET_NOT_EMPTY", str(root))
        for path in [name + ".sln", *files]:
            with (root / path).open("xb") as out:
                out.write((stage / path).read_bytes())
    return dict(success=True, engine="godot", project=str(root), assembly=name, sdk=version, buildVerified=True)


def build(project, csproj, state, editor, env):
    result = subprocess.run(["dotnet", "build", csproj, "--source", str(editor.parent / "GodotSharp/Tools/nupkgs")],
                            cwd=project, env=env, capture_output=True, creationflags=HIDDEN,
                            timeout=120, text=True, encoding="utf-8", errors="replace")
    (state / "build.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        return failure("PROJECT_BUILD_FAILED", (result.stdout + result.stderr)[-1800:])


def revPacket(key, request):
    body = json.dumps(request, separators=(",", ":")).encode("ascii")
    tag = hmac.digest(key, b"request:" + body, "sha256").hex().encode()
    return tag + b" " + body + b"\n"


def editor_status(record, action="editor.status", request_id=None, baseline=None, params=None, plan=None):
    """Request fresh evidence from the editor thread. Never infer readiness from a PID."""
    port = record.get("port")
    if not isinstance(port, int) or not 0 < port < 65536:
        return failure("BRIDGE_UNAVAILABLE", "Restart this CLI session with an A04 editor.")
    if not re.fullmatch("[0-9a-f]{64}", record.get("key", "")):
        return failure("BRIDGE_UPGRADE_REQUIRED", "Stop the old session and reconnect with A04.")
    key = bytes.fromhex(record["key"])
    if request_id is None:
        request_id = uuid.uuid4().hex
    if not re.fullmatch("[0-9a-f]{32}", request_id):
        return failure("INVALID_REQUEST_ID", "Expected 32 lowercase hex characters.")
    request = dict(session=record["session"], requestId=request_id, action=action,
                   nonce=secrets.token_hex(16), expires=str(int(time.time() * 1000) + 5000))
    if baseline is not None:
        request["baseline"] = str(baseline)
    if action == "rev_call":
        request.update(target=params["target"], method=params["action"], arguments=params.get("arguments", {}))
    deadline = time.monotonic() + 5
    if plan:
        if plan["session"] != record["session"]:
            return failure("STALE_SESSION", "Plan editor session changed.")
        request.update(planVersion=plan["version"], polling=plan["polling"])
        deadline = min(deadline, plan["deadline"])
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return failure("ConditionTimeout", "Step deadline expired before dispatch.")
        request["expires"] = str(int((time.time() + remaining) * 1000))
    packet = revPacket(key, request)
    if len(packet) > 1024:
        return failure("REQUEST_TOO_LARGE", "Signed packet exceeds the 1024 byte limit.")
    operation = request.get("method", action)
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=min(3, max(.001, deadline - time.monotonic()))) as conn:
            conn.sendall(packet)
            buf = bytearray()
            while len(buf) < 32768 and time.monotonic() < deadline:
                conn.settimeout(max(.001, deadline - time.monotonic()))
                chunk = conn.recv(32768 - len(buf))
                if not chunk:
                    break
                buf.extend(chunk)
                if b"\n" in buf:
                    break
        tag, _, body = bytes(buf).removesuffix(b"\n").partition(b" ")
        if not hmac.compare_digest(tag, hmac.digest(key, b"reply:" + packet[:64] + body, "sha256").hex().encode()):
            if not buf or operation in {"rev.session.mark", "editor.recompile"}:
                raise ValueError("Missing or invalid signed reply")
            return failure("BRIDGE_MISMATCH", "Invalid response signature.")
        reply = json.loads(body)
        if (not isinstance(reply, dict) or type(reply.get("success")) is not bool
                or reply.get("requestId") != request_id or reply.get("session") != record["session"]
                or reply.get("pid") != record["pid"] or reply.get("protocol") != 2
                or reply.get("mainThread") is not True or reply.get("engine") != "godot"
                or reply.get("bridgeReady") is not True or not isinstance(reply.get("frame"), int)
                or not isinstance(reply.get("project"), str) or Path(reply["project"]) != Path(record["project"])):
            return failure("BRIDGE_MISMATCH", "Editor reply did not match this project session.")
        if not reply["success"]:
            reply["issues"] = [reply["error"]]
        return dict(reply, project=record["project"], lastLaunchBuild=record.get("lastLaunchBuild"))
    except (OSError, ValueError) as exc:
        if plan and plan["polling"] and isinstance(exc, TimeoutError) and time.monotonic() >= plan["deadline"]:
            return failure("ConditionTimeout", "Read deadline elapsed")
        if operation in {"rev.session.mark", "editor.recompile"}:
            return dict(failure("OUTCOME_UNKNOWN", "Query rev.request.status before any retry."),
                        requestId=request.get("arguments", {}).get("requestId", request_id), session=record["session"])
        return failure("BRIDGE_UNAVAILABLE", str(exc))


def connect(args, report):
    import msvcrt
    import psutil

    project = Path(report["project"])
    editor = args.editor.resolve()
    if editor.name.endswith(".console.exe"):
        return failure("USE_GUI_BINARY_HEADLESS", "Use the main .exe, not its console wrapper.")
    key = hashlib.sha256(os.path.normcase(str(project)).encode()).hexdigest()
    state = Path(os.environ["LOCALAPPDATA"]) / "JiYeon/RevCLI" / key
    state.mkdir(parents=True, exist_ok=True)
    with (state / "lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return failure("SESSION_BUSY", "Retry after the pending project operation.")
        path = state / "session.json"
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        if old is not None:
            if (not isinstance(old, dict) or type(old.get("pid")) is not int or old["pid"] <= 0
                    or old.get("project") != str(project) or old.get("headless") is not True
                    or not isinstance(old.get("created"), (float, int))
                    or not re.fullmatch("[0-9a-f]{32}", str(old.get("session", "")))):
                return failure("INVALID_SESSION", str(path))
            try:
                proc = psutil.Process(old["pid"])
                if proc.create_time() == old["created"]:
                    if (Path(proc.exe()) != editor or Path(proc.cwd()) != project
                            or proc.cmdline()[1:] != arguments(project, old["session"])):
                        return failure("SESSION_MISMATCH", "Refusing to attach to an unverified process.")
                    if args.command == "stop":
                        if args.session != old["session"]:
                            return failure("STALE_SESSION", "Specify the current session ID.")
                        build_state = editor_status(old, "rev_call", params={
                            "target": "editor", "action": "editor.compilation"
                        })
                        if build_state.get("state") == "running":
                            return failure("BUILD_BUSY", "Wait for compilation to finish before stopping.")
                        proc.terminate()
                        proc.wait(timeout=10)
                        path.unlink()
                        return dict(success=True, stopped=old["session"])
                    if args.command in {"rev.session.mark", "rev.request.status"}:
                        if args.session != old["session"]:
                            return failure("STALE_SESSION", "Do not replay a write across sessions.")
                        return editor_status(old, args.command, args.request_id, getattr(args, "baseline", None))
                    if args.command in {"rev_discover", "rev_call"}:
                        return editor_status(old, args.command, params=args.params, plan=getattr(args, "plan", None))
                    live = editor_status(old)
                    if args.command == "editor.status" or not live["success"]:
                        return live
                    old.pop("key", None)
                    return dict(old, success=True, reused=True, bridgeReady=True, frame=live["frame"])
            except psutil.NoSuchProcess:
                pass
            except psutil.Error as exc:
                return failure("PROCESS_CHECK_FAILED", str(exc))
        if args.command != "connect" or args.no_launch:
            return failure("SESSION_OFFLINE", str(project))
        csproj = report["csproj"][0]
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
                   NUGET_PACKAGES=str(state / "packages"), DOTNET_CLI_UI_LANGUAGE="en-US",
                   DOTNET_CLI_FORCE_UTF8_ENCODING="1", VSLANG="1033")
        failed = build(project, csproj, state, editor, env)
        session = uuid.uuid4().hex
        secret = secrets.token_hex(32)
        log = state / "editor.log"
        with log.open("wb") as stream:
            child = subprocess.Popen([editor, *arguments(project, session)], cwd=project,
                                     stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                                     creationflags=HIDDEN, env=dict(
                                         env, JIYEON_EDITOR_SESSION=session, REV_EDITOR_KEY=secret,
                                         REV_DOTNET_PATH=report["dotnet"]["path"], REV_BUILD_OK="0" if failed else "1",
                                         REV_PROJECT_FILE=csproj, REV_EDITOR_LOG=str(log),
                                         REV_BUILD_LOG=str(state / "build.log")))
        saved = False
        try:
            created = psutil.Process(child.pid).create_time()
            deadline = time.monotonic() + args.timeout
            while child.poll() is None and time.monotonic() < deadline:
                text = log.read_text(encoding="utf-8", errors="replace")
                plain = re.sub(r"\x1b\[[0-9;]*m", "", text)
                endpoint = re.search(r"JIYEON_EDITOR_PORT=(\d+)", plain)
                if endpoint and re.search(r"\[\s*DONE\s*\]\s*loading_editor_layout", plain):
                    record = dict(key=secret, engine="godot", project=str(project), editor=str(editor), pid=child.pid,
                                  created=created, session=session, headless=True, port=int(endpoint[1]), log=str(log),
                                  lastLaunchBuild=failed or {"success": True})
                    live = editor_status(record)
                    if not live["success"]:
                        return live
                    temp = path.with_suffix(".tmp")
                    temp.write_text(json.dumps(record), encoding="utf-8")
                    temp.replace(path)
                    record.pop("key")
                    saved = True
                    return dict(record, success=True, reused=False, recovered=bool(old), bridgeReady=True, frame=live["frame"])
                time.sleep(.2)
            return failure("EDITOR_NOT_READY", str(log))
        except psutil.NoSuchProcess:
            return failure("EDITOR_EXITED", str(log))
        finally:
            if not saved:
                if child.poll() is None:
                    child.terminate()
                    child.wait(timeout=10)


def arguments(project, session):
    return ["--headless", "--editor", "--path", str(project), "--", "jiyeon-session=" + session]
