#version 460
layout(binding=0) uniform sampler2D t; layout(std140, binding=0) uniform B { ivec4 d; vec4 f; };
layout(location=0) out vec4 o;
void main() { float p = texelFetch(t, ivec2(gl_FragCoord.xy), 0).r; o = vec4(roundEven(p * 65535.0) / 65535.0, 0.0, 0.0, 1.0); }
