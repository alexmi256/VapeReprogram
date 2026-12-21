ENTRY(main_hook)

SECTIONS
{
  .patch_main 0x00001EA2 : { KEEP(*(.patch_main)) }
  .hook       0x00004000 : { KEEP(*(.hook)) }
  .timer      0x00004100 : { KEEP(*(.timer)) }
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) *(.note*) }
}
