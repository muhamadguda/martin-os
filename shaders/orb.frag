#version 440
// MARTIN orb: a glassy plasma sphere with a JARVIS-style HUD, drawn in one pass.
//   sphere  - domain-warped 3D noise seen through a lit glass shell (fresnel rim,
//             specular, inner core light), radius wobbling with the voice
//   halo    - soft outer bloom with a faint iridescent ring
//   bars    - 120 radial bars around the orb driven by the audio level
//   hud     - tick ring, rotating arc segments, a sweeping "thinking" arc
// All colours arrive premultiplied-ready from QML; output is premultiplied.

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float time;      // seconds
    float level;     // smoothed audio level 0..1
    float energy;    // swirl speed / turbulence
    float radius;    // sphere radius in normalised units (1.0 = half the short side)
    float aspect;    // width / height
    float hud;       // HUD opacity 0..1
    float spin;      // HUD rotation (radians), integrated in QML
    float sweep;     // thinking sweep 0..1 (0 = hidden)
    float bars;      // bar ring opacity 0..1
    float glow;      // halo strength
    vec4 colorA;     // deep body colour
    vec4 colorB;     // main body colour
    vec4 colorC;     // filament / highlight colour
    vec4 glowColor;  // rim + halo
};

const float PI = 3.14159265;
const float TAU = 6.2831853;

// ---- noise ------------------------------------------------------------------
float hash13(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return fract((p.x + p.y) * p.z);
}
float noise3(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(hash13(i + vec3(0,0,0)), hash13(i + vec3(1,0,0)), f.x),
                   mix(hash13(i + vec3(0,1,0)), hash13(i + vec3(1,1,0)), f.x), f.y),
               mix(mix(hash13(i + vec3(0,0,1)), hash13(i + vec3(1,0,1)), f.x),
                   mix(hash13(i + vec3(0,1,1)), hash13(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float fbm(vec3 p) {
    float v = 0.0, a = 0.5;
    for (int i = 0; i < 4; i++) {
        v += a * noise3(p);
        p = p * 2.03 + vec3(1.7, 9.2, 4.1);
        a *= 0.5;
    }
    return v;
}
float hash11(float n) { return fract(sin(n * 127.1) * 43758.5453); }

mat3 rotY(float a) { float c = cos(a), s = sin(a); return mat3(c, 0, -s, 0, 1, 0, s, 0, c); }
mat3 rotX(float a) { float c = cos(a), s = sin(a); return mat3(1, 0, 0, 0, c, s, 0, -s, c); }

// Anti-aliased band: 1 inside [a,b], soft edges one pixel wide.
float band(float x, float a, float b, float aa) {
    return smoothstep(a - aa, a + aa, x) * (1.0 - smoothstep(b - aa, b + aa, x));
}

void main() {
    vec2 uv = (qt_TexCoord0 - 0.5) * 2.0;
    uv.y = -uv.y;                           // y up, so light comes from the top-left
    if (aspect >= 1.0) uv.x *= aspect; else uv.y /= aspect;
    float r = length(uv);
    float ang = atan(uv.y, uv.x);           // -PI..PI
    float px = fwidth(r) * 1.25;           // one pixel in these units

    float t = time;
    float lv = clamp(level, 0.0, 1.0);

    // ---- sphere radius, alive: slow breath + voice-driven wobble ------------
    float breath = 0.012 * sin(t * 1.3);
    float wob = noise3(vec3(cos(ang) * 1.6, sin(ang) * 1.6, t * (0.35 + energy * 0.25))) - 0.5;
    float R = radius * (1.0 + breath + lv * 0.07 + wob * (0.02 + lv * 0.11));
    float d = r / R;

    vec3 col = vec3(0.0);
    float alpha = 0.0;

    // ---- the sphere ----------------------------------------------------------
    if (d < 1.0 + px / R * 2.0) {
        float dd = min(d, 0.9999);
        float z = sqrt(1.0 - dd * dd);
        vec3 n = vec3(uv / R, z);

        // Volumetric swirl: rotate the sample point and domain-warp twice.
        float sp = t * (0.12 + energy * 0.22);
        vec3 p = rotY(sp) * rotX(sp * 0.7 + 0.4) * (n * 1.35);
        vec3 q = vec3(fbm(p + vec3(0.0, 0.0, t * 0.15 * energy)),
                      fbm(p + vec3(5.2, 1.3, -t * 0.12 * energy)),
                      fbm(p + vec3(2.1, 7.7, t * 0.1)));
        float f = fbm(p + 1.8 * q + vec3(0.0, t * 0.05, 0.0));
        float g = fbm(p * 1.15 - 1.1 * q + 3.0);

        // Body: deep -> main colour, then bright filaments where the warp folds.
        vec3 body = mix(colorA.rgb, colorB.rgb, smoothstep(0.28, 0.72, f));
        float ridge = 1.0 - abs(g - 0.5) * 2.0;
        float fil = pow(ridge, 4.0) * 0.75 + pow(ridge, 16.0) * 0.25;   // soft ribbon + fine bright core
        float aurora = smoothstep(0.45, 0.8, f) * 0.35;
        body += colorC.rgb * (fil * (0.45 + lv * 0.7) + aurora);

        // Glass shell lighting.
        float fres = pow(1.0 - z, 2.2);
        float core = exp(-dd * dd * 2.6) * (0.18 + lv * 0.55 + energy * 0.06);
        vec3 L = normalize(vec3(-0.45, 0.55, 0.7));
        float spec = pow(max(dot(n, L), 0.0), 48.0);
        float sheen = pow(max(dot(n, normalize(vec3(-0.3, 0.45, 0.85))), 0.0), 6.0) * 0.12;
        // Thin bright rim just inside the edge sells the "glass".
        float rimLine = smoothstep(0.86, 0.985, dd) * (1.0 - smoothstep(0.985, 1.0, dd));

        col = body * (0.28 + 0.72 * pow(z, 0.8))
            + glowColor.rgb * fres * (0.75 + lv * 0.6)
            + colorC.rgb * core
            + vec3(1.0) * (spec * 0.75 + sheen)
            + glowColor.rgb * rimLine * 0.35;

        // Filmic shoulder: bright moments stay coloured instead of clipping white.
        float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));
        col *= (1.0 + lum * 0.15) / (1.0 + lum * 0.85);   // Reinhard on luminance: keeps hue + depth
        alpha = 1.0 - smoothstep(1.0 - px / R, 1.0 + px / R, d);
        col *= alpha;
    }

    // ---- halo: bloom + faint iridescent ring --------------------------------
    float outside = max(r - R, 0.0);
    float spread = R * (0.18 + lv * 0.22);
    float bloom = exp(-outside / spread) * (0.30 + lv * 0.55) * glow;
    vec3 iri = mix(glowColor.rgb, colorC.rgb, 0.5 + 0.5 * sin(ang * 2.0 + t * 0.6));
    float ring = band(r, R * 1.045, R * 1.055, px) * (0.25 + lv * 0.4) * glow;
    vec3 halo = iri * (bloom * (1.0 - alpha) + ring);
    col += halo;
    alpha += (bloom * 0.85 + ring) * (1.0 - alpha);

    // ---- radial sound bars --------------------------------------------------
    if (bars > 0.001) {
        const float N = 120.0;
        // Mirrored left/right (symmetry reads as designed, not random).
        float a01 = abs(ang - PI * 0.5);            // 0 at top, PI at bottom, same both sides
        a01 = min(a01, TAU - a01) / TAU;            // 0..0.5
        float seg = floor(a01 * N);
        float segC = (seg + 0.5) / N;
        // Per-bar height: noise over time, scaled by level; symmetric-ish.
        float h = noise3(vec3(seg * 0.37, t * 3.2, 0.0)) * 0.7 + hash11(seg) * 0.3;
        float len = R * (0.035 + lv * (0.10 + 0.30 * h * h));
        float r0 = R * 1.12;
        float barW = 0.30 / N;                     // fraction of the segment
        float dA = abs(a01 - segC);
        float angAA = px / (TAU * r);
        float inBar = 1.0 - smoothstep(barW - angAA, barW + angAA, dA);
        float radial = band(r, r0, r0 + len, px);
        float b = inBar * radial * bars;
        // Tip glow fades out along the bar.
        float along = clamp((r - r0) / max(len, 1e-4), 0.0, 1.0);
        vec3 bc = mix(glowColor.rgb, colorC.rgb, along) * (0.6 + 0.4 * (1.0 - along));
        col += bc * b * (1.0 - alpha * 0.2);
        alpha += b * 0.9 * (1.0 - alpha);
    }

    // ---- HUD ------------------------------------------------------------------
    if (hud > 0.001) {
        float a = ang - spin;
        vec3 hc = glowColor.rgb;

        // Tick ring: 72 ticks, every 6th long.
        float rt = R * 1.62;
        float tickN = 72.0;
        float ta = fract((a + PI) / TAU * tickN);
        float tickIdx = floor((a + PI) / TAU * tickN);
        bool major = mod(tickIdx, 6.0) < 0.5;
        float tickLen = major ? R * 0.07 : R * 0.035;
        float tickAA = px / (TAU * r) * tickN;
        float tick = (1.0 - smoothstep(0.12 - tickAA, 0.12 + tickAA, abs(ta - 0.5)))
                   * band(r, rt, rt + tickLen, px);
        tick *= major ? 0.55 : 0.28;
        // Hairline circle under the ticks.
        float hair = band(r, rt - px * 0.5, rt + px * 0.5, px) * 0.22;

        // Three arc segments, counter-rotating.
        float a2 = ang + spin * 1.6;
        float seg3 = fract((a2 + PI) / TAU * 3.0);
        float arcs = band(seg3, 0.08, 0.30, px / (TAU * r) * 3.0) * band(r, R * 1.36, R * 1.36 + max(px * 1.6, R * 0.012), px) * 0.6;

        // Thinking sweep: a comet arc chasing around a middle ring.
        float sw = 0.0;
        if (sweep > 0.001) {
            float head = fract(t * 0.55);
            float pos = fract((ang + PI) / TAU - head);           // 0 at head, grows behind
            float tail = 0.28;
            float trail = (1.0 - smoothstep(0.0, tail, pos)) * step(pos, tail);
            sw = trail * band(r, R * 1.26, R * 1.26 + max(px * 2.0, R * 0.018), px) * sweep;
        }

        // Tick marks removed by request (they read as an equalizer); keep the hairline.
        float h = (hair * 0.8 + arcs) * hud;
        col += hc * h + colorC.rgb * sw * 1.2;
        alpha += (h + sw) * (1.0 - alpha);
    }

    // Nothing may reach the item's edge, or the bloom shows a square outline.
    float re = length((qt_TexCoord0 - 0.5) * 2.0);
    float edge = 1.0 - smoothstep(0.80, 0.99, re);
    col *= edge;
    alpha = clamp(alpha * edge, 0.0, 1.0);
    fragColor = vec4(col, alpha) * qt_Opacity;
}
