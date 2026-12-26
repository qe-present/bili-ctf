global main
extern printf
section .data
    msg db 'Hello, World!', 0
section .text
main:
    sub rsp,28h
    mov rcx, msg
    call printf
    add rsp,28h
    ret
