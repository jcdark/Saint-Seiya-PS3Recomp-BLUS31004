/* [75x40] Imagens da tela de escolha de cenario do Versus: 0 = fundo (DXT1 1280x720), 1 = camada com a grade (RGBA 1280x720, alfa).
 * O jogo pede cada uma por um valor marcado na mascara de cor (rsx_commands.c); d3d12_clear grava o pedido na ordem dos desenhos.
 * Os ponteiros e a versao vem de ppu_recomp_001.cpp. Incluido depois de comp38_*. */
const unsigned char* volatile g_port_cena_fundo = 0;
const unsigned char* volatile g_port_cena_camada = 0;
volatile unsigned g_port_cena_ver = 0;
static struct { ID3D12Resource *tex, *env; ID3D12DescriptorHeap* heap; u8* mapa; unsigned ver; int estado; } s_cena[2];     /* estado: 1 pronto, -1 falhou */

static int cena_cria(int k)
{
    const u32 total = k ? 1280u * 720u * 4u : 2560u * 180u;
    D3D12_HEAP_PROPERTIES hp = {0};
    D3D12_RESOURCE_DESC rd = {0};
    D3D12_DESCRIPTOR_HEAP_DESC hd = {0};
    D3D12_CPU_DESCRIPTOR_HANDLE ch;
    if (s_cena[k].estado) return s_cena[k].estado > 0;
    s_cena[k].estado = -1;
    if (!comp38_init()) goto fim;
    hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV; hd.NumDescriptors = 1; hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
    hp.Type = D3D12_HEAP_TYPE_DEFAULT;
    rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
    rd.Width = 1280; rd.Height = 720; rd.DepthOrArraySize = 1; rd.MipLevels = 1; rd.SampleDesc.Count = 1;
    rd.Format = k ? DXGI_FORMAT_R8G8B8A8_UNORM : DXGI_FORMAT_BC1_UNORM;
    if (FAILED(s_d3d.device->lpVtbl->CreateDescriptorHeap(s_d3d.device, &hd, &IID_ID3D12DescriptorHeap, (void**)&s_cena[k].heap)) ||
        FAILED(s_d3d.device->lpVtbl->CreateCommittedResource(s_d3d.device, &hp, D3D12_HEAP_FLAG_NONE, &rd,
               D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE, NULL, &IID_ID3D12Resource, (void**)&s_cena[k].tex)))
        goto fim;
    memset(&rd, 0, sizeof rd);
    hp.Type = D3D12_HEAP_TYPE_UPLOAD;
    rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
    rd.Width = total; rd.Height = 1; rd.DepthOrArraySize = 1; rd.MipLevels = 1; rd.SampleDesc.Count = 1;
    rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    if (FAILED(s_d3d.device->lpVtbl->CreateCommittedResource(s_d3d.device, &hp, D3D12_HEAP_FLAG_NONE, &rd,
               D3D12_RESOURCE_STATE_GENERIC_READ, NULL, &IID_ID3D12Resource, (void**)&s_cena[k].env)) ||
        FAILED(s_cena[k].env->lpVtbl->Map(s_cena[k].env, 0, NULL, (void**)&s_cena[k].mapa)))
        goto fim;
    s_cena[k].heap->lpVtbl->GetCPUDescriptorHandleForHeapStart(s_cena[k].heap, &ch);
    s_d3d.device->lpVtbl->CreateShaderResourceView(s_d3d.device, s_cena[k].tex, NULL, ch);
    s_cena[k].estado = 1;
fim:
    fprintf(stderr, "[CENARIO] imagem %d no motor: %s%c", k, s_cena[k].estado > 0 ? "pronta" : "FALHOU", 10);
    return s_cena[k].estado > 0;
}

/* Desenha em tela cheia no alvo rh. 1 = desenhou: quem chama religa a assinatura, os heaps e o alvo do jogo.
 * O buffer de envio pode ser reescrito aqui: render_frame comeca esperando a GPU terminar o quadro anterior. */
static int cena_desenha(int k, D3D12_CPU_DESCRIPTOR_HANDLE rh, u32 vw, u32 vh)   /* [75x41] vw x vh = o alvo inteiro */
{
    ID3D12GraphicsCommandList* cl = s_d3d.cmd_list;
    const unsigned ver = g_port_cena_ver;
    const unsigned char* p = k ? g_port_cena_camada : g_port_cena_fundo;
    if (!p || !ver || !cena_cria(k)) return 0;
    if (s_cena[k].ver != ver) {
        D3D12_RESOURCE_BARRIER b = {0};
        D3D12_TEXTURE_COPY_LOCATION de = {0}, para = {0};
        memcpy(s_cena[k].mapa, p, k ? 1280u * 720u * 4u : 2560u * 180u);
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition.pResource = s_cena[k].tex;
        b.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
        b.Transition.StateBefore = D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
        b.Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_DEST;
        cl->lpVtbl->ResourceBarrier(cl, 1, &b);
        para.pResource = s_cena[k].tex; para.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        de.pResource = s_cena[k].env; de.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        de.PlacedFootprint.Footprint.Format = k ? DXGI_FORMAT_R8G8B8A8_UNORM : DXGI_FORMAT_BC1_UNORM;
        de.PlacedFootprint.Footprint.Width = 1280; de.PlacedFootprint.Footprint.Height = 720; de.PlacedFootprint.Footprint.Depth = 1;
        de.PlacedFootprint.Footprint.RowPitch = k ? 5120 : 2560;
        cl->lpVtbl->CopyTextureRegion(cl, &para, 0, 0, 0, &de, NULL);
        b.Transition.StateBefore = D3D12_RESOURCE_STATE_COPY_DEST;
        b.Transition.StateAfter = D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
        cl->lpVtbl->ResourceBarrier(cl, 1, &b);
        s_cena[k].ver = ver;
    }
    {   D3D12_VIEWPORT vp = {0, 0, (float)vw, (float)vh, 0.0f, 1.0f};
        D3D12_RECT sc = {0, 0, (LONG)vw, (LONG)vh};
        D3D12_GPU_DESCRIPTOR_HANDLE gh;
        ID3D12DescriptorHeap* hp[] = { s_cena[k].heap };
        s_cena[k].heap->lpVtbl->GetGPUDescriptorHandleForHeapStart(s_cena[k].heap, &gh);
        cl->lpVtbl->OMSetRenderTargets(cl, 1, &rh, FALSE, NULL);
        cl->lpVtbl->RSSetViewports(cl, 1, &vp);
        cl->lpVtbl->RSSetScissorRects(cl, 1, &sc);
        cl->lpVtbl->SetGraphicsRootSignature(cl, s_comp38_rs);
        cl->lpVtbl->SetPipelineState(cl, s_comp38_pso[k]);
        cl->lpVtbl->SetDescriptorHeaps(cl, 1, hp);
        cl->lpVtbl->SetGraphicsRootDescriptorTable(cl, 0, gh);
        cl->lpVtbl->IASetPrimitiveTopology(cl, D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        cl->lpVtbl->DrawInstanced(cl, 3, 1, 0, 0); }
    return 1;
}
