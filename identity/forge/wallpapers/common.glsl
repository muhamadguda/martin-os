layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float aspect;     // width / height
    float px;         // output height in pixels (pixel-exact patterns)
    float seed;
    float variant;    // 0 desktop, 1 lock/dim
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
    for (int i = 0; i < 6; i++) { v += a * noise2(p); p = r * p * 2.02 + 17.0; a *= 0.5; }
    return v;
}
vec3 srgb(vec3 c) { return pow(c, vec3(1.0 / 2.2)); }
vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
float grain(vec2 uv) { return hash12(uv * px * vec2(aspect, 1.0) + seed * 13.1) - 0.5; }
