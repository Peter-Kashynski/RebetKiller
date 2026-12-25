from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.analyze import analyze_frame  # noqa: E402
from src.capture.screen import load_image, prepare_frame  # noqa: E402
from src.config import load_site_config  # noqa: E402
from src.decision.check_down import decide_check_down  # noqa: E402
from src.state.tracker import HandTracker  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run vision on one image and print HandState JSON.")
    parser.add_argument("image", type=Path, help="Screenshot path")
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT / "config" / "sites" / "rebet_chrome_vertical.json",
    )
    args = parser.parse_args()

    cfg = load_site_config(args.config)
    frame = prepare_frame(load_image(args.image), cfg, from_monitor=False)
    raw = analyze_frame(frame, cfg)
    tracker = HandTracker()
    stable, events = tracker.update(raw)
    # Second pass simulates the live loop stabilizer (needs 2 agreeing frames).
    stable, events2 = tracker.update(raw)
    events.extend(events2)
    action = decide_check_down(stable)

    out = {
        "raw_snapshot": raw.to_dict(),
        "snapshot": stable.to_dict(),
        "events": [e.to_dict() for e in events],
        "suggested_action": {"kind": action.kind.value, "reason": action.reason},
    }
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())