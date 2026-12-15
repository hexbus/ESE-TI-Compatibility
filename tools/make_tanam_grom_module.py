#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 hexbus
# SPDX-License-Identifier: Apache-2.0
"""Build a Tanam ROM/RAM W27C512 image from 6-24 KiB of TI GROM data.

Input modes are deliberately explicit:

* ``--grom`` accepts one to four individual 6 KiB GROM dumps.  An 8 KiB
  emulator .G container is also accepted per device; its final 2 KiB logical
  slot tail is discarded.
* ``--packed`` accepts an existing 6/12/18/24 KiB compact payload.
* ``--slot-image`` accepts an 8/16/24/32 KiB image containing complete 8 KiB
  logical GROM slots and compacts the first 6 KiB of every slot.
* ``--collection-image`` accepts one or more collection-style files containing
  complete 8 KiB slots and, optionally, a final unpadded 6 KiB GROM.  This is
  the common form used by the files in ``TI cart files``.

All modes produce the same 24 KiB logical payload, pad absent GROMs with 0xFF,
permute it into the Tanam board's 16 KiB + 8 KiB parallel-ROM windows, and
duplicate the 32 KiB selector bank across the W27C512.

An experimental native extension can also be placed in the CPU-visible
``>8000->BEFF`` portion of the 16 KiB window.  Its versioned TTEX descriptor
lives at ``>BF00`` and the final word at ``>BFFE`` contains the module entry
minus one.  The biased pointer makes an erased cartridge read as zero after
the shim increments it, so old pure-GROM images fail safely rather than
jumping to ``>FFFF``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


GROM_SIZE = 0x1800
SLOT_SIZE = 0x2000
PACKED_SIZE = 0x6000
BANK_SIZE = 0x8000
EPROM_SIZE = 0x10000
NATIVE_CPU_BASE = 0x8000
NATIVE_CPU_LIMIT = 0xBF00
NATIVE_PACKED_BIAS = 0x2000 - NATIVE_CPU_BASE
TTEX_CPU_ADDRESS = 0xBF00
TTEX_PACKED_OFFSET = TTEX_CPU_ADDRESS + NATIVE_PACKED_BIAS
TTEX_HEADER_SIZE = 0x20
ENTRY_POINTER_CPU_ADDRESS = 0xBFFE
ENTRY_POINTER_PACKED_OFFSET = ENTRY_POINTER_CPU_ADDRESS + NATIVE_PACKED_BIAS


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def parse_int(value: str) -> int:
    """Accept ordinary Python integers plus TI-style > hexadecimal."""
    if value.startswith(">"):
        return int(value[1:], 16)
    return int(value, 0)


def put_word(buffer: bytearray, offset: int, value: int) -> None:
    buffer[offset:offset + 2] = value.to_bytes(2, "big")


def install_native_extension(
    packed: bytearray,
    path: Path,
    cpu_address: int,
    entry_address: int,
    returns_to_gpl: bool = False,
) -> dict[str, object]:
    native = path.read_bytes()
    if not native:
        raise SystemExit("--native-extension must not be empty")
    if cpu_address & 1 or entry_address & 1:
        raise SystemExit("native extension and entry addresses must be even")
    native_end = cpu_address + len(native)
    if not NATIVE_CPU_BASE <= cpu_address < NATIVE_CPU_LIMIT:
        raise SystemExit("--native-address must be in CPU range >8000->BEFF")
    if native_end > NATIVE_CPU_LIMIT:
        raise SystemExit(
            f"native extension ends at >{native_end:04X}; >BF00->BFFF is reserved"
        )
    if not cpu_address <= entry_address < native_end:
        raise SystemExit("--native-entry must point inside the native extension")

    packed_start = cpu_address + NATIVE_PACKED_BIAS
    packed_end = packed_start + len(native)
    occupied = packed[packed_start:packed_end]
    if any(value != 0xFF for value in occupied):
        raise SystemExit(
            "native extension overlaps driven GROM bytes; choose another address "
            "or use fewer GROM devices"
        )
    packed[packed_start:packed_end] = native

    checksum = sum(native) & 0xFFFF
    descriptor = bytearray(b"\xFF" * TTEX_HEADER_SIZE)
    descriptor[0:4] = b"TTEX"
    descriptor[4] = 1                 # descriptor version
    descriptor[5] = TTEX_HEADER_SIZE
    descriptor[6] = 1                 # service entry count
    descriptor[7] = 1 | (2 if returns_to_gpl else 0)
    put_word(descriptor, 0x08, cpu_address)
    put_word(descriptor, 0x0A, native_end)
    put_word(descriptor, 0x0C, entry_address)
    put_word(descriptor, 0x0E, checksum)
    descriptor[0x10] = 1              # service 1: module.main.native
    descriptor[0x11] = 1              # TTBI ABI major
    descriptor[0x12] = 0              # TTBI ABI minor
    descriptor[0x13] = 1 | (2 if returns_to_gpl else 0)
    put_word(descriptor, 0x14, entry_address)
    descriptor[0x16:0x18] = b"\x00\x00"
    descriptor[0x18:0x20] = hashlib.sha256(native).digest()[:8]
    packed[TTEX_PACKED_OFFSET:TTEX_PACKED_OFFSET + TTEX_HEADER_SIZE] = descriptor

    # The XML >70 fast path increments this value before testing/jumping.
    put_word(packed, ENTRY_POINTER_PACKED_OFFSET, (entry_address - 1) & 0xFFFF)
    return {
        "file": str(path),
        "size": len(native),
        "sha256": digest(native),
        "cpu_range": f">{cpu_address:04X}->{native_end - 1:04X}",
        "entry": f">{entry_address:04X}",
        "checksum_algorithm": "unsigned-byte-sum-modulo-65536",
        "checksum": f">{checksum:04X}",
        "descriptor_cpu_address": f">{TTEX_CPU_ADDRESS:04X}",
        "biased_entry_pointer_cpu_address": f">{ENTRY_POINTER_CPU_ADDRESS:04X}",
        "biased_entry_pointer": f">{(entry_address - 1) & 0xFFFF:04X}",
        "returns_to_gpl": returns_to_gpl,
    }


def read_device(path: Path) -> tuple[bytes, dict[str, object]]:
    original = path.read_bytes()
    if len(original) == GROM_SIZE:
        payload = original
        interpretation = "raw 6 KiB physical GROM"
    elif len(original) == SLOT_SIZE:
        payload = original[:GROM_SIZE]
        interpretation = "8 KiB logical-slot container; final 2 KiB omitted"
    else:
        raise SystemExit(
            f"{path} is {len(original)} bytes; an individual --grom input must "
            "be 6144 or 8192 bytes"
        )
    return payload, {
        "file": str(path),
        "input_size": len(original),
        "input_sha256": digest(original),
        "payload_sha256": digest(payload),
        "interpretation": interpretation,
    }


def read_collection_image(path: Path) -> tuple[list[bytes], dict[str, object]]:
    original = path.read_bytes()
    if len(original) >= GROM_SIZE and (len(original) - GROM_SIZE) % SLOT_SIZE == 0:
        full_slots = (len(original) - GROM_SIZE) // SLOT_SIZE
        devices = [
            original[index * SLOT_SIZE:index * SLOT_SIZE + GROM_SIZE]
            for index in range(full_slots)
        ]
        devices.append(original[full_slots * SLOT_SIZE:])
        interpretation = (
            f"{full_slots} complete 8 KiB logical slot(s) plus one final 6 KiB GROM"
        )
    elif original and len(original) % SLOT_SIZE == 0:
        slot_count = len(original) // SLOT_SIZE
        devices = [
            original[index * SLOT_SIZE:index * SLOT_SIZE + GROM_SIZE]
            for index in range(slot_count)
        ]
        interpretation = f"{slot_count} complete 8 KiB logical slot(s)"
    else:
        raise SystemExit(
            f"{path} is {len(original)} bytes; --collection-image requires "
            "N complete 8192-byte slots, optionally followed by one 6144-byte GROM"
        )
    return devices, {
        "file": str(path),
        "input_size": len(original),
        "input_sha256": digest(original),
        "payload_sha256": digest(b"".join(devices)),
        "interpretation": interpretation,
    }


def load_payload(args: argparse.Namespace) -> tuple[bytes, list[dict[str, object]], str]:
    records: list[dict[str, object]] = []
    if args.grom:
        devices: list[bytes] = []
        for path in args.grom:
            payload, record = read_device(path)
            devices.append(payload)
            records.append(record)
        compact = b"".join(devices)
        mode = "individual-groms"
    elif args.collection_image:
        devices = []
        for path in args.collection_image:
            image_devices, record = read_collection_image(path)
            devices.extend(image_devices)
            records.append(record)
        if not 1 <= len(devices) <= 4:
            raise SystemExit(
                f"--collection-image inputs contain {len(devices)} GROMs; "
                "the current Tanam payload supports one through four"
            )
        compact = b"".join(devices)
        mode = "collection-images"
    elif args.packed:
        compact = args.packed.read_bytes()
        if len(compact) not in {GROM_SIZE, GROM_SIZE * 2, GROM_SIZE * 3, GROM_SIZE * 4}:
            raise SystemExit(
                f"{args.packed} is {len(compact)} bytes; --packed requires "
                "6144, 12288, 18432, or 24576 bytes"
            )
        records.append({
            "file": str(args.packed),
            "input_size": len(compact),
            "input_sha256": digest(compact),
            "interpretation": "already compacted physical GROM payloads",
        })
        mode = "packed"
    else:
        slot_image = args.slot_image.read_bytes()
        if len(slot_image) not in {SLOT_SIZE, SLOT_SIZE * 2, SLOT_SIZE * 3, SLOT_SIZE * 4}:
            raise SystemExit(
                f"{args.slot_image} is {len(slot_image)} bytes; --slot-image "
                "requires 8192, 16384, 24576, or 32768 bytes"
            )
        slot_count = len(slot_image) // SLOT_SIZE
        compact = b"".join(
            slot_image[index * SLOT_SIZE:index * SLOT_SIZE + GROM_SIZE]
            for index in range(slot_count)
        )
        records.append({
            "file": str(args.slot_image),
            "input_size": len(slot_image),
            "input_sha256": digest(slot_image),
            "interpretation": (
                f"{slot_count} complete 8 KiB logical slots; each final 2 KiB omitted"
            ),
        })
        mode = "logical-slot-image"

    if not compact or len(compact) > PACKED_SIZE:
        raise AssertionError("internal compact-payload size error")
    if compact[0] != 0xAA:
        raise SystemExit("first compact GROM does not begin with TI header byte >AA")
    return compact, records, mode


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument(
        "--grom", type=Path, action="append", metavar="FILE",
        help="individual 6 KiB dump or 8 KiB .G slot; repeat one to four times",
    )
    inputs.add_argument(
        "--collection-image", type=Path, action="append", metavar="FILE",
        help=("collection file with 8 KiB slots and optional final 6 KiB GROM; "
              "repeat for a multi-part pure-GROM module"),
    )
    inputs.add_argument("--packed", type=Path, metavar="FILE")
    inputs.add_argument("--slot-image", type=Path, metavar="FILE")
    parser.add_argument("--output", type=Path, required=True,
                        help="64 KiB W27C512 programmer image")
    parser.add_argument("--payload-output", type=Path,
                        help="optional padded 24 KiB logical payload for testing")
    parser.add_argument("--manifest", type=Path,
                        help="defaults to OUTPUT.json")
    parser.add_argument("--native-extension", type=Path,
                        help="experimental TMS9900 extension for CPU >8000->BEFF")
    parser.add_argument("--native-address", type=parse_int, default=0x8000,
                        help="CPU load address for --native-extension (default >8000)")
    parser.add_argument("--native-entry", type=parse_int,
                        help="even CPU entry address inside --native-extension")
    parser.add_argument(
        "--native-returns", action="store_true",
        help="mark XML >70 native entry as returning to the GPL interpreter",
    )
    args = parser.parse_args()

    if args.grom and not 1 <= len(args.grom) <= 4:
        raise SystemExit("--grom must be supplied one to four times")

    if bool(args.native_extension) != bool(args.native_entry is not None):
        raise SystemExit("--native-extension and --native-entry must be supplied together")
    if args.native_returns and not args.native_extension:
        raise SystemExit("--native-returns requires --native-extension")

    compact, input_records, input_mode = load_payload(args)
    grom_count = len(compact) // GROM_SIZE
    packed = bytearray(compact + (b"\xFF" * (PACKED_SIZE - len(compact))))
    native_record = None
    if args.native_extension:
        native_record = install_native_extension(
            packed, args.native_extension, args.native_address, args.native_entry,
            args.native_returns,
        )
    packed = bytes(packed)

    # Selected Tanam bank: physical 16 KiB -> CPU >8000->BFFF, physical
    # 8 KiB -> CPU >4000->5FFF, then 8 KiB erased where SRAM is selected.
    bank = packed[0x2000:0x6000] + packed[0x0000:0x2000] + (b"\xFF" * 0x2000)
    if len(bank) != BANK_SIZE:
        raise AssertionError("internal selector-bank size error")
    image = bank + bank
    if len(image) != EPROM_SIZE:
        raise AssertionError("internal W27C512 size error")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(image)
    if args.payload_output:
        args.payload_output.parent.mkdir(parents=True, exist_ok=True)
        args.payload_output.write_bytes(packed)

    manifest_path = args.manifest or args.output.with_suffix(args.output.suffix + ".json")
    manifest = {
        "schema": "pyuuta-tanam-grom-module-v1",
        "file": args.output.name,
        "size": len(image),
        "sha256": digest(image),
        "input_mode": input_mode,
        "grom_count": grom_count,
        "driven_grom_bytes": len(compact),
        "padded_payload_size": len(packed),
        "padded_payload_sha256": digest(packed),
        "inputs": input_records,
        "native_extension": native_record,
        "extension_abi": (
            {
                "descriptor": "TTEX v1",
                "descriptor_cpu_range": ">BF00->BF1F",
                "module_entry_service": 1,
                "required_core_abi": "TTBI 1.0",
                "core_service_vector_table": ">3FFE",
            }
            if native_record else None
        ),
        "settings": {"ese": "2/16", "cartridge_selector": "either position"},
        "selected_bank": "same 32 KiB module bank duplicated in both halves",
        "layout": [
            {
                "physical_range": "0x0000-0x3FFF and 0x8000-0xBFFF",
                "cpu_range": ">8000->BFFF",
                "contents": "packed payload offsets 0x2000-0x5FFF",
            },
            {
                "physical_range": "0x4000-0x5FFF and 0xC000-0xDFFF",
                "cpu_range": ">4000->5FFF",
                "contents": "packed payload offsets 0x0000-0x1FFF",
            },
            {
                "physical_range": "0x6000-0x7FFF and 0xE000-0xFFFF",
                "contents": "0xFF; CPU cartridge region is SRAM-selected",
            },
        ],
        "warning": (
            "EXPERIMENTAL_NOT_HARDWARE_QUALIFIED; preserve the original cartridge EPROM."
            if native_record else
            "Program a spare W27C512 and preserve the original cartridge EPROM."
        ),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(f"GROM devices: {grom_count} ({len(compact)} driven bytes)")
    print(f"W27C512 image: {args.output} ({digest(image)})")
    print(f"Manifest: {manifest_path}")
    if native_record:
        print(
            "Native extension: "
            f"{native_record['cpu_range']}, entry {native_record['entry']} "
            "(EXPERIMENTAL_NOT_HARDWARE_QUALIFIED)"
        )
    if args.payload_output:
        print(f"Logical test payload: {args.payload_output} ({digest(packed)})")


if __name__ == "__main__":
    main()
