#version 300 es
// Vanguard: a whisper of phosphor. Scanlines at 18% and a soft vignette; nothing that
// costs readability. Hyprland screen shader (runs once per frame, very cheap).
precision mediump float;
in vec2 v_texcoord;
uniform sampler2D tex;
out vec4 fragColor;
void main() {
    vec4 c = texture(tex, v_texcoord);
    float line = 0.94 + 0.06 * step(0.5, fract(gl_FragCoord.y / 3.0));
    vec2 d = v_texcoord - 0.5;
    float vig = 1.0 - dot(d, d) * 0.35;
    fragColor = vec4(c.rgb * line * vig, c.a);
}
