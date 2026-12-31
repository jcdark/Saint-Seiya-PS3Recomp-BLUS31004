/* Incluido antes de todo fonte do runtime (nao do codigo convertido): completa o que a newlib nao declara. */
#ifndef NX_PRE_H
#define NX_PRE_H
#include <signal.h>
#include <setjmp.h>
#include <time.h>
#include <pthread.h>
#include <limits.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <sys/ucontext.h>
#include "nx_host.h"
typedef struct { int si_signo, si_code, si_errno; void* si_addr; } nx_siginfo;
struct nx_sigaction { union { void (*sa_handler)(int); void (*sa_sigaction)(int, nx_siginfo*, void*); }; sigset_t sa_mask; int sa_flags; };
#ifdef __cplusplus
extern "C" {
#endif
int nx_sigaction(int s, const struct nx_sigaction* n, struct nx_sigaction* v);
int pthread_kill(pthread_t t, int s);
int pthread_mutex_timedlock(pthread_mutex_t* m, const struct timespec* t);
time_t timegm(struct tm* t);
#ifdef __cplusplus
}
#endif
#define siginfo_t nx_siginfo
#define sigaction nx_sigaction
#ifndef SA_SIGINFO
#define SA_SIGINFO 4
#endif
#ifndef SA_RESTART
#define SA_RESTART 0x10000000
#endif
#ifndef SA_ONSTACK
#define SA_ONSTACK 0x08000000
#endif
#ifndef PTHREAD_STACK_MIN
#define PTHREAD_STACK_MIN 0x10000
#endif
#define _setjmp setjmp
#define _longjmp longjmp
#endif
/* 2a parte: nomes que o codigo usa e so' existem no Windows ou na glibc */
#ifndef NX_PRE2_H
#define NX_PRE2_H
#define SA_NODEFER 0x40000000
#define PS3_SUSPEND_SIGNAL 28
#define BUS_ADRALN 1
#define BUS_ADRERR 2
#define BUS_OBJERR 3
#define ILL_PRVOPC 5
#define ILL_PRVREG 6
#define ILL_ILLOPC 1
#define FPE_INTDIV 1
#define FPE_INTOVF 2
#define FPE_FLTDIV 3
#define FPE_FLTOVF 4
#define FPE_FLTUND 5
#define FPE_FLTRES 6
#define FPE_FLTINV 7
#define SEGV_MAPERR 1
#define SEGV_ACCERR 2
#ifndef __stdcall
#define __stdcall
#endif
#define _putenv(s) putenv(strdup(s))
#endif
#ifndef NX_PRE3_H
#define NX_PRE3_H
#define FPE_FLTSUB 8
#define MOVEFILE_REPLACE_EXISTING 1
#define PORT_ARTE ""   /* no PC era ../../../../ */
#define MOVEFILE_WRITE_THROUGH 8
#define MB_OK 0
#define MB_SETFOREGROUND 0
#define MB_TOPMOST 0
#define MB_ICONWARNING 0
#define MB_ICONINFORMATION 0
#define MB_ICONERROR 0
#define MB_YESNO 4
#define IDYES 6
typedef struct { unsigned short wYear, wMonth, wDayOfWeek, wDay, wHour, wMinute, wSecond, wMilliseconds; } SYSTEMTIME;
#ifdef __cplusplus
extern "C" {
#endif
int CopyFileA(const char* de, const char* para, int nao_troca);
unsigned GetPrivateProfileStringA(const char* sec, const char* k, const char* padrao, char* o, unsigned n, const char* arq);
void GetLocalTime(SYSTEMTIME* t);
int MessageBoxA(void* j, const char* t, const char* titulo, unsigned f);
int MessageBoxW(void* j, const wchar_t* t, const wchar_t* titulo, unsigned f);
int MoveFileExA(const char* de, const char* para, unsigned f);
#ifdef __cplusplus
}
#endif
#endif
