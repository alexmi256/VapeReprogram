# Segmented LED display reverse engineering

The board's display is a **7-pin charlieplexed LED matrix** driven directly by MCU GPIO, not
a serial LCD/OLED. The 7 FPC pads connect to:

`P3.0`, `P3.1`, `P3.2`, `P3.4`, `P3.5`, `P3.6`, `P4.3`

(There is no `P3.3` on this QFN-32 device; this is confirmed by the pin-config masks in
`FUN_0000274C`: `GPIO3PMS = 0x01110111`, `GPIO4PMS` nibble 3 = output.)

## 1. Scan architecture

- **Shadow buffer:** 5 bytes at RAM `0x200000EE..0x200000F2` (`DAT_00002748`).
- **Phase counter:** 1 byte at `0x200000F3`.
- **Phase driver:** `FUN_00002880` (code `0x2880..0x3348`), called once per SysTick from
  `0x0880` after `FUN_00002440` blanks all display pins. The handler switches on
  `*0x200000F3` (0..6), drives one **cathode** pin low (output mode), then for each of six
  LED bits in the shadow buffer drives the corresponding **anode** pin high when the bit is
  `1` (and leaves it Hi-Z when the bit is `0`). At the end it increments the phase counter,
  wrapping to 0 after phase 6.
- **Update function:** `FUN_000025C4(battery_pct, liquid_pct, flags)` builds all 5 shadow
  bytes. It is invoked with `flags = 0x4000` at boot (all segments on) and `0x8000` on sleep
  (all off); the UI state machine `0x1018..0x15E0` invokes it with flags `0x9F`, `0xFF`,
  `0x0F`, `0x0D` depending on switch/sensor/charger state.
- **12-bit scan:** Each phase drives exactly one pin low and at most six pins high; the
  remaining pins are Hi-Z (PMS nibble 4). Every logical LED is identified by a unique
  (cathode, anode) pin pair. 7 cathodes × 6 anodes = 42 possible positions; 40 are used.

## 2. Complete 40-LED matrix

Global bit index = `byte_index * 8 + bit_in_byte` in the 5-byte shadow buffer.
"Anode" is driven high; "cathode" is driven low during that phase.

| Phase | Cathode (low) | Shadow bit → Anode (high) |
| --- | --- | --- |
| 0 | `P3.6` | bit 0 → `P3.5`; bit 1 → `P3.4`; bit 2 → `P3.2`; bit 3 → `P3.1`; bit 4 → `P3.0`; bit 5 → `P4.3` |
| 1 | `P3.5` | bit 6 → `P3.6`; bit 8 → `P3.4`; bit 9 → `P3.2`; bit 10 → `P3.1`; bit 11 → `P3.0`; bit 12 → `P4.3` |
| 2 | `P3.4` | bit 13 → `P3.6`; bit 14 → `P3.5`; bit 16 → `P3.2`; bit 17 → `P3.1`; bit 18 → `P3.0`; bit 19 → `P4.3` |
| 3 | `P3.2` | bit 20 → `P3.6`; bit 21 → `P3.5`; bit 22 → `P3.4`; bit 24 → `P3.1`; bit 25 → `P3.0`; bit 26 → `P4.3` |
| 4 | `P3.1` | bit 27 → `P3.6`; bit 28 → `P3.5`; bit 29 → `P3.4`; bit 30 → `P3.2`; bit 36 → `P3.0`; bit 7 → `P4.3` |
| 5 | `P3.0` | bit 15 → `P3.6`; bit 23 → `P3.5`; bit 31 → `P3.4`; bit 32 → `P3.2`; bit 33 → `P3.1`; bit 34 → `P4.3` |
| 6 | `P4.3` | bit 35 → `P3.6`; bit 37 → `P3.5`; bit 38 → `P3.4`; bit 39 → `P3.2` (no bits for `P3.1`/`P3.0`) |

Every index 0..39 appears exactly once. The missing two positions of the 42-position matrix
are (cathode `P4.3`, anode `P3.1`) and (cathode `P4.3`, anode `P3.0`); no shadow bits map to
them, i.e. they are not connected/used.

### Operations per phase (observed instruction pattern)

For each phase, the driver:

1. clears the cathode pin via `GPIOxDOCLR` and sets its PMS nibble to `1` (output);
2. for each of its six shadow bits in order: if bit is 1, sets the anode pin with
   `GPIOxDOSET` and changes its PMS nibble to `1`; if 0, clears its PMS nibble to `4`
   (Hi-Z) — pins retain their prior output level latch but are disconnected;
3. at the end of the frame (`phase >= 6`) resets the phase counter to 0.

`0x2440` (called before every phase) returns all seven pins to Hi-Z (`PMS` cleared) to avoid
ghosting between phases.

## 3. Shadow-buffer logical layout

`FUN_000025C4` writes the 5 bytes as:

| Byte | Shadow address | Meaning |
| --- | --- | --- |
| 0 | `0x200000EE` | Battery readout, **tens** digit (7-seg pattern in bits 0..6; bit 7 = extra LED) |
| 1 | `0x200000EF` | Battery readout, **units** digit (bits 0..6; bit 7 = extra LED) |
| 2 | `0x200000F0` | E-liquid readout, **tens** digit |
| 3 | `0x200000F1` | E-liquid readout, **units** digit |
| 4 | `0x200000F2` | Icon byte (8 icon LEDs, bits 0..7 map to global bits 32..39) |

Caller convention (`0x1018`): `param_1 = battery level index * 5` (0..100 %),
`param_2 = liquid level index * 5` (0..100 %), `param_3 = flags`.

### 7-segment digit encoding

Bytes 0..3 bits 0..6 are a standard active-high 7-segment code (`a..g` = bits 0..6). The
font table is at flash `0x3434` (10 bytes):

| Digit | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hex | `3F` | `06` | `5B` | `4F` | `66` | `6D` | `7D` | `07` | `7F` | `6F` |
| Segments | abcdef | bc | abdeg | abcdg | bcfg | acdfg | acdefg | abc | abcdefg | abcdfg |

Leading tens digit is blanked (byte = `0x00`) when the value is below 10. If a percentage is
`100` (`> 99`), `FUN_000025C4` sets bit 7 (`0x80`) on **both** digit bytes of that readout
(after taking `value % 100` for the tens/units digits). In all other cases bits 7 of bytes
0..3 are 0.

**Bench-confirmed (2026-12-21):** the display has two 3-digit "100-capable" rows. The leading
"1" of each row is formed from the two digit-byte bit-7 LEDs:

| Global bit | Shadow location | Physical LED |
| --- | --- | --- |
| 7 | byte 0 bit 7 | top row leading "1" — **top segment** |
| 15 | byte 1 bit 7 | top row leading "1" — **bottom segment** |
| 23 | byte 2 bit 7 | bottom row leading "1" — **top segment** |
| 31 | byte 3 bit 7 | bottom row leading "1" — **bottom segment** |

So a value of `100` sets both bit-7s on a row, lighting both segments of the leading `1`.
Byte 0/1 are the top (battery) row and byte 2/3 are the bottom (liquid) row; bench test with
top `12` / bottom `34` confirmed tens = byte 0/2, units = byte 1/3.

### Icon byte (`byte 4`) and flag mapping

`FUN_000025C4` builds byte 4 from the low bits of `flags`:

| `flags` bit | Effect on byte 4 | Global bit |
| --- | --- | --- |
| bit 0 (`0x01`) | enable battery digit bytes 0/1 | — |
| bit 1 (`0x02`) | enable e-liquid digit bytes 2/3 | — |
| bit 2 (`0x04`) | byte 4 bit 0 = 1 | 32 |
| bit 3 (`0x08`) | **ignored** | — |
| bit 4 (`0x10`) | byte 4 bit 4 = 1 | 36 |
| bit 5 (`0x20`) | byte 4 bit 5 = 1 | 37 |
| bit 6 (`0x40`) | byte 4 bit 7 = 1 | 39 |
| bit 7 (`0x80`) | byte 4 bit 3 = 1 | 35 |
| bit 14 (`0x4000`) | all 5 bytes = `0xFF` (all LEDs on) | — |
| bit 15 (`0x8000`) | all 5 bytes = `0x00` (blank) | — |

Byte 4 **bits 1, 2 and 6** (global bits 33, 34, 38) are never set by `FUN_000025C4` (except
by the all-on `0x4000` test). Their physical LEDs are only reachable by writing the shadow
buffer directly or by a custom builder.

**Bench-confirmed icon mapping (2026-12-21, `firmware/bench_test` single-bit walk):**

| Global bit | Byte 4 bit | Physical LED |
| --- | --- | --- |
| 32 | 0 | lightning bolt (top/battery readout) |
| 33 | 1 | top `%` symbol |
| 34 | 2 | bottom `%` symbol |
| 35 | 3 | rocket — top row, left |
| 36 | 4 | rocket — top row, right |
| 37 | 5 | rocket — bottom row, right |
| 38 | 6 | liquid droplet (bottom readout) |
| 39 | 7 | rocket — bottom row, left |

The four rockets are global bits 35 (top-left), 36 (top-right), 37 (bottom-right) and
39 (bottom-left). `FUN_000025C4` maps flags bits 4,5,6,7 to byte-4 bits {4,3,5,7} = rockets
{36,35,37,39}, so flags `0xFF` lights all four rockets + bolt + both `%` + droplet, while
`0x9F` omits byte-4 bits 5 and 7 (rockets 37 and 39).

Current UI flag values observed in `0x1018`:

| Flags | Meaning in code |
| --- | --- |
| `0x4000` | boot display test, all LEDs on |
| `0x8000` | blank (sleep / off / fade) |
| `0xFF` | full display (battery + liquid digits + all 5 controlled icons) |
| `0x9F` | battery + liquid digits + icons 32, 35, 36 (missing icon bits 37 and 39) |
| `0x0F` | battery + liquid digits + icon 32 |
| `0x0D` | battery digits + icon 32 (flags bit 3 ignored) |

### Icon behavior (confirmed mapping in the table above)

The board has 4 rocket icons plus the `%`, droplet and bolt symbols shown on the display
overlay/photo. The firmware exposes **8** byte-4 bits; `FUN_000025C4` controls bits 0,3,4,5,7
(global 32,35,36,37,39) via flags, while byte-4 bits 1,2,6 (global 33,34,38) are not reachable
through normal flags (only all-on). Switch-state-dependent calls differ between `0x9F` and `0xFF`: the two extra bits are
`flags` bits 5 and 6 → byte-4 bits 5 and 7 (rockets 37 and 39), so state 1 shows two rockets
and state 2 shows four rockets, with byte-4 bit 0 (bit 32, lightning bolt) as the common
status icon.

An SRAM snapshot captured while halted (`dumps/sram_0x20000000_8k.bin`) shows the shadow
buffer at `0x200000EE` as `00 3F BF BF FF` (byte 0 blank, byte 1 digit `0`, bytes 2-3
digit `0` with bit 7, byte 4 all ones).

## 4. Display UI state machine (`0x1018..0x15E0`)

- Function `0x1018` switches on UI state `*0x200000D2` (0..6; table at `0x1024`) and is
  called from `FUN_000017D0` every main loop while `*0x200000D4 == 0` and `*0x20000020 == 0`.
- It reads switch state `*0x200000AA`, puff flag `*0x200000A9`, battery index `*0x200000BE`
  and liquid index `*0x2000003C` (each converted to percent by `×5`), plus charger-related
  state `*0x200000BC` and activity flags.
- In active states it calls `FUN_000025C4` with `0x9F` (switch state 1) or `0xFF` (switch
  state 2), plus shorter status displays (`0x0F`/`0x0D`) in charging/inactive paths.
- On entry to the off/sleep path (`0x1D28`), `0x25C4(0,0,0x8000)` blanks the display.

## 5. Bench mapping (completed 2026-12-21)

Performed with `firmware/bench_test` (mailbox-controlled shadow-buffer writer, stock SysTick
display scan). Results are in the tables above: bits 32..39 icons, bits 7/15/23/31 leading
"1" segments, bytes 0/1 top row, bytes 2/3 bottom row. If the matrix in §2 needs re-checking,
write mode 1 (single global bit) or mode 2 (raw 5-byte shadow) to mailbox word 1 at
`0x20000400`.
