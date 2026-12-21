# Always-on heater-output firmware

Minimal patch of the stock `FDY011-V1.0R` firmware intended to turn the board into a
continuous power source on the former coil pads.

## Behavior

- Runs the stock reset/startup and stock system init at `0xB08` (clock tree, GPIO pin
  configuration, watchdog and Timer0 setup).
- At `main` address `0x1E72` (immediately after `bl 0xB08`), branches to the injected stub at
  `0x4000` instead of running the stock UI/BMS/puff logic.
- The stub:
  - disables interrupts and turns TIMER0 off;
  - forces `P0.1`, `P0.5`, `P2.5`, `P4.6` to push-pull outputs and drives all four high;
  - feeds the watchdog in an infinite loop (same unlock/refresh sequence as stock
    `FUN_00000EC4`).
- Polarity: each output pin is the input to the stock NPN gate driver / high-side P-channel
  MOSFET; logic **high** turns that MOSFET on. All four `O1..O4` pads therefore sit at
  battery voltage relative to `G` (ground) while the MCU is powered.
- No airflow sensor (`P1.6`), switch state, BMS/ADC logic, supervision inputs, display or
  sleep logic is required: they are bypassed because the main loop never runs.

## Assumptions and limits

- Pads `O1..O4` are high-side switched battery-positive outputs referenced to `G` (as the
  stock silkscreen/README wiring implies). Verify load polarity before connecting the ESP32
  or speaker; do not connect a load between two `O` pads, connect from one `O` pad to `G`.
- Output voltage equals the battery/cell rail (about 3.0–4.2 V Li-ion), not a regulated
  3.3 V rail. Use a regulator if the load requires one.
- The four supervision inputs (`P0.0`, `P0.4`, `P2.6`, `P4.7`) are ignored; with the original
  coils removed they have no effect on the outputs in this firmware.
- The stock deep-sleep and discharge-protection logic are bypassed. Cell undervoltage
  protection is therefore not implemented; do not leave a Li-ion cell connected to a load
  that can over-discharge it.
- The MCU busy-loops feeding the watchdog, so no low-power mode is used.
- This reuses stock code as a base; flash only with a verified stock backup and explicit
  confirmation (see [`../README`](../../README.md) and repo `AGENTS.md`).

## Build

On a host with LLVM (`clang`, `ld.lld`, `llvm-objcopy`; e.g. Arch `clang lld llvm`):

```bash
python3 firmware/always_on/build.py
```

Outputs under `firmware/always_on/build/`:

- `always_on_64k.bin` — full 64 KB image with the branch-link patch at `0x1E72` and stub at `0x4000`
- `always_on.elf` — linked ELF used to extract the sections
- `stub.bin`, `patch.bin` — the injected stub and 4-byte branch encoding

The build script verifies the stock dump SHA-256 (`958cfc…11b`) before patching.

## Flash (destructive — requires verified backup + explicit confirmation)

Target wiring is the same as the dump setup: `SCK` -> SWCLK, `DAT` -> SWDIO, `GND`/`BAT-` ->
GND, `VDD`/`BAT+` -> 3.3 V. OpenOCD has no CMS32F0301 flash driver, so `flash_fmc.py`
drives the FMC controller (`0x49800000`) directly over SWD with the same sequence as the
vendor CMS32F030 FLM (clock setup, `FMCLOCK=0x55AA6699`, chip erase, word program) while
feeding the stock watchdog. It then reads back all 64 KB and compares hashes.

```bash
python3 firmware/always_on/flash_fmc.py --yes
# or: firmware/always_on/flash.sh --yes
```

The stock firmware enters deep sleep quickly and disables SWD, so start the script and then
**power-cycle the board's 3.3 V** (or wake it) during the first seconds; the script retries
until it catches the active window. It prints the verified SHA-256 on success. Keep the
original `dumps/flash_main_0x00000000_64k.bin` as the rollback image and reflash it with the
same script (`--image dumps/flash_main_0x00000000_64k.bin`) if needed.

Do not run the flash script until the user explicitly confirms the write; the repository
`AGENTS.md` requires that confirmation and a verified backup.

**Verified on hardware:** the image was flashed over the ST-Link on `alex-um780` with
`flash_fmc.py --yes`; OpenOCD read back all 65,536 bytes matching the image SHA-256 above,
and the running firmware was confirmed halted in the stub loop (`PC=0x404C`) with
`P0.1`, `P0.5`, `P2.5`, `P4.6` configured as outputs and all driven high.
