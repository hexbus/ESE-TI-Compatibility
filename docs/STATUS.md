<!-- SPDX-FileCopyrightText: 2026 hexbus -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Compatibility status and limits

## Release baseline

The current matched set is dated 2026-12-15 and replaces RC6. It is a useful
engineering baseline, not a production-qualified release.

- ESE W27C512 SHA-256: `B2817F33311BFB714BCCF142A0C93DD2B0C533D60C781A6C7966D8AF8AC6DE73`

| Module | With the current ESE | Physical status |
| --- | --- | --- |
| PHM3112 Parsec (no speech) | Emulator and physical Tutor | Runs well. Full first set of levels and half of the second were played with the previous ESE; later levels untested |
| PHM3001 Demonstration | Emulator and physical Tutor | Runs well |
| PHM3023 Hunt the Wumpus | Emulator and physical Tutor | Runs well; with RC6 a short input could advance twice |
| PHM3032 Blasto | Emulator and physical Tutor | Runs well |
| PHM3052 Tombstone City | Emulator and physical Tutor, rebuilt image only | Runs well |
| PHM3031 The Attack | Emulator | Not yet tried on hardware with this ESE; ignored the Player 1 joystick with RC6 |

### Speed compared with a TI-99/4A

Parsec and Tombstone City were confirmed at TI speed on a physical Tutor with
the previous ESE. The figures below are emulator measurements with one memory
wait state.

| Measurement | TI-99/4A | Previous ESE | Current ESE |
| --- | --- | --- | --- |
| Blasto, frames per game-clock tick | 61 | 107 | 63 |
| The Attack, frame when the board is filled | 1445 | about 2350-2669 | about 1609 |
| Hunt the Wumpus, frames until the maze appears | 58 | 111 | 56 |
| Demonstration, 7494-frame stretch | 7494 | 8110 | 7685 |
| Parsec, frames per pass | 7.47 | 7.44 | 7.34 |

The gain comes from finding GPL instructions and GROM addresses through tables.

### Compatibility with RC6 images

- Pure-GROM module images are unchanged and work with either ESE.
- **The RC6 Tombstone City image does not start with the current ESE.** It calls
  a service address that has moved. Use the rebuilt image.
- The rebuilt Tombstone City and Parsec images require the current ESE.

### Changes since RC6

- A module can register a routine that the ESE calls once per video frame, as
  the TI console does through its user interrupt hook.
- Core services run in a private workspace and no longer disturb the registers
  of the native code that calls them.
- Native modules always receive a return link and can return to GPL.
- Tutor SL is the only fire button. SR shares a matrix contact with the P key.
- The program menu waits for a settled key release before starting a module.
- KSCAN replaces the GPL status byte as the TI does, and the GPL `CLR` and
  `DCLR` instructions leave it alone.
- Several VDP recovery intervals were adjusted.

Automated smoke testing has entered many additional one-to-four-GROM modules,
but it proves only bounded interpreter/service progress. It does not prove all
gameplay paths or peripheral behavior.

## Present capabilities

- TI-style cartridge header and program-record discovery.
- One-to-four-GROM packed module images.
- GPL interpreter with the instruction and service subset exercised by the
  current module suite.
- Native VDP and PSG output with Tutor recovery timing.
- TI-99/4A keyboard/function-key and Tutor joystick translation.
- TI QUIT back to the TOMY master title.
- Experimental optional native extensions using fixed ESE service vectors.

## Known scope limits

- Five-GROM/30 KiB modules require banking.
- CPU-ROM modules require relocation and service adaptation.
- Modules requiring 32 KiB expansion RAM are pending a different RAM profile.
- Disk, RS232, speech, MBX, and most DSR devices are not supplied.
- CS1 cassette translation is designed but not yet a qualified runtime
  service; CS2 should report an error.
- Thermal-printer activity must be detected and safely rejected or stubbed
  until a device service exists.
- Console GROM 1/2 data or service dependencies must be identified per module.

## Development direction

The immediate work is correctness and trace-based module qualification. The
longer-term architecture keeps open:

- banked module storage for five GROMs and CPU ROM;
- a coordinated 32 KiB ESE profile;
- CS1 cassette and additional discoverable services;
- a semantic service registry shared by GPL and relocated native code;
- verified GPL-to-native optimization for frequently executed blocks.

The guiding rule is to fix shared interpreter or console-service contracts
once, then rerun the entire cartridge regression suite. Module-specific
patches are reserved for real hardware dependencies or intentional port
changes, not as substitutes for missing GPL semantics.
