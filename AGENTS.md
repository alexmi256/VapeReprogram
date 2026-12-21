# AGENTS.md — Coding & Hardware Agent Guide for `VapeReprogram`

This repository documents reverse-engineering, dumping, and reprogramming a salvaged vape PCB (`FDY011-V1.0R`) containing a **Cmsemicon CMS32F0301** (ARM Cortex-M0+ r0p1) microcontroller.

---

## Hardware & Safety Rules

1. **Read-only before destructive flash ops:** Never run mass-erase, chip-unlock, flash-write, or option-byte modification commands until the user explicitly confirms and a verified backup exists in `dumps/`.
2. **Never energize heating/atomizer outputs blindly:** This PCB originally controlled a vape heater MOSFET and Li-ion battery circuit. When writing or testing custom GPIO/PWM firmware:
   - Keep the battery disconnected and power from ST-Link `3.3V` (or a current-limited bench supply) during development.
   - Leave unknown GPIOs as inputs (hi-Z) until traced on the PCB or verified in disassembly so you do not drive power MOSFETs or short charger lines.
3. **Never touch SWD pins carelessly in firmware:** Do not remap `SWCLK`/`SWDIO` to GPIO or enter immediate Deep Sleep at boot without a startup delay (e.g., 1–2 s) or wake button, because `NRST` is not wired on the standard 4-pin header.

---

## Target Hardware Quick Reference

- **PCB Marking:** `FDY011-V1.0R`
- **MCU:** Cmsemicon `CMS32F0301` (ARM Cortex-M0+ r0p1, up to 64 MHz, 1.8–5.5 V)
- **Probe:** ST-Link V2 (`VID:PID 0483:3748`), OpenOCD `dapdirect_swd` at `100 kHz`, `reset_config none`
- **Wiring:** `SWCLK` → `SCK`, `SWDIO` → `DAT`, `GND` → `GND`/`BAT-`, `3.3V` → `VDD`/`BAT+` (`NRST` unconnected)
- **Verified IDs:**
  - `DPIDR`: `0x0bc11477`
  - `APIDR`: `0x04770031` (`MEM-AP AHB3`)
  - `CPUID` (`0xE000ED00`): `0x410cc601`
- **Memory Map** (per [`packs/Cmsemicon.CMS32F0301.pdsc`](packs/Cmsemicon.CMS32F0301.pdsc) v0.1.5):
  - Main Code Flash (`IROM1`): `0x00000000`, `64 KB` (`0x10000`)
  - Data Flash: `0x00500000`, `1.5 KB` (`0x600`, datasheet lists 1 KB Data Flash)
  - SRAM (`IRAM1`): `0x20000000`, `8 KB` (`0x2000`)
- **Known MMIO Bases (from stock firmware disassembly):**
  - `SYSCON` / Clock / Power: `0x50000000`
  - GPIO Ports 0–4: `0x52000000`, `0x52800000`, `0x53000000`, `0x53800000`, `0x54000000`
  - Peripherals (Timers / ADC / WDT / FMC): `0x46800000`, `0x47800000`, `0x4D800000`

---

## SWD Connection Behavior (Deep Sleep Gotcha)

The stock firmware enters **Deep Sleep** quickly when idle, turning off the SWD clock (`STLINK_JTAG_GET_IDCODE_ERROR`).
- When connecting to stock firmware without `NRST`, use a polling loop (see [`scripts/dump_cms32f0301.sh`](scripts/dump_cms32f0301.sh)) and ask the user to power-cycle `3.3V` or wake the board.
- Once halted via `halt`, the core stays awake for subsequent SWD commands as long as power is maintained (unless reset by watchdog).

---

## Repository Structure & Conventions

- `README.md` — Project overview, wiring, verified SWD telemetry, memory map, and dump summary.
- `AGENTS.md` — This file; operational rules and hardware context for AI/human contributors.
- `dumps/` — Read-only memory backups, raw OpenOCD telemetry (`probe_info.txt`), and `SHA256SUMS.txt`. Never overwrite original stock dumps; put new captures in separate timestamped files.
- `packs/` — Official CMSIS `.pdsc` metadata (`Cmsemicon.CMS32F0301.pdsc`). Do not commit large binary `.pack` archives (ignored in `.gitignore`).
- `scripts/` — Reproducible OpenOCD / analysis scripts. Keep default probe scripts strictly read-only; name any destructive erase/flash script explicitly (e.g., `flash_*.sh`) and require explicit user confirmation.

---

## Local Tooling

- **OpenOCD** (`openocd` 0.12+): Primary SWD probe/dump tool (`interface/stlink-dap.cfg`, `dapdirect_swd`).
- **Python / pyOCD / Capstone:** Optional local `.venv/` (gitignored) for binary analysis and `pyocd` flashing once a `Cmsemicon.CMS32F0301` `.pack` (`.FLM` flash algorithm) is available.
- **Verify dump integrity:**
  ```bash
  (cd dumps && sha256sum -c SHA256SUMS.txt)
  ```
- **Syntax-check shell scripts:**
  ```bash
  bash -n scripts/*.sh
  ```
