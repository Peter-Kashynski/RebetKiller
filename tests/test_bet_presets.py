from pathlib import Path

import pytest

from src.analyze import analyze_frame
from src.capture.screen import load_image, prepare_frame
from src.config import ROOT, load_site_config

FIXTURES = ROOT / "tests" / "fixtures"


@pytest.mark.parametrize(
    "image,config_name,min_count",
    [
        ("live_native.png", "rebet_chrome_vertical.json", 4),
        ("TurnFacingBet.png", "rebet_chrome_tab.json", 4),
    ],
)
def test_four_green_bet_presets(image: str, config_name: str, min_count: int) -> None:
    path = FIXTURES / image
    if not path.exists():
        pytest.skip(f"missing {path}")
    cfg = load_site_config(ROOT / "config" / "sites" / config_name)
    frame = prepare_frame(load_image(path), cfg, from_monitor=False)
    snap = analyze_frame(frame, cfg)
    assert snap.bet_preset_count >= min_count
    assert len(snap.bet_presets) >= min_count
    assert snap.bet_presets[:4] == ["1/3", "1/2", "3/4", "pot"][: len(snap.bet_presets)]
    assert len(snap.bet_preset_amounts) >= min_count


def test_facing_bet_reads_call_amount_and_opponent_bet() -> None:
    path = FIXTURES / "TurnFacingBet.png"
    if not path.exists():
        pytest.skip(f"missing {path}")
    cfg = load_site_config(ROOT / "config" / "sites" / "rebet_chrome_tab.json")
    frame = prepare_frame(load_image(path), cfg, from_monitor=False)
    snap = analyze_frame(frame, cfg)
    assert snap.check_call_mode == "call"
    assert snap.to_call == 4.0
    assert snap.opponent_bet == 4.0
    assert snap.pot is not None