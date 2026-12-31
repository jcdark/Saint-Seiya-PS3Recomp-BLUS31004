/* Videos do jogo (CRI .usm, MPEG-1): troca do miolo do decodificador da SPU pelo ffmpeg do Switch.
 * O protocolo do jogo fica inteiro: as tres tarefas continuam pegando as fatias e avisando o fim. A primeira que chega
 * em cada imagem decodifica tudo, direto na memoria do jogo; as outras so' passam. Se falhar, a imagem vai pelo caminho antigo.
 * NX_FILME=0 desliga. Chamado por spu_func_00018CC4 (ferramentas/remendo_filme_v1.py). */
#include <switch.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <libavcodec/avcodec.h>
#include <libavutil/cpu.h>
extern uint8_t* vm_base; extern const AVCodec ff_mpeg1video_decoder;
static Mutex s_m; static AVCodecContext* s_c; static AVPacket* s_p; static AVFrame* s_f; static int s_liga = -1;
static u8* s_plano[3]; static int s_passo[3]; static u8 *s_b; static u32 s_cap;
static u32 s_n, s_falha; static u64 s_tk;
static u32 be(const u8* p) { return (u32)p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3]; }
static void nada(void* o, uint8_t* d) {}
static int pega(AVCodecContext* c, AVFrame* f, int fl)
{
    if (f->width > s_passo[0]) return AVERROR(EINVAL);
    f->buf[0] = av_buffer_create(s_plano[0], (size_t)s_passo[0] * f->height, nada, NULL, 0); if (!f->buf[0]) return AVERROR(ENOMEM);
    for (int i = 0; i < 3; i++) { f->data[i] = s_plano[i]; f->linesize[i] = s_passo[i]; }
    f->extended_data = f->data; return 0;
}
static int abre(void)
{
    if (s_c) return 1;
    s_c = avcodec_alloc_context3(&ff_mpeg1video_decoder); s_p = av_packet_alloc(); s_f = av_frame_alloc(); if (!s_c || !s_p || !s_f) return 0;
    { const char* e = getenv("NX_FILME_CPU"); if (e) av_force_cpu_flags((int)strtol(e, NULL, 0)); e = getenv("NX_FILME_IDCT"); if (e) s_c->idct_algo = atoi(e); }
    s_c->get_buffer2 = pega; s_c->thread_count = 1; s_c->flags |= AV_CODEC_FLAG_UNALIGNED;
    const int r = avcodec_open2(s_c, &ff_mpeg1video_decoder, NULL); fprintf(stderr, "[filme] ffmpeg aberto: %d\n", r); return r >= 0;
}
/* tira do bloco da imagem o cabecalho e as fatias, na ordem do MPEG */
static int monta(const u8* job, u32 pic)
{
    const u8* e = vm_base + pic + 640; const u32 p0 = be(e + 4), t0 = be(e + 8), p1 = be(e + 12), t1 = be(e + 16); u32 n = 0;
    if (p0 < 0x10000 || !t0 || t0 > 0x200000 || t1 > 0x200000) return 0;
    if (s_cap < t0 + t1 + 1024) { free(s_b); s_cap = t0 + t1 + 65536; s_b = malloc(s_cap); if (!s_b) { s_cap = 0; return 0; } }
    const u8* v = vm_base + p0; u32 k; for (k = 8; k < 200; k++) if (be(v - k) == 0x100) break;      /* cabecalho da imagem, logo antes da 1a fatia */
    if (k == 200) return -1;
    const u8* s = vm_base + pic + 19840; if (be(s) != 0x1B3) return -2;                /* cabecalho da sequencia, com as matrizes: so' nas imagens I */
    if ((v[5 - (int)k] >> 3 & 7) == 1) { u32 q = 12; if (s[11] >> 1 & 1) q += 64; if (s[q - 1] & 1) q += 64; memcpy(s_b, s, q);
        static const u8 marca[13] = "\0\0\1\xB2\0TMPGEXS";       /* gravador dos 8 videos do jogo: sem esta marca o ffmpeg erra a escala do brilho (DC) */
        memcpy(s_b + q, marca, 12); s_b[q + 12] = 0; n = q + 13; }
    memcpy(s_b + n, v - k, k); n += k; const u32 i0 = n; memcpy(s_b + n, v, t0); n += t0; if (t1 && p1 > 0x10000) { memcpy(s_b + n, vm_base + p1, t1); n += t1; }
    for (u32 i = i0; i + 3 < n; i++) if (!s_b[i] && !s_b[i + 1] && s_b[i + 2] == 1 && (!s_b[i + 3] || s_b[i + 3] > 0xAF)) { n = i; break; }   /* o pedaco pode trazer a imagem seguinte */
    memset(s_b + n, 0, 64); return (int)n;
}
static int decodifica(const u8* job)
{
    const u32 pic = be(job + 4); const u8* o = job + 40; const u32 st = be(o + 12);
    if (!abre()) return 0;
    const int n = monta(job, pic); if (n <= 0) { fprintf(stderr, "[filme] imagem %u sem cabecalho (%d)\n", s_n, n); return 0; }
    s_plano[1] = vm_base + be(o); s_plano[2] = vm_base + be(o + 4); s_plano[0] = vm_base + be(o + 8); s_passo[0] = st & 0xFFFF; s_passo[1] = s_passo[2] = st >> 16;
    if (s_passo[0] < 64 || s_passo[1] * 2 != s_passo[0]) return 0;
    s_p->data = s_b; s_p->size = n; int r = avcodec_send_packet(s_c, s_p); s_p->data = NULL; s_p->size = 0;
    while (avcodec_receive_frame(s_c, s_f) >= 0) av_frame_unref(s_f);
    if (r < 0) fprintf(stderr, "[filme] erro %d na imagem %u\n", r, s_n);
    return r >= 0;
}
/* 1 = esta fatia ja' esta' pronta. LS 0x26F00 = pacote da tarefa; LS 0x2E4B0 = numero da fatia */
int nx_filme(const u8* ls)
{
    if (s_liga < 0) { const char* e = getenv("NX_FILME"); s_liga = !(e && *e == '0'); }
    if (!s_liga) return 0;
    const u8* job = ls + 0x26F00; if (be(job) != 2) return 0;
    const u32 fat = be(ls + 0x2E4B0); const u32 chave = be(vm_base + be(job + 4) + 644) ^ be(job + 48) << 1; int ok = 0;
    static u32 pronta; static int res; static CondVar cv;       /* chave: onde comeca a imagem e para onde ela vai */
    mutexLock(&s_m);
    if (fat == 0) {     /* a fatia 0 so' uma tarefa pega: ela faz a imagem toda */
        const u64 t = armGetSystemTick(); res = decodifica(job); s_tk += armGetSystemTick() - t; s_n++; if (!res) s_falha++;
        pronta = chave; ok = res; condvarWakeAll(&cv);
        if (!(s_n % 150)) { fprintf(stderr, "[filme] %u imagens, %u pelo caminho antigo, %.2f ms por imagem\n", s_n, s_falha, armTicksToNs(s_tk) / 1e6 / 150); s_tk = 0; }
    } else {
        int v = 0; while (pronta != chave && v++ < 20) condvarWaitTimeout(&cv, &s_m, 100000000ull);
        ok = pronta == chave && res;
    }
    mutexUnlock(&s_m); return ok;
}
