"""Windows x64 preflight shared by RevCLI and RevGodot's build scripts."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import struct
import subprocess
import sys

MONO = Path(__file__).resolve().parents[3] / "modules/mono"
PINS = json.loads((MONO / "revDotnet.json").read_text(encoding="utf-8"))
SDK = PINS["sdk"]
RUNTIME = PINS["runtime"]
NATIVE = {"dotnet.exe", "coreclr.dll", "hostfxr.dll", "hostpolicy.dll", "clrjit.dll"}


class RevLockError(ValueError):
    pass


def revCheckFile(path, digest):
    if not path.is_file():
        raise RevLockError(f"REV_DOTNET_MISSING: {path}")
    with path.open("rb") as stream:
        if path.name.lower() in NATIVE:
            header = stream.read(64)
            if len(header) < 64 or header[:2] != b"MZ":
                raise RevLockError(f"REV_DOTNET_INVALID_PE: {path}")
            stream.seek(struct.unpack_from("<I", header, 60)[0])
            if stream.read(6) != b"PE\0\0\x64\x86":
                raise RevLockError(f"REV_DOTNET_ARCH: expected win-x64 {path}")
            stream.seek(0)
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != digest:
        raise RevLockError(f"REV_DOTNET_HASH: {path} SHA256={actual}")


def revCheckRoot(root):
    # The upstream host resolver chooses the newest hostfxr, even if several SDKs coexist.
    for folder in (root / "host/fxr").glob("*"):
        if folder.is_dir() and re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", folder.name):
            if tuple(map(int, folder.name.split("."))) > tuple(map(int, RUNTIME.split("."))):
                raise RevLockError(f"REV_DOTNET_HOST_VERSION: expected {RUNTIME}, found {folder.name}")
    for name, expected in PINS["files"].items():
        revCheckFile(root / name, expected)


def revCheckSdk(cwd, *, select=True):
    cli = shutil.which("dotnet")
    if not cli:
        raise RevLockError("DOTNET_NOT_FOUND")
    root = Path(cli).resolve().parent
    override = os.environ.get("DOTNET_ROOT_X64") or os.environ.get("DOTNET_ROOT")
    if override and Path(override).resolve() != root:
        raise RevLockError(f"REV_DOTNET_ROOT_INVALID: expected {root}")
    revCheckRoot(root)
    if select:
        version = subprocess.run([cli, "--version"], cwd=cwd, capture_output=True, timeout=15,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                 env=dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1"))
        if version.returncode or version.stdout.strip() != SDK.encode():
            raise RevLockError(f"REV_DOTNET_SDK_VERSION: expected {SDK} in {cwd}")
    return root


def revCheckPackage(cache):
    package = cache / "microsoft.netcore.app.runtime.win-x64" / RUNTIME / PINS["package"]
    revCheckFile(package, PINS["packageSha256"])
    return package


def revCheckPlayer(folder, assembly):
    options = json.loads((folder / f"{assembly}.runtimeconfig.json").read_text(encoding="utf-8"))["runtimeOptions"]
    if {"name": "Microsoft.NETCore.App", "version": RUNTIME} not in options.get("includedFrameworks", []):
        raise RevLockError(f"REV_DOTNET_RUNTIME_VERSION: expected {RUNTIME}")
    for name, digest in PINS["files"].items():
        if name.startswith(("host/", "shared/")):
            revCheckFile(folder / Path(name).name, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", action="store_true", help="Also check the export runtime NuGet archive")
    args = parser.parse_args()
    try:
        result = dict(rid=PINS["rid"], sdk=SDK, runtime=RUNTIME, root=str(revCheckSdk(MONO)))
        if args.package:
            cache = Path(os.getenv("NUGET_PACKAGES", Path.home() / ".nuget/packages"))
            result["package"] = str(revCheckPackage(cache))
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, RevLockError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
