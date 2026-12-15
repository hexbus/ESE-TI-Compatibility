<!-- SPDX-FileCopyrightText: 2026 hexbus -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Compatibility status and limits

## Release baseline

The current matched set is dated 2026-12-15 and replaces RC6. It is a useful
engineering baseline, not a production-qualified release.

- ESE W27C512 SHA-256: `02C9AF16DD55337511884436A0174E79273AF8E3CAD813E2DE61B85871430B04`

| Module | With the current ESE | Physical status |
| --- | --- | --- |
| PHM3112 Parsec (no speech) | Emulator and physical Tutor | Full first set of levels and half of the second played at TI speed; later levels untested |
| PHM3001 Demonstration | Emulator | Full loop and menu paths worked with RC6; timing differences from a TI-99/4A remain under study |
| PHM3023 Hunt the Wumpus | Emulator | Gameplay and joystick worked with RC6; a short input could advance twice |
| PHM3032 Blasto | Emulator | Gameplay, joystick, and fire worked well with RC6 |
| PHM3052 Tombstone City | Emulator and physical Tutor, rebuilt image only | Runs at TI speed |
| PHM3031 The Attack | Emulator | Ignored the Player 1 joystick with RC6; not retested, not qualified |

### Speed compared with a TI-99/4A

Only Parsec and Tombstone City have been confirmed on hardware. The rest are
emulator measurements with one memory wait state.

| Module | Speed |
| --- | --- |
| PHM3112 Parsec | Matches |
| PHM3052 Tombstone City | Matches |
| PHM3023 Hunt the Wumpus | Moves match; the maze takes up to twice as long to appear |
| PHM3001 Demonstration | About 8% slow overall; the opening takes about 60% longer |
| PHM3032 Blasto | About 57% of TI speed |
| PHM3031 The Attack | About half TI speed |

The slow modules run entirely in GPL, so the interpreter sets their speed.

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
