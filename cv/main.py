"""Entry point for CV process: capture, detect, track, and stream state."""

from __future__ import annotations

import argparse
import time

import cv2

from ipc import UdpControlReceiver, UdpStatePublisher
from .camera import CameraStream
from .config import load_config
from .logger import RuntimeLogger
from .pipeline import CVPipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AR Pool Table CV runtime")
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--preview", action="store_true", help="Show debug preview window")
    parser.add_argument("--source", default=None, help="Camera index or video file path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    cfg = load_config(args.config)
    if args.source is not None:
        cfg["camera"]["source"] = args.source

    logger = RuntimeLogger(cfg["system"].get("log_file", "logs/runtime.jsonl"))
    camera = CameraStream(cfg["camera"])
    pipeline = CVPipeline(cfg, config_path=args.config)

    state_pub = UdpStatePublisher(cfg["system"]["state_stream_host"], int(cfg["system"]["state_stream_port"]))
    control_rx = UdpControlReceiver(cfg["system"]["control_stream_host"], int(cfg["system"]["control_stream_port"]))

    target_fps = float(cfg["system"].get("max_fps", 60))
    target_dt = 1.0 / max(1.0, target_fps)

    try:
        while True:
            t0 = time.perf_counter()
            packet = camera.read()
            if packet is None:
                logger.write("camera_read_failed", {"timestamp_ms": time.time() * 1000.0})
                time.sleep(0.01)
                continue

            commands = control_rx.poll()
            out = pipeline.process_frame(packet.frame, packet.timestamp_ms, commands)

            ok, err = state_pub.publish(out.payload)
            if not ok:
                logger.write("ipc_publish_failed", {"error": err, "timestamp_ms": packet.timestamp_ms})

            if args.preview:
                cv2.imshow("AR Pool CV Preview", out.overlay_frame)

            key = cv2.waitKey(1)
            if pipeline.handle_hotkeys(key):
                break

            elapsed = time.perf_counter() - t0
            sleep_for = target_dt - elapsed
            if sleep_for > 0:
                time.sleep(sleep_for)

    finally:
        camera.release()
        cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
