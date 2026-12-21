ENTRY(stub_start)

SECTIONS
{
  .patch 0x00001E72 : { KEEP(*(.patch)) }
  .text  0x00004000 : { *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) *(.note*) }
}
