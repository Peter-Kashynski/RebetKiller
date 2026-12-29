from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from src.decision.action import Action, ActionKind

if TYPE_CHECKING:
    from src.dom.rebet_reader import RebetDomReader

_CLICK_JS = r"""
((label) => {
  const btn = document.querySelector('button[data-tcm-string="' + label + '"]');
  if (!btn) return { ok: false, reason: 'missing', label };
  const rect = btn.getBoundingClientRect();
  if (!rect.width || !rect.height) return { ok: false, reason: 'not_visible', label };
  if (btn.disabled || btn.getAttribute('aria-disabled') === 'true') {
    return { ok: false, reason: 'disabled', label };
  }
  btn.click();
  return { ok: true, label };
})
"""

_RAISE_JS = r"""
(() => {
  const btn =
    document.querySelector('button[data-tcm-string="RAISE"]') ||
    document.querySelector('button[data-tcm-string="BET"]');
  if (!btn) return { ok: false, reason: 'missing', label: 'RAISE' };
  const rect = btn.getBoundingClientRect();
  if (!rect.width || !rect.height) return { ok: false, reason: 'not_visible', label: 'RAISE' };
  if (btn.disabled || btn.getAttribute('aria-disabled') === 'true') {
    return { ok: false, reason: 'disabled', label: 'RAISE' };
  }
  const tag = btn.getAttribute('data-tcm-string');
  btn.click();
  return { ok: true, label: tag };
})()
"""

_RAISE_BB_JS = r"""
((bb) => {
  const want = (String(bb).replace(/\.0$/, '') + 'bb').toLowerCase();
  const clickBbPresetWith = (root, label) => {
    if (!root) return false;
    for (const btn of root.querySelectorAll('button')) {
      const parts = [...btn.querySelectorAll('p')].map((p) => (p.textContent || '').trim());
      const hitPart = parts.some((t) => t.toLowerCase() === label);
      const raw = (btn.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
      if (hitPart || raw.includes(label)) {
        btn.click();
        return true;
      }
    }
    return false;
  };
  const tryLabels = [want];
  for (const alt of ['2bb', '3bb', '4bb']) {
    if (!tryLabels.includes(alt)) tryLabels.push(alt);
  }
  const pickPreset = () => {
    const foldBtn = document.querySelector('button[data-tcm-string="FOLD"]');
    const customRaise = document.querySelector('button[aria-label="Custom raise"]');
    const presetContainer =
      customRaise && customRaise.nextElementSibling ? customRaise.nextElementSibling : null;
    for (const label of tryLabels) {
      if (presetContainer && clickBbPresetWith(presetContainer, label)) return label;
    }
    let root = foldBtn && foldBtn.parentElement;
    for (let i = 0; i < 12 && root; i++) {
      for (const label of tryLabels) {
        if (clickBbPresetWith(root, label)) return label;
      }
      root = root.parentElement;
    }
    for (const label of tryLabels) {
      for (const btn of document.querySelectorAll('button')) {
        const parts = [...btn.querySelectorAll('p')].map((p) => (p.textContent || '').trim());
        if (parts.some((t) => t.toLowerCase() === label)) {
          btn.click();
          return label;
        }
      }
    }
    return null;
  };
  const clickRaiseOrBet = () => {
    const betBtn =
      document.querySelector('button[data-tcm-string="RAISE"]') ||
      document.querySelector('button[data-tcm-string="BET"]');
    if (!betBtn) return null;
    const rect = betBtn.getBoundingClientRect();
    const disabled = betBtn.disabled || betBtn.getAttribute('aria-disabled') === 'true';
    if (rect.width > 0 && rect.height > 0 && !disabled) {
      const tag = betBtn.getAttribute('data-tcm-string');
      betBtn.click();
      return tag;
    }
    return null;
  };
  const finish = (picked) => {
    if (!picked) {
      const tag = clickRaiseOrBet();
      if (tag) {
        return { ok: true, label: tag + '_fallback', reason: 'raise_bb_fallback_no_preset' };
      }
      return { ok: false, reason: 'no_bb_preset', label: want };
    }
    const tag = clickRaiseOrBet();
    if (tag) {
      return { ok: true, label: picked + '+' + tag, reason: 'raise_bb_preset' };
    }
    return { ok: true, label: picked, reason: 'raise_bb_preset_only' };
  };

  return new Promise((resolve) => {
    const foldBtn = document.querySelector('button[data-tcm-string="FOLD"]');
    const callBtn = document.querySelector('button[data-tcm-string="CALL"]');
    const checkBtn = document.querySelector('button[data-tcm-string="CHECK"]');
    const completeToBbRow = !!(foldBtn && callBtn && !checkBtn);
    const customRaise = document.querySelector('button[aria-label="Custom raise"]');
    const delays = [0, 120, 280];
    let i = 0;
    const step = () => {
      if (i === 0 && completeToBbRow && customRaise) {
        const r = customRaise.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) customRaise.click();
      }
      const picked = pickPreset();
      if (picked || i >= delays.length - 1) {
        resolve(finish(picked));
        return;
      }
      i += 1;
      setTimeout(step, delays[i]);
    };
    step();
  });
})
"""

_POT_PERCENT_RAISE_JS = r"""
((pct) => {
  const frac = String(pct) + '%';
  const clickPctPreset = (root) => {
    if (!root) return false;
    for (const btn of root.querySelectorAll('button')) {
      const parts = [...btn.querySelectorAll('p')].map((p) => (p.textContent || '').trim());
      if (parts.includes(frac)) {
        btn.click();
        return true;
      }
    }
    return false;
  };
  const pickPreset = () => {
    const foldBtn = document.querySelector('button[data-tcm-string="FOLD"]');
    const customRaise = document.querySelector('button[aria-label="Custom raise"]');
    const presetContainer =
      customRaise && customRaise.nextElementSibling ? customRaise.nextElementSibling : null;
    if (presetContainer && clickPctPreset(presetContainer)) return true;
    let root = foldBtn && foldBtn.parentElement;
    for (let i = 0; i < 12 && root; i++) {
      if (clickPctPreset(root)) return true;
      root = root.parentElement;
    }
    for (const btn of document.querySelectorAll('button')) {
      const parts = [...btn.querySelectorAll('p')].map((p) => (p.textContent || '').trim());
      if (parts.includes(frac)) {
        btn.click();
        return true;
      }
    }
    return false;
  };
  const clickRaiseOrBet = () => {
    const betBtn =
      document.querySelector('button[data-tcm-string="RAISE"]') ||
      document.querySelector('button[data-tcm-string="BET"]');
    if (!betBtn) return null;
    const rect = betBtn.getBoundingClientRect();
    const disabled = betBtn.disabled || betBtn.getAttribute('aria-disabled') === 'true';
    if (rect.width > 0 && rect.height > 0 && !disabled) {
      const tag = betBtn.getAttribute('data-tcm-string');
      betBtn.click();
      return tag;
    }
    return null;
  };
  const failReason = 'no_' + pct + 'pct_preset';
  const finish = (picked) => {
    if (!picked) return { ok: false, reason: failReason, label: frac };
    const tag = clickRaiseOrBet();
    if (tag) {
      return { ok: true, label: frac + '+' + tag, reason: 'raise_pot_percent_preset' };
    }
    return { ok: true, label: frac, reason: 'raise_pot_percent_preset_only' };
  };

  return new Promise((resolve) => {
    const foldBtn = document.querySelector('button[data-tcm-string="FOLD"]');
    const callBtn = document.querySelector('button[data-tcm-string="CALL"]');
    const checkBtn = document.querySelector('button[data-tcm-string="CHECK"]');
    const customRaise = document.querySelector('button[aria-label="Custom raise"]');
    const needsCustomOpen = !!(foldBtn && customRaise && (callBtn || checkBtn));
    const delays = [0, 120, 280];
    let i = 0;
    const step = () => {
      if (i === 0 && needsCustomOpen) {
        const r = customRaise.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) customRaise.click();
      }
      const picked = pickPreset();
      if (picked || i >= delays.length - 1) {
        resolve(finish(picked));
        return;
      }
      i += 1;
      setTimeout(step, delays[i]);
    };
    step();
  });
})
"""

_BET_HALF_POT_JS = r"""
(() => {
  const frac = '50%';
  const clickHalfPreset = (root) => {
    if (!root) return false;
    for (const btn of root.querySelectorAll('button')) {
      const parts = [...btn.querySelectorAll('p')].map((p) => (p.textContent || '').trim());
      if (parts.includes(frac)) {
        btn.click();
        return true;
      }
    }
    return false;
  };
  let picked = false;
  const customRaise = document.querySelector('button[aria-label="Custom raise"]');
  const presetContainer =
    customRaise && customRaise.nextElementSibling ? customRaise.nextElementSibling : null;
  if (presetContainer) picked = clickHalfPreset(presetContainer);
  if (!picked) {
    const foldBtn = document.querySelector('button[data-tcm-string="FOLD"]');
    let root = foldBtn && foldBtn.parentElement;
    for (let i = 0; i < 12 && root && !picked; i++) {
      picked = clickHalfPreset(root);
      root = root.parentElement;
    }
  }
  if (!picked) return { ok: false, reason: 'no_50pct_preset', label: '50%' };
  const betBtn =
    document.querySelector('button[data-tcm-string="BET"]') ||
    document.querySelector('button[data-tcm-string="RAISE"]');
  if (betBtn) {
    const rect = betBtn.getBoundingClientRect();
    const disabled = betBtn.disabled || betBtn.getAttribute('aria-disabled') === 'true';
    if (rect.width > 0 && rect.height > 0 && !disabled) {
      const tag = betBtn.getAttribute('data-tcm-string');
      betBtn.click();
      return { ok: true, label: tag + '+50%', reason: 'bet_half_pot' };
    }
  }
  // ReBet often submits the bet on the 50% preset click alone.
  return { ok: true, label: '50%', reason: 'bet_half_pot_preset' };
})()
"""


@dataclass(frozen=True)
class DomClickResult:
    ok: bool
    label: str | None = None
    reason: str | None = None


def _button_label(action: Action) -> str | None:
    if action.kind == ActionKind.CHECK:
        return "CHECK"
    if action.kind == ActionKind.CALL:
        return "CALL"
    if action.kind == ActionKind.FOLD:
        return "FOLD"
    if action.kind == ActionKind.RAISE:
        return "RAISE"
    return None


def click_tcm_button(
    reader: RebetDomReader,
    label: str,
    *,
    dry_run: bool = False,
) -> DomClickResult:
    """Click a top-level ReBet control located by button[data-tcm-string]."""
    if dry_run:
        return DomClickResult(ok=True, label=label, reason="dry_run")
    try:
        session = reader._ensure_session()  # noqa: SLF001
        raw = session.evaluate(f"({_CLICK_JS})({label!r})")
    except Exception as exc:  # noqa: BLE001
        return DomClickResult(ok=False, reason=str(exc))
    if isinstance(raw, dict):
        return DomClickResult(
            ok=bool(raw.get("ok")),
            label=str(raw.get("label")) if raw.get("label") else None,
            reason=str(raw.get("reason")) if raw.get("reason") else None,
        )
    return DomClickResult(ok=False, reason="bad_cdp_response")


def click_leave_seat(
    reader: RebetDomReader,
    *,
    dry_run: bool = False,
) -> DomClickResult:
    """Leave seat after fold (data-tcm-string LEAVE_SEAT)."""
    return click_tcm_button(reader, "LEAVE_SEAT", dry_run=dry_run)


_LEAVE_SEAT_VISIBLE_JS = r"""
(() => {
  const btn = document.querySelector('button[data-tcm-string="LEAVE_SEAT"]');
  if (!btn) return false;
  const rect = btn.getBoundingClientRect();
  return rect.width > 0 && rect.height > 0;
})()
"""


_TAKE_SEAT_VISIBLE_JS = r"""
(() => {
  for (const btn of document.querySelectorAll("button")) {
    const label = (btn.textContent || "").replace(/\s+/g, " ").trim().toUpperCase();
    if (!label.includes("TAKE THE SEAT")) continue;
    const rect = btn.getBoundingClientRect();
    if (!rect.width || !rect.height) continue;
    if (btn.disabled || btn.getAttribute("aria-disabled") === "true") continue;
    return true;
  }
  return false;
})()
"""


def leave_seat_visible(reader: RebetDomReader) -> bool:
    try:
        session = reader._ensure_session()  # noqa: SLF001
        return bool(session.evaluate(_LEAVE_SEAT_VISIBLE_JS))
    except Exception:  # noqa: BLE001
        return False


_EXIT_GAME_VISIBLE_JS = r"""
(() => {
  const btn = document.querySelector('[aria-label="Exit Game"], [title="Exit Game"]');
  if (!btn) return false;
  const rect = btn.getBoundingClientRect();
  return rect.width > 0 && rect.height > 0;
})()
"""


_CLICK_EXIT_GAME_JS = r"""
(() => {
  const btn = document.querySelector('[aria-label="Exit Game"], [title="Exit Game"]');
  if (!btn) return { ok: false, reason: "missing", label: "Exit Game" };
  const rect = btn.getBoundingClientRect();
  if (!rect.width || !rect.height) return { ok: false, reason: "not_visible", label: "Exit Game" };
  btn.click();
  return { ok: true, label: "Exit Game" };
})()
"""


_CLICK_LEAVE_GAME_CONFIRM_JS = r"""
(() => {
  const want = new Set([
    "LEAVE THE GAME",
    "YES, LEAVE",
    "YES LEAVE",
    "LEAVE",
    "CONFIRM",
  ]);
  for (const btn of document.querySelectorAll("button, [role='button']")) {
    const aria = (btn.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim();
    const text = (btn.textContent || "").replace(/\s+/g, " ").trim();
    const label = (aria || text).toUpperCase();
    if (!want.has(label)) continue;
    if (label === "LEAVE SEAT") continue;
    const rect = btn.getBoundingClientRect();
    if (!rect.width || !rect.height) continue;
    if (btn.disabled || btn.getAttribute("aria-disabled") === "true") continue;
    btn.click();
    return { ok: true, label: aria || text };
  }
  return { ok: false, reason: "missing", label: "Leave the game" };
})()
"""


def exit_game_visible(reader: RebetDomReader) -> bool:
    try:
        session = reader._ensure_session()  # noqa: SLF001
        return bool(session.evaluate(_EXIT_GAME_VISIBLE_JS))
    except Exception:  # noqa: BLE001
        return False


def click_exit_game(
    reader: RebetDomReader,
    *,
    dry_run: bool = False,
) -> DomClickResult:
    """Click the Exit Game icon at the top-right of the table."""
    if dry_run:
        return DomClickResult(ok=True, label="Exit Game", reason="dry_run")
    try:
        session = reader._ensure_session()  # noqa: SLF001
        raw = session.evaluate(_CLICK_EXIT_GAME_JS)
    except Exception as exc:  # noqa: BLE001
        return DomClickResult(ok=False, reason=str(exc))
    if isinstance(raw, dict):
        return DomClickResult(
            ok=bool(raw.get("ok")),
            label=str(raw.get("label")) if raw.get("label") else None,
            reason=str(raw.get("reason")) if raw.get("reason") else None,
        )
    return DomClickResult(ok=False, reason="bad_cdp_response")


def click_leave_game_confirm(
    reader: RebetDomReader,
    *,
    dry_run: bool = False,
) -> DomClickResult:
    """Confirm 'Are you sure you want to leave the game?' when that dialog is up."""
    if dry_run:
        return DomClickResult(ok=True, label="Leave the game", reason="dry_run")
    try:
        session = reader._ensure_session()  # noqa: SLF001
        raw = session.evaluate(_CLICK_LEAVE_GAME_CONFIRM_JS)
    except Exception as exc:  # noqa: BLE001
        return DomClickResult(ok=False, reason=str(exc))
    if isinstance(raw, dict):
        return DomClickResult(
            ok=bool(raw.get("ok")),
            label=str(raw.get("label")) if raw.get("label") else None,
            reason=str(raw.get("reason")) if raw.get("reason") else None,
        )
    return DomClickResult(ok=False, reason="bad_cdp_response")


def take_seat_visible(reader: RebetDomReader) -> bool:
    try:
        session = reader._ensure_session()  # noqa: SLF001
        return bool(session.evaluate(_TAKE_SEAT_VISIBLE_JS))
    except Exception:  # noqa: BLE001
        return False


_IM_BACK_VISIBLE_JS = r"""
(() => {
  const isImBack = (btn) => {
    const tcm = (btn.getAttribute("data-tcm-string") || "").toUpperCase();
    if (tcm === "I_M_BACK") return true;
    const text = (btn.textContent || "").replace(/\s+/g, " ").trim();
    return /^i['’]?m back$/i.test(text);
  };
  for (const btn of document.querySelectorAll("button, [role='button']")) {
    if (!isImBack(btn)) continue;
    const rect = btn.getBoundingClientRect();
    if (!rect.width || !rect.height) continue;
    if (btn.disabled || btn.getAttribute("aria-disabled") === "true") continue;
    return true;
  }
  return false;
})()
"""


_CLICK_IM_BACK_JS = r"""
(() => {
  const isImBack = (btn) => {
    const tcm = (btn.getAttribute("data-tcm-string") || "").toUpperCase();
    if (tcm === "I_M_BACK") return true;
    const text = (btn.textContent || "").replace(/\s+/g, " ").trim();
    return /^i['’]?m back$/i.test(text);
  };
  for (const btn of document.querySelectorAll("button, [role='button']")) {
    if (!isImBack(btn)) continue;
    const rect = btn.getBoundingClientRect();
    if (!rect.width || !rect.height) continue;
    if (btn.disabled || btn.getAttribute("aria-disabled") === "true") continue;
    btn.click();
    return { ok: true, label: "I'm Back" };
  }
  return { ok: false, reason: "missing", label: "I'm Back" };
})()
"""


def im_back_visible(reader: RebetDomReader) -> bool:
    try:
        session = reader._ensure_session()  # noqa: SLF001
        return session.evaluate(_IM_BACK_VISIBLE_JS) is True
    except Exception:  # noqa: BLE001
        return False


def click_im_back(
    reader: RebetDomReader,
    *,
    dry_run: bool = False,
) -> DomClickResult:
    """Rejoin after a timeout sit-out. Button label is I'm Back."""
    if dry_run:
        return DomClickResult(ok=True, label="I'm Back", reason="dry_run")
    try:
        session = reader._ensure_session()  # noqa: SLF001
        raw = session.evaluate(_CLICK_IM_BACK_JS)
    except Exception as exc:  # noqa: BLE001
        return DomClickResult(ok=False, reason=str(exc))
    if isinstance(raw, dict):
        return DomClickResult(
            ok=bool(raw.get("ok")),
            label=str(raw.get("label")) if raw.get("label") else None,
            reason=str(raw.get("reason")) if raw.get("reason") else None,
        )
    return DomClickResult(ok=False, reason="bad_cdp_response")


_INTENDED_STACK_MAX_BUY_IN_JS = r"""
(() => {
  const intended = document.querySelector('[data-tcm-string="INTENDED_STACK"]');
  if (!intended) return null;
  const form = intended.closest("form");
  const scope = form || document;
  const range = scope.querySelector('input[type="range"]');
  if (range) {
    const raw =
      range.getAttribute("aria-valuemax") || range.getAttribute("max") || range.max;
    const max = parseFloat(raw);
    if (Number.isFinite(max) && max > 0) return max;
  }
  for (const p of scope.querySelectorAll("p")) {
    const m = (p.textContent || "").match(/max:\s*([\d.]+)/i);
    if (m) {
      const v = parseFloat(m[1]);
      if (Number.isFinite(v) && v > 0) return v;
    }
  }
  return null;
})()
"""


def read_intended_stack_max_buy_in(reader: RebetDomReader) -> float | None:
    """Max buy-in from Intended Stack seat dialog (slider max), when visible."""
    try:
        session = reader._ensure_session()  # noqa: SLF001
        raw = session.evaluate(_INTENDED_STACK_MAX_BUY_IN_JS)
    except Exception:  # noqa: BLE001
        return None
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


_SET_INTENDED_STACK_MAX_JS = r"""
((fallbackMax) => {
  const intended = document.querySelector('[data-tcm-string="INTENDED_STACK"]');
  if (!intended) return { ok: false, reason: "no_intended_stack" };
  const form = intended.closest("form");
  const scope = form || document;
  const range = scope.querySelector('input[type="range"]');
  let max = null;
  if (range) {
    const raw =
      range.getAttribute("aria-valuemax") || range.getAttribute("max") || range.max;
    const parsed = parseFloat(raw);
    if (Number.isFinite(parsed) && parsed > 0) max = parsed;
  }
  if (max == null) {
    for (const p of scope.querySelectorAll("p")) {
      const m = (p.textContent || "").match(/max:\s*([\d.]+)/i);
      if (m) {
        const v = parseFloat(m[1]);
        if (Number.isFinite(v) && v > 0) {
          max = v;
          break;
        }
      }
    }
  }
  if (max == null && fallbackMax != null) {
    const fb = parseFloat(fallbackMax);
    if (Number.isFinite(fb) && fb > 0) max = fb;
  }
  if (max == null) return { ok: false, reason: "no_max" };

  const setInput = (el, value) => {
    if (!el) return;
    const str = String(value);
    const proto = window.HTMLInputElement.prototype;
    const desc = Object.getOwnPropertyDescriptor(proto, "value");
    if (desc && desc.set) desc.set.call(el, str);
    else el.value = str;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  };

  for (const el of scope.querySelectorAll("input")) {
    const t = (el.getAttribute("type") || "text").toLowerCase();
    if (t === "range") continue;
    if (t === "checkbox" || t === "hidden") continue;
    if (!el.classList.contains("MuiInputBase-input") && t !== "text") continue;
    setInput(el, max);
  }
  if (range) {
    setInput(range, max);
    range.setAttribute("aria-valuenow", String(max));
  }
  return { ok: true, label: String(max), reason: "set_intended_stack_max" };
})
"""


def set_intended_stack_to_max(
    reader: RebetDomReader,
    *,
    fallback_max: float | None = None,
    dry_run: bool = False,
) -> DomClickResult:
    """Set Intended Stack slider/text to table max before TAKE THE SEAT."""
    if dry_run:
        label = str(int(fallback_max)) if fallback_max else "max"
        return DomClickResult(ok=True, label=label, reason="dry_run")
    try:
        session = reader._ensure_session()  # noqa: SLF001
        raw = session.evaluate(f"({_SET_INTENDED_STACK_MAX_JS})({fallback_max!r})")
    except Exception as exc:  # noqa: BLE001
        return DomClickResult(ok=False, reason=str(exc))
    if isinstance(raw, dict):
        return DomClickResult(
            ok=bool(raw.get("ok")),
            label=str(raw.get("label")) if raw.get("label") else None,
            reason=str(raw.get("reason")) if raw.get("reason") else None,
        )
    return DomClickResult(ok=False, reason="bad_cdp_response")


_CLICK_EMPTY_SEAT_JS = r"""
((preferAnchors) => {
  const isOpen = (seatEl) => {
    if (!seatEl) return false;
    const p = seatEl.querySelector('p[data-tcm-color*="global.light"]');
    const label = (p && p.textContent || "").trim().toLowerCase();
    return label === "invite" || label === "sit";
  };
  const seatElFor = (n) => {
    const key = String(n);
    return (
      document.querySelector(
        '[data-request-seat-anchor="' + key + '"][data-seat-chip-target="' + key + '"]'
      ) || document.querySelector('[data-request-seat-anchor="' + key + '"]')
    );
  };
  const tryAnchor = (n) => {
    const seatEl = seatElFor(n);
    if (!isOpen(seatEl)) return false;
    seatEl.click();
    return true;
  };
  const prefs = Array.isArray(preferAnchors)
    ? preferAnchors
    : preferAnchors == null
      ? []
      : [preferAnchors];
  for (const n of prefs) {
    if (tryAnchor(n)) {
      return { ok: true, anchor: String(n), reason: "click_empty_seat" };
    }
  }
  const open = [];
  for (let n = 1; n <= 8; n++) {
    if (isOpen(seatElFor(n))) open.push(n);
  }
  if (!open.length) return { ok: false, reason: "no_empty_seat" };
  const pick = open[Math.floor(Math.random() * open.length)];
  if (tryAnchor(pick)) {
    return { ok: true, anchor: String(pick), reason: "click_empty_seat" };
  }
  return { ok: false, reason: "no_empty_seat" };
})
"""


_CLICK_TAKE_SEAT_JS = r"""
(() => {
  for (const btn of document.querySelectorAll("button")) {
    const label = (btn.textContent || "").replace(/\s+/g, " ").trim().toUpperCase();
    if (label.includes("TAKE THE SEAT")) {
      const rect = btn.getBoundingClientRect();
      if (!rect.width || !rect.height) {
        return { ok: false, reason: "not_visible" };
      }
      if (btn.disabled || btn.getAttribute("aria-disabled") === "true") {
        return { ok: false, reason: "disabled" };
      }
      btn.click();
      return { ok: true, label: "TAKE THE SEAT", reason: "take_seat" };
    }
  }
  return { ok: false, reason: "missing_take_seat" };
})()
"""


def click_take_seat(
    reader: RebetDomReader,
    *,
    dry_run: bool = False,
) -> DomClickResult:
    """Confirm seat after clicking vacant SIT / Invite chip."""
    if dry_run:
        return DomClickResult(ok=True, label="TAKE THE SEAT", reason="dry_run")
    try:
        session = reader._ensure_session()  # noqa: SLF001
        raw = session.evaluate(_CLICK_TAKE_SEAT_JS)
    except Exception as exc:  # noqa: BLE001
        return DomClickResult(ok=False, reason=str(exc))
    if isinstance(raw, dict):
        return DomClickResult(
            ok=bool(raw.get("ok")),
            label=str(raw.get("label")) if raw.get("label") else None,
            reason=str(raw.get("reason")) if raw.get("reason") else None,
        )
    return DomClickResult(ok=False, reason="bad_cdp_response")


def click_empty_seat(
    reader: RebetDomReader,
    *,
    prefer_anchor: int | str | None = None,
    prefer_anchors: list[int | str] | None = None,
    dry_run: bool = False,
) -> DomClickResult:
    """Click a vacant seat chip labeled Invite or SIT."""
    ordered: list[int] = []
    raw_prefs = list(prefer_anchors or [])
    if prefer_anchor is not None:
        raw_prefs = [prefer_anchor, *raw_prefs]
    for item in raw_prefs:
        if item is None or not str(item).isdigit():
            continue
        n = int(item)
        if n not in ordered:
            ordered.append(n)
    if dry_run:
        label = str(ordered[0]) if ordered else "any"
        return DomClickResult(ok=True, label=label, reason="dry_run")
    try:
        session = reader._ensure_session()  # noqa: SLF001
        raw = session.evaluate(
            f"({_CLICK_EMPTY_SEAT_JS})({json.dumps(ordered)})"
        )
    except Exception as exc:  # noqa: BLE001
        return DomClickResult(ok=False, reason=str(exc))
    if isinstance(raw, dict):
        return DomClickResult(
            ok=bool(raw.get("ok")),
            label=str(raw.get("anchor")) if raw.get("anchor") else None,
            reason=str(raw.get("reason")) if raw.get("reason") else None,
        )
    return DomClickResult(ok=False, reason="bad_cdp_response")


def execute_dom_action(
    reader: RebetDomReader,
    action: Action,
    *,
    check_call_mode: str | None,
    dry_run: bool = True,
) -> DomClickResult | None:
    del check_call_mode
    if action.kind == ActionKind.NONE:
        return None

    if dry_run:
        if action.kind == ActionKind.BET_HALF_POT:
            return DomClickResult(ok=True, label="50%+BET", reason="dry_run")
        if action.kind == ActionKind.BET_POT_PERCENT:
            pct = action.raise_pot_percent or 75
            return DomClickResult(ok=True, label=f"{pct}%+BET", reason="dry_run")
        if action.kind == ActionKind.RAISE:
            if action.raise_pot_percent is not None:
                return DomClickResult(
                    ok=True,
                    label=f"{action.raise_pot_percent}%+RAISE",
                    reason="dry_run",
                )
            if action.raise_to_bb is not None:
                bb = int(action.raise_to_bb) if action.raise_to_bb == int(action.raise_to_bb) else action.raise_to_bb
                return DomClickResult(ok=True, label=f"{bb}bb+RAISE", reason="dry_run")
            return DomClickResult(ok=True, label="RAISE", reason="dry_run")
        label = _button_label(action)
        if label:
            return DomClickResult(ok=True, label=label, reason="dry_run")
        return DomClickResult(ok=False, reason="unsupported_action")

    try:
        session = reader._ensure_session()  # noqa: SLF001
        if action.kind == ActionKind.BET_HALF_POT:
            raw = session.evaluate(_BET_HALF_POT_JS)
        elif action.kind == ActionKind.BET_POT_PERCENT:
            pct = int(action.raise_pot_percent or 75)
            raw = session.evaluate(f"({_POT_PERCENT_RAISE_JS})({pct!r})")
        elif action.kind == ActionKind.RAISE:
            if action.raise_pot_percent is not None:
                raw = session.evaluate(
                    f"({_POT_PERCENT_RAISE_JS})({int(action.raise_pot_percent)!r})"
                )
            elif action.raise_to_bb is not None:
                bb = action.raise_to_bb
                bb_lit = int(bb) if bb == int(bb) else bb
                raw = session.evaluate(f"({_RAISE_BB_JS})({bb_lit!r})")
            else:
                raw = session.evaluate(_RAISE_JS)
        else:
            label = _button_label(action)
            if not label:
                return DomClickResult(ok=False, reason="unsupported_action")
            raw = session.evaluate(f"({_CLICK_JS})({label!r})")
    except Exception as exc:  # noqa: BLE001
        return DomClickResult(ok=False, reason=str(exc))

    if isinstance(raw, dict):
        return DomClickResult(
            ok=bool(raw.get("ok")),
            label=str(raw.get("label")) if raw.get("label") else None,
            reason=str(raw.get("reason")) if raw.get("reason") else None,
        )
    if raw is None:
        return DomClickResult(ok=False, reason="cdp_undefined")
    return DomClickResult(ok=False, reason="bad_cdp_response")