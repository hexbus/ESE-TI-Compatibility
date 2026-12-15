<!-- SPDX-FileCopyrightText: 2026 hexbus -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Tomy Tutor/Pyuuta (ぴゅう太) ESE TI-99 Compatibility Shim v3.0

This directory is a public technical overview of a compatibility BIOS that
runs selected TI-99/4A cartridge software on a Tomy Tutor/Pyuuta using an ESE
Game Adapter and a Tanam ROM/RAM cartridge board.

It is not full TI-99 emulation. The compatibility BIOS executes TI GPL,
recreates the console services cartridge programs expect, and drives the
Tutor's real TMS9918-family video and SN76489-family sound hardware. Programs
with suitable TMS9900 native code can also be relocated to execute directly
on the Tutor's related TMS9995 CPU.

```text
ESE Game Adapter                     Tanam ROM/RAM cartridge
16 KiB replacement BIOS              converted TI module + working RAM
          |                                      |
          +------------------+-------------------+
                             |
                    Tomy Tutor/Pyuuta
             TMS9995 + TMS9918 + SN76489
```

## Documentation

- [Complete technical documentation index](docs/README.md)
- [How the compatibility system works](docs/HOW-IT-WORKS.md)
- [Hardware and memory map](docs/HARDWARE-AND-MEMORY.md)
- [Converting and running GROM modules](docs/USING-GROM-MODULES.md)
- [Current compatibility status and limits](docs/STATUS.md)
- [Running it in MAME or Tutti](docs/EMULATORS.md)
- [Lessons learned](docs/LESSONS-LEARNED.md)

## Current hardware arrangement

- ESE Game Adapter set to `2/16`.
- ESE W27C512 containing the matched 64 KiB compatibility image.
- Tanam ROM/RAM cartridge board containing a matched 64 KiB module image.
- Original Tomy Tutor/Pyuuta video, sound, keyboard, and controllers.

The ESE image and module image must be built and tested as a matched set. Do
not combine an experimental native-module image with an older ESE core.

## Demonstrated modules

The current matched set is dated 2026-12-15. PHM3112 Parsec, without speech,
PHM3001 Demonstration, PHM3023 Hunt the Wumpus, PHM3032 Blasto, and PHM3052
Tombstone City all run well on a physical Tutor with it. PHM3031 The Attack
runs in emulation but has not yet been tried on hardware with this image. See
[current status](docs/STATUS.md) for details and limits.

## Repository scope

This repository contains the documentation and the source of the 16 KiB ESE
compatibility core. It contains no TI or Tomy ROM or GROM images, no cartridge
images, and no ready-to-program EPROM files. The native Tombstone City and
Parsec ports are not included because they derive from commercial game code.

Some arithmetic routines in the core closely follow the TI console ROM. The
software license does not cover them; see [LICENSE.md](LICENSE.md).

The larger engineering project holds the module converters, emulator tests,
and the complete chronological worklog.

## Building the ESE core

You need Python 3, the [xdt99](https://github.com/endlos99/xdt99) `xas99`
assembler, and your own dump of the TI-99/4A console GROMs
(`994agrom.bin`, SHA-256
`fc7768cce3803c6f74b20b26c1ca029aa752c049fd82fcb9c9c17abbb5d126ce`).
The core embeds console GROM 0 from that file, so do not redistribute the
built image.

```powershell
.\build-ese.ps1 -Grom 994agrom.bin -Xas99 ..\xdt99\xas99.py
```

The result is `build\ese-core-16k.bin`, SHA-256
`5144235aabf2c45f8a266be5d1d239f8fa51c6d7759ef89a044b00dda7181f0a`. These are
the first 16 KiB of the tested W27C512 image. The next 16 KiB are blank (`>FF`),
and the last 32 KiB hold the original Japanese BIOS, which is not supplied here.

| Path | Contents |
| --- | --- |
| `src/shim_post.a99` | Boot, menu, GPL interpreter, console services, input, video, sound |
| `src/joystick_row_mask.a99` | Controller and keyboard row separation helper |
| `tools/` | GROM 0 preparation, logo builder, image verification |

## License and attribution

- Original documentation: [CC BY 4.0](LICENSE-DOCUMENTATION.md)
- Original source code and tooling: [Apache License 2.0](LICENSE-CODE.txt)
- Required Apache attribution notice: [NOTICE](NOTICE)
- Scope and third-party exclusions: [LICENSE.md](LICENSE.md)

Copyright (c) 2026 hexbus. The licenses do not grant redistribution rights to
TI/Tomy ROMs, GROMs, manuals, logos, or other third-party material.
