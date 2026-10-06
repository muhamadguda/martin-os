#version 440
#include "common.glsl"
void main() {
    vec2 uv=qt_TexCoord0;
    float x=uv.x*aspect;
    vec3 col=mix(vec3(0.92,0.96,0.93),vec3(0.77,0.87,0.82),smoothstep(0.15,0.95,uv.y));
    for (int i=0;i<6;i++) {
        float n=float(i);
        float shore=0.58+n*0.071+sin(x*2.2+n*0.5)*0.033+sin(x*4.3-n*0.3)*0.018;
        float band=smoothstep(shore-0.008,shore+0.035,uv.y);
        col=mix(col,vec3(0.58,0.77,0.70)+n*0.025,band*0.13);
        col+=vec3(0.055,0.06,0.047)*exp(-pow((uv.y-shore)*95.0,2.0));
    }
    col+=vec3(0.06,0.035,0.02)*exp(-length(vec2(x-aspect*0.78,uv.y-0.22))*3.0);
    fragColor=vec4(clamp(col+grain(uv)*0.012,0.0,1.0),1.0)*qt_Opacity;
}
