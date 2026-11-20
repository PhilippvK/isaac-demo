OUTPUT_ARCH(riscv)
ENTRY(_start)
MEMORY {
 ROM (rx) : ORIGIN = 0, LENGTH = 131072
 RAM (rwx) : ORIGIN = 1073741824, LENGTH = 131072
}
SECTIONS {
 .text : { KEEP(*(.text.start)) *(.text*) . = ALIGN(4); } > ROM
 .rodata : { *(.rodata*) . = ALIGN(4); } > ROM
 .data : { _data_start = .; *(.data*) *(.sdata*) . = ALIGN(4); _data_end = .; } > RAM AT > ROM
 _data_load = LOADADDR(.data);
 .bss (NOLOAD) : { . = ALIGN(4); _bss_start = .; *(.bss*) *(.sbss*) *(COMMON) . = ALIGN(4); _bss_end = .; } > RAM
 __global_pointer$ = _data_start + 0x800;
 _stack_top = ORIGIN(RAM) + LENGTH(RAM);
 /DISCARD/ : { *(.eh_frame*) *(.comment*) }
}
