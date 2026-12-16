"""Build JiYeon managed tools and prove C# runs in both editor and game."""
import argparse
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
        result = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, cwd=cwd, env=env, timeout=timeout)
    text = path.read_text(encoding="utf-8", errors="replace")
    if result.returncode or (marker and marker not in text) or "SCRIPT ERROR:" in text or "ERROR:" in text:
        raise SystemExit(f"{label} failed ({result.returncode}). See {path}\n{text[-1600:]}")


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
    }
}
""",
    }
    for name, contents in files.items():
        (folder / name).write_text(contents, encoding="utf-8")
    env = dict(os.environ, NUGET_PACKAGES=str(folder.parent / "packages"), DOTNET_CLI_TELEMETRY_OPTOUT="1")
    run("probe-build", ["dotnet", "build", "Probe.csproj"], folder, env)
    run("probe-editor", [EXE, "--headless", "--editor", "--quit-after", "120", "res://Probe.tscn"],
        folder, env, "B03_EDITOR_READY")
    run("probe-game", [EXE, "--headless", "--quit-after", "5"], folder, env, "B03_GAME_READY")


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
