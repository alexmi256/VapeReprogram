/*
 * Patch site in stock main(): immediately after `bl 0xB08` (system init).
 * Stock bytes at 0x1E72: bl 0x1718. Replaced with a branch to the stub.
 */
    .syntax unified
    .thumb
    .cpu cortex-m0plus

    .section .patch,"ax",%progbits
    .thumb_func
patch_site:
    bl      stub_start              @ 32-bit Thumb BL is valid on ARMv6-M; stub never returns
