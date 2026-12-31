from __future__ import annotations

import re
import shutil
from pathlib import Path

import cv2
import numpy as np

_WINDOWS_TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
_tesseract_configured = False


def configure_tesseract() -> None:
    global _tesseract_configured
    if _tesseract_configured:
        return
    _tesseract_configured = True
    if shutil.which("tesseract"):
        return
    if _WINDOWS_TESSERACT.is_file():
        import pytesseract

        pytesseract.pytesseract.tesseract_cmd = str(_WINDOWS_TESSERACT)


def _prepare_digits(gray: np.ndarray) -> np.ndarray:
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    _, th = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return th


_tesseract_ok: bool | None = None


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
    return _tesseract_ok


def read_number_from_roi(bgr: np.ndarray) -> float | None:
    """Best-effort read of a numeric label (pot, stack, bet)."""
    if bgr.size == 0 or not tesseract_available():
        return None
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    prepared = _prepare_digits(gray)
    text = _ocr_text(prepared)
    return _parse_first_number(text)


_ACTION_WORDS = ("FOLD", "CHECK", "CALL", "BET", "RAISE")


def read_action_bar_text(bgr: np.ndarray) -> str:
    if bgr.size == 0 or not tesseract_available():
        return ""
    text = read_button_text(bgr)
    if text.strip():
        return text.upper()
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    scaled = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    prepared = _prepare_digits(scaled)
    text = _ocr_text(prepared, psm=6, action_words=True)
    if text.strip():
        return text.upper()
    return _ocr_text(scaled, psm=6, action_words=True).upper()


def read_button_text(bgr: np.ndarray) -> str:
    """OCR white label text on colored poker buttons."""
    if bgr.size == 0 or not tesseract_available():
        return ""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    bright = cv2.threshold(gray, 175, 255, cv2.THRESH_BINARY)[1]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    white = cv2.inRange(hsv, (0, 0, 165), (180, 90, 255))
    mask = cv2.bitwise_or(bright, white)
    if float(np.count_nonzero(mask)) / float(mask.size) < 0.01:
        mask = _prepare_digits(gray)
    scaled = cv2.resize(mask, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    for psm in (7, 8, 6):
        text = _ocr_text(scaled, psm=psm, action_words=True)
        if text.strip():
            return text.upper()
    return ""


def _labels_from_text(text: str) -> list[str]:
    if not text:
        return []
    normalized = text.replace("_", " ").upper()
    labels: list[str] = []
    for word in _ACTION_WORDS:
        if word in normalized:
            labels.append(word)
    if "ALL" in normalized and "IN" in normalized:
        labels.append("ALL_IN")
    return labels


def read_action_labels(bgr: np.ndarray) -> list[str]:
    return _labels_from_text(read_action_bar_text(bgr))


def read_call_amount(bgr: np.ndarray) -> float | None:
    """Parse CALL 4 style label from the action bar."""
    return parse_to_call_amount(read_action_bar_text(bgr))


def read_middle_action_amount(bgr: np.ndarray) -> tuple[str | None, float | None]:
    """
    Middle button when hero acts: CHECK => opponent checked; CALL N => opponent bet N.
    Returns (check_call_mode, to_call).
    """
    texts = _middle_button_ocr_texts(bgr)
    for text in texts:
        mode, to_call = classify_middle_button(text)
        if mode:
            if mode == "check":
                amount_line = _middle_button_amount(bgr)
                if amount_line is not None and not _text_is_check_only(text):
                    return "call", amount_line or to_call
            return mode, to_call

    amount_line = _middle_button_amount(bgr)
    if amount_line is not None:
        return "call", amount_line
    return None, None


def _middle_button_ocr_texts(bgr: np.ndarray) -> list[str]:
    if bgr.size == 0:
        return []
    seen: set[str] = set()
    out: list[str] = []

    def add(t: str) -> None:
        t = (t or "").strip()
        if t and t not in seen:
            seen.add(t)
            out.append(t)

    add(read_button_text(bgr))
    add(_read_contrast_button_text(bgr))
    h = bgr.shape[0]
    if h >= 10:
        split = max(int(h * 0.52), 1)
        add(read_button_text(bgr[:split, :]))
        add(_read_contrast_button_text(bgr[:split, :]))
    return out


def _read_contrast_button_text(bgr: np.ndarray) -> str:
    """White-on-orange/green buttons: isolate bright glyphs before OCR."""
    if bgr.size == 0 or not tesseract_available():
        return ""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    white = cv2.inRange(hsv, (0, 0, 175), (180, 85, 255))
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    bright = cv2.threshold(gray, 185, 255, cv2.THRESH_BINARY)[1]
    mask = cv2.bitwise_or(white, bright)
    if float(np.count_nonzero(mask)) / float(mask.size) < 0.008:
        return ""
    scaled = cv2.resize(mask, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    for psm in (7, 8, 6):
        text = _ocr_text(scaled, psm=psm, action_words=True)
        if text.strip():
            return text.upper()
    return ""


def _middle_button_amount(bgr: np.ndarray) -> float | None:
    """CALL buttons usually show a chip amount under the word; CHECK typically does not."""
    if bgr.size == 0:
        return None
    h = bgr.shape[0]
    if h < 8:
        return None
    lower = bgr[int(h * 0.42) :, :]
    return read_number_from_roi(lower)


def _text_is_check_only(text: str) -> bool:
    if not text:
        return False
    upper = text.upper()
    if "CALL" in upper:
        return False
    return "CHECK" in upper and parse_to_call_amount(text) is None


def parse_action_bar_check_call(bar_text: str) -> tuple[str | None, float | None]:
    """Wide action-bar OCR often reads FOLD + CALL + amount in one strip."""
    if not bar_text:
        return None, None
    labels = _labels_from_text(bar_text)
    to_call = parse_to_call_amount(bar_text)
    if "CALL" in labels or to_call is not None:
        return "call", to_call
    if "CHECK" in labels and "RAISE" not in labels and "CALL" not in labels:
        return "check", None
    if "RAISE" in labels and "CHECK" not in labels:
        return "call", to_call
    return None, None


def parse_to_call_amount(text: str, *, max_plausible: float = 500.0) -> float | None:
    if not text:
        return None
    upper = text.upper().replace("_", " ")
    for pattern in (
        r"CALL\s+(\d+(?:\.\d+)?)\b",
        r"CALL(\d+(?:\.\d+)?)(?=\s|$)",
        r"CALL[^\d]*(\d+(?:\.\d+)?)",
    ):
        match = re.search(pattern, upper)
        if not match:
            continue
        try:
            value = float(match.group(1))
        except ValueError:
            continue
        if 0 < value <= max_plausible:
            return value
    return None


def classify_middle_button(text: str) -> tuple[str | None, float | None]:
    if not text:
        return None, None
    upper = text.upper()
    if "CHECK" in upper and "CALL" not in upper:
        return "check", None
    to_call = parse_to_call_amount(text)
    if to_call is not None or "CALL" in upper:
        return "call", to_call
    if "CHECK" in upper:
        return "check", None
    return None, None


def _ocr_text(image: np.ndarray, *, psm: int = 7, action_words: bool = False) -> str:
    configure_tesseract()
    try:
        import pytesseract
    except ImportError:
        return ""
    if action_words:
        whitelist = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
    else:
        whitelist = "0123456789.,$"
    config = f"--psm {psm} -c tessedit_char_whitelist={whitelist}"
    try:
        return pytesseract.image_to_string(image, config=config) or ""
    except Exception:
        return ""


def _parse_first_number(text: str) -> float | None:
    if not text:
        return None
    cleaned = text.replace("$", "").replace(",", "").strip()
    match = re.search(r"\d+(?:\.\d+)?", cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None