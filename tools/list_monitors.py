from __future__ import annotations

import mss


def main() -> int:
    with mss.mss() as sct:
        for i, mon in enumerate(sct.monitors):
            label = "all displays" if i == 0 else f"monitor {i}"
            print(
                f"[{i}] {label}: "
                f"{mon['width']}x{mon['height']} at ({mon['left']}, {mon['top']})"
            )
    print("\nSet capture.monitor_index in config to the monitor where Chrome F11 runs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())