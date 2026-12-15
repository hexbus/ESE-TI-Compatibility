#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 hexbus
# SPDX-License-Identifier: Apache-2.0
"""Extract the verified TI GROM 0 image and native-title subsets.

The source ROM remains external to this project.  This tool verifies the
known console-GROM image.  The complete 6 KiB GROM 0 device is retained for
the reversible original-service execution path; smaller subsets remain for
the native-title baseline and independent byte-level regression checks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


KNOWN_GROM_SHA256 = {
    "fc7768cce3803c6f74b20b26c1ca029aa752c049fd82fcb9c9c17abbb5d126ce"
}
FONT_OFFSET = 0x04B4
FONT_SIZE = 64 * 8
COLOR_OFFSET = 0x0459
COLOR_SIZE = 32
LOGO_OFFSET = 0x0950
LOGO_SIZE = 10 * 8
GROM0_OFFSET = 0x0000
GROM0_SIZE = 0x1800
GROM0_EXEC_SIZE = GROM0_SIZE

# GROM0 >12BF->130F is an 81-byte erased/zero-filled gap between the copied
# XML >F0 helper and the following service data.  The compatibility core uses
# the first 16 bytes as a Tutor-controller direction permutation table.  A
# direct Tutor row arrives as D,L,U,R (bits 0..3 after shifting); each byte
# below is the even offset into the unmodified TI GROM0 axis-pair table at
# >16E0 after conversion to the console's active-low L,R,D,U ordering.
JOYMAP_OFFSET = 0x12BF
JOYMAP = bytes((
    0x1E, 0x16, 0x1C, 0x14, 0x0E, 0x06, 0x0C, 0x04,
    0x1A, 0x12, 0x18, 0x10, 0x0A, 0x02, 0x08, 0x00,
))
# TMS9900 instructions must begin on an even CPU address.  JOYMAP ends at the
# odd offset >12CF, so retain that byte as zero padding and begin at >12D0.
JOYHELP_OFFSET = JOYMAP_OFFSET + len(JOYMAP) + 1
JOYHELP_MAX_SIZE = 0x40

# GROM0's XML >F0 helper is copied from GROM >1267 into TI scratchpad >8300
# and then executed as TMS9900 code.  The Tutor compatibility core stores GPL
# scratchpad at >6000, uses its native workspace at >F0A0, and exposes the VDP
# ports at >E000/>E002.  Keep the verified source artifact unchanged and emit a
# separately named, byte-auditable relocated execution image for the shim.
XML_F0_RELOCATIONS = {
    0x1267: (0x8302, 0x6002),  # scratchpad entry vector
    0x126B: (0x834A, 0x604A),  # FAC start address
    0x126F: (0x834C, 0x604C),  # FAC byte count
    0x1273: (0x83E3, 0xF0A3),  # active workspace R1 low byte
    0x127D: (0xFBFE, 0xFFFE),  # TI VDP read offset from R15 -> Tutor -2
    0x1293: (0x83E3, 0xF0A3),  # active workspace R1 low byte
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grom", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--joystick-helper", type=Path)
    parser.add_argument(
        "--allow-unknown-hash",
        action="store_true",
        help="permit a different source image while retaining bounds checks",
    )
    args = parser.parse_args()

    source = args.grom.read_bytes()
    source_hash = digest(source)
    if source_hash not in KNOWN_GROM_SHA256 and not args.allow_unknown_hash:
        raise SystemExit(
            "refusing unverified console GROM image: "
            f"SHA-256 {source_hash.upper()}"
        )
    if len(source) < max(GROM0_OFFSET + GROM0_SIZE, FONT_OFFSET + FONT_SIZE,
                         LOGO_OFFSET + LOGO_SIZE):
        raise SystemExit(f"console GROM image is too short: {len(source)} bytes")

    font = source[FONT_OFFSET : FONT_OFFSET + FONT_SIZE]
    colors = source[COLOR_OFFSET : COLOR_OFFSET + COLOR_SIZE]
    logo = source[LOGO_OFFSET : LOGO_OFFSET + LOGO_SIZE]
    grom0 = source[GROM0_OFFSET : GROM0_OFFSET + GROM0_SIZE]
    grom0_exec = grom0[:GROM0_EXEC_SIZE]
    grom0_shim = bytearray(grom0_exec)
    for offset, (expected, replacement) in XML_F0_RELOCATIONS.items():
        actual = int.from_bytes(grom0_shim[offset : offset + 2], "big")
        if actual != expected:
            raise SystemExit(
                f"GROM0 XML >F0 relocation mismatch at >{offset:04X}: "
                f"found >{actual:04X}, expected >{expected:04X}"
            )
        grom0_shim[offset : offset + 2] = replacement.to_bytes(2, "big")
    joymap_original = bytes(
        grom0_shim[JOYMAP_OFFSET : JOYMAP_OFFSET + len(JOYMAP)]
    )
    if joymap_original != bytes(len(JOYMAP)):
        raise SystemExit(
            f"GROM0 joystick-map gap at >{JOYMAP_OFFSET:04X} is not empty: "
            f"{joymap_original.hex().upper()}"
        )
    grom0_shim[JOYMAP_OFFSET : JOYMAP_OFFSET + len(JOYMAP)] = JOYMAP
    joyhelp = args.joystick_helper.read_bytes() if args.joystick_helper else b""
    if len(joyhelp) > JOYHELP_MAX_SIZE:
        raise SystemExit(
            f"joystick helper is {len(joyhelp)} bytes; maximum is {JOYHELP_MAX_SIZE}"
        )
    joyhelp_original = bytes(
        grom0_shim[JOYHELP_OFFSET : JOYHELP_OFFSET + len(joyhelp)]
    )
    if joyhelp_original != bytes(len(joyhelp)):
        raise SystemExit(
            f"GROM0 joystick-helper gap at >{JOYHELP_OFFSET:04X} is not empty: "
            f"{joyhelp_original.hex().upper()}"
        )
    grom0_shim[JOYHELP_OFFSET : JOYHELP_OFFSET + len(joyhelp)] = joyhelp
    grom0_shim = bytes(grom0_shim)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    font_path = args.output_dir / "ti-title-font.bin"
    color_path = args.output_dir / "ti-title-colors.bin"
    logo_path = args.output_dir / "ti-title-logo-patterns.bin"
    grom0_path = args.output_dir / "ti-console-grom0.bin"
    grom0_exec_path = args.output_dir / "ti-console-grom0-exec.bin"
    grom0_shim_path = args.output_dir / "ti-console-grom0-shim.bin"
    manifest_path = args.output_dir / "ti-title-assets.json"
    font_path.write_bytes(font)
    color_path.write_bytes(colors)
    logo_path.write_bytes(logo)
    grom0_path.write_bytes(grom0)
    grom0_exec_path.write_bytes(grom0_exec)
    grom0_shim_path.write_bytes(grom0_shim)
    manifest = {
        "schema": "pyuuta-ti-title-assets-v1",
        "source": {
            "path": str(args.grom.resolve()),
            "size": len(source),
            "sha256": source_hash.upper(),
            "copied_into_project": False,
        },
        "assets": [
            {
                "file": grom0_path.name,
                "grom_offset": f">{GROM0_OFFSET:04X}",
                "size": len(grom0),
                "sha256": digest(grom0).upper(),
                "meaning": "complete 6 KiB TI console GROM 0 device for original service execution",
            },
            {
                "file": grom0_exec_path.name,
                "grom_offset": f">{GROM0_OFFSET:04X}",
                "size": len(grom0_exec),
                "sha256": digest(grom0_exec).upper(),
                "meaning": "ROM-resident GROM0 execution span; the unpopulated >1800->1FFF slot tail is guarded",
            },
            {
                "file": grom0_shim_path.name,
                "grom_offset": f">{GROM0_OFFSET:04X}",
                "size": len(grom0_shim),
                "sha256": digest(grom0_shim).upper(),
                "meaning": (
                    "Tutor execution copy with six documented XML >F0 "
                    "scratchpad/workspace/VDP relocations and one 16-byte "
                    "Tutor controller permutation table and controller/keyboard "
                    "alias helper in the verified zero-filled >12BF gap; source "
                    "image retained unchanged"
                ),
                "relocations": [
                    {
                        "grom_offset": f">{offset:04X}",
                        "original": f">{expected:04X}",
                        "replacement": f">{replacement:04X}",
                    }
                    for offset, (expected, replacement) in XML_F0_RELOCATIONS.items()
                ],
                "controller_direction_table": {
                    "grom_offset": f">{JOYMAP_OFFSET:04X}",
                    "size": len(JOYMAP),
                    "original": joymap_original.hex().upper(),
                    "replacement": JOYMAP.hex().upper(),
                    "input_order": "Tutor asserted-high D,L,U,R",
                    "output": "byte offset into TI GROM0 >16E0 axis-pair table",
                },
                "controller_alias_helper": {
                    "grom_offset": f">{JOYHELP_OFFSET:04X}",
                    "size": len(joyhelp),
                    "original": joyhelp_original.hex().upper(),
                    "replacement": joyhelp.hex().upper(),
                    "meaning": "mask an armed Tutor controller row from a preceding TI mode-0 keyboard scan",
                },
            },
            {
                "file": font_path.name,
                "grom_offset": f">{FONT_OFFSET:04X}",
                "size": len(font),
                "sha256": digest(font).upper(),
                "meaning": "TI title-screen patterns for character codes 32-95",
            },
            {
                "file": color_path.name,
                "grom_offset": f">{COLOR_OFFSET:04X}",
                "size": len(colors),
                "sha256": digest(colors).upper(),
                "meaning": "TI title-screen Graphics-I color table",
            },
            {
                "file": logo_path.name,
                "grom_offset": f">{LOGO_OFFSET:04X}",
                "size": len(logo),
                "sha256": digest(logo).upper(),
                "meaning": "TI title-screen retained patterns for character codes 1-10",
            },
        ],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"TI title assets: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
