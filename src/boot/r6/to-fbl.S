.text
.globl _start
_start:
    // arm64 reboot(RESTART2, "bootloader"); only called on the phone.
    mov x0, #0xdead
    movk x0, #0xfee1, lsl #16
    mov x1, #0x1969
    movk x1, #0x2812, lsl #16
    mov x2, #0xc3d4
    movk x2, #0xa1b2, lsl #16
    adr x3, target
    mov x8, #142
    svc #0
    mov x0, #1
    mov x8, #93
    svc #0
target: .asciz "bootloader"

