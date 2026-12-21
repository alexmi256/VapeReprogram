/*
 * Stock-UI always-on coil outputs, with blank display in the bottom switch position.
 *
 * Switch state (*0x200000AA):
 *   0 = middle/off -> clear outputs and call stock FUN_00001d28 (sleep)
 *   1 = bottom     -> force outputs high, zero display shadow buffer (display appears off),
 *                    skip stock sleep
 *   2 = top        -> force outputs high, leave stock UI/display running, skip stock sleep
 *
 * The stock UI (0x1018) keeps running while the display is blanked; the hook runs after
 * the UI update each loop and overwrites the 5-byte shadow buffer at 0x200000EE..F2,
 * so no shadow bit is lit and the charlieplex scan draws no LED current.
 *
 * TIMER0 vector is redirected to ack-only stub (build.py patches vector slot 35), and
 * the stock GPIO-clear stores in 0x1EB4/0x3354 are NOPed in the built image.
 */
    .syntax unified
    .thumb
    .cpu cortex-m0plus

    .section .hook,"ax",%progbits
    .global main_hook
    .thumb_func
main_hook:
    push    {r4, lr}               @ keep 8-byte stack alignment for called stock code

    ldr     r0, =0x200000AA        @ stock switch state (0=off, 1=bottom, 2=top)
    ldrb    r4, [r0]
    cmp     r4, #0
    beq     .Loff

    @ Active (bottom or top): force P0.1, P0.5, P2.5, P4.6 high via GPIOxDOSET
    ldr     r0, =0x52000030
    movs    r1, #0x22              @ P0.1 | P0.5
    str     r1, [r0]
    ldr     r0, =0x53000030
    movs    r1, #0x20              @ P2.5
    str     r1, [r0]
    ldr     r0, =0x54000030
    movs    r1, #0x40              @ P4.6
    str     r1, [r0]

    cmp     r4, #1                 @ bottom = blank display; top = normal UI/display
    bne     .Ldone
    ldr     r0, =0x200000EE        @ zero 5-byte display shadow buffer
    movs    r1, #0
    strb    r1, [r0]
    strb    r1, [r0, #1]
    strb    r1, [r0, #2]
    strb    r1, [r0, #3]
    strb    r1, [r0, #4]

.Ldone:
    @ Active switch: skip stock FUN_00001d28 so the ~4 s inactivity sleep cannot
    @ blank the display/reconfigure the outputs; SWD stays available.
    pop     {r4, pc}

.Loff:
    @ Off/middle: force all four outputs low via GPIOxDOCLR, then run stock sleep.
    ldr     r0, =0x52000034
    movs    r1, #0x22
    str     r1, [r0]
    ldr     r0, =0x53000034
    movs    r1, #0x20
    str     r1, [r0]
    ldr     r0, =0x54000034
    movs    r1, #0x40
    str     r1, [r0]
    ldr     r3, =0x00001D29        @ original stock FUN_00001d28 (Thumb address)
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
