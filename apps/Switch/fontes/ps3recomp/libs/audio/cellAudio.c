/*
 * ps3recomp - cellAudio HLE implementation
 *
 * Real audio mixing and output. A background mixing thread reads audio data
 * from each active port's buffer in guest memory, mixes them, and outputs
 * to the host audio device.
 *
 * Backend selection:
 *   - Windows default: WASAPI (via mmdeviceapi)
 *   - Everywhere else / if PS3RECOMP_AUDIO_USE_SDL2 defined: SDL2 audio
 *
 * Define PS3RECOMP_AUDIO_USE_SDL2 to force SDL2 backend on Windows.
 */

#include "../../runtime/memory/vm.h"   /* vm_commit */
#include "cellAudio.h"
#include "audio_pace.h"
#include "../../runtime/ppu/ppu_memory.h"   /* vm_base, vm_read64, vm_write32 */
#include "../../runtime/ppu/ppu_context.h"  /* AddData: o volume (f1) vem do ctx */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include <math.h>
#include "ps3emu/log_first.h"
#include "ps3emu/thread_name.h"
/* DIA 75u3: estado "voz ativa" do runtime (o sinal do duck da BGM, em
 * runtime/ppu/ppu_loader.cpp) para o AGC; instante do ultimo flip
 * (libs/video/cellGcmSys.c) e relogio de sistema, para o [AHOLD]. */
extern int ps3_bgm_voice_active(void);
extern float ps3_menu_vol_musica(void);   /* [75x13] volume da musica no menu, 0 a 1 */
extern unsigned long long cellGcmLastFlipMs(void);
uint64_t ps3_system_time_us(void);   /* runtime/syscalls/sys_timer.h */

/* Event-queue push/lookup (runtime/syscalls/sys_event.c). Forward-declared
 * rather than including sys_event.h to avoid pulling PPU context/syscall
 * table types into the HLE audio module. */
extern int      sys_event_queue_push_by_id(uint32_t queue_id,
                                            uint64_t source, uint64_t data1,
                                            uint64_t data2,  uint64_t data3);
extern uint32_t sys_event_find_queue_by_key(uint64_t key);
extern uint32_t sys_event_queue_create_direct(uint64_t key, int32_t size);

/* ---------------------------------------------------------------------------
 * Backend selection
 * -----------------------------------------------------------------------*/

#if defined(PS3RECOMP_AUDIO_USE_SDL2)
  #define AUDIO_BACKEND_SDL2    1
  #define AUDIO_BACKEND_WASAPI  0
#elif defined(_WIN32)
  #define AUDIO_BACKEND_SDL2    0
  #define AUDIO_BACKEND_WASAPI  1
#else
  #define AUDIO_BACKEND_SDL2    1
  #define AUDIO_BACKEND_WASAPI  0
#endif

#if AUDIO_BACKEND_WASAPI
  #ifndef WIN32_LEAN_AND_MEAN
    #define WIN32_LEAN_AND_MEAN
  #endif
  #include <windows.h>
  #include <mmdeviceapi.h>
  #include <audioclient.h>
  #include <process.h>

  /* Define WASAPI COM GUIDs (avoids needing uuid.lib linkage for these) */
  #ifdef __cplusplus
    #define GUID_SECT
  #else
    #define GUID_SECT
  #endif
  #ifndef DEFINE_AUDIO_GUID
    #ifdef INITGUID
      #define DEFINE_AUDIO_GUID(name, l, w1, w2, b1, b2, b3, b4, b5, b6, b7, b8) \
              const GUID name = { l, w1, w2, { b1, b2, b3, b4, b5, b6, b7, b8 } }
    #else
      #define DEFINE_AUDIO_GUID(name, l, w1, w2, b1, b2, b3, b4, b5, b6, b7, b8) \
              const GUID name = { l, w1, w2, { b1, b2, b3, b4, b5, b6, b7, b8 } }
    #endif
  #endif
  DEFINE_AUDIO_GUID(ps3r_CLSID_MMDeviceEnumerator, 0xBCDE0395,0xE52F,0x467C,0x8E,0x3D,0xC4,0x57,0x92,0x91,0x69,0x2E);
  DEFINE_AUDIO_GUID(ps3r_IID_IMMDeviceEnumerator,  0xA95664D2,0x9614,0x4F35,0xA7,0x46,0xDE,0x8D,0xB6,0x36,0x17,0xE6);
  DEFINE_AUDIO_GUID(ps3r_IID_IAudioClient,         0x1CB9AD4C,0xDBFA,0x4c32,0xB1,0x78,0xC2,0xF5,0x68,0xA7,0x03,0xB2);
  DEFINE_AUDIO_GUID(ps3r_IID_IAudioRenderClient,   0xF294ACFC,0x3146,0x4483,0xA7,0xBF,0xAD,0xDC,0xA7,0xC2,0x60,0xE2);

  /* Map to the names used in the code */
  #define IID_IMMDeviceEnumerator  ps3r_IID_IMMDeviceEnumerator
  #define CLSID_MMDeviceEnumerator ps3r_CLSID_MMDeviceEnumerator
  #define IID_IAudioClient         ps3r_IID_IAudioClient
  #define IID_IAudioRenderClient   ps3r_IID_IAudioRenderClient
#endif

#if AUDIO_BACKEND_SDL2
  #include <SDL2/SDL.h>
#endif

/* Portable threading */
#ifdef _WIN32
  #include <windows.h>
  typedef HANDLE thread_t;
  typedef CRITICAL_SECTION mutex_t;
  #define mutex_init(m)    InitializeCriticalSection(m)
  #define mutex_destroy(m) DeleteCriticalSection(m)
  #define mutex_lock(m)    EnterCriticalSection(m)
  #define mutex_unlock(m)  LeaveCriticalSection(m)
#else
  #include <pthread.h>
  #include <unistd.h>
  #include <time.h>
  #include <errno.h>   /* EINTR from clock_nanosleep */
  typedef pthread_t thread_t;
  typedef pthread_mutex_t mutex_t;
  #define mutex_init(m)    pthread_mutex_init(m, NULL)
  #define mutex_destroy(m) pthread_mutex_destroy(m)
  #define mutex_lock(m)    pthread_mutex_lock(m)
  #define mutex_unlock(m)  pthread_mutex_unlock(m)
#endif

/* ---------------------------------------------------------------------------
 * Internal state
 * -----------------------------------------------------------------------*/

/* Per-port audio buffer allocated on the host side.
 * In a full emulator these would be in guest VM memory; here we allocate
 * host buffers and expose their addresses through portAddr/readIndexAddr. */
#define AUDIO_PORT_BUF_MAX  (CELL_AUDIO_BLOCK_32 * CELL_AUDIO_BLOCK_SAMPLES * CELL_AUDIO_PORT_8CH)

typedef struct {
    int                  in_use;
    int                  running;
    CellAudioPortParam   param;
    float*               buffer;        /* host audio buffer (float samples) */
    u32                  buf_size;       /* buffer size in bytes */
    u64                  read_index;     /* current read position (block index) */
    u64                  write_index;    /* where the game is writing */
    /* For address reporting to guest */
    u64                  port_addr;      /* guest-visible buffer address */
    u64                  read_idx_addr;  /* guest-visible read index address */
} AudioPortSlot;

static int            s_audio_initialized = 0;
static AudioPortSlot  s_ports[CELL_AUDIO_PORT_MAX];

/* --- Prova de cadeia (dia 15): produtor sintético -----------------------
 * PS3_AUDIO_SINE=1 alimenta o ring com um seno de 440 Hz, provando a cadeia
 * produtor->ring->mixing->WASAPI de ponta a ponta independentemente do jogo
 * (o BLUS31004 nunca instancia o client CRI de áudio -- achado do dia 14/15).
 * Se nenhum porto do jogo estiver aberto, um porto sintético (2ch/8 blocos)
 * é aberto no slot mais alto; se houver, o seno entra no ring do porto real
 * (boot de diagnóstico: sobrescrever o PCM do jogo é aceitável). */
static int  s_sine_on    = -1;   /* -1 = env ainda não consultada; -2 = desistido */
static s32  s_sine_port  = -1;   /* porto sintético aberto pelo HLE, ou -1 */
static u64  s_sine_phase = 0;    /* fase global do seno, em samples */

/* Event queue notification */
typedef struct {
    int  in_use;
    u64  key;
} AudioNotifySlot;
static AudioNotifySlot s_notify_queues[CELL_AUDIO_MAX_NOTIFY_EVENT_QUEUES];

/* Timestamp anchor for cellAudioGetPortTimestamp (microseconds, set at init) */
static u64            s_audio_start_us = 0;

/* Mixing thread */
static unsigned long long g_audio_dropped;   /* frames the device had no room for */
#ifdef _WIN32
static unsigned g_audio_holes[CELL_AUDIO_PORT_MAX];   /* AUDIO_RATE: empty blocks right after a block with sound */
#endif
static volatile int  s_mix_thread_running = 0;
static thread_t      s_mix_thread;
#ifndef _WIN32
/* Is s_mix_thread a thread that exists and has not been joined? The Win32
 * branch asks that of the HANDLE itself, which it nulls after closing;
 * pthread_t has no such value, so carry the flag. */
static int           s_mix_thread_live = 0;
#endif
static mutex_t       s_audio_mutex;

/* Output mix buffer (stereo, one block worth) */
static float s_mix_buffer[CELL_AUDIO_BLOCK_SAMPLES * 2];

/* ---------------------------------------------------------------------------
 * Host audio output backend
 * -----------------------------------------------------------------------*/

#if defined(__SWITCH__)
/* [Switch] audout direto (fontes/nx/nx_som.c): no Eden a fila do SDL nunca anda. */
int nx_som_inicia(void); void nx_som_fecha(void); void nx_som_envia(const float* f, unsigned n); int nx_som_fila(void);
static int  audio_backend_init(void) { return nx_som_inicia(); }
static void audio_backend_shutdown(void) { nx_som_fecha(); }
static void audio_backend_submit(const float* f, u32 n) { nx_som_envia(f, n); }
static int  audio_backend_room(void) { const int q = nx_som_fila(); return q < 0 ? -1 : q < CELL_AUDIO_BLOCK_SAMPLES * 6 ? CELL_AUDIO_BLOCK_SAMPLES : 0; }
static void audio_backend_wait(void) { SDL_Delay(1); }
static u32  audio_backend_queued_samples(void) { const int q = nx_som_fila(); return q < 0 ? 0 : (u32)q; }
#elif AUDIO_BACKEND_SDL2

static SDL_AudioDeviceID s_sdl_audio_dev = 0;

static int audio_backend_init(void)
{
    if (SDL_WasInit(SDL_INIT_AUDIO) == 0) {
        if (SDL_InitSubSystem(SDL_INIT_AUDIO) < 0) {
            printf("[cellAudio] SDL audio init failed: %s\n", SDL_GetError());
            return -1;
        }
    }

    SDL_AudioSpec want, have;
    memset(&want, 0, sizeof(want));
    want.freq     = CELL_AUDIO_SAMPLE_RATE;
    want.format   = AUDIO_F32SYS;
    want.channels = 2;
    want.samples  = CELL_AUDIO_BLOCK_SAMPLES;
    want.callback = NULL; /* We'll use SDL_QueueAudio */

    s_sdl_audio_dev = SDL_OpenAudioDevice(NULL, 0, &want, &have, 0);
    if (s_sdl_audio_dev == 0) {
        printf("[cellAudio] SDL_OpenAudioDevice failed: %s\n", SDL_GetError());
        return -1;
    }

    SDL_PauseAudioDevice(s_sdl_audio_dev, 0); /* Start playback */
    return 0;
}

static void audio_backend_shutdown(void)
{
    if (s_sdl_audio_dev) {
        SDL_CloseAudioDevice(s_sdl_audio_dev);
        s_sdl_audio_dev = 0;
    }
}

static void audio_backend_submit(const float* stereo_samples, u32 num_samples)
{
    if (s_sdl_audio_dev) {
        SDL_QueueAudio(s_sdl_audio_dev, stereo_samples,
                       num_samples * 2 * sizeof(float));
    }
}

/* SDL queues without bound: keep about four blocks ahead of the device. */
static int audio_backend_room(void)
{
    if (!s_sdl_audio_dev) return -1;
    return SDL_GetQueuedAudioSize(s_sdl_audio_dev) / (2 * sizeof(float)) <
           CELL_AUDIO_BLOCK_SAMPLES * 4 ? CELL_AUDIO_BLOCK_SAMPLES : 0;
}

static void audio_backend_wait(void) { SDL_Delay(1); }

static u32 audio_backend_queued_samples(void)
{
    if (s_sdl_audio_dev) {
        return SDL_GetQueuedAudioSize(s_sdl_audio_dev) / (2 * sizeof(float));
    }
    return 0;
}

#endif /* AUDIO_BACKEND_SDL2 */

#if AUDIO_BACKEND_WASAPI

static IAudioClient*        s_wasapi_client = NULL;
static IAudioRenderClient*  s_wasapi_render = NULL;
static HANDLE               s_wasapi_event  = NULL;
static UINT32               s_wasapi_buf_frames = 0;

static int audio_backend_init(void)
{
    HRESULT hr;

    hr = CoInitializeEx(NULL, COINIT_MULTITHREADED);
    if (FAILED(hr) && hr != S_FALSE && hr != RPC_E_CHANGED_MODE) {
        printf("[cellAudio] CoInitializeEx failed: 0x%08lX\n", hr);
        return -1;
    }

    IMMDeviceEnumerator* enumerator = NULL;
    hr = CoCreateInstance(&CLSID_MMDeviceEnumerator, NULL, CLSCTX_ALL,
                          &IID_IMMDeviceEnumerator, (void**)&enumerator);
    if (FAILED(hr)) {
        printf("[cellAudio] Failed to create device enumerator: 0x%08lX\n", hr);
        return -1;
    }

    IMMDevice* device = NULL;
    hr = enumerator->lpVtbl->GetDefaultAudioEndpoint(enumerator, eRender,
                                                      eConsole, &device);
    enumerator->lpVtbl->Release(enumerator);
    if (FAILED(hr)) {
        printf("[cellAudio] Failed to get default audio endpoint: 0x%08lX\n", hr);
        return -1;
    }

    hr = device->lpVtbl->Activate(device, &IID_IAudioClient, CLSCTX_ALL,
                                   NULL, (void**)&s_wasapi_client);
    device->lpVtbl->Release(device);
    if (FAILED(hr)) {
        printf("[cellAudio] Failed to activate audio client: 0x%08lX\n", hr);
        return -1;
    }

    WAVEFORMATEX wfx;
    wfx.wFormatTag      = WAVE_FORMAT_IEEE_FLOAT;
    wfx.nChannels       = 2;
    wfx.nSamplesPerSec  = CELL_AUDIO_SAMPLE_RATE;
    wfx.wBitsPerSample  = 32;
    wfx.nBlockAlign     = wfx.nChannels * (wfx.wBitsPerSample / 8);
    wfx.nAvgBytesPerSec = wfx.nSamplesPerSec * wfx.nBlockAlign;
    wfx.cbSize          = 0;

    /* Event-driven, 60 ms by default (PS3_AUDIO_BUF_MS). The old 20 ms ran
     * dry whenever the mixing thread lost the CPU for a moment -- with every
     * core busy running SPU/PPU code that was often, and each time is an
     * audible stutter (Bink cutscenes most of all). */
    REFERENCE_TIME buf_duration = 600000; /* 60 ms in 100 ns units */
    { const char* e = getenv("PS3_AUDIO_BUF_MS"); const int ms = e ? atoi(e) : 0;
      if (ms >= 10 && ms <= 500) buf_duration = (REFERENCE_TIME)ms * 10000; }
    s_wasapi_event = CreateEventW(NULL, FALSE, FALSE, NULL);

    /* Shared mode only takes the device's own mix format unless the stream
     * asks the audio engine to convert: on a device not running 48 kHz stereo
     * float (a 44.1 kHz or 5.1 output) Initialize failed with
     * AUDCLNT_E_UNSUPPORTED_FORMAT and every title ran silent. */
#ifndef AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM
#define AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM      0x80000000
#endif
#ifndef AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY
#define AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY 0x08000000
#endif
    const DWORD convert = AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY;
    hr = s_wasapi_client->lpVtbl->Initialize(
        s_wasapi_client,
        AUDCLNT_SHAREMODE_SHARED,
        AUDCLNT_STREAMFLAGS_EVENTCALLBACK | convert,
        buf_duration, 0, &wfx, NULL);

    if (FAILED(hr)) {
        /* Fallback: try without event callback */
        hr = s_wasapi_client->lpVtbl->Initialize(
            s_wasapi_client,
            AUDCLNT_SHAREMODE_SHARED,
            convert, buf_duration, 0, &wfx, NULL);
        if (FAILED(hr)) {
            printf("[cellAudio] WASAPI Initialize failed: 0x%08lX\n", hr);
            s_wasapi_client->lpVtbl->Release(s_wasapi_client);
            s_wasapi_client = NULL;
            CloseHandle(s_wasapi_event);
            s_wasapi_event = NULL;
            return -1;
        }
        CloseHandle(s_wasapi_event);
        s_wasapi_event = NULL;
    } else {
        s_wasapi_client->lpVtbl->SetEventHandle(s_wasapi_client, s_wasapi_event);
    }

    s_wasapi_client->lpVtbl->GetBufferSize(s_wasapi_client, &s_wasapi_buf_frames);

    hr = s_wasapi_client->lpVtbl->GetService(
        s_wasapi_client, &IID_IAudioRenderClient, (void**)&s_wasapi_render);
    if (FAILED(hr)) {
        printf("[cellAudio] Failed to get render client: 0x%08lX\n", hr);
        s_wasapi_client->lpVtbl->Release(s_wasapi_client);
        s_wasapi_client = NULL;
        return -1;
    }

    s_wasapi_client->lpVtbl->Start(s_wasapi_client);
    return 0;
}

static void audio_backend_shutdown(void)
{
    if (s_wasapi_client) {
        s_wasapi_client->lpVtbl->Stop(s_wasapi_client);
    }
    if (s_wasapi_render) {
        s_wasapi_render->lpVtbl->Release(s_wasapi_render);
        s_wasapi_render = NULL;
    }
    if (s_wasapi_client) {
        s_wasapi_client->lpVtbl->Release(s_wasapi_client);
        s_wasapi_client = NULL;
    }
    if (s_wasapi_event) {
        CloseHandle(s_wasapi_event);
        s_wasapi_event = NULL;
    }
}

static void audio_backend_submit(const float* stereo_samples, u32 num_samples)
{
    if (!s_wasapi_render) return;

    UINT32 padding = 0;
    s_wasapi_client->lpVtbl->GetCurrentPadding(s_wasapi_client, &padding);

    UINT32 available = s_wasapi_buf_frames - padding;
    if (num_samples > available) {
        g_audio_dropped += num_samples - available;
        num_samples = available;
    }
    if (num_samples == 0) return;

    BYTE* buf = NULL;
    HRESULT hr = s_wasapi_render->lpVtbl->GetBuffer(s_wasapi_render, num_samples, &buf);
    if (SUCCEEDED(hr) && buf) {
        /* PS3_MUTE=1: silence at the device, nothing else changes -- the
         * title still gets a working cellAudio and the device still paces
         * it, unlike PS3_NO_AUDIO, which sends the title down its no-audio
         * path. For unattended runs. */
        static int mute = -1;
        if (mute < 0) mute = getenv("PS3_MUTE") ? 1 : 0;
        memcpy(buf, stereo_samples, num_samples * 2 * sizeof(float));
        s_wasapi_render->lpVtbl->ReleaseBuffer(s_wasapi_render, num_samples,
                                               mute ? AUDCLNT_BUFFERFLAGS_SILENT : 0);
    }
}

/* Frames the device can take right now; -1 with no device open. */
/* s_audio_fake_clock: o device existe mas NÃO consome (padding cheio pra
 * sempre) -- o read_index do port é o clock de cena do BLUS31004, e com o
 * consumo paralisado o CRI Atom congela e a cena do título não avança. Nesse
 * modo o mixer pacea pelo performance counter (mesmo caminho de "device
 * gone") e o submit corta tudo; o clock do jogo vive sem som no host. */
static int s_audio_fake_clock = 0;
static int audio_backend_room(void)
{
    if (s_audio_fake_clock) return -1;
    if (!s_wasapi_client) return -1;
    UINT32 padding = 0;
    const HRESULT hr = s_wasapi_client->lpVtbl->GetCurrentPadding(s_wasapi_client, &padding);
    if (FAILED(hr)) {
        /* Device gone (AUDCLNT_E_DEVICE_INVALIDATED on a default-device
         * change, sleep, ...): pace on the clock rather than spin. */
        static int _n = 0; if (PS3_LOG_FIRST(_n, 4))
            fprintf(stderr, "[cellAudio] GetCurrentPadding failed 0x%08lX -- clock pacing%c", (unsigned long)hr, 10);
        return -1;
    }
    return (int)(s_wasapi_buf_frames - padding);
}

/* Block until the device has consumed some of its buffer. */
static void audio_backend_wait(void)
{
    if (s_wasapi_event) WaitForSingleObject(s_wasapi_event, 10);
    else Sleep(1);
}


#endif /* AUDIO_BACKEND_WASAPI */

/* ---------------------------------------------------------------------------
 * Mixing
 * -----------------------------------------------------------------------*/

/* Guest PCM is BIG-ENDIAN float32; the port buffer is a raw vm_base view, so
 * every sample must be byte-swapped before use. Reading it as a host float
 * turned the whole mix into denormal noise -- silence after clipping (LBP
 * had a verified end-to-end pipeline with no audible output). */
static inline float ld_be_f32(const float* p)
{
    u32 v;
    memcpy(&v, p, 4);
    v = (v >> 24) | ((v >> 8) & 0xFF00u) | ((v << 8) & 0xFF0000u) | (v << 24);
    float f;
    memcpy(&f, &v, 4);
    return f;
}

/* Par de escrita do ld_be_f32: o ring do porto é memória GUEST em big-endian
 * (mesma memória que o mixing lê com ld_be_f32). Gravar float host sem trocar
 * os bytes reproduz o bug do LBP: denormal noise, clip e silêncio. */
static inline void st_be_f32(float* p, float f)
{
    u32 v;
    memcpy(&v, &f, 4);
    v = (v >> 24) | ((v >> 8) & 0xFF00u) | ((v << 8) & 0xFF0000u) | (v << 24);
    memcpy(p, &v, 4);
}

/* Abre o porto sintético do seno (2ch, 8 blocos) no slot mais alto. Lock assumido. */
static void audio_sine_open_port_locked(void)
{
    const u32 p = (u32)(CELL_AUDIO_PORT_MAX - 1);
    AudioPortSlot* port = &s_ports[p];
    if (port->in_use) { s_sine_port = -2; return; }   /* slot ocupado: seno desiste */
    port->in_use  = 1;
    port->running = 1;
    memset(&port->param, 0, sizeof(port->param));
    port->param.nChannel = CELL_AUDIO_PORT_2CH;
    port->param.nBlock   = CELL_AUDIO_BLOCK_8;
    port->param.level    = 1.0f;
    port->read_index  = 0;
    port->write_index = 0;
    port->buf_size = (u32)(CELL_AUDIO_BLOCK_8 * CELL_AUDIO_BLOCK_SAMPLES * 2) * sizeof(float);

    u32 guest_buf  = VM_AUDIO_BASE + p * VM_AUDIO_PORT_SIZE;
    u32 guest_ridx = guest_buf + 0x100000u;
    if (vm_commit(guest_buf, VM_AUDIO_PORT_SIZE) != CELL_OK) {
        port->in_use = 0; port->running = 0;
        s_sine_port = -2;
        return;
    }
    port->buffer = (float*)(vm_base + guest_buf);
    memset(port->buffer, 0, port->buf_size);
    vm_write64(guest_ridx, 0);
    port->port_addr     = guest_buf;
    port->read_idx_addr = guest_ridx;
    s_sine_port = (s32)p;
    fprintf(stderr, "[cellAudio] SINE: porto sintetico aberto (port=%u, 2ch/8blk)\n", p);
}

/* Alimenta o bloco de leitura corrente do porto alvo com o seno. Lock assumido. */
static void audio_sine_feed_locked(void)
{
    if (s_sine_on < 0) s_sine_on = getenv("PS3_AUDIO_SINE") ? 1 : 0;
    if (s_sine_on != 1) return;

    AudioPortSlot* port = NULL;
    if (s_sine_port >= 0) {
        port = &s_ports[s_sine_port];
    } else if (s_sine_port == -1) {
        /* primeira decisão: porto real do jogo se existir, senão o sintético */
        for (int q = 0; q < CELL_AUDIO_PORT_MAX; q++)
            if (s_ports[q].in_use && s_ports[q].buffer) { port = &s_ports[q]; break; }
        if (!port) audio_sine_open_port_locked();
        if (s_sine_port >= 0) port = &s_ports[s_sine_port];
        if (!port) { s_sine_port = -2; return; }
    } else {
        return;   /* -2: desistido */
    }

    const u32 nch    = (u32)port->param.nChannel;
    const u32 nblock = (u32)port->param.nBlock;
    const u32 blk    = (u32)(port->read_index % nblock);
    float* dst = port->buffer + (u64)blk * CELL_AUDIO_BLOCK_SAMPLES * nch;
    for (u32 s = 0; s < CELL_AUDIO_BLOCK_SAMPLES; s++) {
        const float v = 0.2f * sinf(2.0f * 3.14159265f * 440.0f *
                                    (float)((s_sine_phase + s) % 48000u) / 48000.0f);
        st_be_f32(&dst[s * nch + 0], v);
        if (nch >= 2) st_be_f32(&dst[s * nch + 1], v);
    }
    s_sine_phase += CELL_AUDIO_BLOCK_SAMPLES;
    { static unsigned n = 0; n++;
      if (n == 1 || (n % 400u) == 0)
          fprintf(stderr, "[cellAudio] SINE: %u blocos alimentados (port=%s, blk=%u)\n",
                  n, s_sine_port >= 0 ? "sintetico" : "jogo", blk); }
}

/* Mix one block from all active ports into s_mix_buffer (stereo float) */
/* [75x42] Musica do cenario importado (arte/cenario/pronto_v2/musica_*.pcm): estereo 48 kHz, volta para laco. O jogo troca o ponteiro; so' esta thread anda nela.
 * Mesmo ganho da musica do jogo (ps3_musica_ganho: base, duck das falas e volume do menu). */
typedef struct { const short* p; u32 n, laco; } musica_pcm; /* = cen_pcm em port_cenario.h */
extern float ps3_musica_ganho(void);
static const musica_pcm* volatile s_mus_quer = 0;
static volatile u32 s_mus_vez = 0, s_mus_sai = 0;           /* pedido novo; ms de saida, 0 = tocando */
void ps3_musica_toca(const void* m) { s_mus_quer = (const musica_pcm*)m; s_mus_sai = 0; s_mus_vez++; }
void ps3_musica_para(unsigned ms) { if (!s_mus_sai) s_mus_sai = ms ? ms : 1; }
static void musica_mistura(float* o)
{
    static const musica_pcm* m = 0; static u32 vez = 0, pos = 0; static float g = 0.0f, v = 0.0f;
    const u32 sai = s_mus_sai; float alvo;
    if (vez != s_mus_vez) { vez = s_mus_vez; m = s_mus_quer; pos = 0; v = 1.0f; g = ps3_musica_ganho(); }
    if (!m) return;
    alvo = ps3_musica_ganho();
    for (u32 s = 0; s < CELL_AUDIO_BLOCK_SAMPLES; s++) {
        g += (alvo - g) * 0.002f;                           /* sem degrau entre blocos */
        if (sai && (v -= 1.0f / (48.0f * sai)) <= 0.0f) { m = 0; return; }
        o[s * 2 + 0] += m->p[pos * 2 + 0] * (g * v / 32768.0f);
        o[s * 2 + 1] += m->p[pos * 2 + 1] * (g * v / 32768.0f);
        if (++pos >= m->n) pos = m->laco;
    }
}

#ifdef __SWITCH__
static u32 s_nx_cheio[CELL_AUDIO_PORT_MAX];     /* [dk39] o ultimo bloco lido desta porta tinha som */
/* [dk54] O jogo so' escreve com menos de 6 blocos a' frente da leitura; leitura == escrita da' 8 = "cheio", e ele para ate' a leitura andar: a volta inteira
 * do anel (43 ms) sai muda. Por isso a leitura so' passa de r para r+1 depois de r+1 ter sido escrito. Bloco consumido leva NX_LIDO na ultima amostra. */
#define NX_LIDO 0x01000000u     /* 0x00000001 na ordem do PS3 */
static u32 nx_marca(const AudioPortSlot* q, u32 bloco)
{
    const u32 n = CELL_AUDIO_BLOCK_SAMPLES * (u32)q->param.nChannel; u32 v; memcpy(&v, q->buffer + bloco * n + n - 1, 4); return v;
}
static int nx_proximo_falta(void)
{
    int falta = 0; mutex_lock(&s_audio_mutex);
    for (int p = 0; p < CELL_AUDIO_PORT_MAX && !falta; p++) {
        AudioPortSlot* q = &s_ports[p]; if (!q->in_use || !q->running || !q->buffer) continue;
        const u32 nb = (u32)q->param.nBlock, r = (u32)(q->read_index % nb);
        falta = nx_marca(q, r) != NX_LIDO && nx_marca(q, (r + 1) % nb) == NX_LIDO;      /* porta que ninguem escreve nao segura as outras */
    }
    mutex_unlock(&s_audio_mutex); return falta;
}
/* 1 = este periodo passou sem ler o anel */
static int nx_segura_bloco(uint64_t agora)
{
    extern int nx_som_bruto(void); static uint64_t desde, livre, janela, pior, soma; static u32 n, mudos, tetos; static int lig = -1;
    if (lig < 0) { const char* e = getenv("NX_SOM_SEGURA"); lig = !(e && *e == '0'); }
    if (!lig) return 0;
    if (agora - janela > 5000000000ull) { if (n) fprintf(stderr, "[som] esperou o jogo escrever: %u vezes, %.1f ms no total, a maior %.1f ms, %u blocos mudos, %u no teto\n", n, soma / 1e6, pior / 1e6, mudos, tetos);
        n = mudos = tetos = 0; soma = pior = 0; janela = agora; }
    const int falta = agora >= livre && nx_proximo_falta();
    if (desde) {
        const uint64_t d = agora - desde; if (d > pior) pior = d;
        if (!falta) { soma += d; desde = 0; return 0; }
        if (d > 120000000ull) { soma += d; desde = 0; tetos++; livre = agora + 1000000000ull; return 0; }
    } else { if (!falta) return 0; desde = agora; n++; }
    if (nx_som_bruto() < 3 * CELL_AUDIO_BLOCK_SAMPLES) { static const float z[CELL_AUDIO_BLOCK_SAMPLES * 2]; audio_backend_submit(z, CELL_AUDIO_BLOCK_SAMPLES); mudos++; }
    return 1;
}
#endif
static void audio_mix_one_block(void)
{
    memset(s_mix_buffer, 0, sizeof(s_mix_buffer));

    mutex_lock(&s_audio_mutex);

    audio_sine_feed_locked();

    for (int p = 0; p < CELL_AUDIO_PORT_MAX; p++) {
        AudioPortSlot* port = &s_ports[p];
        /* Diagnostic: a port that HOLDS PCM but was never started is inaudible
         * by design -- flag it once so "no PortStart" vs "no data" is decidable
         * from the log (LBP's Bink movie audio port sat exactly there). */
        if (port->in_use && !port->running && port->buffer) {
            static u8 warned[CELL_AUDIO_PORT_MAX];
            if (!warned[p]) {
                u32 probe = (u32)(port->param.nBlock * CELL_AUDIO_BLOCK_SAMPLES *
                                  port->param.nChannel);
                int nz = 0;
                for (u32 s = 0; s < probe; s += 64) if (port->buffer[s] != 0.0f) { nz = 1; break; }
                if (nz) {
                    warned[p] = 1;
                    fprintf(stderr, "[cellAudio] port %d HAS DATA but never started"
                            " -- game withheld PortStart\n", p);
                }
            }
        }
        if (!port->in_use || !port->running || !port->buffer)
            continue;

        u32 nch    = (u32)port->param.nChannel;
        u32 nblock = (u32)port->param.nBlock;
        float level = port->param.level;
        if (level <= 0.0f) level = 1.0f;
        if (level > 1.0f) level = 1.0f;

        /* Read one block at the current read_index */
        u32 block_idx = (u32)(port->read_index % nblock);
        u32 block_offset = block_idx * CELL_AUDIO_BLOCK_SAMPLES * nch;
        float* src = port->buffer + block_offset;

        /* AUDIO_PEAK diag: which blocks of this port's WHOLE ring hold data,
         * vs which block the read cursor is on -- distinguishes "writer never
         * writes" from "writer and reader cycle out of phase". */
        { static int s_pk = -1; if (s_pk < 0) s_pk = getenv("AUDIO_PEAK") ? 1 : 0;
          if (s_pk) { /* contador POR PORT: o global cai sempre no mesmo port
                         (400/ports) e esconde os demais */
            static unsigned _c[CELL_AUDIO_PORT_MAX];
            if ((++_c[p] % 400) == 0) {
                char map[36]; u32 b;
                for (b = 0; b < nblock && b < 32; b++) {
                    const float* bp = port->buffer + b * CELL_AUDIO_BLOCK_SAMPLES * nch;
                    int nz = 0;
                    for (u32 s2 = 0; s2 < CELL_AUDIO_BLOCK_SAMPLES * nch; s2 += 16)
                        if (bp[s2] != 0.0f) { nz = 1; break; }
                    map[b] = nz ? '#' : '.';
                }
                map[b] = 0;
                fprintf(stderr, "[audio-ring] port %d ridx=%llu blk=%u ring=[%s]\n",
                        p, (unsigned long long)port->read_index, block_idx, map);
            } } }

#ifdef __SWITCH__   /* [dk39] bloco vazio logo depois de um com som = falha que se ouve; conta tambem os vazios seguidos */
        { u32* cheio = s_nx_cheio; static u32 falhas[CELL_AUDIO_PORT_MAX], vazios[CELL_AUDIO_PORT_MAX], blocos[CELL_AUDIO_PORT_MAX]; int nz = 0;
          for (u32 s2 = 0; s2 < CELL_AUDIO_BLOCK_SAMPLES * nch; s2 += 2) if (src[s2] != 0.0f) { nz = 1; break; }
          if (!nz) vazios[p]++;
          if (!nz && cheio[p]) falhas[p]++;
          cheio[p] = nz;
          if (++blocos[p] == 938) { fprintf(stderr, "[som] porta %d: em 5 s, %u falhas e %u blocos vazios de 938\n", p, falhas[p], vazios[p]); blocos[p] = falhas[p] = vazios[p] = 0; } }
#endif
#ifdef _WIN32   /* reported by the Windows mix thread's AUDIO_RATE */
        /* AUDIO_RATE: a block with nothing in it right after one with sound is a hole, the guest's audio engine late
         * with it (what the mix then plays is a click or a gap, whatever the device does). */
        { static int hole_on = -1; static u32 prev_nz[CELL_AUDIO_PORT_MAX];
          if (hole_on < 0) hole_on = getenv("AUDIO_RATE") ? 1 : 0;
          if (hole_on) { int nz = 0;
            for (u32 s2 = 0; s2 < CELL_AUDIO_BLOCK_SAMPLES * nch; s2 += 2) if (src[s2] != 0.0f) { nz = 1; break; }
            if (!nz && prev_nz[p]) g_audio_holes[p]++;
            prev_nz[p] = nz; } }
#endif

        /* DIA 75f3 [MONODUP]: paliativo do canal direito mudo. O client do
         * jogo entrega o bloco com so' o canal 0 preenchido (jogo) ou 3
         * canais (video); o mix HLE toma left=ch0, right=ch1, entao tudo do
         * jogo sai so' a esquerda. Quando os canais 1..n-1 estao TODOS em
         * zero e o 0 tem som, copia ch0 -> ch1 antes do somatorio.
         * Autorlimitado: qualquer canal extra com som (estereo real) e o
         * bloco nao e' tocado. Default ligado; AUDIO_MONO_DUP=0 desliga. */
        { static int s_md = -1;
          if (s_md < 0) { const char* e = getenv("AUDIO_MONO_DUP");
                          s_md = (e && *e == '0') ? 0 : 1; }
          if (s_md && nch >= 2) {
              int nz0 = 0, nzr = 0;
              for (u32 s2 = 0; s2 < CELL_AUDIO_BLOCK_SAMPLES * nch; s2 += nch) {
                  if (src[s2] != 0.0f) nz0 = 1;
                  for (u32 c2 = 1; c2 < nch; c2++)
                      if (src[s2 + c2] != 0.0f) { nzr = 1; break; }
                  if (nzr) break;
              }
              if (nz0 && !nzr) {
                  static unsigned _md = 0;
                  if ((_md++ % 188u) == 0)
                      fprintf(stderr, "[cellAudio] MONODUP: port %u bloco mono -> duplica ch0 (n=%u)\n",
                              p, _md);
                  for (u32 s2 = 0; s2 < CELL_AUDIO_BLOCK_SAMPLES; s2++)
                      src[s2 * nch + 1] = src[s2 * nch + 0];
              }
          } }
        for (u32 s = 0; s < CELL_AUDIO_BLOCK_SAMPLES; s++) {
            float left, right;
            if (nch >= 2) {
                left  = ld_be_f32(&src[s * nch + 0]) * level;
                right = ld_be_f32(&src[s * nch + 1]) * level;
            } else {
                /* Mono: duplicate to both channels */
                left = right = ld_be_f32(&src[s]) * level;
            }

            /* If 7.1, mix center and other channels into stereo */
            if (nch == 8) {
                float center = ld_be_f32(&src[s * 8 + 2]) * level * 0.707f;
                float lfe    = ld_be_f32(&src[s * 8 + 3]) * level * 0.5f;
                float rl     = ld_be_f32(&src[s * 8 + 4]) * level * 0.5f;
                float rr     = ld_be_f32(&src[s * 8 + 5]) * level * 0.5f;
                float sl     = ld_be_f32(&src[s * 8 + 6]) * level * 0.3f;
                float sr     = ld_be_f32(&src[s * 8 + 7]) * level * 0.3f;
                left  += center + lfe + rl + sl;
                right += center + lfe + rr + sr;
            }

            s_mix_buffer[s * 2 + 0] += left;
            s_mix_buffer[s * 2 + 1] += right;
        }

        /* Firmware clears a ring-buffer block after consuming it. Besides
         * preventing stale PCM from replaying when a producer stalls, the
         * cleared block is an observable consumption signal for producers. */
        memset(src, 0, CELL_AUDIO_BLOCK_SAMPLES * nch * sizeof(float));
#ifdef __SWITCH__
        { const u32 lido = NX_LIDO; memcpy(src + CELL_AUDIO_BLOCK_SAMPLES * nch - 1, &lido, 4); }   /* [dk54] */
#endif

        /* Keep the monotonic counter for tags/timestamps, but publish the
         * ring slot to the guest. SurMixer multiplies this value by the block
         * size directly; an unbounded counter walks beyond the audio buffer. */
        port->read_index++;
        if (port->read_idx_addr)
            vm_write64((u32)port->read_idx_addr, port->read_index % nblock);
    }

    mutex_unlock(&s_audio_mutex);

    musica_mistura(s_mix_buffer);   /* [75x42] */
    double _x13_e = 0.0;   /* [75x13] energia antes do nivelador */
    for (u32 i = 0; i < CELL_AUDIO_BLOCK_SAMPLES * 2; i++) _x13_e += (double)s_mix_buffer[i] * s_mix_buffer[i];
    /* DIA 75g3 [AGC]: niveis iguais entre telas (prioridade do dono). Mede o
     * RMS do mix (suavizado ~70 ms) e converte o ganho para o alvo (0.10):
     * sobe DEVAGAR (~1.5 s) para nao re-levantar fade/mudo, desce RAPIDO
     * (~30 ms) para nao clipar tela alta, e o ganho efetivo e limitado
     * pelo PEAK do proprio bloco (0.9/peak): uma fala que entra
     * sobre um fundo baixo nao estoura. Silencio nao mexe no ganho.
     * PS3_AGC=0 desliga; PS3_AGC_TARGET=<float> muda o alvo. */
    { static int s_agc = -1;
      if (s_agc < 0) { const char* e = getenv("PS3_AGC"); s_agc = (e && *e == '0') ? 0 : 1; }
      if (s_agc) {
          static double s_env = 0.0;
          static float  s_gain = 1.0f;
          double e2 = 0.0; float pk = 0.0f;
          for (u32 i = 0; i < CELL_AUDIO_BLOCK_SAMPLES * 2; i++) {
              double v = (double)s_mix_buffer[i]; float a = s_mix_buffer[i] < 0 ? -s_mix_buffer[i] : s_mix_buffer[i];
              e2 += v * v; if (a > pk) pk = a; }
          double rms = sqrt(e2 / (double)(CELL_AUDIO_BLOCK_SAMPLES * 2));
          if (rms > 1e-4) {
              s_env = s_env * 0.979 + rms * 0.021;   /* DIA 75u5 (D): env ~250 ms (era ~70 ms): nao reage a silaba */
              { static float s_tgt = 0.0f;
                /* DIA 75i3 [I3AGC]: alvo 0.10 -> 0.08 (no 310 o pico do canal L ficou
 * travado em 0.90 = limitador o tempo todo; 0.08 da folga aos picos). */
                if (s_tgt <= 0.0f) { const char* e = getenv("PS3_AGC_TARGET"); s_tgt = (e && *e) ? (float)atof(e) : 0.10f;   /* DIA 75u3 (B1): alvo 0.08 -> 0.10 */
                                    if (!(s_tgt > 0.0f)) s_tgt = 0.10f; }   /* DIA 75u3 */
                float want = (float)(s_tgt / s_env);
                if (pk > 1e-3f) { float cap = 0.9f / pk; if (want > cap) want = cap; }
                /* DIA 75u3 [AGC] (B1/B2/B3): piso 0.5 -> 0.25 e teto 8 -> 16
                 * (PS3_AGC_LIMITS=<piso>,<teto>); ritmo por bloco: desce 0.30 ->
                 * 0.06 e sobe 0.012 -> 0.03 (PS3_AGC_RATE=<desce>,<sobe>) = menos
                 * bombeamento; desce mais rapido do que sobe. Com fala ativa (e por
                 * PS3_AGC_VOICE_HOLD ms depois, default 1000; 0 desliga) o ganho
                 * NAO sobe, so' desce: a musica nao e' levantada por baixo da voz. */
                static float s_dn = 0.05f, s_ds = 0.0015f, s_up = 0.0015f, s_lo = 0.25f, s_hi = 16.0f;   /* DIA 75u4 (A): desce rapido (~0,1 s) e sobe devagar = nivelador, sem "respirar" */
                static int s_agc_init = 0, s_vact = 0;
                if (!s_agc_init) { s_agc_init = 1;
                    { const char* e = getenv("PS3_AGC_RATE"); float _ra = 0.0f, _rb = 0.0f;
                      if (e && sscanf(e, "%f,%f", &_ra, &_rb) == 2 && _ra >= 0.0f && _ra <= 1.0f && _rb >= 0.0f && _rb <= 1.0f) { s_dn = _ra; s_up = _rb; } }
                    { const char* e = getenv("PS3_AGC_LIMITS"); float _ra = 0.0f, _rb = 0.0f;
                      if (e && sscanf(e, "%f,%f", &_ra, &_rb) == 2 && _ra > 0.0f && _rb > _ra) { s_lo = _ra; s_hi = _rb; } } }
                if (want < s_lo) want = s_lo;
                if (want > s_hi) want = s_hi;
                { static int s_vh = -1; static unsigned long long s_vms = 1000ull, s_vlast = 0ull;
                  if (s_vh < 0) { const char* e = getenv("PS3_AGC_VOICE_HOLD"); s_vh = 1; s_vms = 1000ull;
                      if (e && *e) { unsigned long long v = strtoull(e, NULL, 10); s_vms = v; s_vh = (v > 0ull) ? 1 : 0; } }
                  s_vact = 0;
                  if (s_vh > 0) { unsigned long long now = ps3_system_time_us() / 1000ull;
                      if (ps3_bgm_voice_active() > 0) s_vlast = now;
                      if (s_vlast && now - s_vlast < s_vms) s_vact = 1; } }
                { float _g0 = s_gain;   /* DIA 75u4 (A): subida limitada a PS3_AGC_UP_DB dB/s (padrao 4). O ganho
                   * nao volta a subir junto com a musica (o "respirar" do boot 320); a descida
                   * continua proporcional (rapida). */
                {   /* DIA 75u5: SEM a regra "com voz ativa nao sobe" (75u3 B3: travou o ganho em 0,51 no
                     * boot 321 e deixou as vozes a -38 dBFS). A subida so' comeca 2,5 s depois do
                     * ultimo som "cheio" (PS3_AGC_HANG_MS; nao infla os intervalos entre falas) e
                     * fica no maximo PS3_AGC_RISE_DB (6 dB) acima do que o trecho alto recente pede. */
                  static int s_ag5 = 0; static unsigned long long s_loud_ms = 0ull, s_hang = 3500ull; static float s_rise = 1.41f;   /* DIA 75u7: hang 3500 ms e subida maxima 3 dB viram padrao (boots 324/327) */
                  if (!s_ag5) { s_ag5 = 1; const char* _e5;
                      _e5 = getenv("PS3_AGC_HANG_MS"); if (_e5 && *_e5) s_hang = strtoull(_e5, NULL, 10);
                      _e5 = getenv("PS3_AGC_RISE_DB"); if (_e5 && *_e5) { float _r5 = (float)atof(_e5); if (_r5 >= 0.0f && _r5 <= 40.0f) s_rise = (float)pow(10.0, _r5 / 20.0); } }
                  { unsigned long long _now5 = ps3_system_time_us() / 1000ull;
                    if (want <= s_gain * 1.12f) s_loud_ms = _now5; }
                  { static float s_hold = 1.0f;
                    if (want < s_hold) s_hold += (want - s_hold) * 0.05f; else s_hold += (want - s_hold) * 0.0007f;
                    if (want > s_hold * s_rise) want = s_hold * s_rise; }
                  { unsigned long long _now5 = ps3_system_time_us() / 1000ull;
                    if (want > s_gain && s_loud_ms && _now5 - s_loud_ms < s_hang) want = s_gain; }
                }
  s_gain += (want - s_gain) * ((want < s_gain) ? ((want < s_gain * 0.5f) ? s_dn : s_ds) : s_up);   /* DIA 75u7: desce rapido SO' quando passa 6 dB do alvo; silaba nao mexe no ganho */
  if (s_gain > _g0) { static float _upc = -1.0f;
      if (_upc < 0.0f) { float _db = 8.0f; const char* _ue = getenv("PS3_AGC_UP_DB");
          if (_ue && *_ue) _db = (float)atof(_ue);
          _upc = (_db > 0.0f) ? (float)((pow(10.0, _db / 20.0) - 1.0) / 187.5) : 1.0e9f; }
      { float _mx = _g0 * _upc; if (s_gain - _g0 > _mx) s_gain = _g0 + _mx; } }
      if (s_gain < _g0) { static float _dnc = -1.0f; if (_dnc < 0.0f) _dnc = (float)((1.0 - pow(10.0, -24.0 / 20.0)) / 187.5);   /* DIA 75u5 (D): descida limitada a 24 dB/s */
            { float _mx = _g0 * _dnc; if (_g0 - s_gain > _mx) s_gain = _g0 - _mx; } } }
                /* DIA 75h3 [AGCE]: ganho EFETIVO no momento da aplicacao --
                 * o suavizado ainda esta' alto no 1o bloco de um ataque
                 * forte apos telas baixas; com min(suavizado, 0.9/pk) o
                 * pico do bloco nunca passa de 0.9 (sem distorcao). */
                float _ge = s_gain;
                { float capi = 0.9f / pk;   /* DIA 75u5 (D): limitador com release suave (~107 ms) em vez do min por bloco */
                  static float s_lim = 1.0f;
                  if (capi < s_lim) s_lim = capi; else if (s_lim < s_gain) s_lim += (s_gain - s_lim) * 0.05f;   /* DIA 75u6: relaxa em direcao ao ganho do AGC (o 75u5 ia a 1,0 e travava tudo em <= 1,0) */
                  if (_ge > s_lim) _ge = s_lim; }
                static unsigned _ag = 0;
                if ((_ag++ % 188u) == 0)
                    fprintf(stderr, "[cellAudio] [AGC] rms=%.4f env=%.4f gain=%.2f eff=%.2f want=%.2f pk=%.3f voz=%c\n",
                            (float)rms, (float)s_env, s_gain, _ge, want, pk, s_vact ? 's' : 'n');   /* DIA 75u3 (B4): voz ativa s/n */
                for (u32 i = 0; i < CELL_AUDIO_BLOCK_SAMPLES * 2; i++) {
                    float v = s_mix_buffer[i] * _ge;
                    if (v > 0.95f) v = 0.95f;
                    if (v < -0.95f) v = -0.95f;
                    s_mix_buffer[i] = v; }
              }
          }
      } }
    /* [75x13] Volume da musica do menu, DEPOIS do nivelador, que segue intacto: desfaz so' a parte do ganho que ele deu
     * para compensar a musica baixada. Ganho ate' 1 (som alto, luta) nao muda. */
    { static float s_f = 1.0f;
      const float mv = ps3_menu_vol_musica();
      if (_x13_e > 1e-5) {
          double s = 0.0; float g, f = 1.0f;
          for (u32 i = 0; i < CELL_AUDIO_BLOCK_SAMPLES * 2; i++) s += (double)s_mix_buffer[i] * s_mix_buffer[i];
          g = (float)sqrt(s / _x13_e);
          if (g > 1.0f && mv < 1.0f) f = (g * mv > 1.0f ? g * mv : 1.0f) / g;
          s_f += (f - s_f) * 0.02f;   /* ~0,3 s: sem degrau */
          if (s_f > 0.9999f) s_f = 1.0f;
      }
      if (s_f < 1.0f)
          for (u32 i = 0; i < CELL_AUDIO_BLOCK_SAMPLES * 2; i++) s_mix_buffer[i] *= s_f; }
    /* Clip to [-1.0, 1.0] */
    for (u32 i = 0; i < CELL_AUDIO_BLOCK_SAMPLES * 2; i++) {
        if (s_mix_buffer[i] > 1.0f) s_mix_buffer[i] = 1.0f;
        if (s_mix_buffer[i] < -1.0f) s_mix_buffer[i] = -1.0f;
    }
}

/* ---------------------------------------------------------------------------
 * Mixing thread
 * -----------------------------------------------------------------------*/

static void audio_notify_event_queues(void)
{
    /* Push the audio-period event (data1 = CELL_AUDIO_EVENT_MIX = 0) to each
     * registered notify queue, so the game's audio loop (blocked on
     * sys_event_queue_receive) wakes once per block and writes the next one.
     * Resolve the queue by its ipc_key (set via cellAudioSetNotifyEventQueue).
     *
     * SOURCE (dia 16): o CRI Atom valida o evento com "source >= {pid<<32 |
     * flagid}" (o valor que o start grava em client+0x4060 no boot) e a
     * comparação do lift é SIGNED. A key da queue (0x8000... | porto) é
     * NEGATIVA em signed e reprovava no primeiro evento: a thread "AE Stream"
     * acordava, reprovava o teste e saía por sys_ppu_thread_exit. O firmware
     * real usa o formato (pid,flag) -- positivo. Positivo-alto passa no teste
     * de qualquer client (pid HLE <= 0xFFFF) e não é usado depois da checagem. */
    for (int i = 0; i < CELL_AUDIO_MAX_NOTIFY_EVENT_QUEUES; i++) {
        if (!s_notify_queues[i].in_use) continue;
        uint32_t qid = sys_event_find_queue_by_key(s_notify_queues[i].key);
        if (qid)
            sys_event_queue_push_by_id(qid, 0x0000FFFFFFFEFFFFull /*source*/,
                                       0 /*CELL_AUDIO_EVENT_MIX*/, 0, 0);
    }
}

/* The loudest sample of the block just mixed (AUDIO_PEAK). */
static float audio_mix_peak(void)
{
    float pk = 0.0f;
    for (u32 i = 0; i < CELL_AUDIO_BLOCK_SAMPLES * 2; i++) {
        const float a = s_mix_buffer[i] < 0 ? -s_mix_buffer[i] : s_mix_buffer[i];
        if (a > pk) pk = a;
    }
    return pk;
}

/* AUDIO_WAV=<file>: append the final mix as raw f32le stereo 48 kHz
 * (ffmpeg -f f32le -ar 48000 -ac 2 -i <file>).
 * AUDIO_WAV_SEC=<s>: tamanho de cada janela (default 10 s = ~1875 blocos de
 * 256 frames a 48 kHz) — sem cap, o boot inteiro viraria ~460 MB de f32le.
 * AUDIO_WAV_SKIP=<blocos>: descarta os primeiros N blocos antes de abrir a
 * primeira janela (1 bloco = 256 frames = 5,33 ms). O início do boot é o logo,
 * mudo de verdade (dia 43: os 10 s puros do dump eram silêncio legítimo).
 * AUDIO_WAV_SEGS=<n>: grava n janelas CONSECUTIVAS de AUDIO_WAV_SEC, cada uma
 * em <file>_000, <file>_001... — cobre o título sem depender do relógio do
 * boot (dia 44: o build otimizado muda o timing, então SKIP sozinho é chute).
 * Sem SKIP e sem SEGS o comportamento é o do dia 43: um arquivo só. */
static void audio_dump_mix(void)
{
    static FILE* wf = (FILE*)-1;
    static char wav_base[1024];
    static unsigned long wav_n = 0;      /* blocos gravados na janela atual */
    static unsigned long wav_max = 0;    /* blocos por janela */
    static unsigned long wav_skip = 0;   /* blocos a descartar antes da 1a */
    static unsigned wav_seg = 0, wav_segs = 1;
    if (wf == (FILE*)-1) {
        const char* e = getenv("AUDIO_WAV");
        const char* s = getenv("AUDIO_WAV_SEC");
        const char* p = getenv("AUDIO_WAV_SKIP");
        const char* n = getenv("AUDIO_WAV_SEGS");
        int segs = n ? atoi(n) : 1;
        wf = NULL;
        wav_base[0] = 0;
        /* FIX dia 43: AUDIO_WAV_SEC limita o despejo (default 10 s). */
        wav_max = s ? (unsigned long)(atof(s) * 187.5) : 1875ul;
        wav_skip = p ? (unsigned long)atoi(p) : 0ul;
        wav_segs = segs > 0 ? (unsigned)segs : 1u;
        if (e && *e) {
            strncpy(wav_base, e, sizeof(wav_base) - 1);
            wav_base[sizeof(wav_base) - 1] = 0;
        }
        fprintf(stderr, "[cellAudio] AUDIO_WAV base=%s skip=%lu janela=%lu blocos x%u\n",
                        wav_base, wav_skip, wav_max, wav_segs);
    }
    if (!wav_base[0]) return;
    if (wav_skip) { wav_skip--; return; }
    if (!wf) {
        char nome[1120];
        if (wav_segs > 1) snprintf(nome, sizeof nome, "%s_%03u", wav_base, wav_seg);
        else snprintf(nome, sizeof nome, "%s", wav_base);
        wf = fopen(nome, "wb");
        wav_n = 0;
        fprintf(stderr, "[cellAudio] AUDIO_WAV janela %u/%u -> %s (%s)\n",
                        wav_seg + 1, wav_segs, nome, wf ? "aberta" : "FALHOU");
        if (!wf) { wav_base[0] = 0; return; }
    }
    fwrite(s_mix_buffer, sizeof(float), CELL_AUDIO_BLOCK_SAMPLES * 2, wf);
    if (++wav_n >= wav_max) {
        fclose(wf); wf = NULL;
        fprintf(stderr, "[cellAudio] AUDIO_WAV fechado apos %lu blocos "
                        "(~%lu ms)%c", wav_n, wav_n * 16ul / 3ul, 10);
        if (++wav_seg >= wav_segs) wav_base[0] = 0;
    }
}

#ifdef _WIN32
static unsigned long long g_audio_underruns;
static unsigned __stdcall audio_mix_thread_func(void* arg)
{
    (void)arg;
    ps3_thread_name("audio mix");
    printf("[cellAudio] Mixing thread started\n");

    /* Sleep(1) com o timer padrão do Windows dorme ~15.6 ms: o mixer caía a
     * ~35-64 blocos/s e o clock de áudio do jogo (read_index do port) vivia a
     * 1/6 da taxa real -- o CRI Atom atrasa e animações de cena sincronizadas
     * com áudio arrastam. timeBeginPeriod(1) dá ao Sleep(1) ~1-2 ms. */
    { HMODULE winmm = LoadLibraryW(L"winmm.dll");
      typedef DWORD (WINAPI *tbp_fn)(UINT);
      tbp_fn tbp = winmm ? (tbp_fn)(void*)GetProcAddress(winmm, "timeBeginPeriod") : NULL;
      if (tbp) tbp(1); }

    /* The device deadline is every few ms and the guest threads keep every
     * core busy: run this one ahead of them (MMCSS "Pro Audio" when the
     * service is there, the highest normal priority anyway). avrt.dll is
     * loaded by hand so the runtime does not need avrt.lib to link. */
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_TIME_CRITICAL);
    { HMODULE avrt = LoadLibraryW(L"avrt.dll");
      typedef HANDLE (WINAPI *set_mm_fn)(LPCWSTR, LPDWORD);
      set_mm_fn set_mm = avrt ? (set_mm_fn)(void*)GetProcAddress(avrt, "AvSetMmThreadCharacteristicsW") : NULL;
      DWORD task = 0;
      if (set_mm && !set_mm(L"Pro Audio", &task))
          fprintf(stderr, "[cellAudio] MMCSS Pro Audio unavailable (%lu)%c", (unsigned long)GetLastError(), 10); }

    /* Pace to the device clock. The PS3 consumes one block every 5.33 ms;
     * the old Sleep(2)/Sleep(5) loop keyed on a queue depth the 1056-frame
     * WASAPI buffer can never reach, so it mixed ~225 blocks/s and the device
     * dropped the surplus: 20% of the audio thrown away, and a guest mixer
     * (GH3's FMOD) that could not keep ahead of the read index played gaps.
     * With no device, pace on the performance counter instead. */
    LARGE_INTEGER qf, q0; QueryPerformanceFrequency(&qf); QueryPerformanceCounter(&q0);
    unsigned long long blocks = 0;
    while (s_mix_thread_running) {
        const int room = audio_backend_room();
        if (room >= 0 && room < CELL_AUDIO_BLOCK_SAMPLES) {
            /* Espera o device COM BUDGET: se ele não abre espaço em ~100 ms o
             * clock do jogo morre junto -- o read_index do port é o clock de
             * cena do BLUS31004 (o título congelou com o device consumindo a
             * ~2 blocos/s e o CRI Atom parou de avançar). O submit corta o
             * excedente (g_audio_dropped), então mixar sem room é seguro: o
             * clock vive, o device pega o que couber. */
            static int stalled = 0;
            if (stalled++ < 100) { audio_backend_wait(); continue; }
            static int said;
            if (!said) { said = 1;
                fprintf(stderr, "[cellAudio] device não consome há >100ms -- clock fake (pacing pelo counter, áudio em drop)\n"); }
            s_audio_fake_clock = 1;
        }
#if AUDIO_BACKEND_WASAPI
        /* Device queue under half a block: it is about to play silence (an
         * audible click/stutter). AUDIO_RATE reports how often. */
        if (room >= 0 && blocks > 64 &&
            (UINT32)room + CELL_AUDIO_BLOCK_SAMPLES / 2 >= s_wasapi_buf_frames) g_audio_underruns++;
#endif
        if (room < 0) {
            LARGE_INTEGER now; QueryPerformanceCounter(&now);
            const long long due = q0.QuadPart +
                (long long)(blocks * CELL_AUDIO_BLOCK_SAMPLES * qf.QuadPart / CELL_AUDIO_SAMPLE_RATE);
            if (now.QuadPart < due) { Sleep(1); continue; }
            /* More than 50 ms behind (device just went away, a debugger
             * stop): drop the backlog instead of mixing it in a burst. */
            if (now.QuadPart - due > qf.QuadPart / 20)
                q0.QuadPart = now.QuadPart -
                    (long long)(blocks * CELL_AUDIO_BLOCK_SAMPLES * qf.QuadPart / CELL_AUDIO_SAMPLE_RATE);
        }
        /* DIA 75u3 [AHOLD] (PS3_AUDIO_FLIP_HOLD=<ms>, default 0 = DESLIGADO):
         * o relogio de cena do jogo e' o read_index, que so' anda quando esta
         * thread consome um bloco. Sem flip concluido ha' mais de HOLD ms a
         * tela esta presa (quadro longo, [FLIP-WD]): a thread espera sem
         * consumir, ate' o proximo flip ou no maximo PS3_AUDIO_FLIP_MAX ms
         * (default 400) por episodio. Episodio novo exige um flip NOVO depois
         * do anterior (tela parada sem flip -- loading, tela 2D -- nao trava
         * o jogo). Nunca segura antes do 1o flip. */
        { static int _ah_init = 0, _ah_on = 0, _ah_in = 0;
          static unsigned long long _ah_hold = 0ull, _ah_max = 400ull, _ah_flip = 0ull, _ah_t0 = 0ull;
          static unsigned _ah_n = 0;
          if (!_ah_init) { _ah_init = 1;
              const char* e = getenv("PS3_AUDIO_FLIP_HOLD");
              if (e && *e) _ah_hold = strtoull(e, NULL, 10);
              e = getenv("PS3_AUDIO_FLIP_MAX");
              if (e && *e) _ah_max = strtoull(e, NULL, 10);
              if (_ah_max < 1ull) _ah_max = 1ull;
              _ah_on = (_ah_hold > 0ull);
              if (_ah_on && _ah_n < 400u) { _ah_n++;
                  fprintf(stderr, "[cellAudio] [AHOLD] ligado: hold=%llu ms max=%llu ms\n", _ah_hold, _ah_max); } }
          if (_ah_on) {
              unsigned long long _fl = cellGcmLastFlipMs();
              unsigned long long _now = ps3_system_time_us() / 1000ull;
              int _hold = (_fl != 0ull && _now > _fl + _ah_hold);
              if (_hold && !_ah_in) {
                  if (_fl != _ah_flip) { _ah_in = 1; _ah_t0 = GetTickCount64(); }   /* episodio novo: houve flip desde o ultimo */
                  else _hold = 0; }   /* ja esperou o teto neste intervalo sem flip */
              if (_hold) {
                  unsigned long long _el = GetTickCount64() - _ah_t0;
                  if (_el < _ah_max) { Sleep(1); continue; }
                  _ah_in = 0; _ah_flip = _fl;   /* teto: volta a consumir ate' o proximo flip */
                  if (_ah_n < 400u) { _ah_n++;
                      fprintf(stderr, "[cellAudio] [AHOLD] esperou %llu ms sem flip (idade %llu ms; teto %llu ms)\n",
                              _el, _now - _fl, _ah_max); }
              } else if (_ah_in) {   /* o flip chegou durante a espera */
                  _ah_in = 0;
                  if (_ah_n < 400u) { _ah_n++;
                      fprintf(stderr, "[cellAudio] [AHOLD] esperou %llu ms ate' o flip (idade %llu ms)\n",
                              GetTickCount64() - _ah_t0, _now - _fl); } } } }

        blocks++;
        /* Mix and submit one block */
        audio_mix_one_block();
        /* AUDIO_PEAK=1: report the mixed block's peak amplitude periodically so
         * "is any port producing sound" is answerable (LBP Bink movie audio). */
        { static int _ap = -1; if (_ap < 0) _ap = getenv("AUDIO_PEAK") ? 1 : 0;
          if (_ap) { static unsigned _n = 0; const float pk = audio_mix_peak();
            if ((++_n % 200) == 0 || (pk > 0.001f && _n < 40))
                fprintf(stderr, "[audio-peak] block#%u peak=%.4f\n", _n, pk); } }
        audio_dump_mix();
        audio_backend_submit(s_mix_buffer, CELL_AUDIO_BLOCK_SAMPLES);
        /* AUDIO_RATE=1: blocks mixed vs real time, and frames dropped. */
        { static int on = -1; if (on < 0) on = getenv("AUDIO_RATE") ? 1 : 0;
          if (on) { static ULONGLONG t0; static unsigned n, z; static unsigned long long d0, u0;
            ULONGLONG now = GetTickCount64(); if (!t0) t0 = now; n++;
            { int nz = 0; for (u32 i = 0; i < CELL_AUDIO_BLOCK_SAMPLES * 2; i++) if (s_mix_buffer[i] != 0.0f) { nz = 1; break; }
              if (!nz) z++; }
            if (now - t0 >= 5000) {
                fprintf(stderr, "[audio-rate] %.1f blocks/s (real time 187.5), silent %.1f%%, dropped %.0f frames/s, underruns %llu, device buf %u, holes %u+%u%c",
                        n * 1000.0 / (now - t0), n ? 100.0 * z / n : 0.0, (g_audio_dropped - d0) * 1000.0 / (now - t0),
                        g_audio_underruns - u0,
                #if AUDIO_BACKEND_WASAPI
                        (unsigned)s_wasapi_buf_frames, g_audio_holes[0], g_audio_holes[1], 10);
#else
                        0u, g_audio_holes[0], g_audio_holes[1], 10);
#endif
                g_audio_holes[0] = g_audio_holes[1] = 0;
                n = z = 0; d0 = g_audio_dropped; u0 = g_audio_underruns; t0 = now; } } }

        /* Notify event queues */
        audio_notify_event_queues();
    }

    printf("[cellAudio] Mixing thread stopped\n");
    return 0;
}
#else
static void* audio_mix_thread_func(void* arg)
{
    (void)arg;
#ifdef __SWITCH__
    { extern void nx_prioridade_som(const char*); nx_prioridade_som("audio mix"); }
#endif
    printf("[cellAudio] Mixing thread started\n");

    /* One block per guest audio period on the monotonic clock, the device's
     * queue only guarding against the drift between its clock and ours
     * (audio_pace.h). A fixed sleep after each block left the rate to the
     * sleep's overshoot (197 blocks/s on Linux against the PS3's 187.5);
     * pacing on the queue alone turned the guest's events into pairs on a
     * device that pulls two blocks at once. */
    const uint64_t ns_per_second = 1000000000ull;
    struct timespec clock;
    clock_gettime(CLOCK_MONOTONIC, &clock);
    uint64_t now_ns = (uint64_t)clock.tv_sec * ns_per_second + (uint64_t)clock.tv_nsec;

    audio_pace_state pacer;
    audio_pace_init(&pacer, now_ns);

    unsigned long blocks = 0; float peak = 0.0f;
    while (s_mix_thread_running) {
        clock_gettime(CLOCK_MONOTONIC, &clock);
        now_ns = (uint64_t)clock.tv_sec * ns_per_second + (uint64_t)clock.tv_nsec;

        /* room() answers -1 while no device is open; the queue only guards the
         * drift of a device that is. */
        int has_device = audio_backend_room() >= 0;
        const u32 queued_blocks = has_device
            ? audio_backend_queued_samples() / CELL_AUDIO_BLOCK_SAMPLES : 0;

        /* [Switch] aparelho de som que nao consome ha' mais de 100 ms: o relogio do jogo segue pelo contador, como no PC. */
        { static uint64_t mudou; static u32 antes = ~0u; static int preso;
          if (!queued_blocks || queued_blocks != antes) { antes = queued_blocks; mudou = now_ns; preso = 0; }
          else if (now_ns - mudou > 100000000ull) { if (!preso++) { static int n; if (n++ < 5) fprintf(stderr, "[cellAudio] fila de som parada em %u blocos: relogio pelo contador\n", queued_blocks); } has_device = 0; } }
        const audio_pace_decision dec = audio_pace_decide(&pacer, now_ns, queued_blocks, has_device != 0);

        if (dec.action == AUDIO_PACE_ACTION_SLEEP) {
#if defined(__linux__)
            const struct timespec deadline = { (time_t)(dec.deadline_ns / ns_per_second),
                                               (long)(dec.deadline_ns % ns_per_second) };
            while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &deadline, NULL) == EINTR) {}
#else
            /* macOS has no clock_nanosleep and coalesces its timers, so this
             * sleeps the remaining time; the cadence is held by the deadline
             * arithmetic, not by the sleep's precision. */
            const struct timespec remain = { (time_t)(dec.sleep_ns / ns_per_second),
                                             (long)(dec.sleep_ns % ns_per_second) };
            nanosleep(&remain, NULL);
#endif
            continue;
        }
        if (dec.action == AUDIO_PACE_ACTION_SKIP) { SDL_Delay(1); continue; }   /* the queue is at HI */

#ifdef __SWITCH__
        while (s_mix_thread_running && nx_segura_bloco(now_ns)) { SDL_Delay(1); clock_gettime(CLOCK_MONOTONIC, &clock); now_ns = (uint64_t)clock.tv_sec * ns_per_second + (uint64_t)clock.tv_nsec; }
#endif
        audio_mix_one_block();
        audio_dump_mix();
        audio_backend_submit(s_mix_buffer, CELL_AUDIO_BLOCK_SAMPLES);
        audio_notify_event_queues();
        /* AUDIO_PEAK=1: the loudest sample of every second of mixed output (187.5 blocks of 256). */
        { static int pk_on = -1; if (pk_on < 0) pk_on = getenv("AUDIO_PEAK") ? 1 : 0;
          if (pk_on) {
              const float pk = audio_mix_peak(); if (pk > peak) peak = pk;
              if (++blocks % 188 == 0) { fprintf(stderr, "[audio-peak] %lu s: peak %.4f fila %u relogio %llu ms\n", blocks / 188, peak, queued_blocks, (unsigned long long)(now_ns / 1000000)); peak = 0.0f; }
          } }
    }

    printf("[cellAudio] Mixing thread stopped\n");
    return NULL;
}
#endif

static int audio_start_mix_thread(void)
{
    s_mix_thread_running = 1;

#ifdef _WIN32
    s_mix_thread = (HANDLE)_beginthreadex(NULL, 0, audio_mix_thread_func,
                                           NULL, 0, NULL);
    if (!s_mix_thread) {
        s_mix_thread_running = 0;
        return -1;
    }
#else
    if (pthread_create(&s_mix_thread, NULL, audio_mix_thread_func, NULL) != 0) {
        s_mix_thread_running = 0;
        return -1;
    }
    s_mix_thread_live = 1;
#endif
    return 0;
}

static void audio_stop_mix_thread(void)
{
    s_mix_thread_running = 0;
#ifdef _WIN32
    if (s_mix_thread) {
        WaitForSingleObject(s_mix_thread, 2000);
        CloseHandle(s_mix_thread);
        s_mix_thread = NULL;
    }
#else
    /* Same guard. Init leaves s_audio_initialized set even when the mixing
     * thread failed to start ("continuing silently" -- a title without audio
     * still runs), so Quit reaches here with s_mix_thread never assigned.
     * pthread_t has no null value to test, and joining an unset one, or
     * joining the same one twice, is undefined rather than an error the way
     * WaitForSingleObject on a null HANDLE is. */
    if (s_mix_thread_live) {
        pthread_join(s_mix_thread, NULL);
        s_mix_thread_live = 0;
    }
#endif
}

/* ---------------------------------------------------------------------------
 * API implementations
 * -----------------------------------------------------------------------*/

s32 cellAudioInit(void)
{
    /* PS3_NO_AUDIO=1: report that the audio library is unavailable. Middleware
     * that drives its mixer through SPU jobs will otherwise block the whole boot
     * waiting on work we cannot yet complete; failing here lets a title take its
     * silent path and keep going. Diagnostic first, workaround second. */
    if (getenv("PS3_NO_AUDIO")) {
        printf("[cellAudio] PS3_NO_AUDIO -- reporting audio unavailable\n");
        return (s32)CELL_AUDIO_ERROR_NOT_INIT;
    }
    printf("[cellAudio] Init()\n");

    if (s_audio_initialized)
        return CELL_AUDIO_ERROR_ALREADY_INIT;

    memset(s_ports, 0, sizeof(s_ports));
    memset(s_notify_queues, 0, sizeof(s_notify_queues));
    mutex_init(&s_audio_mutex);

    if (audio_backend_init() < 0) {
        printf("[cellAudio] WARNING: Audio backend init failed, continuing silently\n");
        /* Don't fail -- games should still run without audio */
    }


#ifdef _WIN32
    { LARGE_INTEGER f, c;
      QueryPerformanceFrequency(&f); QueryPerformanceCounter(&c);
      s_audio_start_us = (u64)(c.QuadPart / f.QuadPart) * 1000000ULL +
          (u64)(c.QuadPart % f.QuadPart) * 1000000ULL / (u64)f.QuadPart; }
#else
    { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
      s_audio_start_us = (u64)ts.tv_sec * 1000000ULL + (u64)ts.tv_nsec / 1000ULL; }
#endif
    if (audio_start_mix_thread() < 0) {
        printf("[cellAudio] WARNING: Could not start mixing thread\n");
    }

    s_audio_initialized = 1;
    return CELL_OK;
}

s32 cellAudioQuit(void)
{
    printf("[cellAudio] Quit()\n");

    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;

    audio_stop_mix_thread();
    audio_backend_shutdown();

    /* Port buffers live in the guest vm_base arena (bump-allocated, not host
     * malloc) -- just drop the references; never free() them. */
    for (int i = 0; i < CELL_AUDIO_PORT_MAX; i++) {
        s_ports[i].buffer = NULL;
        s_ports[i].in_use = 0;
        s_ports[i].running = 0;
    }

    mutex_destroy(&s_audio_mutex);
    s_audio_initialized = 0;
    return CELL_OK;
}

s32 cellAudioPortOpen(const CellAudioPortParam* param, u32* portNum)
{
    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;

    /* param / portNum are GUEST addresses; translate, and read the BE u64 param
     * fields via vm_read64 (a raw param->nChannel faults / is host-endian). */
    uint32_t param_ea   = (uint32_t)(uintptr_t)param;
    uint32_t portNum_ea = (uint32_t)(uintptr_t)portNum;
    if (!param_ea || !portNum_ea)
        return CELL_AUDIO_ERROR_PARAM;

    u64 nch  = vm_read64(param_ea + 0);   /* nChannel */
    u64 nblk = vm_read64(param_ea + 8);   /* nBlock   */
    printf("[cellAudio] PortOpen(nChannel=%llu, nBlock=%llu)\n",
           (unsigned long long)nch, (unsigned long long)nblk);

    if (nch != CELL_AUDIO_PORT_2CH && nch != CELL_AUDIO_PORT_8CH)
        return CELL_AUDIO_ERROR_PARAM;
    if (nblk != CELL_AUDIO_BLOCK_8 && nblk != CELL_AUDIO_BLOCK_16 && nblk != CELL_AUDIO_BLOCK_32)
        return CELL_AUDIO_ERROR_PARAM;

    mutex_lock(&s_audio_mutex);

    /* Find a free port slot */
    s32 found = -1;
    for (u32 i = 0; i < CELL_AUDIO_PORT_MAX; i++) {
        if (!s_ports[i].in_use) {
            found = (s32)i;
            break;
        }
    }

    if (found < 0) {
        mutex_unlock(&s_audio_mutex);
        return CELL_AUDIO_ERROR_PORT_FULL;
    }

    AudioPortSlot* port = &s_ports[found];
    port->in_use  = 1;
    port->running = 0;
    /* Store the decoded (host-endian) param values, not the raw BE guest bytes. */
    memset(&port->param, 0, sizeof(port->param));
    port->param.nChannel = nch;
    port->param.nBlock   = nblk;
    port->read_index  = 0;
    port->write_index = 0;

    /* Allocate the audio buffer in GUEST memory so portAddr/readIndexAddr are
     * real guest addresses (the game's mixer -- FMOD here -- writes PCM there
     * and validates them as 1 MB-aligned guest pointers; a host pointer trips
     * its "invalid parameter" check). Bump from a free main-memory window; the
     * host-side `buffer` is just the vm_base view of the same bytes. */
    u32 buf_samples = (u32)(nblk * CELL_AUDIO_BLOCK_SAMPLES * nch);
    port->buf_size = buf_samples * (u32)sizeof(float);

    /* Each port reuses its own two pages in the runtime-owned audio window. */
    _Static_assert(CELL_AUDIO_PORT_MAX * VM_AUDIO_PORT_SIZE <= VM_AUDIO_SIZE,
                   "Audio port storage exceeds its reserved VM window");
    u32 guest_buf = VM_AUDIO_BASE + (u32)found * VM_AUDIO_PORT_SIZE;
    u32 guest_ridx = guest_buf + 0x100000u;
    if (vm_commit(guest_buf, VM_AUDIO_PORT_SIZE) != CELL_OK) {
        port->in_use = 0;
        mutex_unlock(&s_audio_mutex);
        return CELL_AUDIO_ERROR_AUDIOSYSTEM;
    }

    port->buffer = (float*)(vm_base + guest_buf);     /* host view of guest buffer */
    memset(port->buffer, 0, port->buf_size);
    vm_write64(guest_ridx, 0);                        /* read index counter (u64, see below) */

    port->port_addr     = guest_buf;
    port->read_idx_addr = guest_ridx;

    vm_write32(portNum_ea, (u32)found);   /* guest out-param */

    mutex_unlock(&s_audio_mutex);
    return CELL_OK;
}

s32 cellAudioPortClose(u32 portNum)
{
    printf("[cellAudio] PortClose(port=%u)\n", portNum);

    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;

    if (portNum >= CELL_AUDIO_PORT_MAX)
        return CELL_AUDIO_ERROR_PORT_NOT_OPEN;

    mutex_lock(&s_audio_mutex);

    if (!s_ports[portNum].in_use) {
        mutex_unlock(&s_audio_mutex);
        return CELL_AUDIO_ERROR_PORT_NOT_OPEN;
    }

    /* buffer points INTO the guest vm_base arena (reserved per port in PortOpen),
     * not a host malloc -- do NOT free() it (that corrupts the host heap).
     * The guest window is reclaimed wholesale when vm_base is released. */
    s_ports[portNum].buffer = NULL;

    s_ports[portNum].in_use  = 0;
    s_ports[portNum].running = 0;

    mutex_unlock(&s_audio_mutex);
    return CELL_OK;
}

s32 cellAudioPortStart(u32 portNum)
{
    printf("[cellAudio] PortStart(port=%u)\n", portNum);

    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;

    if (portNum >= CELL_AUDIO_PORT_MAX || !s_ports[portNum].in_use)
        return CELL_AUDIO_ERROR_PORT_NOT_OPEN;

    if (s_ports[portNum].running)
        return CELL_AUDIO_ERROR_PORT_ALREADY_RUN;

    mutex_lock(&s_audio_mutex);
    s_ports[portNum].running = 1;
    mutex_unlock(&s_audio_mutex);

    return CELL_OK;
}

s32 cellAudioPortStop(u32 portNum)
{
    printf("[cellAudio] PortStop(port=%u)\n", portNum);

    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;

    if (portNum >= CELL_AUDIO_PORT_MAX || !s_ports[portNum].in_use)
        return CELL_AUDIO_ERROR_PORT_NOT_OPEN;

    if (!s_ports[portNum].running)
        return CELL_AUDIO_ERROR_PORT_NOT_RUN;

    mutex_lock(&s_audio_mutex);
    s_ports[portNum].running = 0;
    mutex_unlock(&s_audio_mutex);

    return CELL_OK;
}

/* ---------------------------------------------------------------------------
 * cellAudioAddData (NID 0xDAB029AA) -- o PRODUTOR do ring.
 *
 * O BLUS31004 importa esta função (ela é a única cellAudio sem nome no
 * EBOOT.imports.json -- o gen_imports não a resolvia porque o banco NID do
 * repo não a listava), e o CRI Atom a chama com um bloco de 256 frames por
 * evento de mix. Sem ela o stub dispatchava para um NID sem handler e caía no
 * fake CELL_OK do dispatcher: o ring ficava em zeros e o port inteiro ficava
 * mudo (peaks 0.0000) -- o elo final do áudio que faltava no port.
 *
 * O firmware escreve no bloco apontado por um cursor interno do porto e o
 * avança; o readIndex publicado ao guest é o do consumidor. O mixing thread
 * zera o bloco depois de consumir, então writer e reader navegam fases
 * distintas do anel (nBlock=8 dá a folga).
 *
 * O volume é float no PPU ABI (f1), então o dispatch precisa do contexto:
 * hle_cell_audio_add_data + cellAudio_register_ctx (chamada por
 * ppu_sysprx.cpp, junto aos outros ctx handlers). O caminho genérico do
 * gen_hle_nids entregaria lixo no volume (r6 não carrega f1).
 */
s32 cellAudioAddData(u32 portNum, const float* src, u32 samples, float volume)
{
    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;
    if (portNum >= CELL_AUDIO_PORT_MAX)
        return CELL_AUDIO_ERROR_PARAM;

    AudioPortSlot* port = &s_ports[portNum];
    if (!port->in_use || !port->buffer)
        return CELL_AUDIO_ERROR_PORT_NOT_OPEN;
    if (samples > CELL_AUDIO_BLOCK_SAMPLES) {
        /* O SDK fixa 256; logar se um título pedir mais que isso (1ªs vezes). */
        static int _bad = 0;
        if (_bad++ < 3)
            fprintf(stderr, "[cellAudio] AddData(port=%u) samples=%u > %u\n",
                    portNum, samples, (u32)CELL_AUDIO_BLOCK_SAMPLES);
        return CELL_AUDIO_ERROR_PARAM;
    }
    /* samples < 256 é aceito (dia 16): o shunt roda o mix loop do jogo com o
     * callback placeholder, que "retorna" 8 (o r3 de entrada, não um count
     * real). O PS3 real devolveria erro e o CRI ignora o retorno -- aceitar e
     * escrever só os frames pedidos mantém a cadeia viva até o mixer real do
     * jogo ser descoberto; os frames restantes do bloco ficam em zero (o
     * firmware real também zera o bloco consumido). */

    uint32_t src_ea = (uint32_t)(uintptr_t)src;
    if (!src_ea)
        return CELL_AUDIO_ERROR_PARAM;

    u32 nch    = (u32)port->param.nChannel;
    u32 nblock = (u32)port->param.nBlock;

    mutex_lock(&s_audio_mutex);

    u32 block_idx = (u32)(port->write_index % nblock);
    float* dst = port->buffer + (u64)block_idx * CELL_AUDIO_BLOCK_SAMPLES * nch;

    /* A fonte é EA guest com floats big-endian; port->buffer é a visão host
     * da mesma arena (vm_base view, como no PortOpen), então converto direto
     * do EA sem vm_read32 por palavra. O ring PERMANECE big-endian: o mixing
     * lê com ld_be_f32, então cada sample volta ao formato BE na gravação
     * (host float puro aqui reproduz o bug LBP: denormal noise -> clip). */
    /* FIX dia 44c: peak do bloco convertido -- o "silent %" dos dias 42/43
     * media denormal como conteudo (o dump audio44.wav_* provou mix VAZIO:
     * peak 0.0000 em 15 janelas de 20 s). O peak AQUI decide se o silencio
     * vem da FONTE (dados BE do jogo, ex.: mixer do client CRI no-op) ou do
     * caminho de mix do HLE. */
    float addpk = 0.0f;
    {
        const u8* gs = vm_base + src_ea;
        u32 total = samples * nch;
        for (u32 i = 0; i < total; i++) {
            float v = ld_be_f32((const float*)(gs + 4u * i)) * volume;
            st_be_f32(&dst[i], v);
            float a = v < 0 ? -v : v;
            if (a > addpk) addpk = a;
        }
    }

    port->write_index++;

    mutex_unlock(&s_audio_mutex);

    /* Diagnóstico do elo: a 1ª chamada e depois ~1/s (188 blocos ~= 1 s),
     * com a fase writer×reader pra decidir adiantado/atrasado no anel. */
    {
        static unsigned _n = 0;
        _n++;
        if (_n == 1 || (_n % 188u) == 0)
            fprintf(stderr, "[cellAudio] AddData(port=%u) blk=%u widx=%llu ridx=%llu vol=%.2f peak=%.4f\n",
                    portNum, block_idx,
                    (unsigned long long)port->write_index,
                    (unsigned long long)port->read_index, volume, addpk);
    }

    return CELL_OK;
}

/* Handler ctx-aware: r3=portNum r4=src r5=samples e o volume em f1. */
static void hle_cell_audio_add_data(ppu_context* ctx)
{
    ctx->gpr[3] = (u64)(s64)cellAudioAddData((u32)ctx->gpr[3],
                    (const float*)(uintptr_t)ctx->gpr[4],
                    (u32)ctx->gpr[5], (float)ctx->fpr[1]);
}

void cellAudio_register_ctx(void)
{
    extern void ps3_hle_register_ctx(uint32_t nid, const char* name,
                                     void (*fn)(ppu_context*));
    ps3_hle_register_ctx(0xDAB029AAu, "cellAudioAddData", hle_cell_audio_add_data);
}

/* DIA 75w1: o SHUNT do dia 16 saiu daqui. 0x1031BF4 não é um singleton, é uma tabela de
 * vtables: o mix gravava em 01033C34..01033D33 por cima das vtables dos efeitos e o jogo caía
 * em chamada de virtual puro no começo da luta. PS3_AUDIO_SHUNT não tem mais efeito. */

static void hle_cell_audio_port_start(ppu_context* ctx)
{
    ctx->gpr[3] = (u64)(s64)cellAudioPortStart((u32)ctx->gpr[3]);
}

void cellAudio_register_shunt(void)
{
    extern void ps3_hle_register_ctx(uint32_t nid, const char* name,
                                     void (*fn)(ppu_context*));
    ps3_hle_register_ctx(0x89BE28F2u, "cellAudioPortStart", hle_cell_audio_port_start);
}

s32 cellAudioGetPortBlockTag(u32 portNum, u64 blockNo, u64* tag)
{
    uint32_t tag_ea = (uint32_t)(uintptr_t)tag;
    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;
    if (portNum >= CELL_AUDIO_PORT_MAX)
        return CELL_AUDIO_ERROR_PARAM;
    if (!s_ports[portNum].in_use)
        return CELL_AUDIO_ERROR_PORT_NOT_OPEN;
    if (!tag_ea)
        return CELL_AUDIO_ERROR_PARAM;

    mutex_lock(&s_audio_mutex);
    AudioPortSlot* port = &s_ports[portNum];
    u64 nblk = port->param.nBlock ? port->param.nBlock : 1;
    if (blockNo >= nblk) {
        mutex_unlock(&s_audio_mutex);
        return CELL_AUDIO_ERROR_PARAM;
    }
    u64 t = port->read_index + blockNo - (port->read_index % nblk);
    if (blockNo < port->read_index % nblk) t += nblk;
    mutex_unlock(&s_audio_mutex);

    vm_write64(tag_ea, t);
    return CELL_OK;
}

s32 cellAudioGetPortTimestamp(u32 portNum, u64 tag, u64* stamp)
{
    uint32_t stamp_ea = (uint32_t)(uintptr_t)stamp;
    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;
    if (portNum >= CELL_AUDIO_PORT_MAX)
        return CELL_AUDIO_ERROR_PARAM;
    if (!s_ports[portNum].in_use)
        return CELL_AUDIO_ERROR_PORT_NOT_OPEN;
    if (!stamp_ea)
        return CELL_AUDIO_ERROR_PARAM;

    mutex_lock(&s_audio_mutex);
    u64 global_counter = s_ports[portNum].read_index;
    mutex_unlock(&s_audio_mutex);
    if (tag > global_counter)
        return CELL_AUDIO_ERROR_TAG_NOT_FOUND;

    u64 t = s_audio_start_us + tag * 256000000ULL / 48000ULL;
    vm_write64(stamp_ea, t);
    return CELL_OK;
}

/* cellAudioCreateNotifyEventQueue(sys_event_queue_t* id, u64* key)
 *
 * Creates the queue the game will block on for audio-period events, and
 * registers it for notification in one step -- the game never calls
 * SetNotifyEventQueue for this one.
 *
 * This was missing entirely. YDKJ imports it, got the unimplemented-NID path,
 * and then blocked on an id nothing had created: sys_event_queue_receive
 * answered CELL_ESRCH every time and the title logged 1.7 MILLION
 * "ERROR - LIBAUDIO DROPOUT" lines in a 60 s run.
 *
 * Both params are GUEST addresses and both are big-endian out-values; the id
 * is 32-bit and the key 64-bit, so they cannot be written with a plain store. */
s32 cellAudioCreateNotifyEventQueue(u32* id, u64* key)
{
    uint32_t id_ea  = (uint32_t)(uintptr_t)id;
    uint32_t key_ea = (uint32_t)(uintptr_t)key;

    printf("[cellAudio] CreateNotifyEventQueue(id_ea=0x%08X key_ea=0x%08X)\n",
           id_ea, key_ea);

    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;
    if (!id_ea || !key_ea)
        return CELL_AUDIO_ERROR_PARAM;

    /* A distinct key per queue: the notify path resolves queues BY KEY, and the
     * game creates its other queues with key 0, so reusing 0 here would make
     * find_queue_by_key ambiguous and post audio events to whichever matched. */
    static uint64_t s_next_key = 0x8000000000000001ull;
    uint64_t k = s_next_key++;

    uint32_t qid = sys_event_queue_create_direct(k, 8);
    if (!qid)
        return CELL_AUDIO_ERROR_EVENT_QUEUE;

    mutex_lock(&s_audio_mutex);
    int slot = -1;
    for (int i = 0; i < CELL_AUDIO_MAX_NOTIFY_EVENT_QUEUES; i++) {
        if (!s_notify_queues[i].in_use) { slot = i; break; }
    }
    if (slot < 0) { mutex_unlock(&s_audio_mutex); return CELL_AUDIO_ERROR_PARAM; }
    s_notify_queues[slot].in_use = 1;
    s_notify_queues[slot].key    = k;
    mutex_unlock(&s_audio_mutex);

    vm_write32(id_ea, qid);
    vm_write64(key_ea, k);
    printf("[cellAudio] CreateNotifyEventQueue -> id=%u key=0x%llX\n",
           qid, (unsigned long long)k);
    return CELL_OK;
}

s32 cellAudioSetNotifyEventQueue(u64 key)
{
    printf("[cellAudio] SetNotifyEventQueue(key=0x%llX)\n",
           (unsigned long long)key);

    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;

    mutex_lock(&s_audio_mutex);

    for (int i = 0; i < CELL_AUDIO_MAX_NOTIFY_EVENT_QUEUES; i++) {
        if (!s_notify_queues[i].in_use) {
            s_notify_queues[i].in_use = 1;
            s_notify_queues[i].key = key;
            mutex_unlock(&s_audio_mutex);
            return CELL_OK;
        }
    }

    mutex_unlock(&s_audio_mutex);
    return CELL_AUDIO_ERROR_PARAM; /* no free slots */
}

s32 cellAudioRemoveNotifyEventQueue(u64 key)
{
    printf("[cellAudio] RemoveNotifyEventQueue(key=0x%llX)\n",
           (unsigned long long)key);

    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;

    mutex_lock(&s_audio_mutex);

    for (int i = 0; i < CELL_AUDIO_MAX_NOTIFY_EVENT_QUEUES; i++) {
        if (s_notify_queues[i].in_use && s_notify_queues[i].key == key) {
            s_notify_queues[i].in_use = 0;
            mutex_unlock(&s_audio_mutex);
            return CELL_OK;
        }
    }

    mutex_unlock(&s_audio_mutex);
    return CELL_AUDIO_ERROR_PARAM;
}

s32 cellAudioGetPortConfig(u32 portNum, CellAudioPortConfig* config)
{
    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;

    if (portNum >= CELL_AUDIO_PORT_MAX || !s_ports[portNum].in_use)
        return CELL_AUDIO_ERROR_PORT_NOT_OPEN;

    if (!config)
        return CELL_AUDIO_ERROR_PARAM;

    /* `config` is a GUEST address; write the BE struct field-by-field at its
     * guest offsets (8-byte aligned u64s). */
    uint32_t cfg = (uint32_t)(uintptr_t)config;
    if (!cfg)
        return CELL_AUDIO_ERROR_PARAM;

    mutex_lock(&s_audio_mutex);
    AudioPortSlot* port = &s_ports[portNum];

    /* CellAudioPortConfig (cell/audio.h). sys_addr_t is uintptr_t, which on the
     * 32-bit PPU ABI is FOUR bytes -- not eight. Writing the two sys_addr_t
     * fields as u64 shifted every field past it and left the game reading the
     * high (zero) half of readIndexAddr as its pointer:
     *   sys_addr_t readIndexAddr;  u32 @  0
     *   uint32_t   status;         u32 @  4
     *   uint64_t   nChannel;       u64 @  8
     *   uint64_t   nBlock;         u64 @ 16
     *   uint32_t   portSize;       u32 @ 24
     *   sys_addr_t portAddr;       u32 @ 28      -> 32 bytes */
    vm_write32(cfg +  0, (u32)port->read_idx_addr);                          /* readIndexAddr */
    vm_write32(cfg +  4, port->running ? CELL_AUDIO_STATUS_RUN
                                       : CELL_AUDIO_STATUS_READY);           /* status */
    vm_write64(cfg +  8, port->param.nChannel);                             /* nChannel */
    vm_write64(cfg + 16, port->param.nBlock);                               /* nBlock */
    vm_write32(cfg + 24, port->buf_size);                                   /* portSize */
    vm_write32(cfg + 28, (u32)port->port_addr);                             /* portAddr */

    { static int _n = 0; if (PS3_LOG_FIRST(_n, 24))
        fprintf(stderr, "[cellAudio] GetPortConfig(port=%u) status=%s bufEA=0x%08X ridxEA=0x%08X\n",
                portNum, port->running ? "RUN" : "READY",
                (u32)port->port_addr, (u32)port->read_idx_addr); }

    mutex_unlock(&s_audio_mutex);
    return CELL_OK;
}

s32 cellAudioPortGetStatus(u32 portNum, u32* status)
{
    if (!s_audio_initialized)
        return CELL_AUDIO_ERROR_NOT_INIT;

    if (portNum >= CELL_AUDIO_PORT_MAX || !status)
        return CELL_AUDIO_ERROR_PARAM;

    if (!s_ports[portNum].in_use) {
        vm_write32((u32)(uintptr_t)status, CELL_AUDIO_STATUS_CLOSE);
    } else if (s_ports[portNum].running) {
        vm_write32((u32)(uintptr_t)status, CELL_AUDIO_STATUS_RUN);
    } else {
        vm_write32((u32)(uintptr_t)status, CELL_AUDIO_STATUS_READY);
    }

    return CELL_OK;
}

s32 cellAudioSetPersonalDevice(s32 iPersonalStream, s32 iDevice)
{
    (void)iPersonalStream;
    (void)iDevice;
    printf("[cellAudio] SetPersonalDevice(stream=%d, device=%d) - stub\n",
           iPersonalStream, iDevice);
    return CELL_OK;
}

s32 cellAudioUnsetPersonalDevice(s32 iPersonalStream)
{
    (void)iPersonalStream;
    printf("[cellAudio] UnsetPersonalDevice(stream=%d) - stub\n", iPersonalStream);
    return CELL_OK;
}
