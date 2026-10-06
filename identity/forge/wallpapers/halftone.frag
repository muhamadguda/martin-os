#version 440
// MONOLITH: a planet printed in dots. OLED black; a huge sphere on the right rendered as a
// halftone (dot size = light), lit from the upper left; one red dot sits on the terminator,
// the only colour on screen. A faint registration grid of single pixels everywhere else.
#include "common.glsl"

void main() {
    vec2 uv = qt_TexCoord0;
    vec2 P = uv * vec2(px * aspect, px);              // pixel coordinates
    float cell = floor(px / 90.0);                    // ~12 px at 1080p
    vec2 g = floor(P / cell);
    vec2 c = (g + 0.5) * cell;                        // this dot's centre
    vec2 cu = c / px;                                 // centre in height units
    // the sphere
    vec2 C = vec2(aspect * 0.78, 0.86);
    float R = 0.58;
    vec2 d = (cu - C) / R;
    float rr = dot(d, d);
    float shade = 0.0;
    if (rr < 1.0) {
        vec3 n = vec3(d, sqrt(1.0 - rr));
        vec3 L = normalize(vec3(-0.75, -0.55, 0.45));
        shade = clamp(dot(n, L), 0.0, 1.0);
        shade = pow(shade, 0.8);
        // continents: a little texture in the light
        shade *= 0.80 + 0.35 * smoothstep(0.45, 0.62, fbm(n.xy * 2.4 + seed));
    }
    float rad = cell * 0.5 * shade * 0.92;
    float dist = length(P - c);
    float dotv = smoothstep(rad + 0.6, rad - 0.6, dist) * step(0.02, shade);
    // rim: a thin ring of tiny dots marks the dark limb
    float limb = smoothstep(0.035, 0.0, abs(sqrt(rr) - 1.0)) * smoothstep(1.2, 0.6, length(P - c) / 1.2);
    // registration grid: one faint pixel every 3 cells
    vec2 gg = mod(g, 3.0);
    float reg = (gg.x == 0.0 && gg.y == 0.0) ? smoothstep(1.2, 0.4, dist) * 0.10 : 0.0;
    float ink = max(max(dotv * (0.30 + 0.42 * shade), limb * 0.28), reg);
    vec3 col = vec3(ink);
    // the signal: one red dot on the terminator
    vec2 S = C + R * normalize(vec2(0.30, -0.95)) * 0.97;
    vec2 Sc = (floor(S * px / cell) + 0.5) * cell;
    float sig = smoothstep(cell * 0.42 + 0.6, cell * 0.42 - 0.6, length(P - Sc));
    col = mix(col, vec3(1.0, 0.23, 0.19), sig);
    if (variant > 0.5) col *= 0.5;
    fragColor = vec4(col, 1.0) * qt_Opacity;
}
