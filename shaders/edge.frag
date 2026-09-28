#version 440
// Immersive-mode screen-edge glow: a soft band of light hugging all four edges,
// its colours flowing around the frame and swelling with the voice.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float time;
    float level;
    float aspect;     // width / height
    float strength;   // 0..1 overall
    vec4 c1;
    vec4 c2;
    vec4 c3;
};

void main() {
    vec2 uv = qt_TexCoord0;
    // Distance to the nearest edge in "height" units so the band is even all round.
    vec2 p = vec2(uv.x * aspect, uv.y);
    float d = min(min(p.x, aspect - p.x), min(p.y, 1.0 - p.y));

    // Position along the frame 0..1 (clockwise), for flowing colour.
    vec2 c = uv - 0.5;
    float ang = atan(c.y, c.x) / 6.2831853 + 0.5;
    float flow = fract(ang - time * 0.05);

    vec3 col = mix(c1.rgb, c2.rgb, smoothstep(0.0, 0.33, flow));
    col = mix(col, c3.rgb, smoothstep(0.33, 0.66, flow));
    col = mix(col, c1.rgb, smoothstep(0.66, 1.0, flow));

    // Two layers: a crisp inner line and a wide soft bloom, breathing with the level.
    float lv = clamp(level, 0.0, 1.0);
    float width = 0.018 + lv * 0.05 + 0.006 * sin(time * 1.7 + ang * 12.0);
    float bloom = exp(-d / width) * (0.55 + lv * 0.6);
    float line = exp(-d / 0.0025) * 0.6;
    float a = clamp((bloom + line) * strength, 0.0, 1.0);

    fragColor = vec4(col * a, a) * qt_Opacity;
}
