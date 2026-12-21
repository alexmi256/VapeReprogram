ENTRY(test_main)

SECTIONS
{
  .patch_main 0x00001E72 : { KEEP(*(.patch_main)) }
  .text       0x00004000 : { *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) *(.note*) }
}
