#pragma once
#ifdef __cplusplus
extern "C"
#endif
/* slot[a] = posicao do atributo a no vertice compacto (-1 = ausente). O texto devolvido e' do chamador (free). */
char* nx_hlsl_glsl(const char* hlsl, int pixel, const signed char* slot, unsigned alvos);
