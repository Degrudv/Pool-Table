"""Probe available camera indices and recommended source arguments."""

from __future__ import annotations

import argparse
import cv2


BACKENDS: list[tuple[str, int]] = [
    ("DSHOW", cv2.CAP_DSHOW),
    ("MSMF", cv2.CAP_MSMF),
    ("ANY", cv2.CAP_ANY),
]


def probe_index(index: int, backend: int) -> tuple[bool, tuple[int, int] | None]:
    cap = cv2.VideoCapture(index, backend)
    if not cap.isOpened():
        cap.release()
        return False, None
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        return False, None
    h, w = frame.shape[:2]
    return True, (w, h)


def main() -> int:
    parser = argparse.ArgumentParser(description="List working camera indices.")
    parser.add_argument("--max-index", type=int, default=10, help="Probe indices [0..max-index].")
    args = parser.parse_args()

    found: dict[int, set[str]] = {}
    resolutions: dict[int, tuple[int, int]] = {}

    print(f"Probing camera indices 0..{args.max_index}")
    for name, backend in BACKENDS:
        for idx in range(args.max_index + 1):
            ok, res = probe_index(idx, backend)
            if ok:
                found.setdefault(idx, set()).add(name)
                if res is not None:
                    resolutions[idx] = res

    if not found:
        print("No working camera indices found.")
        print("Check USB connection/power and Windows camera privacy settings.")
        return 1

    print("\nWorking camera sources:")
    for idx in sorted(found):
        backend_names = ", ".join(sorted(found[idx]))
        res = resolutions.get(idx)
        res_text = f"{res[0]}x{res[1]}" if res else "unknown"
        print(f"  index {idx}: backends={backend_names}, sample_res={res_text}")

    print("\nUse one of these when launching CV:")
    print("  powershell -ExecutionPolicy Bypass -File .\\scripts\\run_all_unreal.ps1 -Source <index>")
    print("  # Example: -Source 1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
