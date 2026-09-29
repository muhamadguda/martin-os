#version 440
// MARTIN OS backdrop: deep space with a slow cyan/violet nebula, a faint dot grid,
// the horizon arc of an enormous orb and a scatter of stars. Used for the wallpaper
// (rendered once to PNG) and, animated, behind the splash, lock and login screens.
// Output is premultiplied, fully opaque.

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float time;       // seconds (0 for the still wallpaper)
    float aspect;     // width / height
    float grid;       // dot grid opacity 0..1
    float arc;        // horizon arc strength 0..1
    float nebula;     // nebula strength 0..1
    float focusX;     // where the light gathers (0..1 of width)
    float focusY;
    float dim;        // 0 = full, 1 = black (lock/login fade)
    vec4 tint;        // accent, e.g. cyan
    vec4 tint2;       // secondary, e.g. violet
};

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}
float noise2(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1, 0)), f.x),
               mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) {
    float v = 0.0, a = 0.5;
    mat2 r = mat2(0.8, -0.6, 0.6, 0.8);
    for (int i = 0; i < 5; i++) {
        v += a * noise2(p);
        p = r * p * 2.02 + 17.3;
        a *= 0.5;
    }
    return v;
}

void main() {
    vec2 uv = qt_TexCoord0;
    vec2 p = vec2((uv.x - 0.5) * aspect, uv.y - 0.5);           // centred, height = 1
    vec2 f = vec2((focusX - 0.5) * aspect, focusY - 0.5);
    float t = time * 0.02;

    // Base: near-black navy, a touch lighter towards the focus.
    float d = length(p - f);
    vec3 col = mix(vec3(0.020, 0.027, 0.055), vec3(0.008, 0.010, 0.022), smoothstep(0.0, 1.1, d));

    // Nebula: two domain-warped layers, cyan near the focus, violet further out.
    vec2 q = p * 1.6;
    vec2 w = vec2(fbm(q + vec2(t, -t * 0.7)), fbm(q + vec2(5.2 - t * 0.5, 1.3)));
    float n = fbm(q + 2.2 * w + vec2(0.0, t));
    float n2 = fbm(q * 0.7 - 1.7 * w + vec2(t * 0.6, 3.1));
    float cloud = smoothstep(0.35, 0.95, n) * exp(-d * 1.35);
    float cloud2 = smoothstep(0.45, 1.0, n2) * exp(-length(p - f * -0.6) * 1.1);
    col += nebula * (tint.rgb * cloud * 0.55 + tint2.rgb * cloud2 * 0.32);
    col += nebula * tint.rgb * 0.10 * exp(-d * d * 9.0);          // soft core light

    // Horizon arc of a giant orb, centred below-right of the focus.
    vec2 c = f + vec2(0.0, 1.75);
    float r = length(p - c);
    float ring = 1.46;
    float rim = exp(-abs(r - ring) * 180.0) * 0.9 + exp(-abs(r - ring) * 22.0) * 0.18;
    float atm = smoothstep(ring + 0.25, ring, r) * smoothstep(ring - 0.02, ring, r);
    float along = exp(-pow((p.x - f.x) / (0.95 * aspect), 2.0));   // fades towards the sides
    col += arc * along * (mix(tint.rgb, vec3(0.85, 0.97, 1.0), 0.35) * rim + tint.rgb * atm * 0.08);
    // Inside the orb: darker, with a faint lit limb.
    float inside = smoothstep(ring, ring - 0.004, r);
    col = mix(col, col * 0.35 + tint2.rgb * 0.015, inside * arc);

    // Dot grid (HUD), only in a band around the focus, fading out with distance.
    vec2 g = uv * vec2(aspect, 1.0) * 60.0;
    vec2 gc = fract(g) - 0.5;
    float dotm = smoothstep(0.09, 0.03, length(gc));
    float gfade = exp(-d * 2.2) * (1.0 - inside);
    col += grid * dotm * gfade * mix(tint.rgb, vec3(1.0), 0.4) * 0.22;

    // Stars: sparse, a few bright, slowly twinkling.
    vec2 sg = uv * vec2(aspect, 1.0) * 220.0;
    vec2 si = floor(sg);
    float h = hash12(si);
    if (h > 0.992) {
        vec2 sp = fract(sg) - vec2(hash12(si + 3.1), hash12(si + 7.7));
        float tw = 0.65 + 0.35 * sin(time * (0.6 + h * 2.0) + h * 40.0);
        float s = exp(-dot(sp, sp) * 900.0) * tw * (1.0 - inside) * (0.4 + 0.6 * hash12(si + 1.3));
        col += vec3(0.85, 0.92, 1.0) * s;
    }

    // Vignette + film grain (grain hides banding in the dark gradient).
    float vig = smoothstep(1.25, 0.25, length(vec2(p.x / aspect * 1.25, p.y * 1.1)));
    col *= mix(0.55, 1.0, vig);
    col += (hash12(uv * 1931.0 + fract(time)) - 0.5) * 0.012;

    col *= 1.0 - dim;
    fragColor = vec4(max(col, 0.0), 1.0) * qt_Opacity;
}
