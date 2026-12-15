<!-- SPDX-FileCopyrightText: 2026 hexbus -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Running the ESE and a cartridge in MAME or Tutti

You need two files. Neither is supplied here, because both contain TI code:

| File | Size | How to get it |
|---|---|---|
| ESE image | 16 KiB or 64 KiB | Build the 16 KiB core with `build-ese.ps1` and your own console GROM dump |
| Cartridge image | 64 KiB | Convert your own GROM dump, as below |

```powershell
python tools\make_tanam_grom_module.py --grom blasto.bin --output blasto-w27c512.bin
```

Repeat `--grom` for each GROM, in order. If one file holds several GROMs, use
`--collection-image` instead. Parsec and Tombstone City need converted program
code as well, so this tool alone cannot make them.

## MAME (recommended for speed)

An ordinary MAME download works. MAME has no Tanam board, so
`emulators/tanam.lua` supplies its ROM and RAM. It also turns on the wait state a
real Tutor has; without it, games run too fast.

On Windows, from the repository folder:

```powershell
.\emulators\run-mame.ps1 -Mame C:\mame\mame.exe -Ese build\ese-core-16k.bin -Cart blasto-w27c512.bin -window
```

On macOS or Linux:

```sh
mkdir -p roms/pyuuta
{ head -c 16384 ese.bin; head -c 16384 /dev/zero | LC_ALL=C tr '\0' '\377'; } > roms/pyuuta/tomy29.7
TANAM_CART=blasto-w27c512.bin mame pyuuta -rompath roms \
  -autoboot_delay 0 -autoboot_script emulators/tanam.lua -window
```

MAME warns that `tomy29.7` has the wrong checksum. That is expected, because the
ESE image replaces the Tomy BIOS. Press a key to continue.

At `READY-PRESS ANY KEY TO BEGIN` press Space, then press the program's number.

| Control | Default key |
|---|---|
| Move | Numeric keypad 8, 2, 4, 6 |
| Fire (SL) | Left Ctrl |
| SR | Left Alt |

Press Tab to change the keys. If Tab or Esc does nothing, press Scroll Lock first
(Forward Delete on a Mac).

Keep a separate `roms` folder for this. Do not overwrite a real `tomy29.7`.

## Tutti

The ordinary Tutti II has no ESE or Tanam support. Use the modified Windows
build, `Tutti-ESE-Debugger.exe`:

```powershell
.\Tutti-ESE-Debugger.exe --ese ese-64k.bin --tanam blasto-w27c512.bin
```

Or double-click `Run-ESE-Debugger.cmd` and choose the two files. That version
also shows a live debugger beside the game.

Tutti needs a 64 KiB ESE image. To extend a 16 KiB core:

```powershell
$b = New-Object byte[] 65536
for ($i = 0; $i -lt 65536; $i++) { $b[$i] = 255 }
[IO.File]::ReadAllBytes("$PWD\build\ese-core-16k.bin").CopyTo($b, 0)
[IO.File]::WriteAllBytes("$PWD\ese-64k.bin", $b)
```

| Control | Key |
|---|---|
| Move | Numeric keypad 8, 5, 4, 6 |
| Fire (SL) | Numeric keypad 0 |
| SR | Numeric keypad . |
| Pause or step / resume | F1 / F2 |

A USB game pad also works as Controller 1. Tutti does not model the Tutor's wait
states, so do not use it to judge game speed.

## What was tested

On 2026-12-15, all six matched-set cartridges started and reached their game or
demonstration screens in MAME 0.289 with the unmodified `pyuuta` driver. Blasto
and Parsec started in the modified Tutti, with sound. The macOS and Linux
commands have not been tried on those systems.
