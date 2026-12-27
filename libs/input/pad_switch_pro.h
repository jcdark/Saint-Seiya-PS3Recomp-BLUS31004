/* [75x26] Switch Pro (057E:2009) lido direto pelo HID, para quando ele nao aparece como XInput. Uma linha de execucao procura e le;
 * o jogo so' consulta s_pro. Ele so' ocupa uma porta se o mesmo toque nao chegar tambem por XInput (Steam, BetterJoy e outros
 * emuladores repetem o controle), para um controle nao virar dois.
 * shortcut: um Switch Pro por vez e sem vibracao; sticks sem a calibracao de fabrica; ampliar se aparecer um segundo. */
#include <stdint.h>

/* 0-15 botoes do PS3, 16-23 lx, 24-31 ly, 32-39 rx, 40-47 ry, 48 = ligado */
static uint64_t pad_pro_junta(unsigned b, int lx, int ly, int rx, int ry)
{
    return (uint64_t)(b & 0xFFFF) | (uint64_t)lx << 16 | (uint64_t)ly << 24 | (uint64_t)rx << 32 | (uint64_t)ry << 40 | 1ull << 48;
}
static int pad_pro_eixo(int v, int sentido)                 /* 12 bits, centro 2048 -> 0..255, centro 128 */
{
    int d = (v - 2048) * sentido;
    if (d > -300 && d < 300) return 128;
    d = 128 + (d > 0 ? d - 300 : d + 300) * 127 / 1100;
    return d < 0 ? 0 : d > 255 ? 255 : d;
}
/* Relatorio 0x30 (completo) ou 0x3F (simples, Bluetooth). Botoes pela posicao: B embaixo = X do PS3. 0 = nao e' de entrada. */
static uint64_t pad_pro_le(const uint8_t* r, unsigned n)
{
    unsigned b = 0;
    if (n >= 12 && r[0] == 0x30) {
        static const uint16_t D[8] = { CELL_PAD_CTRL_SQUARE, CELL_PAD_CTRL_TRIANGLE, CELL_PAD_CTRL_CROSS, CELL_PAD_CTRL_CIRCLE, 0, 0, CELL_PAD_CTRL_R1, CELL_PAD_CTRL_R2 };
        static const uint16_t M[8] = { CELL_PAD_CTRL_SELECT, CELL_PAD_CTRL_START, CELL_PAD_CTRL_R3, CELL_PAD_CTRL_L3, 0, 0, 0, 0 };
        static const uint16_t E[8] = { CELL_PAD_CTRL_DOWN, CELL_PAD_CTRL_UP, CELL_PAD_CTRL_RIGHT, CELL_PAD_CTRL_LEFT, 0, 0, CELL_PAD_CTRL_L1, CELL_PAD_CTRL_L2 };
        for (int i = 0; i < 8; i++) b |= (r[3] >> i & 1 ? D[i] : 0) | (r[4] >> i & 1 ? M[i] : 0) | (r[5] >> i & 1 ? E[i] : 0);
        return pad_pro_junta(b, pad_pro_eixo(r[6] | (r[7] & 15) << 8, 1), pad_pro_eixo(r[7] >> 4 | r[8] << 4, -1),
                                pad_pro_eixo(r[9] | (r[10] & 15) << 8, 1), pad_pro_eixo(r[10] >> 4 | r[11] << 4, -1));
    }
    if (n >= 12 && r[0] == 0x3F) {
        static const uint16_t D[8] = { CELL_PAD_CTRL_CROSS, CELL_PAD_CTRL_CIRCLE, CELL_PAD_CTRL_SQUARE, CELL_PAD_CTRL_TRIANGLE, CELL_PAD_CTRL_L1, CELL_PAD_CTRL_R1, CELL_PAD_CTRL_L2, CELL_PAD_CTRL_R2 };
        static const uint16_t M[8] = { CELL_PAD_CTRL_SELECT, CELL_PAD_CTRL_START, CELL_PAD_CTRL_L3, CELL_PAD_CTRL_R3, 0, 0, 0, 0 };
        for (int i = 0; i < 8; i++) b |= (r[1] >> i & 1 ? D[i] : 0) | (r[2] >> i & 1 ? M[i] : 0);
        const int h = r[3];                                 /* 0 = cima, 2 = direita... 8 = solto */
        if (h == 7 || h <= 1) b |= CELL_PAD_CTRL_UP;
        if (h >= 1 && h <= 3) b |= CELL_PAD_CTRL_RIGHT;
        if (h >= 3 && h <= 5) b |= CELL_PAD_CTRL_DOWN;
        if (h >= 5 && h <= 7) b |= CELL_PAD_CTRL_LEFT;
        return pad_pro_junta(b, pad_pro_eixo((r[4] | r[5] << 8) >> 4, 1), pad_pro_eixo((r[6] | r[7] << 8) >> 4, 1),
                                pad_pro_eixo((r[8] | r[9] << 8) >> 4, 1), pad_pro_eixo((r[10] | r[11] << 8) >> 4, 1));
    }
    return 0;
}
/* 1 = o Pro ocupa uma porta. xi = algum botao apertado em XInput; tem_xi = ha' controle XInput. */
static int pad_pro_aceita(uint64_t pro, int xi, int tem_xi, unsigned long long agora)
{
    static int meu;
    static unsigned long long desde;
    if (!pro) { meu = 0; desde = 0; return 0; }
    if (meu) return 1;
    if (!tem_xi) return meu = 1;
    if (xi || !(pro & 0xFFFF)) { desde = 0; return 0; }
    if (!desde) { desde = agora ? agora : 1; return 0; }
    return meu = agora - desde >= 100;                      /* o emulador repetiria o toque bem antes disso */
}

#ifndef PAD_PRO_TESTE
#include <hidsdi.h>
#include <setupapi.h>
#pragma comment(lib, "hid.lib")
#pragma comment(lib, "setupapi.lib")
static volatile LONG64 s_pro;

static HANDLE pad_pro_abre(unsigned* sai)
{
    GUID g;
    HANDLE h = INVALID_HANDLE_VALUE;
    HidD_GetHidGuid(&g);
    HDEVINFO l = SetupDiGetClassDevsW(&g, NULL, NULL, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE);
    if (l == INVALID_HANDLE_VALUE) return h;
    SP_DEVICE_INTERFACE_DATA d = { sizeof d };
    for (DWORD i = 0; h == INVALID_HANDLE_VALUE && SetupDiEnumDeviceInterfaces(l, NULL, &g, i, &d); i++) {
        union { SP_DEVICE_INTERFACE_DETAIL_DATA_W d; WCHAR b[600]; } c;
        c.d.cbSize = sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_W);
        if (!SetupDiGetDeviceInterfaceDetailW(l, &d, &c.d, sizeof c, NULL, NULL)) continue;
        HANDLE x = CreateFileW(c.d.DevicePath, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, NULL);
        if (x == INVALID_HANDLE_VALUE) continue;
        HIDD_ATTRIBUTES a = { sizeof a };
        PHIDP_PREPARSED_DATA p;
        HIDP_CAPS k;
        if (HidD_GetAttributes(x, &a) && a.VendorID == 0x057E && a.ProductID == 0x2009 && HidD_GetPreparsedData(x, &p)) {
            if (HidP_GetCaps(p, &k) == HIDP_STATUS_SUCCESS && k.InputReportByteLength >= 12) { h = x; *sai = k.OutputReportByteLength; }
            HidD_FreePreparsedData(p);
        }
        if (h != x) CloseHandle(x);
    }
    SetupDiDestroyDeviceInfoList(l);
    return h;
}
/* Le ou escreve com prazo. -1 = o controle saiu; 0 = prazo esgotado. */
static int pad_pro_io(HANDLE h, HANDLE ev, uint8_t* b, unsigned n, int escreve, DWORD ms)
{
    OVERLAPPED o = { 0 };
    DWORD q = 0;
    o.hEvent = ev;
    if (!(escreve ? WriteFile(h, b, n, NULL, &o) : ReadFile(h, b, n, NULL, &o)) && GetLastError() != ERROR_IO_PENDING) return -1;
    if (WaitForSingleObject(ev, ms) != WAIT_OBJECT_0) {
        CancelIoEx(h, &o);
        if (!GetOverlappedResult(h, &o, &q, TRUE)) return GetLastError() == ERROR_OPERATION_ABORTED ? 0 : -1;
        return (int)q;
    }
    return GetOverlappedResult(h, &o, &q, TRUE) ? (int)q : -1;
}
static DWORD WINAPI pad_pro_linha(LPVOID nada)
{
    /* No cabo ele fica mudo ate' receber isto: aperto de mao, so' USB, e relatorio completo. */
    static const uint8_t ACORDA[3][12] = { { 0x80, 2 }, { 0x80, 4 }, { 1, 0, 0, 1, 0x40, 0x40, 0, 1, 0x40, 0x40, 3, 0x30 } };
    HANDLE ev = CreateEventW(NULL, FALSE, FALSE, NULL);
    (void)nada;
    for (;;) {
        unsigned sai = 0;
        HANDLE h = pad_pro_abre(&sai);
        if (h == INVALID_HANDLE_VALUE) { Sleep(2000); continue; }
        fprintf(stderr, "[cellPad] Switch Pro encontrado (%s)\n", sai == 64 ? "cabo" : "Bluetooth");
        for (int falou = 0;;) {
            uint8_t b[512];
            const int n = pad_pro_io(h, ev, b, sizeof b, 0, 500);
            if (n < 0) break;
            const uint64_t e = pad_pro_le(b, (unsigned)n);
            if (e) { falou = 1; InterlockedExchange64(&s_pro, (LONG64)e); }
            else if (!n && !falou && sai == 64)
                for (int i = 0; i < 3; i++) { uint8_t c[64] = { 0 }; memcpy(c, ACORDA[i], 12); if (pad_pro_io(h, ev, c, 64, 1, 200) < 0) break; }
        }
        CloseHandle(h);
        InterlockedExchange64(&s_pro, 0);
        fprintf(stderr, "[cellPad] Switch Pro saiu\n");
        Sleep(500);
    }
}
#endif
