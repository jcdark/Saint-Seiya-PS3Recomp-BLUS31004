#version 460
layout(binding=0) uniform sampler2D t; layout(std140, binding=0) uniform B { ivec4 d; vec4 f; };
layout(location=0) out vec4 o;
void main() { uint k = uint(roundEven(texelFetch(t, ivec2(gl_FragCoord.xy), 0).r * 16777215.0)); o = vec4(float(k >> 8 & 255u), float(k & 255u), 0.0, float(k >> 16 & 255u)) / 255.0; }
