#version 440
#include "common.glsl"
void main() {
    vec2 uv=qt_TexCoord0;
    vec2 p=vec2(uv.x*aspect,uv.y);
    float elevation=fbm(p*2.3+vec2(seed,0.0))*0.55+0.2*sin(p.x*3.0+p.y*2.0);
    float contour=1.0-smoothstep(0.012,0.035,abs(fract(elevation*23.0)-0.5));
    float minor=1.0-smoothstep(0.018,0.05,abs(fract(elevation*46.0)-0.5));
    vec3 col=mix(vec3(0.025,0.067,0.086),vec3(0.055,0.15,0.17),uv.y);
    col+=vec3(0.13,0.42,0.35)*(contour*0.10+minor*0.045);
    vec2 grid=abs(fract(p*12.0)-0.5);
    col+=vec3(0.16,0.35,0.3)*smoothstep(0.49,0.5,max(grid.x,grid.y))*0.05;
    col+=vec3(0.03,0.08,0.055)*exp(-length(p-vec2(aspect*0.65,0.35))*2.0);
    fragColor=vec4(col+grain(uv)*0.012,1.0)*qt_Opacity;
}
