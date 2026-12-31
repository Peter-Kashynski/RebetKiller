"""Cache the tesseract probe and the analyzed fixtures; mark the pipeline tests slow."""
from __future__ import annotations

import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OCR = ROOT / "src" / "vision" / "ocr.py"
TEST = ROOT / "tests" / "test_bet_presets.py"
INI = ROOT / "pytest.ini"

CHANGES: list[str] = []
MISSES: list[str] = []

TEST_SRC = '''from __future__ import annotations

import pytest

from src.analyze import analyze_frame
from src.capture.screen import load_image, prepare_frame
from src.config import ROOT, load_site_config

FIXTURES = ROOT / "tests" / "fixtures"
_CACHE: dict[tuple[str, str], object] = {}


def _analyzed(image: str, config_name: str):
    """Analyze each fixture once: a run costs a dozen tesseract subprocesses."""
    key = (image, config_name)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached
    path = FIXTURES / image
    if not path.exists():
        pytest.skip(f"missing {path}")
    cfg = load_site_config(ROOT / "config" / "sites" / config_name)
    frame = prepare_frame(load_image(path), cfg, from_monitor=False)
    snap = analyze_frame(frame, cfg)
    _CACHE[key] = snap
    return snap


@pytest.mark.slow
@pytest.mark.parametrize(
    "image,config_name,min_count",
    [
        ("live_native.png", "rebet_chrome_vertical.json", 4),
        ("TurnFacingBet.png", "rebet_chrome_tab.json", 4),
    ],
)
def test_four_green_bet_presets(image: str, config_name: str, min_count: int) -> None:
    snap = _analyzed(image, config_name)
    assert snap.bet_preset_count >= min_count
    assert len(snap.bet_presets) >= min_count
    assert snap.bet_presets[:4] == ["1/3", "1/2", "3/4", "pot"][: len(snap.bet_presets)]
    assert len(snap.bet_preset_amounts) >= min_count


@pytest.mark.slow
def test_facing_bet_reads_call_amount_and_opponent_bet() -> None:
    snap = _analyzed("TurnFacingBet.png", "rebet_chrome_tab.json")
    assert snap.check_call_mode == "call"
    assert snap.to_call == 4.0
    assert snap.opponent_bet == 4.0
    assert snap.pot is not None
'''


def load(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"missing file: {path}")
    return path.read_text(encoding="utf-8")


def main() -> None:
    text = load(OCR)
    old = '''def tesseract_available() -> bool:
    configure_tesseract()
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False'''
    new = '''_tesseract_ok: bool | None = None


def tesseract_available() -> bool:
    """Probe the binary once: get_tesseract_version spawns a subprocess."""
    global _tesseract_ok
    if _tesseract_ok is not None:
        return _tesseract_ok
    configure_tesseract()
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        _tesseract_ok = True
    except Exception:
        _tesseract_ok = False
    return _tesseract_ok'''
    if "_tesseract_ok" in text:
        CHANGES.append("ocr: probe already cached")
    elif old in text:
        text = text.replace(old, new, 1)
        CHANGES.append("ocr: tesseract probe cached")
    else:
        MISSES.append("ocr: tesseract probe cached")
    if "MISSES" and "_tesseract_ok" in text:
        tmp = OCR.parent / "ocr.tmpcheck.py"
        tmp.write_text(text, encoding="utf-8")
        try:
            py_compile.compile(str(tmp), doraise=True)
        except py_compile.PyCompileError as exc:
            tmp.unlink()
            raise SystemExit(f"compile failed for ocr.py:\n{exc}")
        tmp.unlink()
        OCR.write_text(text, encoding="utf-8")

    TEST.write_text(TEST_SRC, encoding="utf-8")
    CHANGES.append("tests: fixture analysis cached, both tests marked slow")

    ini = load(INI)
    if "markers =" not in ini:
        if "[pytest]" in ini:
            ini = ini.replace(
                "[pytest]\n",
                "[pytest]\nmarkers =\n    slow: full vision pipeline on a real screenshot\n",
                1,
            )
            CHANGES.append("pytest.ini: slow marker registered")
        else:
            MISSES.append("pytest.ini: slow marker registered")
    if "not slow" not in ini:
        if re.search(r"^addopts\s*=", ini, re.M):
            ini = re.sub(
                r"^addopts\s*=(.*)$",
                lambda m: f'addopts ={m.group(1)} -m "not slow"',
                ini,
                count=1,
                flags=re.M,
            )
        elif "[pytest]" in ini:
            ini = ini.replace("[pytest]\n", "[pytest]\naddopts = -m \"not slow\"\n", 1)
        CHANGES.append("pytest.ini: slow excluded by default")
    INI.write_text(ini, encoding="utf-8")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    print("\n--- vision tests, forced on ---")
    subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_bet_presets.py", "-q", "--no-header",
         "--durations=5", "-m", "slow", "-p", "no:cacheprovider"],
        cwd=ROOT,
    )
    print("\n--- full suite, slow excluded ---")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
