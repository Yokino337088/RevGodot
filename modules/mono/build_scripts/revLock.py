"""Embed the reviewed Windows pins into the editor, never learn hashes at launch."""
import json
import re
from pathlib import Path


def revGenerate(target, source, env):
    pins = json.loads(Path(str(source[0])).read_text(encoding="utf-8"))
    sdk = json.loads(Path(str(source[1])).read_text(encoding="utf-8"))["sdk"]
    if sdk != dict(version=pins["sdk"], rollForward="disable", allowPrerelease=False) or pins["rid"] != "win-x64":
        raise ValueError("RevGodot SDK lock mismatch")
    host = f"host/fxr/{pins['runtime']}/hostfxr.dll"
    required = {"dotnet.exe", host, f"sdk/{pins['sdk']}/dotnet.dll", f"sdk/{pins['sdk']}/MSBuild.dll"}
    required.update(f"shared/Microsoft.NETCore.App/{pins['runtime']}/{name}" for name in
                    ("coreclr.dll", "hostpolicy.dll", "clrjit.dll", "System.Private.CoreLib.dll"))
    if (set(pins["files"]) != required
            or not all(re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", pins[k]) for k in ("sdk", "runtime"))
            or not all(re.fullmatch("[0-9a-f]{64}", h) for h in [*pins["files"].values(), pins["packageSha256"]])
            or pins["package"] != f"microsoft.netcore.app.runtime.win-x64.{pins['runtime']}.nupkg"):
        raise ValueError("Invalid RevGodot runtime lock")
    lines = [
        "#pragma once",
        f'constexpr const char *RevHostPath = "{host}";',
        f'constexpr const char *RevRuntimeVersion = "{pins["runtime"]}";',
        "constexpr struct RevPin { const char *name; const char *digest; bool nativeImage; } RevFiles[] = {",
    ]
    for name, digest in pins["files"].items():
        native = Path(name).name in {"dotnet.exe", "coreclr.dll", "hostpolicy.dll", "hostfxr.dll", "clrjit.dll"}
        lines.append(f'    {{ "{name}", "{digest}", {str(native).lower()} }},')
    lines.append("};")
    Path(str(target[0])).write_text("\n".join(lines) + "\n", encoding="utf-8")
