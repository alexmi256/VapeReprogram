# VapeReprogram — Salvaged `FDY011-V1.0R` (`Cmsemicon CMS32F0301`)

Hardware reverse-engineering and reprogramming notes for a salvaged vape PCB marked **`FDY011-V1.0R`** (`2024/7/15`, `E090`) taken from a **MOFO × UWELL VISCORE Re fuel** dual-chamber disposable vape, powered by a **Cmsemicon CMS32F0301QN32** (ARM Cortex-M0+) microcontroller.

## Status

- **SWD access:** **Unlocked & readable** (no Readout Protection enabled)
- **Full stock firmware backed up:** 64 KB main flash (`13,664` bytes used, `50.7 KB` blank `0xFF`)
- **Next milestone:** Trace exact MCU GPIO assignments (7-pin LED matrix, slide switch, puff sensor `SE`, and `O1`–`O4` heater drivers) and set up a custom firmware build + flash workflow

---

## Board Overview & Components

| Component | Visible Marking | Package | Qty | Role / Notes |
|---|---|---|---|---|
| **Microcontroller** | `CMS32F0301` / `241201A` | QFN-32 (5×5 mm) | 1 | **Cmsemicon `CMS32F0301QN32`** (ARM Cortex-M0+ r0p1, up to 64 MHz, 64 KB Flash, 8 KB SRAM, 1 KB Data Flash) |
| **Battery Charger IC** | `ETA609x` / `B408C` *(approx.)* | 10-pin MSOP/DFN | 1 | ETA Solutions `ETA6098`/`ETA6096`-class switching Li-ion battery charger paired with an external shielded power inductor near USB-C |
| **Heater Power MOSFETs** | `R1` | SOT-23 | 4 | High-side P-channel MOSFETs (`CJ3401`/`AO3401`-class) switching heater outputs `O1`, `O2`, `O3`, and `O4` |
| **MOSFET Gate Drivers** | `E23` | SOT-323 / SC-70 | 4 | NPN digital bias-resistor transistors (`DTC143Z`-class), one paired with each `R1` MOSFET to pull its gate low from MCU GPIO |
| **Aux / Protection SOT-23** | `8K` + `2` | SOT-23 | 1 | Adjacent to USB-C `5V` and decoupling caps (likely a 6.8 V Zener/OVP such as `MMBZ5235B` or supervisor/LDO — exact part TBD via multimeter) |
| **Segmented LED Display** | *(custom module)* | 7-pin FPC ribbon | 1 | Wired directly to 7 pins of the MCU (charlieplexed matrix): dual 2-digit `%` readouts (battery ⚡ + e-liquid 💧) and 4 rocket mode icons |
| **Slide Switch** | *(3-position)* | SMD side-actuated | 1 | Power / boost mode selector |
| **Puff / Airflow Sensor** | *(3-pin mic capsule)* | Wired to `VDD`, `SE`, `GND` | 1 | Capacitive/electret airflow trigger connected to the `SE` test pad |
| **USB-C Receptacle** | — | SMD | 1 | 5 V charging input (`5V` test pad) |

### PCB Photos

**Front — MCU (`CMS32F0301QN32`), 4× `R1`/`E23` heater stages, `ETA609x` charger, slide switch, and 7-pin display FPC:**

![FDY011-V1.0R PCB front showing CMS32F0301 MCU, MOSFETs, charger IC, and display ribbon](docs/images/pcb_front_components.jpg)

**Back — Silkscreen (`FDY011-V1.0R 2024/7/15 E090`), SWD pads (`SCK`, `DAT`), sensor pads (`VDD`, `SE`, `GND`), power (`BAT+`, `BAT-`, `5V`), and coil outputs (`O1`–`O4`, `G`):**

![FDY011-V1.0R PCB back showing test pads and silkscreen](docs/images/pcb_back_testpads.jpg)

**Assembled Front — Segmented LED display (`%` battery, `%` liquid, 4 rocket icons) and dual atomizer chimneys:**

![Assembled front view with segmented LED display and dual chimneys](docs/images/assembly_front_display_coils.jpg)

---

## SWD Wiring (ST-Link V2)

| ST-Link V2 Pin | PCB `FDY011-V1.0R` Pad | Notes |
|---|---|---|
| `SWCLK` | `SCK` | SWD clock |
| `SWDIO` | `DAT` | SWD bidirectional data |
| `GND` | `GND` / `BAT-` | Common ground |
| `3.3V` | `VDD` / `BAT+` | Battery disconnected; measured `3.26 V` |
| `RST` | *(not connected)* | Probed with `reset_config none` |

![ST-Link V2 wired to FDY011-V1.0R SWD pads](docs/images/stlink_v2_wiring_overview.jpg)

### Important Note: Deep Sleep Wake Window

The stock firmware places the CMS32F0301 into **Deep Sleep** shortly after boot when idle, which turns off the SWD clock and causes `STLINK_JTAG_GET_IDCODE_ERROR` / `init mode failed`.

Without `NRST` wired, start a polling OpenOCD connect loop (see [`scripts/dump_cms32f0301.sh`](scripts/dump_cms32f0301.sh)) and **power-cycle `3.3V` (or wake the board)** to catch the active window and halt the core.

---

## Verified Chip & SWD Telemetry

Captured with **OpenOCD `0.12.0`** over **ST-Link V2** (`VID:PID 0483:3748`, firmware `V2J39S7`, `dapdirect_swd`, `100 kHz`, `reset_config none`):

| Register / Property | Value | Details |
|---|---|---|
| **SWD DPIDR** | `0x0bc11477` | ARM Cortex-M0+ SW-DP |
| **AP #0 APIDR** | `0x04770031` | `MEM-AP AHB3` |
| **MEM-AP BASE** | `0xe00ff003` | Valid ARM Cortex-M0+ ROM table (`0xe00ff000`) |
| **ROM Table Components** | SCS `0xe000e000`, DWT `0xe0001000`, BPU `0xe0002000` | 4 hardware breakpoints, 2 watchpoints |
| **CPUID (`0xE000ED00`)** | `0x410cc601` | **ARM Cortex-M0+ r0p1** |
| **Core Halt State** | `Thread` mode | `xPSR: 0x21000000`, `pc: 0x00001e4c`, `msp: 0x200008f4` |

Full raw OpenOCD log: [`dumps/probe_info.txt`](dumps/probe_info.txt)

---

## CMS32F0301 Official Memory Map

From the official CMSIS Device Family Pack descriptor [`packs/Cmsemicon.CMS32F0301.pdsc`](packs/Cmsemicon.CMS32F0301.pdsc) (`Cmsemicon::CMS32F0301@0.1.5`):

- **Core:** ARM Cortex-M0+ r0p1, up to 64 MHz (24–64 MHz internal RC ±1%), MPU present
- **Supply voltage:** `1.8 V – 5.5 V`
- **Peripherals:** 15-ch 12-bit ADC, 2× PGA, 2× CMP, Temp sensor, I2C, 4-wire SPI, 5× 3-wire SPI, 3× UART, TIM40/TIM41, RTC, WDT

| Region | Start Address | Size | Notes |
|---|---|---|---|
| **Main Code Flash (`IROM1`)** | `0x00000000` | `0x10000` (64 KB) | Executable code & vector table |
| **Data Flash** | `0x00500000` | `0x00600` (1.5 KB) | Listed as 1 KB Data Flash; `CMS32F0301_DataFlash.FLM` covers `0x600` |
| **SRAM (`IRAM1`)** | `0x20000000` | `0x02000` (8 KB) | System RAM |

---

## Memory Dumps & Checksums

| File | Address | Size | SHA-256 | Notes |
|---|---|---|---|---|
| [`dumps/flash_main_0x00000000_64k.bin`](dumps/flash_main_0x00000000_64k.bin) | `0x00000000` | 64 KB (`65536` B) | `958cfc376bb47495675a7156ca10d945cc7893d5f4a6f41e32125ae3f1ef911b` | Firmware occupies `0x0000`–`0x355F` (`13,664` B); `0x3560`–`0xFFFF` is blank `0xFF` |
| [`dumps/dataflash_0x00500000_1536b.bin`](dumps/dataflash_0x00500000_1536b.bin) | `0x00500000` | 1.5 KB (`1536` B) | `80422bc3d307b4a25bdafcc84ac7fb01cb55a09810e8b0f37bb12e0edb5c48ca` | Read back all `0x00` (unused by stock firmware or clock/read-gated) |
| [`dumps/sram_0x20000000_8k.bin`](dumps/sram_0x20000000_8k.bin) | `0x20000000` | 8 KB (`8192` B) | `0561f64821b3c44ef637836c8cdbe333550242ad4343bf82f020435811a58c10` | Runtime SRAM snapshot captured while halted |

Verify checksums with:

```bash
(cd dumps && sha256sum -c SHA256SUMS.txt)
```

---

## Initial Static Analysis of Stock Firmware

### Vector Table (`0x00000000 – 0x000000BF`)

- **Initial Stack Pointer (`MSP`):** `0x200008f8` (~2.2 KB of the 8 KB SRAM used)
- **Active Handlers** (all unused IRQs point to default loop `0x000000eb`):
  - `Reset`: `0x000000d9`
  - `NMI`: `0x000000e1`
  - `HardFault`: `0x000000e3`
  - `SVCall`: `0x000000e5`
  - `PendSV`: `0x000000e7`
  - `SysTick`: `0x00000881`
  - `IRQ0`: `0x00000311`
  - `IRQ1`: `0x00000379`
  - `IRQ2`: `0x00000395`
  - `IRQ4`: `0x000003fd`
  - `IRQ12`: `0x000002a5`
  - `IRQ19`: `0x00000bb9`
  - `IRQ31`: `0x00000535`

### Observed MMIO & Peripheral Base Addresses

Extracted from PC-relative `LDR` literal pools and `MOVS`/`LSLS` base-address constructions in `0x00C0–0x355F`:

- **Core / NVIC / SCB:** `0xE000E000`, `0xE000E100`, `0xE000E180`, `0xE000E280`, `0xE000ED00`, `0xE000ED1C`
- **System Control / Clock / Power (`SYSCON`):** `0x50000000` (`0x50000080`, `0x50000100`, `0x500001C0`)
- **GPIO Ports 0–4:** `0x52000000`, `0x52800000`, `0x53000000`, `0x53800000` (heaviest usage — likely charlieplexed 7-pin LED matrix), `0x54000000`
- **APB / AHB Peripherals:** `0x46800000`, `0x47800000` (`0x47800500`), `0x4D800000` (`0x4D800080`)
- **Unlock / Protection Keys Seen:** `0x55AA6699`, `0x55AA55AA`, `0x5A690000`, `0x5A69000A`
- **Data Flash (`0x00500000`):** No references found in the firmware binary.

---

## Reproducing the Read-Only Probe & Dump (Linux)

### 1. Install OpenOCD & ST-Link `udev` Rules (Arch Linux)

```bash
sudo pacman -S openocd
sudo udevadm control --reload-rules && sudo udevadm trigger
```

Verify the ST-Link V2 (`0483:3748`) is visible:

```bash
lsusb -d 0483:
```

### 2. Run the Catch-and-Dump Script

```bash
./scripts/dump_cms32f0301.sh
```

Power-cycle `3.3V` (or wake the board) while the script polls; it halts the core immediately on connect and writes all dumps plus `SHA256SUMS.txt` into `dumps/`.

---

## Reverse-Engineering Analysis & Roadmap

REA 7.2.0 / Ghidra 12.2 analysis of the stock firmware is documented under
[`docs/analysis/`](docs/analysis/):

- [`docs/analysis/pinmap.md`](docs/analysis/pinmap.md) — GPIO pin roles, peripheral/register map, confidence levels
- [`docs/analysis/display.md`](docs/analysis/display.md) — 7-pin charlieplex display matrix, 40-LED shadow buffer, 7-segment font, icon flag mapping
- [`docs/analysis/firmware-stock.md`](docs/analysis/firmware-stock.md) — boot/main loop, switch/puff gating, heater PWM, battery/charging logic, sleep/wake, watchdog
- [`docs/analysis/software-guide.md`](docs/analysis/software-guide.md) — firmware development guide: RAM map, toolchain, FMC flashing, WDT/sleep/SWD pitfalls, example images, BMS notes
- [`docs/analysis/bench-plan.md`](docs/analysis/bench-plan.md) — bench checks to confirm output-to-`O1..O4` mapping, display artwork, and supervision inputs
- [`docs/analysis/bms-spec.md`](docs/analysis/bms-spec.md) — draft BMS/continuous-output state machine and protection thresholds

Issue roadmap: [#1 pin map](https://github.com/alexmi256/VapeReprogram/issues/1) ·
[#2 display matrix](https://github.com/alexmi256/VapeReprogram/issues/2) ·
[#3 stock firmware analysis](https://github.com/alexmi256/VapeReprogram/issues/3) ·
[#4 toolchain/flash](https://github.com/alexmi256/VapeReprogram/issues/4) ·
[#5 BMS/continuous-output firmware](https://github.com/alexmi256/VapeReprogram/issues/5) ·
[#6 bench verification](https://github.com/alexmi256/VapeReprogram/issues/6) ·
[#7 BMS spec](https://github.com/alexmi256/VapeReprogram/issues/7)

---

## Always-on heater-output firmware

[`firmware/always_on/`](firmware/always_on/) contains a minimal prototype image that reuses
the stock init (`0xB08`) and then branches to an injected stub at `0x4000`. The stub disables
interrupts/Timer0, configures `P0.1`, `P0.5`, `P2.5`, `P4.6` as push-pull outputs and drives
all four high (all `O1..O4` pads at battery voltage relative to `G`), and feeds the watchdog
forever. No airflow-sensor (`P1.6`), switch, display/UI, sleep or BMS logic remains. See
[`firmware/always_on/README.md`](firmware/always_on/README.md) for build, verification, and
the destructive `flash_fmc.py` procedure.

[`firmware/stock_ui_always_on/`](firmware/stock_ui_always_on/) is the stock-preserving variant:
display/UI, switch, battery/charging, e-liquid and sleep logic are all left intact; only the
four coil gate outputs are forced high continuously while the slide switch is in an active
position by a small main-loop hook, with the stock PWM ISR neutralised and stock output-clear
stores NOPed. Use this one if the display/battery indicator should keep working like stock.

[`firmware/stock_ui_bottom_blank/`](firmware/stock_ui_bottom_blank/) is the same stock-UI
always-on firmware, except the display shadow buffer is zeroed while the switch is in the
**bottom** position (outputs stay on, stock UI/BMS still runs). Switch **top** keeps the full
stock battery/liquid display. Switch middle remains stock off/sleep.

[`firmware/bench_test/`](firmware/bench_test/) is a temporary mailbox-controlled test firmware
(display bit walking, per-output driving, raw GPIO/ADC readback over SWD) used to confirm the
display and output mappings now recorded in `docs/analysis/`.

---

## Additional Photos

More teardown and enclosure reference images are stored in [`docs/images/`](docs/images/) (EXIF-stripped):

- [`docs/images/stlink_v2_solder_closeup.jpg`](docs/images/stlink_v2_solder_closeup.jpg) — Close-up of SWD jumper solder joints on `VDD`, `GND`, `SCK`, and `DAT`
- [`docs/images/teardown_back_wired_1.jpg`](docs/images/teardown_back_wired_1.jpg) — Stock teardown wiring (battery leads, 3-wire puff sensor, quad coil leads)
- [`docs/images/teardown_back_wired_2.jpg`](docs/images/teardown_back_wired_2.jpg) — Alternate angle of original teardown wiring and sensor mount
- [`docs/images/donor_enclosure_front.jpg`](docs/images/donor_enclosure_front.jpg) — Donor enclosure front (`MOFO × UWELL VISCORE Re fuel`)
- [`docs/images/donor_enclosure_back.jpg`](docs/images/donor_enclosure_back.jpg) — Donor enclosure back (`Flavorless / Sans saveur`, 20 ml)

---

## Repository Layout

```text
.
├── README.md
├── AGENTS.md
├── .gitignore
├── docs/
│   └── images/
│       ├── assembly_front_display_coils.jpg
│       ├── donor_enclosure_back.jpg
│       ├── donor_enclosure_front.jpg
│       ├── pcb_back_testpads.jpg
│       ├── pcb_front_components.jpg
│       ├── stlink_v2_solder_closeup.jpg
│       ├── stlink_v2_wiring_overview.jpg
│       ├── teardown_back_wired_1.jpg
│       └── teardown_back_wired_2.jpg
├── dumps/
│   ├── SHA256SUMS.txt
│   ├── probe_info.txt
│   ├── flash_main_0x00000000_64k.bin
│   ├── dataflash_0x00500000_1536b.bin
│   └── sram_0x20000000_8k.bin
├── packs/
│   └── Cmsemicon.CMS32F0301.pdsc
└── scripts/
    └── dump_cms32f0301.sh
```
