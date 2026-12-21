/*
 * Bench-test firmware for FDY011-V1.0R.
 *
 * Reuses the stock init (0xB08) for clocks, GPIO and SysTick display scanning,
 * then replaces the stock main loop with a mailbox-controlled test loop.
 *
 * Mailbox at 0x20000400 (32-bit words):
 *   [0]  magic        0x54455354 written by firmware
 *   [1]  disp_mode    0=blank, 1=single global bit (arg 0..39), 2=raw 5 bytes in [3..7],
 *                    3=live switch position (1=top,2=middle,3=bottom,4=both-high)
 *                    (mode 3 is the default at boot for live switch testing)
 *   [2]  disp_arg     bit index for mode 1
 *   [3..7] raw shadow bytes 0..4 (low 8 bits each) for mode 2
 *   [8]  out_mask     bit0=P0.1, bit1=P0.5, bit2=P2.5, bit3=P4.6
 *   [9]  heartbeat    increments each loop
 *   [10] gpio0_di
 *   [11] gpio1_di
 *   [12] gpio2_di
 *   [13] gpio3_di
 *   [14] gpio4_di
 *   [15] battery_mv   result of stock FUN_000017F4(7)
 *
 * The stock SysTick handler continues to scan the 7-pin charlieplex display
 * from the shadow buffer at 0x200000EE..F2 while the CPU runs this loop.
 */
#include <stdint.h>

#define MB ((volatile uint32_t *)0x20000400)

#define GPIO0_PMS  (*(volatile uint32_t *)0x52000000)
#define GPIO0_DI   (*(volatile uint32_t *)0x5200000C)
#define GPIO0_DOSET (*(volatile uint32_t *)0x52000030)
#define GPIO0_DOCLR (*(volatile uint32_t *)0x52000034)
#define GPIO1_DI   (*(volatile uint32_t *)0x5280000C)
#define GPIO2_DI   (*(volatile uint32_t *)0x5300000C)
#define GPIO2_DOSET (*(volatile uint32_t *)0x53000030)
#define GPIO2_DOCLR (*(volatile uint32_t *)0x53000034)
#define GPIO3_DI   (*(volatile uint32_t *)0x5380000C)
#define GPIO4_DI   (*(volatile uint32_t *)0x5400000C)
#define GPIO4_DOSET (*(volatile uint32_t *)0x54000030)
#define GPIO4_DOCLR (*(volatile uint32_t *)0x54000034)
#define WDT_LOCK   (*(volatile uint32_t *)0x47800500)
#define WDT_ICLR   (*(volatile uint32_t *)0x47800014)
#define NVIC_ICER  (*(volatile uint32_t *)0xE000E180)
#define SHADOW     ((volatile uint8_t *)0x200000EE)

static void feed_wdt(void) {
    WDT_LOCK = 0x55AA6699u;
    WDT_ICLR = 0x55AA55AAu;
    WDT_LOCK = 0;
}

static void write_shadow_single(uint32_t bit) {
    uint8_t i;
    for (i = 0; i < 5; i++) SHADOW[i] = 0;
    if (bit < 40) SHADOW[bit >> 3] = (uint8_t)(1u << (bit & 7));
}

void test_main(void) {
    uint32_t last_mask = 0;
    uint32_t mode, arg, m, diff, v;
    uint32_t i;

    /* Mask all peripheral IRQs; SysTick (display scan) remains active. */
    NVIC_ICER = 0xFFFFFFFFu;

    /* Make sure the four heater gate outputs start low. */
    GPIO0_DOCLR = 0x22u;
    GPIO2_DOCLR = 0x20u;
    GPIO4_DOCLR = 0x40u;

    MB[0] = 0x54455354u;
    MB[1] = 3;
    MB[2] = 0;
    MB[8] = 0;
    MB[9] = 0;
    for (i = 3; i < 8; i++) MB[i] = 0;

    for (;;) {
        feed_wdt();

        mode = MB[1];
        arg = MB[2];
        if (mode == 0) {
            for (i = 0; i < 5; i++) SHADOW[i] = 0;
        } else if (mode == 1) {
            write_shadow_single(arg);
        } else if (mode == 2) {
            for (i = 0; i < 5; i++) SHADOW[i] = (uint8_t)MB[3 + i];
        } else if (mode == 3) {
            uint32_t raw = GPIO2_DI;
            uint32_t b1 = (raw >> 1) & 1u;   /* P2.1 */
            uint32_t b2 = (raw >> 2) & 1u;   /* P2.2 */
            uint8_t top;
            if (b1 && !b2) top = 0x06;       /* "1" = top */
            else if (!b1 && !b2) top = 0x5B; /* "2" = middle */
            else if (!b1 && b2) top = 0x4F;  /* "3" = bottom */
            else top = 0x66;                 /* "4" = both high */
            SHADOW[0] = 0;
            SHADOW[1] = top;
            SHADOW[2] = b1 ? 0x06 : 0x3F;    /* raw P2.1 (1/0) */
            SHADOW[3] = b2 ? 0x06 : 0x3F;    /* raw P2.2 (1/0) */
            SHADOW[4] = 0;
        }

        m = MB[8] & 0xFu;
        if (m != last_mask) {
            diff = m ^ last_mask;
            if (diff & 1u) {
                if (m & 1u) GPIO0_DOSET = 1u << 1; else GPIO0_DOCLR = 1u << 1;
            }
            if (diff & 2u) {
                if (m & 2u) GPIO0_DOSET = 1u << 5; else GPIO0_DOCLR = 1u << 5;
            }
            if (diff & 4u) {
                if (m & 4u) GPIO2_DOSET = 1u << 5; else GPIO2_DOCLR = 1u << 5;
            }
            if (diff & 8u) {
                if (m & 8u) GPIO4_DOSET = 1u << 6; else GPIO4_DOCLR = 1u << 6;
            }
            last_mask = m;
        }

        MB[10] = GPIO0_DI;
        MB[11] = GPIO1_DI;
        MB[12] = GPIO2_DI;
        MB[13] = GPIO3_DI;
        MB[14] = GPIO4_DI;
        v = ((uint32_t (*)(int))0x000017F5)(7);
        MB[15] = v;
        MB[9]++;
    }
}
