#version 440
// VANGUARD: a survey map on a phosphor screen. Warm graphite; amber contour lines from a
// height field (index contours brighter every fifth), a coordinate grid with tick marks,
// two survey reticles, scanlines and a soft CRT vignette.
#include "common.glsl"

float height(vec2 p) {
    float h = fbm(p * 1.3 + seed);
    h += 0.45 * exp(-dot(p - vec2(1.25, 0.42), p - vec2(1.25, 0.42)) * 4.0);   // a massif
    h -= 0.25 * exp(-dot(p - vec2(0.45, 0.70), p - vec2(0.45, 0.70)) * 6.0);   // a basin
    return h;
}

void main() {
    vec2 uv = qt_TexCoord0;
    vec2 p = vec2(uv.x * aspect, uv.y);
    vec2 P = uv * vec2(px * aspect, px);
    float h = height(p);
    // contours: anti-aliased iso-lines using the screen-space derivative
    float spacing = 0.035;
    float v = h / spacing;
    float w = fwidth(v);
    float line = 1.0 - smoothstep(0.0, w * 1.4, abs(fract(v + 0.5) - 0.5));
    float index = 1.0 - smoothstep(0.0, w * 1.8, abs(fract(v / 5.0 + 0.5) - 0.5) * 5.0);
    vec3 amber = lin(vec3(1.0, 0.69, 0.0));
    vec3 base = lin(vec3(0.055, 0.047, 0.035));
    vec3 col = base;
    float elev = smoothstep(0.25, 1.0, h);
    col += amber * line * (0.05 + 0.13 * elev);
    col += amber * index * (0.12 + 0.20 * elev);
    // grid every 1/12 of the height, ticks every 1/60
    vec2 gp = P / (px / 12.0);
    vec2 gd = abs(fract(gp - 0.5) - 0.5) * (px / 12.0);
    float grid = (1.0 - smoothstep(0.0, 1.0, min(gd.x, gd.y))) * 0.10;
    vec2 tp = P / (px / 60.0);
    vec2 td = abs(fract(tp - 0.5) - 0.5) * (px / 60.0);
    float ticks = (1.0 - smoothstep(0.0, 1.0, td.x)) * step(min(gd.y, 1e3), 4.0) + (1.0 - smoothstep(0.0, 1.0, td.y)) * step(gd.x, 4.0);
    col += amber * (grid * 0.6 + ticks * 0.05);
    // reticles
    for (int i = 0; i < 2; i++) {
        vec2 c = i == 0 ? vec2(aspect * 0.70, 0.36) : vec2(aspect * 0.22, 0.62);
        float r = length(p - c) * px;
        float ring = 1.0 - smoothstep(0.0, 1.2, abs(r - (i == 0 ? 46.0 : 30.0)));
        vec2 dd = abs(p - c) * px;
        float cross = (1.0 - smoothstep(0.0, 1.0, dd.x)) * step(dd.y, 14.0) * step(6.0, dd.y)
                    + (1.0 - smoothstep(0.0, 1.0, dd.y)) * step(dd.x, 14.0) * step(6.0, dd.x);
        col += amber * (ring * 0.35 + cross * 0.5) * (i == 0 ? 1.0 : 0.6);
    }
    // scanlines + vignette
    col *= 0.88 + 0.12 * step(0.5, fract(P.y / 3.0));
    float vig = smoothstep(1.35, 0.35, length((uv - 0.5) * vec2(aspect, 1.0)));
    col *= mix(0.35, 1.0, vig);
    if (variant > 0.5) col *= 0.55;
    vec3 outc = srgb(col) + grain(uv) * 0.02;
    fragColor = vec4(clamp(outc, 0.0, 1.0), 1.0) * qt_Opacity;
}
