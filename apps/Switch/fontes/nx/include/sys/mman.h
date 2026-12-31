/* Camada do Switch: mmap/mprotect sobre a janela de 4 GB do jogo (nx_host.c). */
#ifndef NX_SYS_MMAN_H
#define NX_SYS_MMAN_H
#include <stddef.h>
#include <sys/types.h>
#define PROT_NONE 0
#define PROT_READ 1
#define PROT_WRITE 2
#define PROT_EXEC 4
#define MAP_SHARED 1
#define MAP_PRIVATE 2
#define MAP_FIXED 0x10
#define MAP_ANONYMOUS 0x20
#define MAP_ANON MAP_ANONYMOUS
#define MAP_NORESERVE 0x4000
#define MAP_FAILED ((void*)-1)
#define MADV_DONTNEED 4
#ifdef __cplusplus
extern "C" {
#endif
void* mmap(void* a, size_t n, int prot, int flags, int fd, off_t off);
int   munmap(void* a, size_t n);
int   mprotect(void* a, size_t n, int prot);
int   madvise(void* a, size_t n, int adv);
#ifdef __cplusplus
}
#endif
#endif
