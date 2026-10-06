#version 440
// HALO: liquid silk. A few broad ribbons of iridescent light fold across deep indigo; each
// carries a thin specular crest along its upper edge, like light on curved glass. Calm: most
// of the screen stays dark, the light gathers low and sweeps up to the right.
#include "common.glsl"

float smoothfbm(vec2 p) {
    float v = 0.0, a = 0.5;
    for (int i = 0; i < 3; i++) { v += a * noise2(p); p = p * 2.03 + 11.0; a *= 0.5; }
    return v;
}

void main() {
    vec2 uv = qt_TexCoord0;
    float x = uv.x * aspect;
    vec3 iris = lin(vec3(0.60, 0.67, 1.00));
    vec3 lilac = lin(vec3(0.83, 0.62, 1.00));
    vec3 teal = lin(vec3(0.42, 0.86, 1.00));
    vec3 rose = lin(vec3(1.00, 0.52, 0.80));

    vec3 col = mix(lin(vec3(0.030, 0.034, 0.068)), lin(vec3(0.060, 0.050, 0.130)), smoothstep(0.1, 1.0, uv.y));
    // ambient pool of light low on the right
    col += lin(vec3(0.20, 0.16, 0.42)) * 0.35 * exp(-dot(vec2(x - aspect * 0.72, uv.y - 0.85), vec2(x - aspect * 0.72, uv.y - 0.85)) * 2.2);

    for (int i = 0; i < 5; i++) {
        float fi = float(i);
        float w = smoothfbm(vec2(x * 0.55 + fi * 3.1, fi * 1.7 + seed)) - 0.5;
        // centreline: rises to the right, gently undulating
        float yc = 0.92 - 0.30 * (x / aspect) - fi * 0.055 + 0.07 * sin(x * (1.2 + fi * 0.17) + fi * 1.9 + seed) + 0.10 * w;
        float thick = 0.030 + 0.030 * (0.5 + 0.5 * sin(x * 0.9 + fi * 2.3));
        float d = (uv.y - yc) / thick;
        float body = exp(-d * d);                                  // the ribbon's glow
        float crest = exp(-pow((uv.y - (yc - thick * 0.85)) * px / 1.6, 2.0));   // a 1-2 px specular line
        float hue = x / aspect * 0.8 + fi * 0.21 + w * 0.6;
        // continuous cycle iris -> lilac -> teal -> iris (no wrap seams)
        float a1 = 0.5 + 0.5 * cos(6.2832 * hue), a2 = 0.5 + 0.5 * cos(6.2832 * (hue - 0.33)), a3 = 0.5 + 0.5 * cos(6.2832 * (hue - 0.66));
        vec3 c = (iris * a1 + lilac * a2 + teal * a3 + rose * 0.15 * a2) / (a1 + a2 + a3 + 0.15 * a2);
        float fade = smoothstep(0.0, 0.35, x / aspect) * (1.0 - 0.15 * fi);
        col += c * body * 0.42 * fade;
        col += mix(c, vec3(1.0), 0.6) * crest * 0.32 * fade * smoothstep(0.0, 0.25, 0.5 - abs(w));
    }
    // vignette + quiet top for windows
    float vig = smoothstep(1.3, 0.3, length((uv - vec2(0.55, 0.62)) * vec2(aspect * 0.75, 1.0)));
    col *= mix(0.6, 1.0, vig);
    if (variant > 0.5) col *= 0.55;
    vec3 outc = srgb(col) + grain(uv) * 0.016;
    fragColor = vec4(clamp(outc, 0.0, 1.0), 1.0) * qt_Opacity;
}
