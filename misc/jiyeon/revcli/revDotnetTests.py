"""Windows H01 lock checks. Never modify installed SDKs or shared package caches."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

import revDotnet as lock


class RevDotnetTests(unittest.TestCase):
    def testPackage(self):
        cache = Path(os.getenv("NUGET_PACKAGES", Path.home() / ".nuget/packages"))
        package = lock.revCheckPackage(cache)
        with tempfile.TemporaryDirectory() as temp:
            invalid = Path(temp) / package.relative_to(cache)
            invalid.parent.mkdir(parents=True)
            invalid.write_bytes(b"invalid")
            with self.assertRaisesRegex(lock.RevLockError, "REV_DOTNET_HASH"):
                lock.revCheckPackage(Path(temp))

    def testPinnedEditor(self):
        installed = lock.revCheckSdk(lock.MONO)
        editor = lock.MONO.parents[1] / "bin/godot.windows.editor.x86_64.mono.console.exe"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in lock.PINS["files"]:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(installed / name, root / name)
            lock.revCheckRoot(root)

            def reject(reason):
                result = subprocess.run([editor, "--headless", "--editor", "--quit"],
                                        cwd=root, env=dict(os.environ, DOTNET_ROOT_X64=str(root)),
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
                self.assertNotEqual(result.returncode, 0, result.stdout[-500:])
                self.assertIn(reason.encode(), result.stdout)
                self.assertNotIn(b"loading_editor_layout", result.stdout)

            other = root / "host/fxr/99.0.0"
            other.mkdir()
            host = root / f"host/fxr/{lock.RUNTIME}/hostfxr.dll"
            copy = other / host.name
            shutil.copyfile(host, copy)
            reject("REV_DOTNET_HOST_VERSION")
            copy.unlink()
            other.rmdir()
            clr = root / f"shared/Microsoft.NETCore.App/{lock.RUNTIME}/coreclr.dll"
            with clr.open("r+b") as stream:
                stream.seek(60)
                machine = struct.unpack("<I", stream.read(4))[0] + 4
                stream.seek(machine)
                stream.write(b"\x64\xaa")
            with self.assertRaisesRegex(lock.RevLockError, "REV_DOTNET_ARCH"):
                lock.revCheckRoot(root)
            reject("REV_DOTNET_ARCH")
            with clr.open("r+b") as stream:
                stream.seek(machine)
                stream.write(b"\x64\x86")
                stream.seek(0, 2)
                stream.write(b"modified")
            with self.assertRaisesRegex(lock.RevLockError, "REV_DOTNET_HASH"):
                lock.revCheckRoot(root)
            reject("REV_DOTNET_HASH")
            clr.unlink()
            reject("REV_DOTNET_MISSING")


if __name__ == "__main__":
    unittest.main()
