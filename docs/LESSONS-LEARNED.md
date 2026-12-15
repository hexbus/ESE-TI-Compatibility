<!-- SPDX-FileCopyrightText: 2026 hexbus -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Lessons learned

These are the faults that taught us the most while bringing TI-99/4A cartridges
to the Tomy Tutor. Each entry gives the symptom, the cause, and the lesson.
Addresses use TI `>` notation. "Port" means the Tutor version of a module.

## The short version

1. A passing emulator run is evidence only for what that emulator models.
2. When hardware and emulator disagree, list what the emulator assumes: memory
   contents at power-on, wait states, video timing, and input polarity.
3. Compare against a stock TI-99/4A running the same cartridge, not against an
   idea of what it should do.
4. Relocating native code needs a complete operand audit, not a search for
   known addresses.
5. Most faults that look like graphics problems are not in the graphics code.
6. Keep failed results. Several wrong theories passed every test we had.

## Parsec (PHM3112)

Parsec was the hardest port because most of it is native TMS9900 code.

### Damaged scenery

- **Symptom:** the landscape broke up when flying in reverse. It looked like
  lost video writes, and only real hardware showed it.
- **Cause:** one table reference was written as "table minus one". The
  relocation changed the table but not the minus-one form, so the game read
  masks from the wrong address.
- **Lesson:** check expressions such as `LABEL-1`, not only plain labels.

While this was misread as a write fault, a read-back check was added to every
scenery block. It never addressed the cause, and it later made the game slower
than a TI.

### Laser lines left on the screen

- **Symptom:** horizontal laser lines stayed on the screen.
- **Cause:** the game remembers one laser line at a time. A second shot could
  start before the first was erased, and the first was then forgotten.
- **Lesson:** single-entry state needs a guard when a port changes the timing.

### Blobs during the ship explosion

- **Symptom:** three clumps of pixels appeared when the ship was destroyed.
- **Cause:** the explosion fills 16 sprite entries and writes no end marker, so
  the video chip also shows the next 16. The TI console clears video memory at
  power-on. The Tutor does not, and emulators start with it blank.
- **Lesson:** test with random data in both video memory and cartridge RAM.

### Shots along the top of the screen

- **Symptom:** shots crossed the top of the screen during the first Urbite.
- **Cause:** the instruction that retires an alien shot still held TI addresses,
  so the sprite mover kept moving it. The recovered source showed this
  instruction as `DATA` words, which hid it from the relocation.
- **Lesson:** follow the code from its entry points and compare every operand
  with the relocated image. That audit found six such instructions and now runs
  in the build.

### Reset after the first Urbite

- **Symptom:** the Tutor reset after the first Urbite.
- **Cause:** four branches were also written as `DATA` words and jumped to their
  original TI addresses.
- **Lesson:** treat `DATA >0460` followed by an address as a branch.

### "Crash with ground" at the top of the screen

- **Symptom:** the ship hit the ground while at the top edge.
- **Cause:** just above the top edge the ship's Y position wraps to a large
  number. An unsigned comparison then placed the ship below the ground. It was
  reproduced only with the game loop slowed to about ten frames per pass.
- **Lesson:** slow the game down on purpose. Some faults need a missed deadline.

### Sprites that stopped during messages

- **Symptom:** motion froze for more than three seconds during "ALIEN CRAFT
  ADVANCING".
- **Cause:** Parsec installs a routine that the TI console calls on every video
  interrupt, even while GPL is running. The port called it only from native code.
- **Lesson:** reproduce the console's interrupt hook in the core. This became
  the [per-frame module hook](module-service-extension-abi.md#per-frame-module-hook).

### Corruption from a shared workspace

- **Symptom:** the footer, lasers, and explosions were corrupted, and the
  machine reset.
- **Cause:** a core service ended by switching to the game's workspace and
  restoring a register there, overwriting a live game variable on every call.
- **Lesson:** core services need a private workspace. `BLWP` provides one.

### Game speed

- **Symptom:** the port ran faster than a TI in the emulator and slower than a
  TI on the Tutor.
- **Cause:** the emulator ran external memory with no wait states. With one wait
  state per access it matched what was seen on hardware.

  | Version | Video frames per game loop |
  | --- | --- |
  | Stock TI-99/4A | 7.47 |
  | Port with the read-back check | 9.92 |
  | Port without it, with a small matching delay | 7.44 |

- **Lesson:** measure speed under realistic memory timing, then tune. The wait
  state is inferred from game speed and has not been measured on the bus.

## Demonstration (PHM3001)

### Broken characters and stale tiles

- **Symptom:** menus and text had missing or wrong pieces on hardware only.
- **Cause:** the TMS9995 reached the video chip faster than it can accept data.
  The chip needs about 8 microseconds between video memory accesses. The delay
  between setting a read address and the first read also counts.
- **Lesson:** copy the spacing the original Tutor BIOS uses, and make the test
  model reject accesses that come too soon.

### Chess pieces, bus, and football in fragments

- **Symptom:** large sprites were drawn as separated quarters.
- **Cause:** the cartridge asked for 16x16 sprites through a GPL `MOVE` to a
  video register, and that form was not handled correctly on hardware.
- **Lesson:** check the video registers before suspecting the sprite data.

### A football player who wrapped around the screen

- **Cause:** a GPL `CLR` lost the high half of its video address while decoding,
  so it cleared the wrong byte and the player never stopped.
- **Lesson:** a motion fault can be a failed "stop" instruction.

## Hunt the Wumpus (PHM3023)

- **Symptom:** impossible deaths, extra Wumpuses, and mazes that changed.
- **Cause:** the TI console starts the GPL data stack at `>9E`. The core started
  it at zero, so the game's own `PUSH` wrote over the maze.
- **Lesson:** console state set before a cartridge starts is part of the
  interface. Record it from a stock machine.

## Blasto (PHM3032) and the controllers

- **Symptom:** one release read FIRE as always pressed, with no controller
  connected.
- **Cause:** controller contacts were assumed to be active-low because the TI's
  are. On the Tutor a pressed contact reads as 1. The emulator model had the same
  wrong assumption, so its tests passed.
- **Lesson:** a test built on the assumption it is checking proves nothing. Take
  polarity from working native software or from the hardware.

## The Attack (PHM3031)

- **Symptom:** objects were drawn in the wrong places.
- **Cause:** GPL logical instructions with a two-byte constant lost the first
  byte while fetching the second. The old test still passed, because the pattern
  it looked for was on every screen.
- **Lesson:** confirm that a test fails when the fault is present.

Physical joystick input for this module is still unresolved.

## Tombstone City (PHM3052)

### Damage that built up over several games

- **Cause:** added service calls replaced the caller's return address in R11, so
  code resumed in the wrong place. Video access was also too fast, and the game
  uses the screen as its collision map, so a bad read became a bad move.
- **Lesson:** preserve R11 around every added call. Where the screen is also
  game data, a display fault is a logic fault.

### Music that slowed or held a note

- **Cause:** the TI keeps playing music from interrupts during long delay loops.
  The port serviced sound only once, after each loop had finished.
- **Lesson:** split long waits and service the frame between the pieces.

### A game that ran at twice TI speed

- **Cause:** the game paces itself with counting loops. The Tutor's processor
  finishes them in about half the time.
- **Fix:** the delay routine now waits as long as it does on a TI and services
  the frame about every two milliseconds. This also replaced the split delays
  described above.
- **Lesson:** time every delay loop against a stock machine. "It plays well" does
  not show that the speed is right.

### A GPL interpreter at half speed

- **Cause:** the interpreter found each GPL instruction by a long list of
  compares, and worked out each GROM address from scratch.
- **Fix:** both now use lookup tables. Blasto's clock went from 107 frames per
  tick to 63; a TI takes 61.
- **Lesson:** measure where the interpreter spends its time before changing a
  game. One fix in the core sped up every GPL cartridge.

### A freeze at an odd address

- **Cause:** the TI reads GPL word operands a byte at a time, so odd addresses
  work. Five native word reads in the port did not allow for that, and The
  Attack could freeze after about a minute.
- **Lesson:** never assume that GPL data is word-aligned.

### An older cartridge that stopped at the menu

- **Cause:** a core service moved and changed its calling method, but the
  interface version number did not change.
- **Lesson:** raise the version number for any incompatible change, and publish
  the core and native modules as a matched set.

## How we test now

- Run a stock TI-99/4A beside the port and compare state, not only screenshots.
- Fill video memory and cartridge RAM with random data before starting.
- Run with one wait state, and again with the game loop slowed on purpose.
- Audit every reachable native operand during the build.
- Reject video accesses that come closer together than the chip allows.
- Put each suspected fault back on purpose and confirm that the test catches it.
- Record the hash of both chips with every hardware result.
- Change one thing at a time, and treat hardware as the final answer.

## Still open

- A reset during the Bynite wave was recalled from an earlier Parsec build. It has
  not been reproduced, has not recurred in the current build, and has no known
  cause.
- Parsec is untested past the middle of its second set of levels.
- The Attack has not yet been tried on a Tutor with the current core.
