#version 330 core

in vec2 v_uv;
out vec4 fragColor;

uniform float u_time;
uniform vec2 u_resolution;
uniform int u_theme;
uniform float u_profile_quality;
uniform int u_ball_count;
uniform vec4 u_balls[16];     // xy, speed, radius
uniform int u_segment_count;
uniform vec4 u_segments[16];  // x1 y1 x2 y2
uniform vec4 u_cue_line;
uniform int u_has_cue;
uniform vec2 u_celebration_pos;
uniform float u_celebration_age;

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

float line_dist(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a;
    vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / max(1e-6, dot(ba, ba)), 0.0, 1.0);
    return length(pa - ba * h);
}

vec3 theme_color(int theme, vec2 uv, float t) {
    if (theme == 0) {
        float wave = sin((uv.x + t * 0.2) * 20.0) * 0.05 + sin((uv.y - t * 0.25) * 26.0) * 0.04;
        return vec3(0.04, 0.20, 0.28) + vec3(0.02, 0.08, 0.10) * wave;
    }
    if (theme == 1) {
        vec2 g = abs(fract(uv * 18.0 - t * 0.3) - 0.5);
        float grid = smoothstep(0.49, 0.46, min(g.x, g.y));
        return vec3(0.01, 0.01, 0.03) + vec3(0.0, 0.9, 1.0) * grid * 0.5;
    }
    if (theme == 2) {
        float n = hash12(uv * 300.0 + t);
        float neb = sin(uv.x * 8.0 + t * 0.2) * sin(uv.y * 7.0 - t * 0.17);
        return vec3(0.03, 0.02, 0.07) + vec3(0.2, 0.1, 0.35) * neb + vec3(n * 0.6);
    }
    if (theme == 3) {
        float flow = sin((uv.x + uv.y) * 12.0 + t * 1.3);
        return vec3(0.15, 0.03, 0.01) + vec3(0.65, 0.23, 0.02) * max(0.0, flow);
    }
    if (theme == 4) {
        float scan = sin((uv.y + t * 0.8) * 220.0) * 0.03;
        return vec3(0.04, 0.03, 0.06) + vec3(0.8, 0.2, 0.5) * scan + vec3(0.02, 0.07, 0.12);
    }
    if (theme == 5) {
        vec2 g = abs(fract(uv * 24.0) - 0.5);
        float grid = smoothstep(0.48, 0.46, min(g.x, g.y));
        return vec3(0.01, 0.05, 0.14) + vec3(0.05, 0.22, 0.6) * grid;
    }
    if (theme == 6) {
        float crystalline = sin(uv.x * 26.0 - t * 0.7) * sin(uv.y * 24.0 + t * 0.8);
        return vec3(0.78, 0.88, 0.96) * (0.42 + 0.20 * crystalline);
    }
    return vec3(0.02, 0.26, 0.08); // classic felt enhancement
}

void main() {
    vec2 uv = v_uv;
    float t = u_time;

    vec3 color = theme_color(u_theme, uv, t);

    float ripple_acc = 0.0;
    for (int i = 0; i < u_ball_count; ++i) {
        vec4 b = u_balls[i];
        float d = distance(uv, b.xy);
        float speed = b.z;
        float radius = max(0.003, b.w);

        float ring = sin(70.0 * (d - t * (0.15 + speed * 0.8))) * exp(-20.0 * d);
        ripple_acc += ring * (0.3 + 0.7 * speed) * u_profile_quality;

        float glow = smoothstep(radius * 3.0, 0.0, d);
        color += vec3(0.15, 0.5, 0.9) * glow * (0.4 + speed * 0.6);
    }
    color += vec3(0.12, 0.28, 0.5) * ripple_acc;

    for (int i = 0; i < u_segment_count; ++i) {
        vec4 seg = u_segments[i];
        float d = line_dist(uv, seg.xy, seg.zw);
        float line = smoothstep(0.0045, 0.0009, d);
        color += vec3(0.95, 0.75, 0.25) * line * 0.9;
    }

    if (u_has_cue == 1) {
        float dcue = line_dist(uv, u_cue_line.xy, u_cue_line.zw);
        float lcue = smoothstep(0.0035, 0.0007, dcue);
        color += vec3(0.0, 1.0, 0.9) * lcue;
    }

    // Projected icon rail UI (non-intrusive).
    vec2 icon_uv = uv;
    float icon = 0.0;
    icon += smoothstep(0.0, 0.005, 0.09 - length(icon_uv - vec2(0.07, 0.08)));
    icon += smoothstep(0.0, 0.005, 0.09 - length(icon_uv - vec2(0.17, 0.08)));
    icon += smoothstep(0.0, 0.005, 0.09 - length(icon_uv - vec2(0.27, 0.08)));
    icon += smoothstep(0.0, 0.005, 0.09 - length(icon_uv - vec2(0.37, 0.08)));
    color = mix(color, color + vec3(0.15, 0.2, 0.35), clamp(icon * 0.18, 0.0, 0.3));

    // Pocket celebration pulse.
    if (u_celebration_age < 1.7) {
        float d = distance(uv, u_celebration_pos);
        float pulse = sin(80.0 * d - u_celebration_age * 18.0) * exp(-4.0 * u_celebration_age) * exp(-9.0 * d);
        float bloom = smoothstep(0.18, 0.0, d) * exp(-1.8 * u_celebration_age);
        color += vec3(1.0, 0.45, 0.1) * pulse;
        color += vec3(1.0, 0.75, 0.35) * bloom * 0.7;
    }

    color = clamp(color, 0.0, 1.0);
    fragColor = vec4(color, 1.0);
}
