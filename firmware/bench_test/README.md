# Bench-test firmware

Mailbox-controlled test firmware for the `FDY011-V1.0R` board. Runs the stock init (`0xB08`)
for clocks/GPIO/SysTick, then replaces the main loop with a test loop. **Temporary** — restore
`firmware/stock_ui_always_on/build/stock_ui_always_on_64k.bin` afterward.

## Mailbox at `0x20000400` (32-bit words)

| Word | Offset | Meaning |
| --- | --- | --- |
| 0 | `0x00` | magic `0x54455354` written by firmware |
| 1 | `0x04` | display mode: `0` blank, `1` single global bit, `2` raw 5-byte shadow from words 3..7, `3` live switch state (`1`=top/P2.1 high, `2`=middle/both low, `3`=bottom, `4`=both high; bottom digits show raw P2.1/P2.2) |
| 2 | `0x08` | bit index 0..39 for mode 1 |
| 3..7 | `0x0C..0x1C` | raw shadow bytes 0..4 (low 8 bits each) for mode 2 |
| 8 | `0x20` | output mask: bit0=`P0.1`, bit1=`P0.5`, bit2=`P2.5`, bit3=`P4.6` |
| 9 | `0x24` | heartbeat counter |
| 10..14 | `0x28..0x38` | raw `GPIO0DI..GPIO4DI` |
| 15 | `0x3C` | stock ADC battery voltage in mV (`FUN_000017F4(7)`) |

The stock SysTick handler keeps scanning the display from `0x200000EE..0x200000F2`; the test
loop just writes that shadow buffer. All peripheral IRQs are masked in NVIC so stock GPIO/
TIMER ISRs cannot alter the output pins; SysTick remains active for the display.

## Build/flash

```bash
python3 firmware/bench_test/build.py
python3 firmware/always_on/flash_fmc.py --yes \
  --image firmware/bench_test/build/bench_test_64k.bin
```
