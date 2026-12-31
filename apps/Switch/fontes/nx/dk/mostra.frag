#version 460
layout(binding=0) uniform sampler2D t; layout(std140, binding=0) uniform B { ivec4 d; vec4 f; };
layout(location=0) out vec4 o;
void main() { o = vec4(texture(t, gl_FragCoord.xy * f.xy).rgb, 1.0); }
