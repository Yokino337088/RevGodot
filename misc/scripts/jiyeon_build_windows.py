"""Build JiYeon's Windows x64 editor or export template. Managed assemblies are built separately."""

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "bin/b02"
GITHUB = "https://github.com/godotengine"
NUGET = "https://www.nuget.org/api/v2/package"
# Windows x64 subset of install_accesskit.py, install_angle.py and install_d3d12_sdk_windows.py.
PACKAGES = {
    "accesskit": (
        f"{GITHUB}/godot-accesskit-c-static/releases/download/0.23.1/accesskit-c-0.23.1.zip",
        "b9b42ccf2443c880afdb69057347c0d359e10865e29c35bff92ef7a4981ec3f7",
        "accesskit-c-0.23.1/lib/windows/x86_64/msvc/static/accesskit.lib",
    ),
    "mesa-x86_64-msvc": (
        f"{GITHUB}/godot-nir-static/releases/download/25.3.1-3/godot-nir-static-x86_64-msvc-release.zip",
        "f7796c97657fab348774906dc938bb46fbfd1e45434244141fc8886e5e4b5530",
        "mesa-x86_64-msvc/bin/libNIR.windows.x86_64.lib",
    ),
    "angle-x86_64-msvc": (
        f"{GITHUB}/godot-angle-static/releases/download/chromium/8118.1/godot-angle-static-x86_64-msvc-release.zip",
        "8c837f3d583dbf699da857d86ae821b3759524f0e646eb6f9528ff5a09347993",
        "angle-x86_64-msvc/libANGLE.windows.x86_64.lib",
    ),
    "agility_sdk": (
        f"{NUGET}/Microsoft.Direct3D.D3D12/1.618.5",
        "0027fc24f947c48dbded13ada7d280be221eb651644e23a8a476f0f1f0a079dd",
        "agility_sdk/build/native/bin/x64/D3D12Core.dll",
    ),
    "pix": (
        f"{NUGET}/WinPixEventRuntime/1.0.240308001",
        "726acc93d6968e2146261a1e415521747d50ad69894c2b42b5d0d4c29fd66ec4",
        "pix/bin/x64/WinPixEventRuntime.lib",
    ),
}


def prepare():
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, (url, digest, expected) in PACKAGES.items():
        archive = CACHE / (name + ".zip")
        if not archive.exists():
            part = archive.with_suffix(".part")
            subprocess.run(["curl.exe", "-fLSs", "--retry", "3", "--max-time", "600", "-o", part, url], check=True)
            part.replace(archive)
        sha = hashlib.sha256()
        with archive.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                sha.update(block)
        if sha.hexdigest() != digest:
            raise SystemExit(f"SHA-256 mismatch. Inspect and move aside {archive} before retrying.")
        folder = expected.split("/")[0]
        if not (CACHE / folder).exists():
            with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
                stage = Path(tmp)
                with zipfile.ZipFile(archive) as package:
                    package.extractall(stage if name == "accesskit" else stage / folder)
                if name == "accesskit":
                    (stage / folder / "version").write_text("0.23.1", encoding="ascii")
                (stage / folder).rename(CACHE / folder)
        if not (CACHE / expected).is_file():
            raise SystemExit(f"Incomplete dependency in {CACHE / folder}")
    deps = CACHE / "python"
    if not all((deps / p).exists() for p in ("scons-4.11.1.dist-info", "zstandard-0.25.0.dist-info")):
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--target", deps, "SCons==4.11.1", "zstandard==0.25.0"],
            check=True,
        )
    return dict(os.environ, PYTHONPATH=str(deps))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-j", type=int, default=12)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--target", choices=("editor", "template_debug", "template_release"), default="editor")
    args = parser.parse_args()
    if sys.platform != "win32" or args.j < 1:
        parser.error("Windows and a positive job count are required.")
    env = prepare()
    subprocess.run([sys.executable, "-m", "SCons", "--version"], env=env, check=True)
    if args.prepare_only:
        return
    d = CACHE.as_posix()
    options = [
        f"-j{args.j}", "platform=windows", "arch=x86_64", f"target={args.target}",
        "optimize=none" if args.target == "editor" else "optimize=auto",
        f"accesskit_sdk_path={d}/accesskit-c-0.23.1", f"mesa_libs={d}/mesa", f"angle_libs={d}/angle",
        f"agility_sdk_path={d}/agility_sdk", f"pix_path={d}/pix",
    ]
    start = time.monotonic()
    subprocess.run([sys.executable, "-m", "SCons", *options], cwd=ROOT, env=env, check=True)
    exe = ROOT / f"bin/godot.windows.{args.target}.x86_64.mono.exe"
    flags = (ROOT / "modules/modules_enabled.gen.h").read_text(encoding="utf-8").splitlines()
    if "#define MODULE_MONO_ENABLED" not in flags or "#define MODULE_GDSCRIPT_ENABLED" in flags:
        raise SystemExit("Unexpected scripting modules")
    console = exe.with_suffix(".console.exe")
    version = subprocess.check_output([console, "--version"], cwd=ROOT, text=True, timeout=30).strip()
    if ".mono." not in version:
        raise SystemExit(f"Unexpected editor version: {version}")
    print(version)
    print(f"Built {args.target}: {exe} ({time.monotonic() - start:.1f}s)")


if __name__ == "__main__":
    main()
