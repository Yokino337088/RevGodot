"""Export and run the B04 C# smoke project with local Windows x64 templates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.sax.saxutils import quoteattr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "jiyeon/revcli"))
import revDotnet

BIN = Path(__file__).resolve().parents[2] / "bin"
EDITOR = BIN / "godot.windows.editor.x86_64.mono.console.exe"
FEED = BIN / "GodotSharp/Tools/nupkgs"


def template(mode):
    return BIN / f"godot.windows.template_{mode}.x86_64.mono.exe"


def create_project(project):
    sdk, = FEED.glob("Godot.NET.Sdk.*.nupkg")
    version = sdk.stem.removeprefix("Godot.NET.Sdk.")
    cache = Path(os.getenv("NUGET_PACKAGES", Path.home() / ".nuget/packages"))
    files = {
        "global.json": (revDotnet.MONO / "global.json").read_text(encoding="utf-8"),
        "NuGet.Config": f"""<configuration><packageSources><clear/>
<add key="JiYeon" value={quoteattr(str(FEED))}/>
<add key="LocalRuntime" value={quoteattr(str(cache))}/>
</packageSources></configuration>""",
        "Probe.csproj": f"""<Project Sdk="Godot.NET.Sdk/{version}">
<PropertyGroup><TargetFramework>net10.0</TargetFramework><EnableDynamicLoading>true</EnableDynamicLoading>
<RuntimeFrameworkVersion>{revDotnet.RUNTIME}</RuntimeFrameworkVersion><RollForward>Disable</RollForward>
</PropertyGroup></Project>""",
        "project.godot": """config_version=5
[application]
config/name="Probe"
config/features=PackedStringArray("4.9", "C#")
run/main_scene="res://Probe.tscn"
[dotnet]
project/assembly_name="Probe"
[rendering]
renderer/rendering_method="gl_compatibility"
""",
        "Probe.tscn": """[gd_scene format=3]

[ext_resource type="Script" path="res://Probe.cs" id="1"]

[node name="Probe" type="Node2D"]
script = ExtResource("1")
""",
        "Probe.cs": """using Godot;

public partial class Probe : Node2D
{
    public override void _Ready()
    {
        if (!IsInsideTree() || OS.HasFeature("editor") || DisplayServer.GetName() != "headless")
        {
            GetTree().Quit(1);
            return;
        }
        GD.Print("B04_READY_", OS.IsDebugBuild() ? "debug" : "release");
        GD.Print(System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription);
        GetTree().Quit();
    }
}
""",
        "export_presets.cfg": f"""[preset.0]
name="B04"
platform="Windows Desktop"
runnable=true
export_filter="all_resources"
include_filter=""
exclude_filter=""
export_path=""
[preset.0.options]
custom_template/debug="{template('debug').as_posix()}"
custom_template/release="{template('release').as_posix()}"
binary_format/architecture="x86_64"
binary_format/embed_pck=false
application/modify_resources=false
debug/export_console_wrapper=2
""",
    }
    for name, text in files.items():
        (project / name).write_text(text, encoding="utf-8")


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["both", "debug", "release", "prepare"], default="both")
    args = parser.parse_args()
    revDotnet.revCheckSdk(revDotnet.MONO)
    if args.mode != "prepare":
        revDotnet.revCheckPackage(Path(os.getenv("NUGET_PACKAGES", Path.home() / ".nuget/packages")))
    out = BIN / "b04"
    out.mkdir(exist_ok=True)
    workspace = Path(tempfile.mkdtemp(prefix="run-", dir=out))
    print(workspace, flush=True)
    project = workspace / "source"
    project.mkdir()
    create_project(project)
    env = dict(os.environ, NUGET_PACKAGES=str(workspace / "packages"), DOTNET_CLI_TELEMETRY_OPTOUT="1")

    def run(label, command, cwd=project, marker=None):
        log = workspace / (label + ".log")
        with log.open("wb") as f:
            result = subprocess.run(command, env=env, cwd=cwd, stdout=f, stderr=subprocess.STDOUT,
                                    timeout=300, creationflags=subprocess.CREATE_NO_WINDOW)
        text = log.read_text(encoding="utf-8", errors="replace")
        if result.returncode or "ERROR:" in text or (marker and marker not in text):
            raise SystemExit(f"Failed: {log}\n{text[-1200:]}")
        print(f"{label} OK", flush=True)

    run("solution", ["dotnet", "new", "sln", "--format", "sln", "-n", "Probe"])
    run("add", ["dotnet", "sln", "Probe.sln", "add", "Probe.csproj"])
    run("build", ["dotnet", "build", "Probe.csproj"])
    run("import", [EDITOR, "--headless", "--import"])
    if args.mode == "prepare":
        return
    results = {}
    for mode in (["debug", "release"] if args.mode == "both" else [args.mode]):
        target = workspace / mode
        target.mkdir()
        exe = target / "Probe.exe"
        run("export-" + mode, [EDITOR, "--headless", "--export-" + mode, "B04", exe])
        if digest(exe) != digest(template(mode)) or not exe.with_suffix(".pck").stat().st_size:
            raise SystemExit("Template or content mismatch")
        revDotnet.revCheckPlayer(target / "data_Probe_windows_x86_64", "Probe")
        run("play-" + mode, [target / "Probe.console.exe", "--headless", "--quit-after", "60"],
            target, "B04_READY_" + mode)
        results[mode] = dict(sha256=digest(exe), bytes=exe.stat().st_size)
    (workspace / "verified.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
