/*
 * ps3recomp game project -- game-specific hooks and overrides.
 *
 * main.cpp is the runner and is game-agnostic. This file is where a port puts
 * everything that is not: the PRX loading hook it must answer, overrides for
 * firmware functions the HLE library gets wrong for this title, and patches
 * over recompiled code.
 *
 * It starts out as the empty version of all of that, which is what a game with
 * no lifted PRX and no overrides needs.
 */

#include <cstdio>
#include <cstring>

#include "ps3emu/ps3types.h"
#include "ps3emu/error_codes.h"

/* ---------------------------------------------------------------------------
 * PRX loading
 *
 * main.cpp calls this once, after the lifted function table is registered and
 * vm_base is live, before the game runs. A title that lifts a real system PRX
 * -- libsre, which is cellSpurs and cellSync -- loads its image into guest RAM
 * here and registers its exports. Most ports never need to: the HLE library
 * answers those modules instead.
 * -----------------------------------------------------------------------*/

extern "C" void ps3_load_prx_modules(void)
{
}

/* ---------------------------------------------------------------------------
 * Example: Override a specific NID
 *
 * The module system resolves function imports by NID.  To replace a default
 * HLE stub with custom logic, register your function at init time.
 * -----------------------------------------------------------------------*/

/*
 * Example: override cellGcmSetFlipMode (NID 0xA53D12AE) to force vsync.
 *
 *   static void my_cellGcmSetFlipMode(u32 mode)
 *   {
 *       printf("[hook] cellGcmSetFlipMode: forcing VSYNC (was %u)\n", mode);
 *       // Force vsync regardless of what the game requested
 *       cellGcmSetFlipMode(CELL_GCM_DISPLAY_VSYNC);
 *   }
 *
 * Then in your init code:
 *
 *   ps3::modules::override_nid(0xA53D12AE,
 *       reinterpret_cast<void*>(my_cellGcmSetFlipMode));
 */

/* ---------------------------------------------------------------------------
 * Example: Hook into module loading
 *
 * You can intercept cellSysmoduleLoadModule to perform custom actions
 * when a particular module is loaded.
 * -----------------------------------------------------------------------*/

/*
 *   static s32 my_loadmodule_hook(u16 id)
 *   {
 *       printf("[hook] Module 0x%04X loaded\n", id);
 *
 *       if (id == CELL_SYSMODULE_AUDIO) {
 *           // Perform custom audio backend initialization
 *           init_my_audio_backend();
 *       }
 *
 *       // Call the original implementation
 *       return cellSysmoduleLoadModule(id);
 *   }
 */

/* ---------------------------------------------------------------------------
 * Game-specific patches
 *
 * Sometimes you need to patch recompiled code at specific addresses.
 * Use the patch system to modify behavior without editing generated code.
 * -----------------------------------------------------------------------*/

/*
 *   // Skip an integrity check at guest address 0x00812FA0
 *   ps3::patches::nop_range(0x00812FA0, 0x00812FB0);
 *
 *   // Replace a function call with a direct return
 *   ps3::patches::force_return(0x009A1000, 0);  // return 0
 */

/* ---------------------------------------------------------------------------
 * Relator de crash nativo (Windows): imprime o offset do RIP dentro do exe
 * para simbolizar contra o .map do link. Registrado como VEH por ultimo
 * (0 = fim da lista), so observa: Access Violation / stack overflow seguem
 * para o filtro do runtime, que faz o flush do log, e o processo morre.
 * -----------------------------------------------------------------------*/
#ifdef _WIN32
#include <windows.h>

/* PROBE dia 25 (declaracoes em escopo de arquivo: extern "C" nao pode ficar
 * dentro de funcao). g_active_ctx e thread-local no runtime ppu; no VEH o
 * acesso acontece no proprio thread que crashou. */
extern "C" void* g_active_ctx;
extern "C" void ppu_dump_guest_stack(void*, const char*);

static LONG WINAPI relatar_crash_vep(PEXCEPTION_POINTERS ep)
{
    PEXCEPTION_RECORD rec = ep->ExceptionRecord;
    if (rec->ExceptionCode == 0xC0000005 /* access violation */ ||
        rec->ExceptionCode == 0xC00000FD /* stack overflow */) {
        HMODULE mod    = GetModuleHandleA(nullptr);
        uintptr_t base = (uintptr_t)mod;
        uintptr_t rip  = (uintptr_t)ep->ContextRecord->Rip;
        uintptr_t ea   = (uintptr_t)rec->ExceptionAddress;
        MEMORY_BASIC_INFORMATION mbi_rip{}, mbi_ea{};
        int dentro_arena = (ea >= base + 0x10000000); /* fora do modulo = suspeito */
        VirtualQuery((LPCVOID)ea, &mbi_ea, sizeof mbi_ea);
        VirtualQuery((LPCVOID)rip, &mbi_rip, sizeof mbi_rip);
        /* FIX dia 69 (doc: ferramentas/patch_dia69.md): profundidade da pilha do HOST no
         * momento da excecao (o boot 225 morreu de STATUS_STACK_OVERFLOW
         * com a pilha de 1 MB da thread main cheia). Usa o Rsp do CONTEXTO
         * faultado, nao o do proprio handler; fica antes do primeiro
         * fprintf do crash para sobreviver com a pilha esgotada. */
        { ULONG_PTR f69_lo = 0, f69_hi = 0;
          GetCurrentThreadStackLimits(&f69_lo, &f69_hi);
          fprintf(stderr, "[CRASH] pilha-host rsp=%p base=%p topo=%p tamanho=%llu KB usado=%llu KB\n",
                  (void*)(ULONG_PTR)ep->ContextRecord->Rsp, (void*)f69_lo, (void*)f69_hi,
                  (unsigned long long)((f69_hi - f69_lo) / 1024),
                  (unsigned long long)((f69_hi - (ULONG_PTR)ep->ContextRecord->Rsp) / 1024)); }
        fprintf(stderr,
                "\n[CRASH] exc=0x%08lX acesso=%s endereco=%p tid=%lu\n"
                "[CRASH] base=%p | ExceptionAddress=%p (exe+0x%llX, estado=%08lX) | RIP=%p (exe+0x%llX, estado=%08lX)\n",
                (unsigned long)rec->ExceptionCode,
                rec->ExceptionInformation[0] == 0 ? "LEITURA" :
                rec->ExceptionInformation[0] == 1 ? "ESCRITA"  : "outro",
                (void*)(uintptr_t)rec->ExceptionInformation[1],
                GetCurrentThreadId(),
                (void*)base,
                (void*)ea, (unsigned long long)(ea - base), (unsigned long)mbi_ea.State,
                (void*)rip, (unsigned long long)(rip - base), (unsigned long)mbi_rip.State);
        /* PROBE dia 25: nome do modulo do RIP (identificar a DLL do 0x...7E17
         * nos boots 160/161) + cadeia guest do thread acusado -- g_active_ctx
         * e thread-local, entao o VEH roda no proprio thread que crashou. */
        { char modname[MAX_PATH] = {0};
          if (GetModuleFileNameA((HMODULE)mbi_rip.AllocationBase, modname, MAX_PATH))
              fprintf(stderr, "[CRASH] rip_module=%s\n", modname); }
        { void* c = g_active_ctx;
          if (c) ppu_dump_guest_stack(c, "crash"); }
        fflush(stderr);
    }
    return EXCEPTION_CONTINUE_SEARCH;
}

static const int _reg_crash_reporter = [] {
    AddVectoredExceptionHandler(0, relatar_crash_vep);
    /* FIX dia 69 (doc: ferramentas/patch_dia69.md): reserva 256 KB no fundo da pilha desta
     * thread para o handler do [CRASH] -- sem isto, num STATUS_STACK_OVERFLOW
     * o handler morre antes de imprimir a cadeia do convidado (boot 225: 3
     * linhas e silencio). As threads PPU do convidado ja fazem o mesmo
     * (guest_host_thread.h). */
    { ULONG f69g = 256u * 1024u; SetThreadStackGuarantee(&f69g); }
    return 0;
}();
#endif
