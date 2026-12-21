/* Replace stock main() continuation at 0x1E72 with a call to test_main. */
    .syntax unified
    .thumb
    .cpu cortex-m0plus

    .section .patch_main,"ax",%progbits
    .thumb_func
patch_main:
    bl      test_main
