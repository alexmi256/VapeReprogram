#!/usr/bin/env bash
# Read-only SWD catch-and-dump script for Cmsemicon CMS32F0301 (FDY011-V1.0R)
# Polls SWD with ST-Link V2 until the MCU wakes (power-cycle 3.3V if sleeping),
# then halts the core and dumps Main Flash (64 KB), Data Flash (1.5 KB), and SRAM (8 KB).

set -u

OUT_DIR="${1:-dumps}"
TIMEOUT_SEC="${2:-120}"
SWD_KHZ="${3:-100}"

mkdir -p "$OUT_DIR"

echo "Polling ST-Link V2 over SWD (${SWD_KHZ} kHz, reset_config none) for up to ${TIMEOUT_SEC}s..."
echo "If the board is in deep sleep, power-cycle 3.3V or wake the board now."

end=$((SECONDS + TIMEOUT_SEC))
attempt=0

while [ "$SECONDS" -lt "$end" ]; do
  attempt=$((attempt + 1))
  out=$(openocd -f interface/stlink-dap.cfg \
    -c "transport select dapdirect_swd" \
    -c "adapter speed ${SWD_KHZ}" \
    -c "reset_config none" \
    -c "swd newdap chip cpu -expected-id 0" \
    -c "dap create chip.dap -chain-position chip.cpu" \
    -c "target create chip.cpu cortex_m -dap chip.dap" \
    -c "init" \
    -c "halt 500" \
    -c "echo {=== DAP INFO ===}" \
    -c "chip.dap info" \
    -c "echo \"APIDR: [chip.dap apreg 0 0xfc]\"" \
    -c "echo {=== CPUID ===}" \
    -c "mdw 0xE000ED00 1" \
    -c "echo {=== REGISTERS ===}" \
    -c "reg" \
    -c "echo {=== DUMP MAIN FLASH 64KB ===}" \
    -c "dump_image ${OUT_DIR}/flash_main_0x00000000_64k.bin 0x00000000 0x10000" \
    -c "echo {=== DUMP DATA FLASH 1.5KB ===}" \
    -c "catch {dump_image ${OUT_DIR}/dataflash_0x00500000_1536b.bin 0x00500000 0x600}" \
    -c "echo {=== DUMP SRAM 8KB ===}" \
    -c "dump_image ${OUT_DIR}/sram_0x20000000_8k.bin 0x20000000 0x2000" \
    -c "shutdown" 2>&1)
  rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "Connected and dumped on attempt ${attempt} (t=${SECONDS}s)."
    printf '%s\n' "$out" > "${OUT_DIR}/probe_info.txt"
    (cd "$OUT_DIR" && sha256sum flash_main_0x00000000_64k.bin dataflash_0x00500000_1536b.bin sram_0x20000000_8k.bin | tee SHA256SUMS.txt)
    exit 0
  fi
  sleep 0.05
done

echo "No SWD response after ${attempt} attempts over ${TIMEOUT_SEC}s." >&2
printf '%s\n' "$out" >&2
exit 1
