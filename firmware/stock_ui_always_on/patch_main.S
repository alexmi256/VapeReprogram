/* Replace stock `bl FUN_00001d28` at 0x1EA2 with a call to main_hook. */
    .syntax unified
    .thumb
    .cpu cortex-m0plus

    .section .patch_main,"ax",%progbits
    .thumb_func
patch_main:
    bl      main_hook
