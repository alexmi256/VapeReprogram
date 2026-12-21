/*
 * Minimal stock-preserving "coil pads always on" patches for FDY011-V1.0R.
 *
 * - main_hook runs once per stock main-loop iteration (wired into the
 *   existing `bl FUN_00001d28` call site at 0x1EA2). When the stock slide
 *   stock switch is in either active position (*0x200000AA != 0), it drives all
 *   four heater gate-drive outputs high and skips the stock inactivity/sleep
 *   routine (0x1D28), because without the airflow sensor that routine
 *   auto-sleeps after ~4 s and blanks the display. When switch state is 0
 *   (off) it drives them low and calls stock 0x1D28 unchanged, so switch-off
 *   sleep remains stock.
 *
 * - timer_isr_stub replaces the stock TIMER0 PWM ISR via vector slot 35.
 *   It just acknowledges the TIMER0 interrupt and returns, so stock PWM
 *   code cannot turn the coil outputs off or alter them.
 *
 * Build script also NOPs the stock GPIO clear stores in FUN_00001EB4
 * (0x205C/0x2068/0x2074/0x207E) and FUN_00003354
 * (0x335C/0x3368/0x3374/0x337E).
 */
    .syntax unified
    .thumb
    .cpu cortex-m0plus

    .section .hook,"ax",%progbits
    .global main_hook
    .thumb_func
main_hook:
    push    {r4, lr}               @ keep 8-byte stack alignment for called stock code

    ldr     r0, =0x200000AA        @ stock switch state (0=off, 1/2=active)
    ldrb    r0, [r0]
    cmp     r0, #0
    beq     .Loff

    @ Active: force P0.1, P0.5, P2.5, P4.6 high via GPIOxDOSET
    ldr     r0, =0x52000030
    movs    r1, #0x22              @ P0.1 | P0.5
    str     r1, [r0]
    ldr     r0, =0x53000030
    movs    r1, #0x20              @ P2.5
    str     r1, [r0]
    ldr     r0, =0x54000030
    movs    r1, #0x40              @ P4.6
    str     r1, [r0]
    @ While the switch is active, do NOT call stock FUN_00001d28: with the
    @ airflow sensor absent it would auto-sleep after its activity timeout
    @ (blank display + 0x18D0 turns the gate pins back into inputs).
    pop     {r4, pc}

.Loff:
    @ Off: force all four outputs low via GPIOxDOCLR
    ldr     r0, =0x52000034
    movs    r1, #0x22
    str     r1, [r0]
    ldr     r0, =0x53000034
    movs    r1, #0x20
    str     r1, [r0]
    ldr     r0, =0x54000034
    movs    r1, #0x40
    str     r1, [r0]

.Lcall_sleep:
    @ Call the original stock FUN_00001d28 (sleep/UI housekeeping) and return
    ldr     r3, =0x00001D29        @ Thumb function address (bit 0 set for BLX)
    blx     r3
    pop     {r4, pc}
    .ltorg

    .section .timer,"ax",%progbits
    .global timer_isr_stub
    .thumb_func
timer_isr_stub:
    ldr     r0, =0x46800000        @ TIMER0 base
    movs    r1, #1
    str     r1, [r0, #0x14]        @ TIMER0ICLR = 1 (ack interrupt)
    bx      lr
    .ltorg
