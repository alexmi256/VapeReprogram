# Stock firmware control-flow and behavior analysis

Target: `dumps/flash_main_0x00000000_64k.bin`
(`sha256 958cfc376bb47495675a7156ca10d945cc7893d5f4a6f41e32125ae3f1ef911b`).

The firmware occupies `0x0000..0x355F` (13,664 bytes); the rest of the 64 KB image is `0xFF`.
The flash is readable with no readout protection. Analysis was done with REA 7.2.0 + Ghidra
12.2 for the main call graph and direct Thumb disassembly for handlers/regions that Ghidra did
not seed from an entry point. Addresses below are Cortex-M code addresses (`0x00000000` base).

## 1. Boot, startup and main loop

| Address | Role |
| --- | --- |
| `0x000000D8` | Reset vector. Calls the stub at `0x0AB0` (`bx lr`), then jumps to `0x00C0`. |
| `0x000000C0` | Startup: loads SP = `0x200008F8`, calls runtime init at `0x0148` (which then branches to `main` via the stub at `0x00C8`). |
| `0x00000148` | Runtime init: runs the init function-pointer table at `0x344C` (data copy + BSS clear), then calls `0x00C8` which loads `0x1E69` and branches to `main` at `0x1E68`. |
| `0x00001E68` | `main`: sets awake flag `*0x20000020 = 1`, calls `0x0B08` (system init), `0x1718` (UI state init), display all-on self-test `0x25C4(0,0,0x4000)`, sets display timer `*0x200000D4 = 1500`, then loops forever. |

Main loop body (`0x1E68..0x1EA8`), in order each iteration:

1. `FUN_00000EC4` — watchdog refresh (unlock `WDTLOCK`, clear `WDTICLR`, relock).
2. `FUN_00002144` — battery voltage/charge state-of-charge update (see §4).
3. `FUN_00001E44` — every 10th iteration calls `FUN_000024F4` (switch + puff-sensor poll, see §3).
4. `FUN_00001628` — airflow/heater enable gate (see §3).
5. `FUN_00001EB4` — constant-power heater duty computation, idle clear, liquid level (see §3/§5).
6. `FUN_000017D0` — if display not blanked, runs UI state machine `0x1018` (see [`display.md`](display.md)).
7. `FUN_00001D28` — sleep/inactivity check (see §6).

The loop is free-running; SysTick supplies the display scan and software timers (§2).

## 2. Vector table and interrupts

Initial SP `0x200008F8`; reset `0x000000D9` (Thumb). Active vector slots (index = vector
number; IRQn = index-16):

| Slot | Value | Handler | Notes |
| --- | --- | --- | --- |
| 0 | `200008F8` | initial SP | |
| 1 | `000000D9` | Reset | |
| 2,3,11,14 | `000000E1..E7` | fault/stub handlers | infinite loops / default |
| 15 | `00000881` | SysTick (`0x0880`) | software timers, display scan |
| 16 (IRQ0) | `00000311` | `0x0310` | GPIO0: checks `P0.0`, `P0.4`; may call `0x3354` |
| 17 (IRQ1) | `00000379` | `0x0378` | GPIO1: checks `P1.6`; clear via `0x44C` |
| 18 (IRQ2) | `00000395` | `0x0394` | GPIO2: checks `P2.6`, `P2.1`, `P2.2`; may call `0x3354` |
| 20 (IRQ4) | `000003FD` | `0x03FC` | GPIO4: checks `P4.7`, `P4.0`; may call `0x3354` |
| 28 (IRQ12) | `000002A5` | `0x02A4` | calls `0x0278(7)` / `0x0198(7)` (ADC result setup path) |
| 35 (IRQ19) | `00000BB9` | `0x0BB8` | TIMER0: heater PWM + supervision (see §3) |
| 47 (IRQ31) | `00000535` | `0x0534` | status check, may call `0x3354` / `0x0770` |

`0x0880` (SysTick handler):

- decrements a block of 16-bit/32-bit software timers (`0x20000018`, `0x200000B0`,
  `0x200000AC`, `0x200000AE`, `0x200000A6`, `0x2000002A`, `0x200000B8`, `0x20000032`
  only while `*0x20000031==1`, `0x200000E8`, `0x200000EA`, `0x200000D4`, `0x200000E2`,
  `0x200000BA`, etc.);
- when `*0x200000ED == 0`, calls `0x2440` (blank all 7 display pins to Hi-Z) then `0x2880`
  (advance one charlieplex phase) every tick;
- when `*0x20000031 == 1`, decrements the 32-bit e-liquid consumption counter
  `*0x20000038` by 1; if switch state `*0x200000AA == 2`, also counts 10 ticks via
  `*0x2000003D` and subtracts 6 more (so mode 2 drains 1.6 units/tick vs 1.0);
- timer `*0x2000002A` is a 16-bit timeout reloaded with `1000` by `0x1628`/`0x3354`.

SysTick frequency is set in clock/SysTick init (`0x050C`, `0x0784..0x0864`); the exact tick
period was not derived (routes through `SYSCON` clock dividers/`SysTick` reload). Treat
`1 tick = 1 software timer unit` and measure the actual period on the bench.

## 3. Puff sensor, switch, heater path

### Switch + airflow poll (`FUN_000024F4`, called every 10 main-loop iterations)

- Switch `P2.1`/`P2.2` are read via `GPIO2DI` (bits 1 and 2) and debounced into
  `*0x200000AA` (0 = both low/off, 1 = `P2.1` low & `P2.2` high, 2 = `P2.1` high). See
  [`pinmap.md`](pinmap.md) for the state table.
- `P1.6` is read via `GPIO1DI` bit 6 and stored as `*0x200000A9` (`0`/`1`). This is the
  stock puff/airflow-sensor gate. With the sensor removed, this input floats or sits low,
  so the stock heater path remains disabled.

### Enable gate (`FUN_00001628`)

Called every main-loop iteration. It only acts when `*0x200000AA != 0` (switch not off) and
`*0x20000020 == 0` (not sleeping/blanked):

- If `*0x200000A9 == 1` (sensor active):
  - if `*0x2000002F != 0`: restore `*0x2000002E = *0x2000002F`, reload `*0x2000002A = 1000`;
  - else: compute status bits — set bit 2 (`0x04`) of `*0x2000002E` while battery index
    `*0x200000BE == 0` (empty/low-battery status), set bit 1 (`0x02`) while
    `*0x20000032 == 0 && *0x20000031 == 1`, otherwise clear those bits;
  - set `*0x2000002D = 1` (heating allowed), copy `*0x2000002F = *0x2000002E`, and call
    `0x0EB0(TIMER0)` to set the TIMER0 enable bit (`TIMER0CON |= 0x80`).
- If `*0x200000A9 != 1` (no puff): once timeout `*0x2000002A` reaches 0, clear
  `*0x2000002E = 0` and `*0x2000002F = 0`; set `*0x2000002D = 0`.

`*0x2000002D` is the "heating active" flag consumed by `0x1EB4`. `*0x2000002E`/`0x2F` are
status/mode bitfields read by the UI (`0x1018` checks bit 3, etc.) and by `0x1EB4`.

### Constant-power PWM (`FUN_00001EB4`)

Runs every loop. While `*0x2000002D == 1`:

- Reads battery voltage in mV via `FUN_000017F4(7)` (see §4).
- Computes a duty threshold:
  `q = 360000 / battery_mV`, `duty = (q * q) / 100`, clamped to 100.
  This equals `(3600 / battery_mV)^2 * 100`, i.e. constant-power feed-forward: lower
  battery voltage raises duty to maintain coil power.
- Writes per-channel duty thresholds `*0x2000003E`, `*0x2000003F`, `*0x20000040`,
  `*0x20000041` and copies to `*0x20000042..45` depending on the active mode/switch state
  (switch state 2 uses the boosted/parallel path; the exact per-channel assignment is in the
  `0x1EC0..0x2050` branches — all four channels are driven from these four thresholds).
- If heating is not active (`*2D != 1`), it clears all eight duty bytes, forces the four
  heater outputs low via `GPIOxDOCLR` (`P0.1`, `P4.6`, `P2.5`, `P0.5`), and clears
  `*0x20000032`, `*0x20000031`, `*0x20000030`, `*0x20000029`.

### Timer0 ISR (`FUN_00000BB8`, IRQ19)

TIMER0 is initialized by `FUN_00000DE0`: load `0x640` (1600), control register setup, enable
IRQ19 in NVIC (`FUN_00000680(0x13, 3)`). The ISR runs a 100-step PWM frame tracked by
`*0x20000029` (0..99, wraps at 100):

| Channel | Pin | ON condition | Turn-off bookkeeping |
| --- | --- | --- | --- |
| A | `P0.1` | `phase < *0x2000003E` | on falling edge `*0x20000025 = 20` |
| B | `P4.6` | `phase >= 100 - *0x2000003F` | `*0x20000026 = 20` |
| C | `P2.5` | `phase < *0x20000040` | `*0x20000027 = 20` |
| D | `P0.5` | `phase >= 100 - *0x20000041` | `*0x20000028 = 20` |

So A/C are active in the first part of the frame and B/D in the second part (interleaved
drive). Every tick it also decrements per-channel timers `0x25..0x28` (set to 20 when a
channel turns off) and, at end of frame (`phase == 100`), copies the pending duty values
`0x42..45` into the active thresholds `0x3E..41`, wraps `phase` to 0, and acknowledges
TIMER0 (`0x0E58(TIMER0)` writes `TIMER0ICLR = 1`).

While a channel is ON, the ISR checks its paired GPIO input:

- `P0.1` on → if `P0.0 == 0` and `*0x20000021 == 1` → call `FUN_00003354`.
- `P4.6` on → if `P4.7 == 0` and `*0x20000022 == 1` → call `0x3354`.
- `P2.5` on → if `P2.6 == 0` and `*0x20000023 == 1` → call `0x3354`.
- `P0.5` on → if `P0.4 == 0` and `*0x20000024 == 1` → call `0x3354`.

After each check the flag `0x21..24` is set to 1 (armed). `FUN_00003354` is a
reset/lockout action: it forces `P4.6`, `P2.5`, `P0.5` low (again `P0.1` is controlled only
by the ISR), clears counters `0x2000003E..45`, sets bit 3 (`0x08`) of `*0x2000002E`, and
reloads timeout `*0x2000002A = 1000`. The same routine is called from wake GPIO handlers
when the state conditions match.

> Hardware meaning of `P0.0/P0.4/P2.6/P4.7` is not established from firmware alone; they are
> treated as active-low per-channel supervision/fault inputs. With coils/sensor removed
> these lines may float or be pulled, and the stock firmware will abort heating if they read
> low while the corresponding output is on. Custom firmware must configure, emulate, or
> ignore them deliberately (bench ticket).

## 4. Battery voltage, state of charge and charger detect

### Voltage measurement (`FUN_000017F4`)

- Selects ADC channel value `0x1E` at `ADCCON2` (ADC base `0x4D800000`, register `+0x04`),
  triggers conversion, waits for completion (`ADCCON2 & 0x80`), then reads `ADCDATA7`
  (`0x4D80009C`) **10 times**.
- Drops the min and max sample, averages the remaining 8, then computes
  `result = (0x4B0000 / average) & 0xFFFF` — i.e. `(1200 << 12) / average`. This matches a
  ratiometric VDD measurement against an internal ~1.2 V reference, returning **battery
  voltage in millivolts** (typical values 3500..4130 mV line up with the SoC tables).
- The helper first reconfigures ADC (`0x1DC`, `0x1B6`, `0x2B8`, `0x2D8`, `0x294`) and calls
  the same conversion multiple times; ADC init is at `0x1890`.

### Percentage mapping (`FUN_00001770`, tables `0x33E4`, `0x340C`)

- Two 20-entry `uint16_t` tables (values in mV) map battery voltage to a 0..20 index (0..100 %
  in 5 % steps). Selector is `*0x200000BC`:
  - `*0x200000BC == 0` → table at `0x340C`: `3500, 3580, 3605, 3620, 3635, 3650, 3665,
    3680, 3695, 3715, 3735, 3755, 3775, 3795, 3820, 3850, 3880, 3920, 3960, 4010`
  - `*0x200000BC != 0` → table at `0x33E4`: `3745, 3780, 3810, 3830, 3840, 3860, 3880,
    3900, 3915, 3930, 3950, 3980, 4005, 4025, 4050, 4070, 4090, 4110, 4115, 4130`

### State machine (`FUN_00002144`)

Runs every main-loop iteration. Reads ADC voltage into `*0x200000C0`, maps via `0x1770`
or `0x2120` depending on charger/state, and smooths the displayed battery index in
`*0x200000CC` / `*0x200000BE` with debounce counters (`0x200000C8`, `0x200000CA`,
`0x200000D0`, `0x200000D1`, `0x200000BD`, `0x200000CD`). Notable observations:

- `GPIO4DI & 1` (`P4.0`) low → `*0x200000BC = 1` (charging/charger-present path, charging
  table) and increments/decrements the displayed index with different rates; high →
  `*0x200000BC = 0` (discharge path).
- `GPIO1DI & 1` (`P1.0`) has a separate debounce path that sets `*0x200000BD`/`*0x200000CD`
  and can force the target index to 20 (full) when transitioning (likely charge-complete /
  USB status — verify).
- If measured voltage is below `0x0140` (320) the index is forced to 0 in one branch.
- Low-voltage cutoff / output gating itself is not in this function; the e-liquid/UI state
  machine and `0x1628` status bits consume the result.

> **Interpretation caveat:** `*0x200000BE` is the battery level index passed to the display
> builder as `param_1 * 5` (0..100 %). In `0x1628` a status bit is set while `*0x200000BE == 0`
> (empty/low battery); this looks like an empty-battery indicator rather than an output enable.

## 5. E-liquid accounting (`0x20000038`, `0x1EB4` tail)

- A 32-bit counter at `0x20000038` is decremented by the SysTick handler while activity flag
  `*0x20000031 == 1` (1 unit/tick; switch state 2 subtracts 6 more every 10 ticks).
- `FUN_00001EB4` maps the remaining counter to a 0..20 index (`*0x2000003C`) using a 20-entry
  linear table in SRAM at `0x20000048` (initialized from flash at `0x34BC`):
  `0, 90000, 180000, 270000, ... 1,800,000` (step `0x15F90` = 90,000; 20 entries). It
  increments the index while `table[index] < *0x20000038`, giving 5 % steps. When the counter
  is 0 the index is 0. The display multiplies that index by 5.
- The counter's initial value and where it is loaded were not traced to a single constant;
  it is initialized as part of system/UI startup (`0x1718`, `0x0B08`) or persists in retained
  SRAM until cleared. Treat the mapping and decrement behavior as **derived**; confirm
  reset/refill semantics on hardware before relying on e-liquid level.

## 6. Sleep, wake and watchdog

### Sleep entry (`FUN_00001D28`)

Called every main loop. When the inactivity/sleep timer reaches 0 (`*0x200000E8` etc. path):

1. `FUN_000025C4(0,0,0x8000)` blanks the display shadow buffer.
2. `FUN_00000E34` disables TIMER0 (clears enable bit).
3. `FUN_000002F4` disables ADC.
4. `FUN_000018D0` configures pre-sleep GPIOs and wake interrupts:
   - disables/clears NVIC IRQ0/1/2/4;
   - writes GPIO PMS defaults (`GPIO0=0x44444444`, `GPIO1=0x40441443`,
     `GPIO2=0x44400004`, `GPIO3=0x44444444`, `GPIO4=0x44444443`);
   - configures `P1.6` (IRQ1), `P2.1`+`P2.2` (IRQ2), `P4.0`+`P4.4` (IRQ4) as wake
     inputs (various edge/both-edge modes) and enables NVIC IRQ1/2/4.
5. `FUN_000007FE`, `FUN_00000F7C` (watchdog re-arm/lock setup helpers), delay loop
   `FUN_000017BC(1)`.
6. Sets `SCB->SCR` bit 2 `SLEEPDEEP` (`0xE000ED00 + 0x10`, via `FUN`? code holds
   `DAT_1E38 = 0xE000ED00` and ORs `0x4` into `+0x10`).
7. Writes the deep-sleep key to `SYSCON->PCON` (`0x50000014`): value `0x5A69000A`
   (`DAT_1E3C` multiplied by `0x8000000` wraps to `0x50000000`, then `+0x14`).
8. Executes `WFI` (`WaitForInterrupt`).

On a wake event, the board continues at `FUN_00000B08` (system re-init), sets state
`*0x20000020 = 2`, and re-enters the main loop. `FUN_00001A44` (post-wake config) sets up
`P0.0`, `P0.4`, `P2.6`, `P4.7` as interrupt inputs, reconfigures `P0.1`/`P0.5`/`P2.5`/`P4.6`
as outputs and re-enables NVIC IRQ0/2/4; `FUN_0000274C` reconfigures the display pins.

### Watchdog

- Init path `FUN_00000EE8` / `0x0F30` / `0x0F60` sets up WDT and locks it with keys
  (`0x55AA6699`, `0x55AA55AA`, `0x5A69xxxx` observed in `0xF7C`/`0xFB4` helpers).
- `FUN_00000EC4` is called every main-loop pass: writes the WDT reload/lock sequence
  (`WDTLOAD` context via `WDTICLR` at `0x47800014`). If the main loop stalls, WDT reset is
  expected; exact timeout not derived.
- `0x0B08` initial init also calls `0xEE8` (WDT setup) and `0x1890` (ADC init), `0xDE0`
  (TIMER0 init), `0x050C` (clock setup).

## 7. Display pipeline summary

- `FUN_0000274C` configures the 7 display pins (`P3.0/P3.1/P3.2/P3.4/P3.5/P3.6` and `P4.3`)
  as GPIO outputs; `P3DIDB=1`, `P4DIDB=8`.
- `FUN_000025C4` builds the 5-byte shadow buffer at `0x200000EE` from
  `(battery_index*5, liquid_index*5, flags)`: bytes 0/1 battery tens/units, bytes 2/3 liquid
  tens/units (7-seg font at `0x3434`), byte 4 icons. See [`display.md`](display.md) for the
  full bit/flag truth table.
- SysTick → `0x2440` (blank all pins) → `0x2880` (one of 7 charlieplex phases from
  `*0x200000F3`) runs continuously; phase 6 wraps to 0.
- `FUN_00001018` is the display/UI state machine driven from `FUN_000017D0`; it selects
  `flags` (`0x9F` / `0xFF` / `0x0F` / `0x0D` / `0x8000`) based on switch state, sensor
  activity, charging and timers, and calls `0x25C4`.

## 8. Unknowns and limitations

- Ghidra import was raw-binary with only Reset seeded; IRQ handlers and regions
  `0x0880..0x0A24`, `0x0BB8..0x0DE0`, `0x1018..0x15E0`, `0x2440..0x2880`, `0x2880..0x3354`
  were decoded manually. Individual function boundaries in those regions are inferred from
  prologues/call targets.
- Register field semantics (GPIO PMS nibble values, ADC channel `0x1E`, WDT unlock key
  sequence, SYSCON PCON deep-sleep key) are inferred from instruction patterns and SVD
  register offsets; the vendor header/CMSIS pack field descriptions were not obtained (pack
  URL returned HTTP 403).
- SysTick/TIMER0 time bases, WDT timeout, and exact per-channel mapping to `O1..O4` pads are
  not established from static analysis; see [`bench-plan.md`](bench-plan.md).
- No claim is made that the stock image contains all code paths; the analysis covers the
  reachable main flow and the listed IRQ vectors.
