#version 460
layout(binding=0) uniform sampler2D t; layout(std140, binding=0) uniform B { ivec4 d; vec4 f; };
void main() { gl_FragDepth = texelFetch(t, ivec2(gl_FragCoord.xy) + d.xy, 0).r; }
