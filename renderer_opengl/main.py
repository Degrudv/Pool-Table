"""OpenGL fallback renderer for AR Pool Table visuals."""

from __future__ import annotations

import argparse
from pathlib import Path
import time
from typing import Any

import glfw
import moderngl
import numpy as np

from cv.config import load_config
from .ipc_client import ControlSender, StateReceiver


THEME_TO_ID = {
    "water": 0,
    "neon_grid": 1,
    "galaxy": 2,
    "lava": 3,
    "cyberpunk": 4,
    "blueprint": 5,
    "ice": 6,
    "classic_felt": 7,
}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="AR Pool OpenGL renderer")
    p.add_argument("--config", default="configs/default.yaml")
    return p.parse_args()


def _load_shader(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _norm_xy(x: float, y: float, size: list[float]) -> tuple[float, float]:
    w, h = size
    if w <= 0 or h <= 0:
        return 0.0, 0.0
    return x / w, y / h


def main() -> int:
    args = parse_args()
    cfg = load_config(args.config)

    state_rx = StateReceiver(cfg["system"]["state_stream_host"], int(cfg["system"]["state_stream_port"]))
    ctrl_tx = ControlSender(cfg["system"]["control_stream_host"], int(cfg["system"]["control_stream_port"]))

    width = int(cfg["projector"].get("width", 1920))
    height = int(cfg["projector"].get("height", 1080))
    fullscreen = bool(cfg["projector"].get("fullscreen", True))
    monitor_index = int(cfg["projector"].get("monitor_index", 0))

    if not glfw.init():
        raise RuntimeError("glfw init failed")

    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)

    monitor = None
    if fullscreen:
        monitors = glfw.get_monitors()
        if monitors:
            monitor = monitors[min(max(0, monitor_index), len(monitors) - 1)]

    window = glfw.create_window(width, height, "AR Pool Renderer", monitor, None)
    if window is None:
        glfw.terminate()
        raise RuntimeError("failed to create glfw window")

    glfw.make_context_current(window)
    ctx = moderngl.create_context()

    shader_dir = Path(__file__).resolve().parent / "shaders"
    prog = ctx.program(
        vertex_shader=_load_shader(shader_dir / "vertex.glsl"),
        fragment_shader=_load_shader(shader_dir / "fragment.glsl"),
    )

    quad = np.array(
        [
            -1.0,
            -1.0,
            1.0,
            -1.0,
            -1.0,
            1.0,
            1.0,
            1.0,
        ],
        dtype="f4",
    )
    vbo = ctx.buffer(quad.tobytes())
    vao = ctx.simple_vertex_array(prog, vbo, "in_pos")

    start_time = time.perf_counter()
    celebration_pos = (0.5, 0.5)
    celebration_start = -10.0
    theme_id = THEME_TO_ID.get(str(cfg["renderer"].get("default_theme", "water")), 0)

    while not glfw.window_should_close(window):
        glfw.poll_events()
        state = state_rx.poll_latest()

        now = time.perf_counter()
        t = now - start_time

        profile_quality = 1.0
        ball_data = np.zeros((16, 4), dtype=np.float32)
        seg_data = np.zeros((16, 4), dtype=np.float32)
        cue_line = np.zeros(4, dtype=np.float32)
        has_cue = 0
        ball_count = 0
        seg_count = 0
        table_size = [float(width), float(height)]

        if state is not None:
            profile = str(state.get("profile", "HIGH"))
            profile_quality = float(cfg["performance_profiles"].get(profile, {}).get("shader_quality", 1.0))

            theme_name = str(state.get("debug", {}).get("theme", cfg["renderer"].get("default_theme", "water")))
            theme_id = THEME_TO_ID.get(theme_name, theme_id)
            table_size = [float(state.get("table", {}).get("size_px", [width, height])[0]), float(state.get("table", {}).get("size_px", [width, height])[1])]

            balls = state.get("balls", [])[:16]
            for i, b in enumerate(balls):
                bx, by = _norm_xy(float(b.get("x", 0.0)), float(b.get("y", 0.0)), table_size)
                speed = min(1.0, float(np.hypot(float(b.get("vx", 0.0)), float(b.get("vy", 0.0))) / 20.0))
                br = float(b.get("r", 12.0)) / max(1.0, table_size[1])
                ball_data[i, :] = [bx, by, speed, br]
            ball_count = len(balls)

            pred = state.get("prediction", {}).get("segments", [])[:16]
            for i, s in enumerate(pred):
                x1, y1 = _norm_xy(float(s[0]), float(s[1]), table_size)
                x2, y2 = _norm_xy(float(s[2]), float(s[3]), table_size)
                seg_data[i, :] = [x1, y1, x2, y2]
            seg_count = len(pred)

            cue = state.get("cue", {})
            if bool(cue.get("detected", False)):
                x1, y1, x2, y2 = cue.get("line", [0.0, 0.0, 0.0, 0.0])
                x1n, y1n = _norm_xy(float(x1), float(y1), table_size)
                x2n, y2n = _norm_xy(float(x2), float(y2), table_size)
                cue_line[:] = [x1n, y1n, x2n, y2n]
                has_cue = 1

            for ev in state.get("events", []):
                if ev.get("type") == "BALL_POTTED":
                    payload = ev.get("payload", {})
                    px, py = _norm_xy(float(payload.get("x", table_size[0] * 0.5)), float(payload.get("y", table_size[1] * 0.5)), table_size)
                    celebration_pos = (px, py)
                    celebration_start = t

        if glfw.get_key(window, glfw.KEY_1) == glfw.PRESS:
            ctrl_tx.send("SET_PROFILE", {"profile": "LOW"})
        if glfw.get_key(window, glfw.KEY_2) == glfw.PRESS:
            ctrl_tx.send("SET_PROFILE", {"profile": "MEDIUM"})
        if glfw.get_key(window, glfw.KEY_3) == glfw.PRESS:
            ctrl_tx.send("SET_PROFILE", {"profile": "HIGH"})
        if glfw.get_key(window, glfw.KEY_R) == glfw.PRESS:
            ctrl_tx.send("RUN_QUICK_RECAL")
        if glfw.get_key(window, glfw.KEY_C) == glfw.PRESS:
            ctrl_tx.send("RUN_FULL_RECAL")
        if glfw.get_key(window, glfw.KEY_A) == glfw.PRESS:
            ctrl_tx.send("TOGGLE_AIM_ASSIST")
        if glfw.get_key(window, glfw.KEY_F1) == glfw.PRESS:
            ctrl_tx.send("TOGGLE_DEBUG")

        if glfw.get_key(window, glfw.KEY_ESCAPE) == glfw.PRESS:
            break

        prog["u_time"].value = t
        prog["u_resolution"].value = (float(width), float(height))
        prog["u_theme"].value = int(theme_id)
        prog["u_profile_quality"].value = profile_quality
        prog["u_ball_count"].value = int(ball_count)
        prog["u_segment_count"].value = int(seg_count)
        prog["u_has_cue"].value = int(has_cue)
        prog["u_celebration_pos"].value = celebration_pos
        prog["u_celebration_age"].value = max(0.0, t - celebration_start)
        prog["u_cue_line"].value = tuple(float(v) for v in cue_line.tolist())

        prog["u_balls"].write(ball_data.astype("f4").tobytes())
        prog["u_segments"].write(seg_data.astype("f4").tobytes())

        ctx.clear(0.0, 0.0, 0.0, 1.0)
        vao.render(moderngl.TRIANGLE_STRIP)
        glfw.swap_buffers(window)

    glfw.destroy_window(window)
    glfw.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
