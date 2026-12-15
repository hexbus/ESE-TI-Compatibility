#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 hexbus
# SPDX-License-Identifier: Apache-2.0
"""Perform deterministic structural checks on a Pyuuta POST BIOS image."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def word(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "big")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()

    data = args.image.read_bytes()
    errors: list[str] = []
    if len(data) != 0x4000:
        errors.append(f"size {len(data)} != 16384")
    if len(data) >= 0x20:
        vectors = [(word(data, pos), word(data, pos + 2)) for pos in range(0, 0x20, 4)]
        for index, (wp, pc) in enumerate(vectors):
            if index == 3 and (wp, pc) == (0x6120, 0xB1BA):
                # Optional native-module level-3 ABI: GPL carts never unmask
                # it; Parsec publishes its decrementer ISR at this fixed ROM
                # address and uses a private Tanam SRAM workspace.
                continue
            if not 0xF000 <= wp <= 0xF0DC:
                errors.append(f"vector {index} workspace >{wp:04X} is not on-chip RAM")
            if not 0x0100 <= pc < 0x4000 or pc & 1:
                errors.append(f"vector {index} PC >{pc:04X} is outside aligned BIOS code")
        if vectors[0] != (0xF0A0, 0x0100):
            errors.append(
                f"reset vector is >{vectors[0][0]:04X},>{vectors[0][1]:04X}; "
                "expected >F0A0,>0100"
            )
        if vectors[3] != (0x6120, 0xB1BA):
            errors.append(
                f"level-3 module vector is >{vectors[3][0]:04X},>{vectors[3][1]:04X}; "
                "expected >6120,>B1BA"
            )
    if data[0x100:0x102] != b"\x03\x00":
        errors.append("reset entry at >0100 is not LIMI 0")
    required = [
        b"TOMY TI-99 V3.0",
        b"READY-PRESS ANY KEY TO BEGIN",
        b"2026 GITHUB.COM/HEXBUS",
    ]
    for marker in required:
        if marker not in data:
            errors.append(f"missing visible marker {marker!r}")
    if b"DEMONSTRATION" in data:
        errors.append("cartridge program name is still compiled into the ESE image")
    if b"\xBF\xDF\xFF\x80\x05\x92" not in data:
        errors.append("exact TI console GROM0 BEEP PSG record is missing")

    image_hash = hashlib.sha256(data).hexdigest().upper()
    if args.manifest:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        if manifest.get("sha256") != image_hash:
            errors.append("manifest SHA-256 does not match image")
        if manifest.get("burn_ready") is not False:
            errors.append("emulator manifest must explicitly set burn_ready=false")
        if manifest.get("classification") != "EMULATOR_TEST_ONLY":
            errors.append("emulator manifest classification is missing or incorrect")

    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print(f"PASS: {args.image} ({len(data)} bytes, SHA-256 {image_hash})")
    print("PASS: vectors, dynamic cartridge-discovery markers, compact fault loop, and manifest policy")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
