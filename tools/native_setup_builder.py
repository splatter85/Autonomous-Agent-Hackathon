"""Build the opt-in native WinForms bootstrap from locked release inputs."""
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile

EXE = "Agent Desk Setup.exe"
SOURCE = "setup/native_windows/AgentDeskSetup.cs"
APP_MANIFEST = "setup/native_windows/AgentDeskSetup.manifest"
ICON = "tools/desk.ico"
GUIDE = "release/GUIDED_README_NATIVE.md"
BUILDER = "tools/native_setup_builder.py"
INPUTS = (SOURCE, APP_MANIFEST, ICON)
PROFILE = "agentdesk.windows-bootstrap-preview.v1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compiler():
    if os.name != "nt":
        raise OSError("Build the native bootstrap on Windows 11 or a qualified Windows builder.")
    root = Path(os.environ.get("SystemRoot", r"C:\Windows")).resolve(strict=True)
    csc = root / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    if not csc.is_file():
        raise OSError("The installed Windows .NET Framework C# compiler was not found.")
    return csc


def command(csc, sources, output, icon, manifest, *, main=None):
    args = [str(csc), "/nologo", "/noconfig", "/target:" + ("exe" if main else "winexe"),
            "/optimize+", "/debug-", "/platform:anycpu", "/codepage:65001", "/out:" + str(output),
            "/reference:System.dll", "/reference:System.Core.dll",
            "/reference:System.Windows.Forms.dll", "/reference:System.Drawing.dll",
            "/win32icon:" + str(icon), "/win32manifest:" + str(manifest)]
    if main:
        args += ["/main:" + main]
    return [*args, *map(str, sources)]


def gui_pe(data):
    """Check the released application is PE32/PE32+ with a GUI, not a shell script."""
    if len(data) < 256 or len(data) > 2_000_000 or data[:2] != b"MZ":
        return False
    offset = struct.unpack_from("<I", data, 60)[0]
    if offset > len(data) - 96 or data[offset:offset + 4] != b"PE\0\0":
        return False
    offset += 24
    magic = struct.unpack_from("<H", data, offset)[0]
    subsystem = struct.unpack_from("<H", data, offset + 68)[0]
    return magic in (0x10b, 0x20b) and subsystem == 2


def build(locked):
    csc = compiler()
    with tempfile.TemporaryDirectory(prefix="Agent Desk Native ") as scratch:
        root = Path(scratch)
        src, manifest, icon = (root / Path(p).name for p in INPUTS)
        for name, path in zip(INPUTS, (src, manifest, icon)):
            path.write_bytes(locked[name])
        exe = root / EXE
        subprocess.run(command(csc, [src], exe, icon, manifest), cwd=root, check=True,
                       timeout=40, stdin=subprocess.DEVNULL, capture_output=True)
        data = exe.read_bytes()
        if not gui_pe(data):
            raise ValueError("The generated bootstrap was not a Windows GUI executable.")
    meta = {"profile": PROFILE, "entry": EXE, "signature": "unsigned-preview",
            "generator": BUILDER, "inputSha256": {name: sha(locked[name]) for name in INPUTS},
            "compilerSha256": sha(csc.read_bytes())}
    return data, meta
