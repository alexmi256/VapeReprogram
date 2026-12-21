/*
 * Minimal always-on heater-output stub for FDY011-V1.0R (CMS32F0301).
 *
 * Entered from main() after stock system/GPIO/timer/watchdog init (0xB08).
 * Disables interrupts and Timer0, forces the four heater gate-drive pins
 * (P0.1, P0.5, P2.5, P4.6) to push-pull outputs driven high, then feeds the
 * watchdog forever. All four high-side MOSFET outputs O1..O4 (relative to G)
 * are therefore enabled continuously.
 */
    .syntax unified
    .thumb
    .cpu cortex-m0plus

    .section .text.stub,"ax",%progbits
    .global stub_start
    .thumb_func
stub_start:
    cpsid   i                       @ no IRQ/ISR can turn outputs off

    @ Disable TIMER0 (clear enable bit 7 of TIMER0CON at 0x46800000)
    ldr     r0, =0x46800000
    ldr     r1, [r0]
    movs    r2, #0x80
    bics    r1, r2
    str     r1, [r0]

    @ GPIO0: P0.1 and P0.5 push-pull outputs (PMS nibbles 1 and 5 = 1)
    ldr     r0, =0x52000000
    ldr     r1, [r0]
    ldr     r2, =0xFF0FFF0F        @ clear nibbles 1 and 5
    ands    r1, r2
    ldr     r2, =0x00100010        @ mode 1 in nibbles 1 and 5
    orrs    r1, r2
    str     r1, [r0]
    ldr     r2, =0x52000030        @ GPIO0DOSET
    movs    r1, #0x22             @ P0.1 | P0.5
    str     r1, [r2]

    @ GPIO2: P2.5 push-pull output (PMS nibble 5 = 1)
    ldr     r0, =0x53000000
    ldr     r1, [r0]
    ldr     r2, =0xFF0FFFFF        @ clear nibble 5
    ands    r1, r2
    ldr     r2, =0x00100000
    orrs    r1, r2
    str     r1, [r0]
    ldr     r2, =0x53000030        @ GPIO2DOSET
    movs    r1, #0x20             @ P2.5
    str     r1, [r2]

    @ GPIO4: P4.6 push-pull output (PMS nibble 6 = 1)
    ldr     r0, =0x54000000
    ldr     r1, [r0]
    ldr     r2, =0xF0FFFFFF        @ clear nibble 6
    ands    r1, r2
    ldr     r2, =0x01000000
    orrs    r1, r2
    str     r1, [r0]
    ldr     r2, =0x54000030        @ GPIO4DOSET
    movs    r1, #0x40             @ P4.6
    str     r1, [r2]

    @ Feed watchdog exactly like stock FUN_00000EC4, forever.
    @ Also keeps the CPU alive without entering deep sleep.
1:
    ldr     r0, =0x47800500        @ WDTLOCK
    ldr     r1, =0x55AA6699
    str     r1, [r0]               @ unlock
    ldr     r2, =0x47800000        @ WDT base
    ldr     r1, =0x55AA55AA
    str     r1, [r2, #0x14]        @ WDTICLR / reload
    movs    r1, #0
    str     r1, [r0]               @ lock
    b       1b

    .ltorg
