#version 440
// SOLACE: dawn over soft dunes. A cream sky warming to peach and coral at the horizon, a low
// sun blooming through haze, three ranges of rounded hills fading with distance (aerial
// perspective), and paper grain. Bright and calm; the panel pill sits on the nearest hill.
#include "common.glsl"

float hills(float x, float base, float amp, float freq, float off) {
    return base + amp * (0.55 * sin(x * freq + off) + 0.30 * sin(x * freq * 2.1 + off * 1.7) + 0.15 * (fbm(vec2(x * freq * 0.8, off)) - 0.5) * 2.0);
}

void main() {
    vec2 uv = qt_TexCoord0;
    float x = uv.x * aspect;
    // sky (y = 0 top)
    vec3 top = lin(vec3(0.965, 0.937, 0.902));
    vec3 mid = lin(vec3(0.973, 0.835, 0.715));
    vec3 hor = lin(vec3(0.945, 0.600, 0.470));
    float t = uv.y;
    vec3 sky = mix(top, mid, smoothstep(0.05, 0.55, t));
    sky = mix(sky, hor, smoothstep(0.45, 0.72, t));
    // the sun: low, left of centre, a disk inside a wide bloom
    vec2 sun = vec2(aspect * 0.36, 0.60);
    float sd = length(vec2(x, uv.y) - sun);
    sky += lin(vec3(1.0, 0.86, 0.66)) * exp(-sd * sd / 0.06) * 0.55;
    sky += lin(vec3(1.0, 0.95, 0.85)) * smoothstep(0.075, 0.068, sd) * 0.9;
    // haze bands
    sky = mix(sky, lin(vec3(0.98, 0.88, 0.80)), 0.25 * smoothstep(0.0, 1.0, fbm(vec2(x * 0.8, uv.y * 6.0) + seed)) * smoothstep(0.3, 0.6, t));
    vec3 col = sky;
    // three ranges, far to near
    vec3 far = lin(vec3(0.910, 0.640, 0.540));
    vec3 midc = lin(vec3(0.830, 0.470, 0.370));
    vec3 near = lin(vec3(0.640, 0.320, 0.240));
    float h1 = hills(x, 0.66, 0.035, 2.2, seed + 1.0);
    float h2 = hills(x, 0.76, 0.045, 1.6, seed + 4.0);
    float h3 = hills(x, 0.88, 0.050, 1.1, seed + 9.0);
    float e = 1.5 / px;
    col = mix(col, mix(far, sky, 0.35), smoothstep(h1 - e, h1 + e, uv.y));
    col = mix(col, mix(midc, sky, 0.18), smoothstep(h2 - e, h2 + e, uv.y));
    col = mix(col, near, smoothstep(h3 - e, h3 + e, uv.y));
    // light catching each crest
    col += lin(vec3(1.0, 0.85, 0.7)) * 0.12 * exp(-pow((uv.y - h2) * px / 3.0, 2.0));
    col += lin(vec3(1.0, 0.85, 0.7)) * 0.10 * exp(-pow((uv.y - h3) * px / 3.0, 2.0));
    if (variant > 0.5) col *= 0.6;
    vec3 outc = srgb(col) + grain(uv) * 0.035;
    fragColor = vec4(clamp(outc, 0.0, 1.0), 1.0) * qt_Opacity;
}
