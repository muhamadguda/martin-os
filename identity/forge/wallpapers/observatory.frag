#version 440
#include "common.glsl"
void main() {
    vec2 uv=qt_TexCoord0;
    vec2 p=vec2((uv.x-0.5)*aspect,uv.y-0.47);
    float r=length(p);
    vec3 col=vec3(0.026,0.025,0.063);
    col+=vec3(0.08,0.045,0.12)*exp(-r*r*2.2)*fbm(p*2.0+seed);
    float rings=1.0-smoothstep(0.0008,0.0025,abs(fract(r*4.0)-0.5));
    col+=vec3(0.34,0.25,0.45)*rings*0.10;
    vec2 cell=floor(vec2(uv.x*aspect,uv.y)*115.0);
    float star=hash12(cell+seed);
    vec2 local=fract(vec2(uv.x*aspect,uv.y)*115.0)-0.5;
    col+=vec3(0.9,0.78,0.62)*step(0.987,star)*exp(-dot(local,local)*45.0)*(0.25+star*0.4);
    fragColor=vec4(col+grain(uv)*0.007,1.0)*qt_Opacity;
}
