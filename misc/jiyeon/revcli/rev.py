"""JiYeon RevCLI for Windows x64. Editor sessions are headless only."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import revDotnet

ROOT = Path(__file__).resolve().parents[3]
EDITOR = ROOT / "bin/godot.windows.editor.x86_64.mono.exe"


def identify(path, engine, issues):
    path = path.resolve()
    if path.is_file() and path.name == "project.godot":
        path = path.parent
    if not path.is_dir():
        issues.append("PROJECT_PATH_INVALID")
        return None
    for folder in (path, *path.parents):
        godot = (folder / "project.godot").is_file()
        unity = (folder / "Assets").is_dir() and (folder / "ProjectSettings/ProjectVersion.txt").is_file()
        if godot and unity and engine != "godot":
            issues.append("AMBIGUOUS_ENGINE")
            return None
        if godot:
            return folder
        if unity or (folder / ".git").exists():
            break
    issues.append("GODOT_PROJECT_NOT_FOUND")
    return None


def sdk_info(project, issues):
    dotnet = shutil.which("dotnet")
    if not dotnet:
        issues.append("DOTNET_NOT_FOUND")
        return {}
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
               DOTNET_NOLOGO="1", DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1")
    info = {"path": dotnet, "requiredSdk": revDotnet.SDK, "requiredRuntime": revDotnet.RUNTIME,
            "rid": revDotnet.PINS["rid"]}
    try:
        revDotnet.revCheckSdk(project, select=False)
        for option in ("--list-sdks", "--version"):
            result = subprocess.run([dotnet, option], cwd=project, env=env, capture_output=True, text=True,
                                    errors="replace", timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode:
                issues.append("CHECK_GLOBAL_JSON" if option == "--version" else "SDK_QUERY_FAILED")
                return info
            if option == "--list-sdks":
                info["installed"] = re.findall(r"(?m)^(\d+\.\d+\.\d+\S*)\s+\[", result.stdout)
                if not any(v.startswith("10.") for v in info["installed"]):
                    issues.append("DOTNET_10_SDK_MISSING")
                    return info
            else:
                info["selected"] = result.stdout.strip()
                if info["selected"] != revDotnet.SDK:
                    issues.append("CHECK_GLOBAL_JSON")
    except revDotnet.RevLockError as exc:
        info["diagnostic"] = str(exc)
        issues.append(str(exc).split(":")[0])
    except (OSError, subprocess.TimeoutExpired) as exc:
        info["diagnostic"] = str(exc)
        issues.append("SDK_QUERY_FAILED")
    return info


def doctor(args):
    issues = []
    project = identify(args.project, args.engine, issues)
    result = dict(success=False, engine=None, project=None, issues=issues, offline=True)
    if project is None:
        result["message"] = "请选择包含 project.godot 的工程目录。双引擎同根时显式指定 --engine godot。"
        return result
    result.update(engine="godot", project=str(project))
    config = (project / "project.godot").read_text(encoding="utf-8-sig")
    if not re.search(r"(?m)^config_version\s*=\s*5\s*(?:;.*)?$", config):
        issues.append("PROJECT_CONFIG_VERSION")
    editor = args.editor.resolve()
    result["editor"] = str(editor)
    sharp = editor.parent / "GodotSharp"
    files = [editor, sharp / "Tools/GodotTools.dll"]
    files += [sharp / "Api/Debug" / name for name in
              ("GodotSharp.dll", "GodotSharpEditor.dll", "GodotPlugins.dll", "GodotPlugins.runtimeconfig.json")]
    result["missingFiles"] = [str(f) for f in files if not f.is_file() or not f.stat().st_size]
    if result["missingFiles"]:
        issues.append("EDITOR_OR_BINDINGS_MISSING")
    result["dotnet"] = sdk_info(project, issues)
    projects = sorted(project.glob("*.csproj"))
    match = re.search(r'(?m)^project/assembly_name\s*=\s*"([^"]+)"', config)
    if match:
        projects = [p for p in projects if p.stem == match[1]]
    result["csproj"] = [p.name for p in projects]
    if not projects:
        issues.append("CSPROJ_MISSING")
    elif len(projects) > 1:
        issues.append("AMBIGUOUS_CSPROJ")
    else:
        cs = projects[0]
        tree = ET.parse(cs)
        sdk = tree.getroot().get("Sdk", "")
        result["projectSdk"] = sdk
        result["target"] = tree.findtext(".//TargetFramework")
        if result["target"] != "net10.0":
            issues.append("EXPECTED_NET10")
        if not re.fullmatch(r"Godot\.NET\.Sdk/[\w.+-]+", sdk):
            issues.append("EXPECTED_GODOT_SDK")
        else:
            version = sdk.split("/")[1]
            pkg = sharp / "Tools/nupkgs" / f"Godot.NET.Sdk.{version}.nupkg"
            if not pkg.is_file():
                issues.append("LOCAL_GODOT_SDK_MISSING")
        result["exportSolution"] = cs.with_suffix(".sln").is_file()
        if not result["exportSolution"]:
            result["warnings"] = ["SOLUTION_MISSING_FOR_EXPORT"]
    result["success"] = not issues
    if issues:
        result["message"] = "核对 B02 编辑器、B03 本地 SDK 与程序集、.NET 10 SDK 和项目配置。"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path)
    parser.add_argument("--engine", choices=["auto", "godot"], default="auto")
    parser.add_argument("--editor", type=Path, default=EDITOR)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor")
    commands.add_parser("editor.status")
    commands.add_parser("rev_run").add_argument("plan", type=Path)
    discover = commands.add_parser("rev_discover")
    discover.add_argument("--target", default="editor")
    discover.add_argument("--query", default="")
    discover.add_argument("--limit", type=int, default=20)
    discover.add_argument("--offset", type=int, default=0)
    call = commands.add_parser("rev_call")
    call.add_argument("action")
    call.add_argument("--target", default="editor")
    call.add_argument("--arguments", type=json.loads, default={})
    for action in ("rev.session.mark", "rev.request.status"):
        command = commands.add_parser(action)
        command.add_argument("--session", required=True)
        command.add_argument("--request-id", required=True)
        if action == "rev.session.mark":
            command.add_argument("--baseline", required=True, type=int)
    create = commands.add_parser("project.create")
    create.add_argument("--name", default="RoomDemo")
    connect = commands.add_parser("connect")
    connect.add_argument("--no-launch", action="store_true")
    connect.add_argument("--timeout", type=int, default=90)
    stop = commands.add_parser("stop")
    stop.add_argument("--session", required=True)
    args = parser.parse_args()
    if args.command == "project.create" and not args.project:
        parser.error("project.create requires an explicit --project")
    args.project = args.project or Path.cwd()
    try:
        if args.command == "doctor":
            result = doctor(args)
        else:
            import session
            if args.command == "project.create":
                result = session.create(args)
            elif args.command != "connect" or args.no_launch:
                issues = []
                project = identify(args.project, args.engine, issues)
                if not project:
                    result = dict(success=False, issues=issues)
                elif args.command in {"rev_discover", "rev_call", "rev_run"}:
                    from revHub import revInvoke
                    params = {k: v for k, v in vars(args).items() if k not in {"project", "engine", "editor", "command"}}
                    if args.command == "rev_run":
                        params = {"plan": json.loads(args.plan.read_text(encoding="utf-8-sig"))}
                    result = revInvoke(project, args.editor, args.command, params)
                else:
                    result = session.connect(args, {"project": str(project)})
            else:
                report = doctor(args)
                result = session.connect(args, report) if report["success"] else report
    except revDotnet.RevLockError as exc:
        result = dict(success=False, issues=[str(exc).split(":")[0]], message=str(exc))
    except ImportError as exc:
        result = dict(success=False, issues=["DEPENDENCY_MISSING"], message=str(exc))
    except (OSError, ValueError, KeyError, ET.ParseError, subprocess.TimeoutExpired) as exc:
        result = dict(success=False, issues=["INSPECTION_FAILED"], message=str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
