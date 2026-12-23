"""CI (macOS): the oldest macOS each program and library of a built app accepts (B166, C354, 1.5.1).

    python packaging/check_macos_min.py dist/DJSync.app 11.0 --arch x86_64

Reads the Mach-O headers (LC_BUILD_VERSION / LC_VERSION_MIN_MACOSX): the version announced in the README and in
Info.plist is then the one the files really accept. Exit code 1, with GitHub error annotations, if a file needs a newer
macOS than the one given, or does not contain the wanted architecture.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path
from typing import Dict, List, Tuple

CPU = {0x01000007: "x86_64", 0x0100000C: "arm64"}
LC_VERSION_MIN_MACOSX, LC_BUILD_VERSION = 0x24, 0x32
Version = Tuple[int, int]


def _thin(data: bytes, at: int) -> Dict[str, Version]:
    magic = data[at:at + 4]
    if magic != b"\xcf\xfa\xed\xfe":                    # 64 bits, little endian: every Mac since 2006
        return {}
    cpu, _sub, _type, ncmds = struct.unpack_from("<iiII", data, at + 4)
    pos, found = at + 32, (0, 0)
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, pos)
        if cmd == LC_VERSION_MIN_MACOSX:
            v = struct.unpack_from("<I", data, pos + 8)[0]
            found = (v >> 16, (v >> 8) & 255)
        elif cmd == LC_BUILD_VERSION:
            platform, v = struct.unpack_from("<II", data, pos + 8)
            if platform == 1:
                found = (v >> 16, (v >> 8) & 255)
        pos += max(8, size)
    return {CPU.get(cpu, hex(cpu)): found}


def min_versions(path: Path) -> Dict[str, Version]:
    """{architecture: oldest macOS} of a Mach-O file ({} for any other file)."""
    data = path.read_bytes()
    if data[:4] == b"\xca\xfe\xba\xbe" and len(data) > 8:                       # universal file
        count = struct.unpack_from(">I", data, 4)[0]
        out: Dict[str, Version] = {}
        if count < 20:                                                         # (not a Java class)
            for i in range(count):
                out.update(_thin(data, struct.unpack_from(">iiIII", data, 8 + 20 * i)[2]))
        return out
    return _thin(data, 0) if len(data) > 32 else {}


def check(folder: Path, wanted: Version, arch: str) -> Tuple[int, List[str], Version]:
    """(number of files read, problems, highest version found)."""
    bad: List[str] = []
    count, top = 0, (0, 0)
    for f in sorted(folder.rglob("*")):
        if f.is_symlink() or not f.is_file():
            continue
        versions = min_versions(f)
        if not versions:
            continue
        count += 1
        name = f.relative_to(folder).as_posix()
        if arch not in versions:
            bad.append(f"{name}: no {arch} code ({', '.join(versions)})")
            continue
        top = max(top, versions[arch])
        if versions[arch] > wanted:
            bad.append(f"{name}: needs macOS {versions[arch][0]}.{versions[arch][1]}")
    return count, bad, top


def main(argv: List[str]) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("version")
    p.add_argument("--arch", default="arm64")
    p.add_argument("--report-only", action="store_true", help="one summary line, never fails on a newer version")
    a = p.parse_args(argv)
    major, _, minor = a.version.partition(".")
    count, bad, top = check(a.folder, (int(major), int(minor or 0)), a.arch)
    if a.report_only and count:
        print(f"::notice title=macOS version::{count} files read, {len(bad)} built for a newer macOS than {a.version} "
              f"(highest: {top[0]}.{top[1]}, {a.arch}); libraries still load when they use nothing newer")
        for b in bad:
            print("  " + b)
        return 0
    for b in bad:
        print(f"::error title=macOS {a.version}::{b}")
    print(f"::notice title=macOS version::{count} files read, all run from macOS {top[0]}.{top[1]} ({a.arch})"
          if count and not bad else f"{count} files read, {len(bad)} problem(s)")
    return 1 if bad or not count else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
