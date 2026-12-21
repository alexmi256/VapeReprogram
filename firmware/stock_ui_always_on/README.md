# Stock-UI always-on coil-output firmware

This variant preserves the stock firmware's display, switch handling, battery/charging
logic, e-liquid accounting, sleep and watchdog behavior. The only functional change is that
the four heater gate outputs are continuously driven on while the stock slide switch is in
an active position (state 1 or 2), without requiring the airflow sensor or stock PWM/duty.

## Exact changes vs `dumps/flash_main_0x00000000_64k.bin`

1. **Main-loop hook** — the stock `bl FUN_00001d28` at `0x1EA2` is changed to `bl main_hook`
   at `0x4000`. `main_hook` reads stock switch state `*0x200000AA`:
   - nonzero (switch on in either mode): sets `GPIO0DOSET=0x22`, `GPIO2DOSET=0x20`,
     `GPIO4DOSET=0x40` → `P0.1`, `P0.5`, `P2.5`, `P4.6` high;
   - zero (switch off): sets the corresponding `GPIOxDOCLR` bits → all four low.
   In the active state the hook returns immediately and skips stock `FUN_00001d28`
   (inactivity auto-sleep: without the airflow sensor it would blank the display and
   reconfigure the GPIOs as inputs after ~4 s). In the off state it calls the original
   stock `FUN_00001d28` unchanged, preserving stock switch-off sleep.
2. **TIMER0 PWM ISR disabled** — vector slot 35 at `0x008C` now points to an injected stub
   at `0x4100` that only writes `TIMER0ICLR=1` and returns, so the stock PWM ISR cannot
   toggle or clear the outputs.
3. **Stock GPIO-clear paths NOPed** — the output-clear stores in `FUN_00001EB4`
   (`0x205C`, `0x2068`, `0x2074`, `0x207E`) and `FUN_00003354`
   (`0x335C`, `0x3368`, `0x3374`, `0x337E`) are replaced with 2-byte NOPs so the stock
   inactive/fault paths cannot turn the outputs off.
4. Injected code is placed in unused flash at `0x4000`–`0x41xx`; nothing else changes.

## Behavior

- Switch in either active position: all `O1..O4` pads are continuously at battery voltage
  relative to `G`, and the stock UI/display stays awake (inactivity sleep is skipped). The
  airflow sensor (`P1.6`), puff timeout and PWM duty are irrelevant.
- Switch in the off/middle position: stock behavior — hook drives outputs low; stock UI goes
  off and stock deep-sleep logic still runs (display/UI/BMS/charging logic is unchanged).
- Display and battery/status UI are running the original stock code again.

## Build

```bash
python3 firmware/stock_ui_always_on/build.py
```

Output: `firmware/stock_ui_always_on/build/stock_ui_always_on_64k.bin`.

Flash with the existing FMC flasher (same wiring/retry behavior as the other image):

```bash
python3 firmware/always_on/flash_fmc.py --yes \
  --image firmware/stock_ui_always_on/build/stock_ui_always_on_64k.bin
```

Repo `AGENTS.md` rules apply; flash only with explicit confirmation and a verified backup.
