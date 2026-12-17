"""Build RevGodot managed tools and prove C# runs in both editor and game."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "jiyeon/revcli"))
import revDotnet

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "bin"
EXE = OUT / "godot.windows.editor.x86_64.mono.console.exe"
LOG = OUT / "b03"
SHARP = OUT / "GodotSharp"


def run(label, args, cwd=ROOT, env=None, marker=None, timeout=180):
    path = LOG / (label + ".log")
    print(label, path, flush=True)
    with path.open("wb") as log:
        result = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, cwd=cwd, env=env, timeout=timeout,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    text = path.read_text(encoding="utf-8", errors="replace")
    if result.returncode or (marker and marker not in text) or "SCRIPT ERROR:" in text or "ERROR:" in text:
        raise SystemExit(f"{label} failed ({result.returncode}). See {path}\n{text[-1600:]}")

    return text


def revCheckIdentity(text):
    def read(prefix):
        entries = [line[len(prefix):] for line in text.splitlines() if line.startswith(prefix)]
        if len(entries) != 1:
            raise ValueError(f"Expected exactly one {prefix} record")
        return json.loads(entries[0])

    native = read("REV_DOTNET_IDENTITY=")
    managed = read("REV_DOTNET_OBSERVED=")
    if (native["verified"] is not True or native["runtime"] != "CoreCLR" or native["rid"] != revDotnet.PINS["rid"]
            or native["pid"] != managed["pid"] or native["runtimeVersion"] != revDotnet.RUNTIME
            or managed["runtimeVersion"] != revDotnet.RUNTIME):
        raise ValueError("Inconsistent managed runtime identity")
    for name in ("coreclr", "hostfxr"):
        module = native[name]
        observed = managed[name]
        expected = next(v for k, v in revDotnet.PINS["files"].items() if k.endswith("/" + name + ".dll"))
        if (Path(module["path"]).resolve() != Path(observed["path"]).resolve()
                or module["sha256"] != expected or module["fileVersion"] != observed["fileVersion"]):
            raise ValueError(f"Loaded {name} differs from native evidence or pins")
    print("H02 verified", native["runtimeVersion"], native["coreclr"]["path"])


def check(folder):
    packages = SHARP / "Tools/nupkgs"
    prefix = "Godot.NET.Sdk."
    sdk, = packages.glob(prefix + "*.nupkg")
    version = sdk.stem[len(prefix):]
    print("Local SDK:", version)
    files = {
        "global.json": (revDotnet.MONO / "global.json").read_text(encoding="utf-8"),
        "NuGet.Config": f"""<configuration><packageSources><clear/>
<add key="JiYeon" value={quoteattr(str(packages))}/></packageSources></configuration>""",
        "Probe.csproj": f"""<Project Sdk="Godot.NET.Sdk/{version}">
<PropertyGroup><TargetFramework>net10.0</TargetFramework><EnableDynamicLoading>true</EnableDynamicLoading>
</PropertyGroup></Project>""",
        "project.godot": """config_version=5
[application]
config/name="Probe"
config/features=PackedStringArray("4.9", "C#")
run/main_scene="res://Probe.tscn"
[dotnet]
project/assembly_name="Probe"
""",
        "Probe.tscn": """[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://Probe.cs" id="1"]

[node name="Probe" type="Node2D"]
script = ExtResource("1")
""",
        "Probe.cs": """using Godot;

[Tool]
public partial class Probe : Node2D
{
    public override void _Ready()
    {
        if (!IsInsideTree()) return;
        GD.Print(Engine.IsEditorHint() ? "B03_EDITOR_READY" : "B03_GAME_READY");
        GD.Print(System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription);
        using var process = System.Diagnostics.Process.GetCurrentProcess();
        var identity = new System.Collections.Generic.Dictionary<string, object>
        {
            ["pid"] = process.Id,
            ["runtimeVersion"] = System.Environment.Version.ToString()
        };
        foreach (System.Diagnostics.ProcessModule module in process.Modules)
        {
            var name = System.IO.Path.GetFileNameWithoutExtension(module.ModuleName).ToLowerInvariant();
            if (name != "coreclr" && name != "hostfxr") continue;
            var info = module.FileVersionInfo;
            identity.Add(name, new {
                path = module.FileName,
                fileVersion = $"{info.FileMajorPart}.{info.FileMinorPart}.{info.FileBuildPart}.{info.FilePrivatePart}"
            });
        }
        GD.Print("REV_DOTNET_OBSERVED=", System.Text.Json.JsonSerializer.Serialize(identity));
    }
}
""",
    }
    for name, contents in files.items():
        (folder / name).write_text(contents, encoding="utf-8")
    env = dict(os.environ, NUGET_PACKAGES=str(folder.parent / "packages"), DOTNET_CLI_TELEMETRY_OPTOUT="1")
    run("probe-build", ["dotnet", "build", "Probe.csproj"], folder, env)
    editor = run("probe-editor", [EXE, "--headless", "--editor", "--quit-after", "120", "res://Probe.tscn"],
        folder, env, "B03_EDITOR_READY")
    revCheckIdentity(editor)
    game = run("probe-game", [EXE, "--headless", "--quit-after", "5"], folder, env, "B03_GAME_READY")
    revCheckIdentity(game)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    revDotnet.revCheckSdk(revDotnet.MONO)
    LOG.mkdir(exist_ok=True)
    if not args.verify_only:
        run("glue", [EXE, "--headless", "--generate-mono-glue", "./modules/mono/glue"])
        run("build", [sys.executable, "modules/mono/build_scripts/build_assemblies.py",
                      "--godot-output-dir=./bin", "--godot-platform=windows"], timeout=1200)
    with tempfile.TemporaryDirectory(dir=LOG) as temp:
        project = Path(temp) / "project"
        project.mkdir()
        check(project)
    print("B03 passed")


if __name__ == "__main__":
    main()
