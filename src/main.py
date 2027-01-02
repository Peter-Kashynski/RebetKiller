from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from typing import Callable

from src.config import ROOT, load_site_config
from src.decision.action import Action, ActionKind
from src.decision.check_down import decide_check_down
from src.decision.chart_preflop import (
    decide_chart_preflop_check_down,
    decide_chart_preflop_or_pair,
    is_preflop_spot,
)
from src.decision.pair_strategy import decide_pair_strategy
from src.decision.simple_preflop import decide_simple_preflop_only
from src.decision.timing import (
    HUMAN_DELAY_STRATEGIES,
    human_act_delay_s,
    uses_human_delay,
)
from src.actuation.top_up import TopUpRunner, top_up_config_from_dom, top_up_status_line
from src.dom.rebet_reader import DomConfig, RebetDomReader
from src.dom.snapshot_from_dom import snapshot_from_dom
from src.state.hand_state import HandSnapshot
from src.state.tracker import HandTracker
from src.decision.team_preflop import TeamConfig, decide_team_preflop
from src.strategy.strategy_names import (
    TEAM_ACCOUNTS,
    is_pairs_axs_54s_plus,
    strategy_log_name,
    team_account,
)

# After hand_end / hand_start, wait before first-to-act preflop if hole cards are not in DOM yet.


from src.state.tracker import hero_stack_chips as _hero_stack_chips

PREFLOP_DEAL_GRACE_S = 5.0


def _append_flop_review(payload: dict, snap: HandSnapshot) -> None:
    """Append one reviewable block for a hand that saw the flop."""
    ts = str(payload.get("ts", ""))
    day = ts[:10] or "unknown"
    path = Path(__file__).resolve().parents[1] / "runs" / "flop_hands" / f"{day}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    holes = " ".join(snap.hero_hole_cards or []) or "?"
    board = " ".join(snap.board_cards or []) or "-"
    bb = payload.get("profit_bb")
    result = f"{bb:+.2f} bb" if isinstance(bb, (int, float)) else "n/a"
    head = (
        f"[{ts[:19].replace('T', ' ')}] hand {payload.get('hand_number')} | "
        f"{holes} | board {board} | {result}"
    )
    history = str(payload.get("hand_history") or "").strip()
    with path.open("a", encoding="utf-8") as fh:
        fh.write(head + "\n")
        if history:
            fh.write(f"    {history}\n")
        fh.write("\n")

# Live visibility for silent holds: any gate that blocks an action prints
# its reason and how long it has held, at most once a second.
_wait_reason: str | None = None
_wait_since: float | None = None
_wait_printed: float = 0.0


def _hero_first_to_act_preflop(snap: HandSnapshot) -> bool:
    """Unposted on preflop (e.g. BTN before blinds complete in the UI)."""
    if not is_preflop_spot(snap) or not snap.hero_to_act:
        return False
    return (snap.hero_street_bet or 0.0) < 0.02


def _print_json(obj: dict) -> None:
    print(json.dumps(obj, indent=2))


def _played_postflop(snap: HandSnapshot) -> bool:
    """True when hero is still in a hand that has reached the flop."""
    return (not is_preflop_spot(snap)) and (not snap.hero_folded)


def _utc_ts() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _snapshot_key(snap: HandSnapshot) -> tuple:
    return (
        snap.street,
        snap.board_card_count,
        snap.pot,
        snap.hero_to_act,
        tuple(snap.action_labels),
        snap.check_call_mode,
        snap.bet_preset_count,
        tuple(snap.bet_presets),
        tuple(snap.bet_preset_amounts),
        snap.to_call,
        snap.opponent_bet,
        snap.hero_street_bet,
        snap.hero_folded,
        snap.opponent_folded,
        snap.hero_checked,
        snap.opponent_checked,
        tuple(snap.board_cards),
        tuple(snap.hero_hole_cards),
        tuple(snap.opponent_hole_cards),
        snap.occupied_seat_count,
        snap.acting_seat_anchor,
        _seats_watch_key(snap.seats),
    )


def _seats_watch_key(seats: dict) -> tuple:
    if not seats:
        return ()
    items = []
    for anchor in sorted(seats.keys(), key=lambda a: int(a) if str(a).isdigit() else 0):
        s = seats[anchor]
        items.append(
            (
                anchor,
                s.occupied,
                s.stack,
                s.street_bet,
                s.folded,
                s.checked,
                s.acting,
                tuple(s.hole_cards),
            )
        )
    return tuple(items)


def run_loop(
    *,
    config_path: Path | None,
    image_path: Path | None,
    fps: float,
    dry_run: bool,
    log_path: Path | None,
    once: bool,
    watch: bool,
    monitor_override: int | None,
    use_cdp: bool,
    dom_first: bool,
    dom_on_change: bool,
    dom_config_path: Path | None,
    cdp_url_override: str | None,
    print_events: bool,
    strategy: str,
    team_config_path: Path | None = None,
) -> int:
    cfg = load_site_config(config_path)
    if monitor_override is not None:
        cfg.monitor_index = monitor_override

    tracker = HandTracker()
    last_action_key: str | None = None
    last_watch_key: tuple | None = None
    act_ready_at: float | None = None
    last_hero_turn_sig: tuple | None = None
    last_delay_sig: tuple | None = None
    preflop_deal_ready_at: float | None = None
    hand_stack_start: float | None = None
    console_preflop_lines: list[str] = []
    console_hand_postflop: bool = False
    console_hand_holes: list[str] = []
    console_preflop_raised: bool = False
    console_preflop_fold_logged: bool = False
    console_showdown_villains: list[tuple[str, list[str]]] = []
    console_showdown_printed: bool = False
    console_button_anchor: int | None = None
    from src.stats.win_screenshot import ShowdownShotBuffer

    showdown_shot_buf = ShowdownShotBuffer()
    if strategy == "chart_preflop":
        decide = decide_chart_preflop_check_down
    elif strategy == "simple_preflop":
        decide = decide_simple_preflop_only
    elif strategy == "hu_preflop":
        decide: Callable[[HandSnapshot], Action] = decide_chart_preflop_or_pair
    elif is_pairs_axs_54s_plus(strategy):
        from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy

        decide = decide_pairs_ak_strategy
    elif strategy in TEAM_ACCOUNTS:
        from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy

        team_cfg = TeamConfig.load(team_account(strategy) or "", path=team_config_path)
        decide = partial(
            decide_team_preflop,
            team=team_cfg,
            fallback=decide_pairs_ak_strategy,
        )
    elif strategy == "pair":
        decide = decide_pair_strategy
    else:
        decide = decide_check_down
    if strategy in TEAM_ACCOUNTS:
        print(
            f"TEAM account={team_cfg.account!r} partner={team_cfg.partner_username!r} "
            f"offset={team_cfg.partner_seat_offset} src={team_cfg.source}"
        )

    human_delay = uses_human_delay(strategy, watch=watch)
    if log_path:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_file = log_path.open("a", encoding="utf-8")
    else:
        log_file = None

    strategy_label = strategy_log_name(strategy)
    if log_file:
        log_file.write(
            json.dumps(
                {
                    "event": "session_start",
                    "strategy": strategy_label,
                    "ts": _utc_ts(),
                }
            )
            + "\n"
        )
        log_file.flush()

    dom_reader: RebetDomReader | None = None
    top_up: TopUpRunner | None = None
    if use_cdp or dom_first:
        dom_cfg = DomConfig.load(dom_config_path)
        if cdp_url_override:
            dom_cfg.cdp_url = cdp_url_override
        dom_reader = RebetDomReader(dom_config=dom_cfg)
        top_up = TopUpRunner(top_up_config_from_dom(dom_cfg))

    if dom_first and dom_reader is None:
        print("ERROR: --dom-first could not initialize CDP reader.")
        return 1

    if dom_first:
        try:
            from src.stats.profit_canvas import ensure_pnl_reload_background

            ensure_pnl_reload_background()
        except Exception:
            pass

    act_mode = dom_first and not watch
    if watch or dom_first:
        if act_mode:
            log_note = f", log {log_path}" if log_path else ""
            delay_note = (
                ", street-timed delay" if strategy in HUMAN_DELAY_STRATEGIES else ""
            )
            compact_log = "" if print_events else " · compact log"
            print(
                f"ACT — {strategy_label}{delay_note}{log_note}{compact_log} "
                f"· CDP {dom_reader.cfg.cdp_url} · Ctrl+C"
            )
            if top_up is not None:
                status = top_up_status_line(
                    buy_in=dom_cfg.top_up_buy_in_chips,
                    threshold=dom_cfg.top_up_threshold,
                    min_players=dom_cfg.min_players_at_table,
                    enabled=dom_cfg.top_up_enabled,
                )
                if status:
                    print("  " + status)
        elif dom_first:
            print("DOM-first mode — Chrome page only (no screen vision).")
            mode = "on DOM change" if dom_on_change else f"fixed {fps} Hz"
            print(f"CDP: {dom_reader.cfg.cdp_url} (page contains {dom_reader.cfg.page_url_contains!r})")
            print(f"DOM poll: {mode} (--fps is heartbeat / max idle interval)")
            if log_path and not print_events:
                print("Watching — events go to log only (Ctrl+C to stop).")
            else:
                print("Watch — JSON on change (Ctrl+C to stop). No mouse clicks unless --execute.")
            if log_path:
                print(f"JSONL log: {log_path.resolve()}")
                print("  Summarize: python tools/summarize_hands.py", log_path)
                print(
                    "  Strategy P&L (all accounts): python tools/strategy_profitability.py --update-canvas",
                )
                if not print_events:
                    print("  (--print-events to mirror JSON to this terminal)")
            else:
                print(
                    "Tip: add --log runs/dom_watch.jsonl so full hands are on disk "
                    "(terminal scrollback is not enough for agents or replay)."
                )
        else:
            from src.vision.ocr import tesseract_available

            status = "ok" if tesseract_available() else "missing — install Tesseract for pot/CALL OCR"
            print(f"Tesseract: {status}")
            print(f"Capture: monitor_index={cfg.monitor_index} table_slot={cfg.table_slot}")
            if dom_reader:
                print(f"DOM/CDP: {dom_reader.cfg.cdp_url} (page contains {dom_reader.cfg.page_url_contains!r})")
            print("Watch — JSON on change (Ctrl+C to stop). No mouse clicks unless --execute.")
        print()

    def grab_frame():
        from src.capture.screen import capture_for_config, load_image, prepare_frame

        if image_path:
            return prepare_frame(load_image(image_path), cfg, from_monitor=False)
        return capture_for_config(cfg)

    def _process_snapshot(raw: HandSnapshot, source: str, frame) -> None:
        nonlocal last_action_key, last_watch_key, act_ready_at
        nonlocal last_hero_turn_sig, last_delay_sig, preflop_deal_ready_at
        nonlocal hand_stack_start, console_preflop_lines, console_hand_postflop
        nonlocal console_hand_holes, console_preflop_raised, console_preflop_fold_logged
        nonlocal console_showdown_villains, console_showdown_printed
        nonlocal console_button_anchor
        if dom_first:
            try:
                from src.stats.profit_canvas import poll_canvas_pnl_reload_request

                poll_canvas_pnl_reload_request(quiet=True)
            except OSError:
                pass
            except Exception:
                pass
        if dom_first and dom_reader is not None and tracker.hand_number > 0:
            from src.stats.capture_next_showdown import capture_next_showdown_armed
            from src.stats.win_screenshot import buffer_showdown_screenshot

            buffer_showdown_screenshot(
                showdown_shot_buf,
                dom_reader,
                raw,
                hand_number=tracker.hand_number,
                log_path=log_path,
                observer_showdown=capture_next_showdown_armed(),
            )

        if strategy in TEAM_ACCOUNTS and len(raw.hero_hole_cards) >= 2:
            from src.team.sync import publish

            publish(team_cfg.account, raw.hero_hole_cards)
        snap, events = tracker.update(raw)
        # Stabilizer wants 2 agreeing frames in live mode.
        if not image_path and not dom_first:
            snap, events2 = tracker.update(raw)
            events.extend(events2)
        elif dom_first:
            snap, events2 = tracker.update(raw)
            events.extend(events2)


        if not watch and not print_events:
            from src.stats.hand_pnl_console import (
                compact_showdown_console_line,
                showdown_villain_hands,
            )

            from src.poker.position_8max import infer_button_from_blinds

            btn = infer_button_from_blinds(snap)
            if btn is not None:
                console_button_anchor = btn
            seen = showdown_villain_hands(snap, button_anchor=console_button_anchor)
            if seen:
                console_showdown_villains = seen
                if not console_showdown_printed and not snap.hero_to_act:
                    line = compact_showdown_console_line(seen)
                    if line:
                        print(line)
                        console_showdown_printed = True

        top_up_paused = False
        top_up_just_completed = False
        if act_mode and not dry_run and top_up is not None and dom_reader is not None:
            top_up_paused = top_up.tick(dom_reader, snap, quiet=watch)
            top_up_done = top_up.consume_completed()
            if top_up_done is not None:
                top_up_just_completed = True
                tracker.note_top_up(
                    top_up_done.stack_before, top_up_done.stack_after
                )
                if log_file:
                    log_file.write(
                        json.dumps(
                            {
                                "event": "top_up",
                                "ts": _utc_ts(),
                                "stack_before": top_up_done.stack_before,
                                "stack_after": top_up_done.stack_after,
                            }
                        )
                        + "\n"
                    )
                    log_file.flush()
                if not watch:
                    print(top_up_done.console_line())

        for ev in events:
            if ev.event == "hand_start":
                if strategy in TEAM_ACCOUNTS:
                    from src.team.sync import clear

                    clear(team_cfg.account)
                preflop_deal_ready_at = time.monotonic() + PREFLOP_DEAL_GRACE_S
                hand_stack_start = _hero_stack_chips(snap)
                console_preflop_lines = []
                console_hand_postflop = False
                console_hand_holes = (
                    list(snap.hero_hole_cards) if len(snap.hero_hole_cards) >= 2 else []
                )
                console_preflop_raised = False
                console_preflop_fold_logged = False
                console_showdown_villains = []
                console_showdown_printed = False
                console_button_anchor = None
                showdown_shot_buf.clear()
            elif ev.event == "hand_end":
                preflop_deal_ready_at = time.monotonic() + PREFLOP_DEAL_GRACE_S
                compact_end = not watch and not print_events
                saw_flop = (
                    ev.pnl_hero_saw_flop
                    if ev.pnl_hero_saw_flop is not None
                    else tracker.hero_saw_flop
                )
                from src.stats.hand_pnl_console import (
                    compact_pnl_hole_cards,
                    compact_preflop_recap_at_hand_end,
                    hand_pnl_console_line,
                    hand_pnl_console_visible,
                    hand_pnl_skip_top_up_artifact,
                )

                show_pnl_console = False
                preflop_lines_to_print = list(console_preflop_lines)
                holes_this_hand = list(console_hand_holes)
                played_postflop = console_hand_postflop
                showdown_villains_this_hand = list(console_showdown_villains)
                showdown_already_printed = console_showdown_printed
                console_preflop_lines = []
                console_hand_postflop = False
                console_hand_holes = []
                console_preflop_raised = False
                console_preflop_fold_logged = False
                console_showdown_villains = []
                console_showdown_printed = False
                from src.poker.position_8max import infer_bb_size

                end_stack = _hero_stack_chips(snap)
                bb = infer_bb_size(snap)
                if (
                    hand_stack_start is not None
                    and end_stack is not None
                    and bb is not None
                    and bb > 0.01
                ):
                    stack_open = (
                        ev.pnl_stack_open
                        if ev.pnl_stack_open is not None
                        else tracker.hand_pnl_stack_open
                    )
                    start_stack = stack_open or hand_stack_start
                    buy_in_excluded = (
                        ev.pnl_buy_in_excluded_chips
                        if ev.pnl_buy_in_excluded_chips is not None
                        else tracker.hand_pnl_buy_in_chips
                    )
                    max_pot = (
                        ev.pnl_max_pot
                        if ev.pnl_max_pot is not None
                        else tracker.hand_pnl_max_pot
                    )
                    invested = (
                        ev.pnl_hero_invested_chips
                        if ev.pnl_hero_invested_chips is not None
                        else tracker._hero_invested_chips()
                    )
                    profit_chips = None
                    if stack_open is not None:
                        profit_chips = end_stack - stack_open - buy_in_excluded
                    elif start_stack is not None:
                        profit_chips = end_stack - start_stack - buy_in_excluded
                    if top_up_just_completed:
                        profit_chips = None
                    elif profit_chips is not None and abs(profit_chips) < 0.05:
                        profit_chips = 0.0
                    if profit_chips is not None:
                        skip_console_artifact = hand_pnl_skip_top_up_artifact(
                            saw_flop=saw_flop,
                            profit_chips=profit_chips,
                            bb_size=bb,
                            max_pot=max_pot or 0.0,
                            buy_in_excluded_chips=buy_in_excluded,
                            hero_invested_chips=invested,
                        )
                        show_pnl_console = (
                            hand_pnl_console_visible(
                                saw_flop=saw_flop,
                                profit_chips=profit_chips,
                                bb_size=bb,
                                hero_invested_chips=invested,
                            )
                            and not skip_console_artifact
                        )
                        if (
                            compact_end
                            and show_pnl_console
                            and compact_preflop_recap_at_hand_end(
                                played_postflop=played_postflop,
                                preflop_lines=preflop_lines_to_print,
                            )
                        ):
                            for line in preflop_lines_to_print:
                                print(line)
                        ts = _utc_ts()
                        pnl_payload = {
                            "event": "hand_pnl",
                            "strategy": strategy_label,
                            "source": source,
                            "ts": ts,
                            "hero_saw_flop": saw_flop,
                            "hand_number": ev.hand_number,
                            "hero_stack_start": start_stack,
                            "hero_stack_end": end_stack,
                            "profit_chips": profit_chips,
                            "buy_in_excluded_chips": buy_in_excluded,
                            "hand_max_pot": max_pot,
                            "hero_invested_chips": invested,
                            "bb_size": bb,
                            "profit_bb": profit_chips / bb,
                        }
                        if ev.action_line:
                            pnl_payload["hand_history"] = ev.action_line
                        from src.stats.capture_next_showdown import (
                            capture_next_showdown_armed,
                            consume_capture_next_showdown_flag,
                        )
                        from src.stats.capture_next_win import (
                            capture_next_win_armed,
                            consume_capture_next_win_flag,
                        )
                        from src.stats.strategy_pnl import DAILY_BIG_HAND_MIN_BB
                        from src.stats.win_screenshot import (
                            capture_big_win_screenshot,
                            capture_win_screenshot,
                            dashboard_showdown_capture_ready,
                            hand_reached_showdown,
                            observer_showdown_capture_ready,
                        )

                        if dom_first and dom_reader is not None:
                            sd_armed = capture_next_showdown_armed()
                            win_armed = capture_next_win_armed()
                            won_big = profit_chips > 0 and profit_chips > bb * (
                                DAILY_BIG_HAND_MIN_BB
                            )
                            shot = None
                            if won_big:
                                shot = showdown_shot_buf.take_for_hand(
                                    ev.hand_number
                                )
                                if not shot:
                                    shot = capture_big_win_screenshot(
                                        dom_reader,
                                        log_path=log_path,
                                        hand_number=ev.hand_number,
                                        ts=ts,
                                    )
                                if shot:
                                    pnl_payload["win_screenshot"] = shot
                                    print(
                                        f"★ Big win screenshot (+{profit_chips / bb:.1f} bb)"
                                    )
                                if sd_armed:
                                    consume_capture_next_showdown_flag()
                            elif win_armed and profit_chips > 0:
                                shot = showdown_shot_buf.take_for_hand(
                                    ev.hand_number
                                )
                                if not shot:
                                    shot = capture_big_win_screenshot(
                                        dom_reader,
                                        log_path=log_path,
                                        hand_number=ev.hand_number,
                                        ts=ts,
                                    )
                                if shot:
                                    pnl_payload["win_screenshot"] = shot
                                    pnl_payload["dashboard_screenshot"] = True
                                    consume_capture_next_win_flag()
                                    print(
                                        f"★ Dashboard test screenshot saved ({profit_chips / bb:.1f} bb)"
                                    )
                            elif sd_armed:
                                shot = showdown_shot_buf.take_for_hand(
                                    ev.hand_number,
                                    showdown_test_only=True,
                                )
                                if not shot:
                                    shot = showdown_shot_buf.take_for_hand(
                                        ev.hand_number
                                    )
                                if not shot and (
                                    observer_showdown_capture_ready(snap)
                                    or dashboard_showdown_capture_ready(snap)
                                    or hand_reached_showdown(snap)
                                ):
                                    shot = capture_win_screenshot(
                                        dom_reader,
                                        log_path=log_path,
                                        hand_number=ev.hand_number,
                                        ts=ts,
                                    )
                                if shot:
                                    pnl_payload["win_screenshot"] = shot
                                    pnl_payload["dashboard_screenshot"] = True
                                    consume_capture_next_showdown_flag()
                                    print(
                                        "★ Dashboard test screenshot saved (showdown)"
                                    )
                        if log_file:
                            log_file.write(json.dumps(pnl_payload) + "\n")
                            log_file.flush()
                        if saw_flop:
                            try:
                                _append_flop_review(pnl_payload, snap)
                            except OSError:
                                pass
                        if compact_end and show_pnl_console:
                            pnl_holes = compact_pnl_hole_cards(
                                played_postflop=played_postflop,
                                hole_cards=holes_this_hand,
                            )
                            print(
                                hand_pnl_console_line(
                                    profit_chips, bb, hole_cards=pnl_holes
                                )
                            )
                        if compact_end and not showdown_already_printed:
                            from src.stats.hand_pnl_console import (
                                compact_showdown_console_line,
                            )

                            showdown_line = compact_showdown_console_line(
                                showdown_villains_this_hand
                            )
                            if showdown_line:
                                print(showdown_line)
                if log_file:
                    try:
                        from src.stats.profit_canvas import (
                            refresh_profit_dashboard_from_runs,
                        )

                        refresh_profit_dashboard_from_runs(quiet=True)
                    except OSError:
                        pass
                hand_stack_start = None
            if (
                not watch
                and not print_events
                and ev.event == "seat_action"
                and not snap.hero_folded
                and len(snap.hero_hole_cards) >= 2
            ):
                from src.stats.hand_pnl_console import (
                    compact_seat_action_console_line,
                )

                action_line = compact_seat_action_console_line(
                    snap, ev, button_anchor=console_button_anchor
                )
                if action_line:
                    if snap.street == "preflop" and not console_hand_postflop:
                        console_preflop_lines.append(action_line)
                    else:
                        print(action_line)
            line = json.dumps({"source": source, **ev.to_dict()})
            if print_events:
                print(line)
            if log_file:
                log_file.write(line + "\n")
                log_file.flush()

        hand_ended = any(ev.event == "hand_end" for ev in events)
        if (
            not hand_ended
            and len(snap.hero_hole_cards) >= 2
        ):
            console_hand_holes = list(snap.hero_hole_cards)

        watch_key = _snapshot_key(snap)
        if watch and watch_key != last_watch_key:
            payload = {"source": source, "snapshot": snap.to_dict()}
            if print_events:
                print(json.dumps(payload))
            if log_file:
                log_file.write(json.dumps(payload) + "\n")
                log_file.flush()
            last_watch_key = watch_key

        compact_console = not watch and not print_events
        if compact_console and _played_postflop(snap) and not console_hand_postflop:
            for line in console_preflop_lines:
                print(line)
            console_preflop_lines = []
            console_hand_postflop = True

        if not snap.hero_to_act:
            if last_action_key is not None:
                last_action_key = None
            act_ready_at = None
            last_hero_turn_sig = None
            last_delay_sig = None
        if top_up_paused:
            if not watch:
                print("… top_up_paused")
            return
        if watch or not snap.hero_to_act:
            return

        turn_sig = (
            snap.street,
            snap.board_card_count,
            tuple(snap.board_cards),
            tuple(snap.hero_hole_cards),
            snap.check_call_mode,
            tuple(snap.action_labels),
        )

        if snap.hero_to_act and len(snap.hero_hole_cards) < 2:
            if is_preflop_spot(snap):
                return
            if (
                preflop_deal_ready_at is not None
                and time.monotonic() < preflop_deal_ready_at
                and _hero_first_to_act_preflop(snap)
            ):
                return

        action = decide(snap)
        if action.kind == ActionKind.NONE:
            global _wait_reason, _wait_since, _wait_printed
            now = time.monotonic()
            if action.reason != _wait_reason:
                _wait_reason = action.reason
                if _wait_since is None:
                    _wait_since = now
                _wait_printed = 0.0
            held = now - (_wait_since if _wait_since is not None else now)
            if not watch and now - _wait_printed >= 1.0:
                _wait_printed = now
                print(f"… {action.reason} ({held:.1f}s)")
            return
        _wait_reason = None
        _wait_since = None
        action_key = f"{snap.street}:{action.kind}:{action.reason}"
        if action_key == last_action_key:
            now = time.monotonic()
            tag = f"dedupe:{action_key}"
            if _wait_reason != tag:
                _wait_reason = tag
                _wait_since = now
                _wait_printed = 0.0
            held = now - (_wait_since if _wait_since is not None else now)
            if not watch and now - _wait_printed >= 1.0:
                _wait_printed = now
                print(f"… ready but not clicking: {action.reason} ({held:.1f}s)")
            return

        if human_delay:
            delay_sig = (turn_sig, action_key)
            if act_ready_at is None or delay_sig != last_delay_sig:
                act_ready_at = time.monotonic() + human_act_delay_s(
                    snap.street, action.kind, strategy=strategy, reason=action.reason
                )
                last_delay_sig = delay_sig
                last_hero_turn_sig = turn_sig
            if time.monotonic() < act_ready_at:
                return

        payload = {
            "source": source,
            "strategy": strategy_label,
            "decision": action.kind.value,
            "reason": action.reason,
            "snapshot": snap.to_dict(),
        }
        if print_events:
            _print_json(payload)
        elif compact_console:
            from src.stats.hand_pnl_console import compact_decision_console_line

            decision_line = compact_decision_console_line(
                snap, action, button_anchor=console_button_anchor
            )
            if is_preflop_spot(snap):
                from src.stats.hand_pnl_console import (
                    compact_preflop_fold_console_visible,
                )

                show_preflop_fold = (
                    action.kind == ActionKind.FOLD
                    and compact_preflop_fold_console_visible(
                        reason=action.reason,
                        preflop_3bet=bool(snap.preflop_3bet),
                        raised_this_hand=console_preflop_raised,
                    )
                )
                if action.kind != ActionKind.FOLD or show_preflop_fold:
                    console_preflop_lines.append(decision_line)
                console_preflop_fold_logged = show_preflop_fold
                if action.kind == ActionKind.RAISE:
                    console_preflop_raised = True
            else:
                print(decision_line)
        if log_file:
            log_file.write(json.dumps(payload) + "\n")
            log_file.flush()
        if dom_first and dom_reader is not None:
            from src.actuation.dom_clicker import execute_dom_action

            result = execute_dom_action(
                dom_reader,
                action,
                check_call_mode=snap.check_call_mode,
                dry_run=dry_run,
            )
            if result and (print_events or compact_console):
                tag = "would click" if dry_run else "clicked"
                ok = "ok" if result.ok else f"fail:{result.reason}"
                click_line = f"   {tag} {result.label or action.kind.value} ({ok})"
                if print_events or console_hand_postflop or not is_preflop_spot(snap):
                    print(click_line)
                elif compact_console and (
                    action.kind != ActionKind.FOLD or console_preflop_fold_logged
                ):
                    console_preflop_lines.append(click_line)
            if result is None or result.ok or action.kind not in (
                ActionKind.RAISE,
                ActionKind.BET_HALF_POT,
                ActionKind.BET_POT_PERCENT,
            ):
                tracker.note_premium_top_set_flop_action(
                    reason=action.reason, street=snap.street
                )
                last_action_key = action_key
        else:
            from src.actuation.clicker import execute_action

            pt = execute_action(frame, cfg, action, dry_run=dry_run)
            if pt and (print_events or compact_console):
                click_line = (
                    f"{'[dry-run] would click' if dry_run else 'clicked'} check/call @ {pt}"
                )
                if print_events or console_hand_postflop or not is_preflop_spot(snap):
                    print(click_line)
                elif compact_console and (
                    action.kind != ActionKind.FOLD or console_preflop_fold_logged
                ):
                    console_preflop_lines.append(click_line)
            tracker.note_premium_top_set_flop_action(
                reason=action.reason, street=snap.street
            )
            last_action_key = action_key

    def handle_dom_tick(frame) -> None:
        assert dom_reader is not None
        dom_snap = dom_reader.read()
        source = "dom" if dom_snap else f"dom_miss:{dom_reader.last_error or 'unknown'}"
        raw = snapshot_from_dom(dom_snap)
        _process_snapshot(raw, source, frame)

    def handle_frame(frame, source: str) -> None:
        from src.analyze import analyze_frame
        from src.dom.merge import merge_vision_dom

        raw = analyze_frame(frame, cfg)
        if dom_reader and not dom_first:
            dom_snap = dom_reader.read()
            raw = merge_vision_dom(raw, dom_snap)
            source = f"{source}+dom" if dom_snap else f"{source}+dom_miss"
        _process_snapshot(raw, source, frame)

    dom_last_rev: int | None = None
    dom_last_read_at = 0.0
    if dom_first and dom_reader and dom_on_change:
        dom_reader.ensure_dom_observer()

    try:
        while True:
            frame = None
            if dom_first:
                heartbeat_s = 1.0 / max(fps, 0.5)
                if dom_on_change and dom_reader and not once:
                    rev = dom_reader.dom_revision()
                    now = time.monotonic()
                    due_heartbeat = (now - dom_last_read_at) >= heartbeat_s
                    if rev is not None and (rev != dom_last_rev or due_heartbeat):
                        handle_dom_tick(frame)
                        dom_last_rev = rev
                        dom_last_read_at = now
                        time.sleep(0.02)
                    else:
                        time.sleep(0.05)
                else:
                    handle_dom_tick(frame)
                    if dom_reader:
                        dom_last_rev = dom_reader.dom_revision()
                    dom_last_read_at = time.monotonic()
                    if not once:
                        time.sleep(heartbeat_s)
            else:
                frame = grab_frame()
                handle_frame(frame, source=str(image_path) if image_path else "live")
                if once:
                    break
                if image_path and not dom_first:
                    break
                time.sleep(1.0 / max(fps, 0.5))
            if once:
                break
            if image_path and not dom_first:
                break
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        if dom_reader:
            dom_reader.close()
        if log_file:
            log_file.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RebetKiller — analyze table, optional check-down.")
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT / "config" / "sites" / "rebet_chrome_vertical.json",
        help="Site profile (default: Chrome vertical fullscreen).",
    )
    parser.add_argument("--image", type=Path, help="Analyze a screenshot instead of live capture.")
    parser.add_argument("--fps", type=float, default=2.0, help="Capture rate for live mode.")
    parser.add_argument("--monitor", type=int, help="Override config monitor_index.")
    parser.add_argument("--live", action="store_true", help="Capture from screen.")
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Live read-only: print JSON state when it changes (no clicks).",
    )
    parser.add_argument("--execute", action="store_true", help="Actually click (not used with --watch).")
    parser.add_argument(
        "--strategy",
        choices=(
            "check_down",
            "pair",
            "hu_preflop",
            "chart_preflop",
            "simple_preflop",
            "pairs_Axs_54s+",
            "pairs_ak",
            "team_bobbymack",
            "team_johnbowerisanit",
            "team_vishy",
            "team_robjungle",
        ),
        default="check_down",
        help=(
            "chart_preflop = 8-max chart preflop + check-down postflop; "
            "simple_preflop = simple open/defend preflop only (no postflop clicks); "
            "pairs_Axs_54s+ = 22-JJ, suited Axs + 54s+, QQ+/AK (pairs_ak alias); "
            "hu_preflop = chart preflop + pair postflop; pair; check_down."
        ),
    )
    parser.add_argument(
        "--team-config",
        type=Path,
        default=ROOT / "config" / "team" / "team.json",
        help="Two-account team config (partner username, seat offset, sizing).",
    )
    parser.add_argument("--log", type=Path, help="Append JSONL events to this file.")
    parser.add_argument(
        "--print-events",
        action="store_true",
        help="Mirror JSON events to stdout (default: off when --log is set).",
    )
    parser.add_argument("--once", action="store_true", help="Single frame then exit.")
    parser.add_argument(
        "--cdp",
        action="store_true",
        help="Merge DOM into vision (screen capture still required).",
    )
    parser.add_argument(
        "--dom-first",
        action="store_true",
        help="State from Chrome DOM only; no vision/OCR (requires debug port).",
    )
    parser.add_argument(
        "--dom-config",
        type=Path,
        default=ROOT / "config" / "dom" / "rebet.json",
        help="CDP URL and page filter for DOM reader.",
    )
    parser.add_argument("--cdp-url", help="Override cdp_url in dom config (e.g. http://127.0.0.1:9222).")
    parser.add_argument(
        "--dom-on-change",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="DOM-first: snapshot when table HTML changes (default). Use --no-dom-on-change for timer-only.",
    )
    args = parser.parse_args(argv)

    if args.dom_first and args.cdp:
        print("Note: --dom-first ignores --cdp merge (DOM only).")
    if args.dom_first and args.image:
        print("Note: --dom-first ignores --image.")
    if args.watch and args.execute:
        print("--watch ignores --execute (read-only).")
    dry_run = not args.execute

    if args.dom_first:
        args.cdp = False
        if args.execute:
            args.watch = False
        elif not args.watch and not args.once:
            args.watch = True
    elif args.cdp and not (args.live or args.watch or args.once):
        print("Note: --cdp merges into vision; enabling --live capture.")
        args.live = True

    image = args.image if not args.dom_first else None
    live = args.live or args.watch
    if image is None and not live and not args.dom_first:
        sample = ROOT / "tests" / "fixtures" / "sample_table.png"
        if sample.exists():
            image = sample
            print(f"Using fixture {sample} (pass --live or --watch for screen capture)")

    if args.execute and not dry_run and not args.dom_first:
        print("WARNING: --execute enabled; fail-safe: move mouse to top-left corner.")

    print_events = args.print_events or args.log is None

    return run_loop(
        config_path=args.config,
        image_path=image,
        fps=args.fps,
        dry_run=dry_run,
        log_path=args.log,
        once=args.once or (image is not None and not args.watch),
        watch=args.watch,
        monitor_override=args.monitor,
        use_cdp=args.cdp,
        dom_first=args.dom_first,
        dom_on_change=args.dom_on_change,
        dom_config_path=args.dom_config,
        cdp_url_override=args.cdp_url,
        print_events=print_events,
        strategy=args.strategy,
        team_config_path=args.team_config,
    )


if __name__ == "__main__":
    sys.exit(main())