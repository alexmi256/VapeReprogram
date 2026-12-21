# Stock-UI always-on with bottom-position display blank

Variant of `firmware/stock_ui_always_on`:

- Switch **top** (state 2): coil outputs continuously on; stock display/UI works as before.
- Switch **bottom** (state 1): coil outputs continuously on; the 5-byte display shadow buffer
  is zeroed every loop after the stock UI update, so the LCD/LED display shows nothing
  (LED current is zero), while stock UI/BMS logic still runs.
- Switch **middle/off** (state 0): outputs off, stock sleep/display-off behavior unchanged.

Everything else from `stock_ui_always_on` is unchanged: stock init/UI/BMS/charging/sleep,
TIMER0 ISR ack-only stub, NOPed stock output-clear stores, skips stock inactivity sleep
while switch is active.

## Build

```bash
python3 firmware/stock_ui_bottom_blank/build.py
```

Output: `firmware/stock_ui_bottom_blank/build/stock_ui_bottom_blank_64k.bin`.

Flash with:

```bash
python3 firmware/always_on/flash_fmc.py --yes \
  --image firmware/stock_ui_bottom_blank/build/stock_ui_bottom_blank_64k.bin
```
