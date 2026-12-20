/* STM32L496RET6: 512KiB flash, 256KiB SRAM1 +64KiB SRAM2.
 * Controls uses SRAM2 for 64 playlist paths; scan initializes all words
 * explicitly before access. Vendor startup clears SRAM1 BSS only. */
ENTRY(Reset_Handler)
MEMORY {
  FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 512K
  RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 256K
  SRAM2 (rwx) : ORIGIN = 0x10000000, LENGTH = 64K
}
_estack = ORIGIN(RAM) + LENGTH(RAM);
_stack_reserve = 32K;
SECTIONS {
 .isr_vector : { . = ALIGN(512); KEEP(*(.isr_vector)) } > FLASH
 .text : { *(.text*) *(.rodata*) . = ALIGN(4); } > FLASH
 .ARM.extab : { *(.ARM.extab*) } > FLASH
 .ARM.exidx : { __exidx_start = .; *(.ARM.exidx*) __exidx_end = .; } > FLASH
 .preinit_array : {
   __preinit_array_start = .; KEEP(*(.preinit_array*)) __preinit_array_end = .;
 } > FLASH
 .init_array : {
   __init_array_start = .; KEEP(*(SORT(.init_array.*))) KEEP(*(.init_array)) __init_array_end = .;
 } > FLASH
 _sidata = LOADADDR(.data);
 .data : { . = ALIGN(4); _sdata = .; *(.data*) . = ALIGN(4); _edata = .; } > RAM AT> FLASH
 .playlist_sram2 (NOLOAD) : { . = ALIGN(4); KEEP(*(.playlist_sram2)) } > SRAM2
 .bss (NOLOAD) : { . = ALIGN(4); _sbss = .; *(.bss*) *(COMMON) . = ALIGN(4); _ebss = .; } > RAM
 /DISCARD/ : { *(.note*) *(.comment*) }
 ASSERT(_ebss <= _estack - _stack_reserve, "SRAM1 exceeds stack reserve")
 ASSERT((_sdata % 4) == 0 && (_edata % 4) == 0, "ST startup data alignment")
 ASSERT((_sbss % 4) == 0 && (_ebss % 4) == 0, "ST startup BSS alignment")
}
