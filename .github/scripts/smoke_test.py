#!/usr/bin/env python3
"""Smoke test NusantaraPRJCT zip artifact BEFORE uploading / releasing."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import re
import struct
import sys
import zipfile
from pathlib import Path

EXPECTED_KERNEL_STRING = "NusantaraPRJCT Kernel by JR"
EXPECTED_LOCALVERSION = b"-NusantaraPRJCT"
EXPECTED_DEVICES = ("oriole", "raven", "bluejay")
MIN_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_BYTES = 256 * 1024 * 1024

LZ4_LEGACY_MAGIC = b"\x02\x21\x4c\x18"
LZ4_FRAME_MAGIC = b"\x04\x22\x4d\x18"
FDT_MAGIC = b"\xd0\x0d\xfe\xed"
DTBO_MAGIC = b"\xd7\xb7\xab\x1e"


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[bool | None, str, str]] = []
        self.failed = 0

    def check(self, ok: bool, name: str, detail: str = "") -> bool:
        self.rows.append((bool(ok), name, detail))
        if not ok:
            self.failed += 1
        return bool(ok)

    def warn(self, name: str, detail: str = "") -> None:
        self.rows.append((None, name, detail))

    def render(self) -> None:
        width = max(len(r[1]) for r in self.rows) + 2
        for ok, name, detail in self.rows:
            mark = "OK  " if ok else ("WARN" if ok is None else "FAIL")
            print(f"  [{mark}] {name:<{width}} {detail}")
        print()
        if self.failed:
            print(f"RESULT: FAILED — {self.failed} check(s) did not pass")
        else:
            print(f"RESULT: PASSED — {len(self.rows)} check(s)")


def lz4_legacy_decompress(data: bytes, limit: int = MAX_IMAGE_BYTES) -> bytes:
    if not data.startswith(LZ4_LEGACY_MAGIC):
        raise ValueError("not an LZ4 legacy frame")
    out = bytearray()
    pos = 4
    total = len(data)
    while pos + 4 <= total:
        size = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if size == 0:
            break
        raw = bool(size & 0x80000000)
        size &= 0x7FFFFFFF
        if size > total - pos:
            raise ValueError("truncated block")
        chunk = data[pos:pos + size]
        pos += size
        if raw:
            out += chunk
            continue
        i, n = 0, len(chunk)
        while i < n:
            token = chunk[i]
            i += 1
            literals = token >> 4
            if literals == 15:
                while i < n:
                    byte = chunk[i]
                    i += 1
                    literals += byte
                    if byte != 255:
                        break
            out += chunk[i:i + literals]
            i += literals
            if i >= n:
                break
            offset = chunk[i] | (chunk[i + 1] << 8)
            i += 2
            length = (token & 0x0F) + 4
            if (token & 0x0F) == 15:
                while i < n:
                    byte = chunk[i]
                    i += 1
                    length += byte
                    if byte != 255:
                        break
            start = len(out) - offset
            if start < 0:
                raise ValueError("LZ4 offset out of bounds")
            for k in range(length):
                out.append(out[start + k])
        if len(out) > limit:
            raise ValueError("decompressed image exceeds limit")
    return bytes(out)


def extract_kernel_image(zf: zipfile.ZipFile, report: Report) -> bytes | None:
    candidates = [n for n in ("Image", "Image.gz", "Image.lz4") if n in zf.namelist()]
    if not report.check(
        len(candidates) == 1,
        "kernel image (exactly one)",
        ", ".join(candidates) or "missing Image/Image.gz/Image.lz4",
    ):
        return None
    name = candidates[0]
    blob = zf.read(name)
    report.check(len(blob) > 1_000_000, f"{name} size", f"{len(blob) / 1e6:.1f} MB")
    try:
        if name.endswith(".lz4"):
            if blob.startswith(LZ4_LEGACY_MAGIC):
                raw = lz4_legacy_decompress(blob)
            elif blob.startswith(LZ4_FRAME_MAGIC):
                raise ValueError("modern LZ4 frame — not yet supported by this script")
            else:
                raise ValueError(f"unknown magic: {blob[:4].hex()}")
        elif name.endswith(".gz"):
            raw = gzip.decompress(blob)
        else:
            raw = blob
    except Exception as exc:
        report.check(False, f"decompress {name}", str(exc))
        return None
    report.check(
        MIN_IMAGE_BYTES < len(raw) <= MAX_IMAGE_BYTES,
        f"decompress {name}",
        f"{len(raw) / 1e6:.1f} MB",
    )
    return raw


def check_anykernel(text: str, report: Report) -> None:
    lines = [ln.strip() for ln in text.splitlines()]
    strings = [ln for ln in lines if ln.startswith("kernel.string=")]
    report.check(
        strings == [f"kernel.string={EXPECTED_KERNEL_STRING}"],
        "kernel.string",
        strings[0] if strings else "not found",
    )
    devices = {
        ln.split("=", 1)[1]
        for ln in lines
        if ln.startswith("device.name") and "=" in ln
    }
    missing = [d for d in EXPECTED_DEVICES if d not in devices]
    report.check(
        not missing,
        "device.name oriole/raven/bluejay",
        f"missing: {', '.join(missing)}" if missing else "complete",
    )
    report.check("do.devicecheck=1" in lines, "do.devicecheck=1")
    report.check("do.modules=0" in lines, "do.modules=0", "vendor modules must not be overwritten")
    report.check("flash_generic dtbo" in text, "flash_generic dtbo", "Pixel dtbo must be flashed")
    versions = [ln for ln in lines if ln.startswith("supported.versions=")]
    if versions:
        report.warn("supported.versions", versions[0].split("=", 1)[1])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", default="out", help="directory containing zip + checksums.txt")
    parser.add_argument(
        "--expect-version",
        default=r"6\.1\.",
        help="expected kernel version regex in banner",
    )
    args = parser.parse_args()

    dist = Path(args.dist)
    report = Report()

    zips = sorted(dist.glob("*.zip")) if dist.is_dir() else []
    if not report.check(
        len(zips) == 1,
        "exactly one zip in dist",
        ", ".join(p.name for p in zips) or f"{dist} is empty",
    ):
        report.render()
        return 1
    zip_path = zips[0]

    report.check(zip_path.stat().st_size > 5_000_000, "zip size", f"{zip_path.stat().st_size / 1e6:.1f} MB")

    with zipfile.ZipFile(zip_path) as zf:
        bad = zf.testzip()
        report.check(bad is None, "zip CRC integrity", bad or "all entries intact")

        names = zf.namelist()
        report.check("anykernel.sh" in names, "anykernel.sh exists")
        if "anykernel.sh" in names:
            check_anykernel(zf.read("anykernel.sh").decode("utf-8", "ignore"), report)

        image = extract_kernel_image(zf, report)
        if image is not None:
            banner = re.search(rb"Linux version (\d+\.\d+\.\d+[^\s\x00]*)", image)
            report.check(
                banner is not None,
                "'Linux version' banner in Image",
                banner.group(1).decode() if banner else "not found",
            )
            report.check(
                EXPECTED_LOCALVERSION in image,
                "'-NusantaraPRJCT' identity in Image",
                f"{image.count(EXPECTED_LOCALVERSION)} occurrences",
            )
            if EXPECTED_KERNEL_STRING.encode() in image:
                report.check(
                    True,
                    "NusantaraPRJCT banner in Image",
                    f"{image.count(EXPECTED_KERNEL_STRING.encode())} occurrences",
                )
            else:
                report.warn("NusantaraPRJCT banner in Image", "not found (patch 9005 skipped)")
            if banner:
                report.check(
                    bool(re.search(args.expect_version, banner.group(1).decode())),
                    "kernel version matches",
                    banner.group(1).decode(),
                )

        if "dtb" in names:
            report.check(zf.read("dtb")[:4] == FDT_MAGIC, "dtb magic (FDT)", zf.read("dtb")[:4].hex())
        else:
            report.check(False, "dtb exists")

        if "dtbo.img" in names:
            report.check(zf.read("dtbo.img")[:4] == DTBO_MAGIC, "dtbo.img magic", zf.read("dtbo.img")[:4].hex())
        else:
            report.check(False, "dtbo.img exists")

        stray_modules = [n for n in names if n.startswith("modules/")]
        if stray_modules:
            report.warn("modules inside zip", f"{len(stray_modules)} entries (do.modules=0)")

        checksums = dist / "checksums.txt"
        if report.check(checksums.is_file(), "checksums.txt exists"):
            digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
            match = re.search(
                rf"^([0-9a-f]{{64}})\s+\*?{re.escape(zip_path.name)}$",
                checksums.read_text(),
                re.M,
            )
            report.check(match is not None, "checksums.txt contains zip entry")
            report.check(bool(match) and match.group(1) == digest, "zip sha256 == checksums.txt", digest[:16] + "...")

    report.render()
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())