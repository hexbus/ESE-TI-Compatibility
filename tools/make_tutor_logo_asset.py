#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 hexbus
# SPDX-License-Identifier: Apache-2.0
"""Build the native TMS9918 2x2-tile TOMY wordmark used by the ESE screen."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path


GLYPHS = {
    "T": (
        "11111111",
        "11111111",
        "00011000",
        "00011000",
        "00011000",
        "00011000",
        "00011000",
        "00011000",
    ),
    "O": (
        "00111100",
        "01100110",
        "11000011",
        "11000011",
        "11000011",
        "11000011",
        "01100110",
        "00111100",
    ),
    "M": (
        "11000011",
        "11100111",
        "11111111",
        "11011011",
        "11000011",
        "11000011",
        "11000011",
        "11000011",
    ),
    "Y": (
        "11000011",
        "01100110",
        "00111100",
        "00011000",
        "00011000",
        "00011000",
        "00011000",
        "00011000",
    ),
}


def expand(glyph: tuple[str, ...]) -> list[list[int]]:
    pixels: list[list[int]] = []
    for row in glyph:
        doubled = [int(bit) for bit in row for _ in range(2)]
        pixels.extend((doubled[:], doubled[:]))
    return pixels


def tile_bytes(pixels: list[list[int]], tile_x: int, tile_y: int) -> bytes:
    result = bytearray()
    for y in range(tile_y * 8, tile_y * 8 + 8):
        value = 0
        for x in range(tile_x * 8, tile_x * 8 + 8):
            value = (value << 1) | pixels[y][x]
        result.append(value)
    return bytes(result)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    patterns = bytearray()
    # Store the complete upper row first and the complete lower row second.
    # Besides matching the order in which the VDP consumes the name table, this
    # lets the 16 KiB shim render the logo with consecutive character numbers
    # instead of carrying another sixteen-byte lookup table.
    for tile_y in (0, 1):
        for letter in "TOMY":
            pixels = expand(GLYPHS[letter])
            for tile_x in (0, 1):
                patterns.extend(tile_bytes(pixels, tile_x, tile_y))
    if len(patterns) != 16 * 8:
        raise AssertionError("TOMY wordmark must occupy sixteen 8-byte patterns")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(patterns)
    rle = bytearray()
    offset = 0
    while offset < len(patterns):
        value = patterns[offset]
        count = 1
        while offset + count < len(patterns) and patterns[offset + count] == value and count < 255:
            count += 1
        rle.extend((count, value))
        offset += count
    restored = bytearray()
    for index in range(0, len(rle), 2):
        restored.extend([rle[index + 1]] * rle[index])
    if restored != patterns:
        raise AssertionError("TOMY wordmark RLE does not reproduce the raw patterns")
    rle_output = args.output.with_name(f"{args.output.stem}-rle{args.output.suffix}")
    rle_output.write_bytes(rle)
    digest = hashlib.sha256(patterns).hexdigest().upper()
    print(f"Tutor TOMY logo: {args.output} ({len(patterns)} bytes, SHA-256 {digest})")
    print(f"Tutor TOMY logo RLE: {rle_output} ({len(rle)} bytes, {len(rle) // 2} runs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
