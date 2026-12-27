from pathlib import Path
import json

ROOT = Path(".")
if not (ROOT / "src/main.py").is_file():
    raise SystemExit("run me from the repo root")

MODULE = r'''"""Two-account team preflop. Role is derived per hand, not per process.

Premium (QQ+) limps, then re-raises the partner's raise to 75% pot. Otherwise
hero is the aggressor: open 4bb with any two, 50% pot squeeze if a third party
raises, fold to the partner's re-raise.

force_premium skips the QQ+ gate so the first account to act takes the premium
line with any two cards (testing only).

Partner recognition needs BOTH a username match and the configured seat offset
(4 = directly across in 8-max). Anything outside the scripted line falls
through to the caller's normal strategy.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal

from src.config import ROOT
from src.decision.action import Action, ActionKind
from src.decision.chart_preflop import is_preflop_spot
from src.decision.pair_strategy import _can_check, _facing_bet
from src.poker.hole_cards import hole_cards_key
from src.poker.position_8max import infer_bb_size
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

Role = Literal["aggressor", "premium"]
PREMIUM_KEYS = frozenset({"AA", "KK", "QQ"})
DEFAULT_CFG_PATH = ROOT / "config" / "team" / "team.json"

Fallback = Callable[[HandSnapshot], Action] | None


@dataclass(frozen=True)
class TeamConfig:
    account: str
    hero_username: str = ""
    partner_username: str = ""
    partner_seat_offset: int = 4
    open_to_bb: float = 4.0
    squeeze_pct_pot: int = 50
    premium_reraise_pct_pot: int = 75
    require_partner_name: bool = True
    strict_hero_name: bool = True
    force_premium: bool = False
    seat_anchors_clockwise: tuple[int, ...] = (1, 2, 3, 4, 5, 6, 7, 8)
    source: str = "default"

    @classmethod
    def load(cls, account: str, *, path: Path | None = None) -> TeamConfig:
        cfg_path = path or DEFAULT_CFG_PATH
        if not cfg_path.is_file():
            return cls(account=account, source=f"missing:{cfg_path}")
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        mine = (data.get("accounts") or {}).get(account) or {}
        clockwise = data.get("seat_anchors_clockwise") or [1, 2, 3, 4, 5, 6, 7, 8]
        return cls(
            account=account,
            hero_username=str(mine.get("username", account)),
            partner_username=str(mine.get("partner", "")),
            partner_seat_offset=int(data.get("partner_seat_offset", 4)),
            open_to_bb=float(data.get("open_to_bb", 4.0)),
            squeeze_pct_pot=int(data.get("squeeze_pct_pot", 50)),
            premium_reraise_pct_pot=int(data.get("premium_reraise_pct_pot", 75)),
            require_partner_name=bool(data.get("require_partner_name", True)),
            strict_hero_name=bool(data.get("strict_hero_name", True)),
            force_premium=bool(data.get("force_premium", False)),
            seat_anchors_clockwise=tuple(int(x) for x in clockwise),
            source=str(cfg_path),
        )


def _anchor_int(anchor: str | None) -> int | None:
    if anchor is None:
        return None
    try:
        return int(anchor)
    except (TypeError, ValueError):
        return None


def _hero_seat(snapshot: HandSnapshot) -> SeatSnapshot | None:
    for seat in snapshot.seats.values():
        if seat.is_hero:
            return seat
    return None


def _partner_seat(snapshot: HandSnapshot, team: TeamConfig) -> SeatSnapshot | None:
    """Seat at the configured offset, and only if the display name matches."""
    hero = _hero_seat(snapshot)
    if hero is None:
        return None
    hero_anchor = _anchor_int(hero.anchor)
    if hero_anchor is None:
        return None
    seq = team.seat_anchors_clockwise
    if hero_anchor not in seq:
        return None
    want = seq[(seq.index(hero_anchor) + team.partner_seat_offset) % len(seq)]
    seat = snapshot.seats.get(str(want))
    if seat is None or not seat.occupied:
        return None
    if team.require_partner_name and team.partner_username:
        name = (seat.name or "").strip().lower()
        if not name or name != team.partner_username.strip().lower():
            return None
    return seat


def _hero_name_ok(snapshot: HandSnapshot, team: TeamConfig) -> bool:
    if not (team.strict_hero_name and team.hero_username):
        return True
    hero = _hero_seat(snapshot)
    if hero is None or not hero.name:
        return True
    return hero.name.strip().lower() == team.hero_username.strip().lower()


def _last_raiser_anchor(
    snapshot: HandSnapshot, *, bb_size: float, prefer: str | None = None
) -> str | None:
    """Anchor holding the largest wager above the BB (None = unraised)."""
    threshold = (bb_size if bb_size > 0 else 1.0) + 0.02
    best_bet = threshold
    at_max: list[str] = []
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded:
            continue
        bet = seat.street_bet or 0.0
        if bet > best_bet + 0.01:
            best_bet = bet
            at_max = [seat.anchor]
        elif abs(bet - best_bet) <= 0.01 and bet > threshold:
            at_max.append(seat.anchor)
    if not at_max:
        return None
    if prefer is not None and prefer in at_max:
        return prefer
    return at_max[0]


def _hero_raised(snapshot: HandSnapshot, bb: float) -> bool:
    hero = _hero_seat(snapshot)
    return hero is not None and (hero.street_bet or 0.0) > bb + 0.02


def _partner_at_bb(partner: SeatSnapshot, bb: float) -> bool:
    return abs((partner.street_bet or 0.0) - bb) <= 0.03


def _raise_to_bb(snapshot: HandSnapshot, bb: float, team: TeamConfig, reason: str) -> Action:
    stack = (_hero_seat(snapshot) or SeatSnapshot(anchor="0")).stack
    if stack is not None and stack > 0 and bb * team.open_to_bb >= stack:
        return Action(ActionKind.RAISE, f"{reason}_jam", raise_to_bb=team.open_to_bb)
    return Action(ActionKind.RAISE, reason, raise_to_bb=team.open_to_bb)


def _raise_pct(snapshot: HandSnapshot, pct: int, reason: str) -> Action:
    stack = (_hero_seat(snapshot) or SeatSnapshot(anchor="0")).stack
    if stack is not None and stack > 0 and (snapshot.pot or 0.0) * (pct / 100.0) >= stack:
        return Action(ActionKind.RAISE, f"{reason}_jam", raise_pot_percent=pct)
    return Action(ActionKind.RAISE, reason, raise_pot_percent=pct)


def _fallback(snapshot: HandSnapshot, fallback: Fallback, reason: str) -> Action:
    if fallback is None:
        from src.decision.check_down import decide_check_down

        fallback = decide_check_down
    action = fallback(snapshot)
    if action.kind == ActionKind.NONE:
        return action
    return Action(
        action.kind,
        f"{reason}|{action.reason}",
        action.raise_to_bb,
        action.raise_pot_percent,
    )


def _role_for_hand(
    snapshot: HandSnapshot,
    partner: SeatSnapshot,
    raiser: str | None,
    bb: float,
    team: TeamConfig,
) -> tuple[Role | None, str]:
    """Role from hero's own cards and the partner's action. None = normal rules."""
    premium_hand = hole_cards_key(snapshot.hero_hole_cards) in PREMIUM_KEYS
    if not premium_hand and not team.force_premium:
        return "aggressor", "team_aggressor"
    if _hero_raised(snapshot, bb):
        return None, "team_premium_already_raised"
    if raiser is None:
        if _partner_at_bb(partner, bb):
            return "aggressor", "team_aggressor_partner_limped"
        return "premium", ("team_premium" if premium_hand else "team_premium_forced")
    if raiser == partner.anchor:
        return "premium", "team_premium_3bet"
    return None, "team_third_party_raise"


def _aggressor(
    snapshot: HandSnapshot,
    partner: SeatSnapshot,
    raiser: str | None,
    bb: float,
    team: TeamConfig,
    role_reason: str,
) -> Action:
    if raiser == partner.anchor:
        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_3bet")
    if raiser is None:
        return _raise_to_bb(snapshot, bb, team, f"{role_reason}_open_4bb")
    return _raise_pct(snapshot, team.squeeze_pct_pot, f"{role_reason}_squeeze_{raiser}")


def _premium(
    snapshot: HandSnapshot,
    partner: SeatSnapshot,
    raiser: str | None,
    team: TeamConfig,
    fallback: Fallback,
    role_reason: str,
) -> Action:
    if raiser == partner.anchor:
        return _raise_pct(snapshot, team.premium_reraise_pct_pot, f"{role_reason}_3bet_75")
    if raiser is None:
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, f"{role_reason}_limp_check")
        if _facing_bet(snapshot):
            return Action(ActionKind.CALL, f"{role_reason}_limp_call")
        return Action(ActionKind.CALL, f"{role_reason}_limp_call_heuristic")
    return _fallback(snapshot, fallback, f"{role_reason}_third_party_{raiser}")


def decide_team_preflop(
    snapshot: HandSnapshot,
    *,
    team: TeamConfig,
    fallback: Fallback = None,
) -> Action:
    if not snapshot.hero_to_act:
        return Action(ActionKind.NONE, "team_waiting")
    if not is_preflop_spot(snapshot):
        return _fallback(snapshot, fallback, "team_postflop")
    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "team_unknown_hole_cards")
    if not _hero_name_ok(snapshot, team):
        return _fallback(snapshot, fallback, "team_hero_name_mismatch")

    partner = _partner_seat(snapshot, team)
    if partner is None:
        return _fallback(snapshot, fallback, "team_no_partner")
    if partner.folded:
        return _fallback(snapshot, fallback, "team_partner_folded")

    bb = infer_bb_size(snapshot)
    raiser = _last_raiser_anchor(snapshot, bb_size=bb, prefer=partner.anchor)
    role, role_reason = _role_for_hand(snapshot, partner, raiser, bb, team)
    if role is None:
        return _fallback(snapshot, fallback, role_reason)
    if role == "aggressor":
        return _aggressor(snapshot, partner, raiser, bb, team, role_reason)
    return _premium(snapshot, partner, raiser, team, fallback, role_reason)
'''

TESTS = r'''from src.decision.action import Action, ActionKind
from src.decision.team_preflop import TeamConfig, decide_team_preflop
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

HERO = "1"
PARTNER = "5"
THIRD = "3"


def _stub(snap: HandSnapshot) -> Action:
    return Action(ActionKind.FOLD, "stub_normal")


def _cfg(account: str, **kw) -> TeamConfig:
    other = "johnbowerisanit" if account == "bobbymack" else "bobbymack"
    base = dict(account=account, hero_username=account, partner_username=other)
    base.update(kw)
    return TeamConfig(**base)


def _snap(
    *,
    hero_cards=("Ah", "Ad"),
    hero_bet=0.0,
    partner_bet=0.0,
    third_bet=0.0,
    partner_folded=False,
    hero_name="johnbowerisanit",
    partner_name="bobbymack",
    partner_anchor=PARTNER,
    check_call_mode="call",
    labels=("FOLD", "CALL", "RAISE"),
    pot=3.0,
    **kw,
):
    seats = {
        "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=1.0, name="sb"),
        THIRD: SeatSnapshot(anchor=THIRD, occupied=True, stack=100.0, street_bet=third_bet, name="third"),
        "4": SeatSnapshot(anchor="4", occupied=True, stack=100.0, name="empty4"),
        HERO: SeatSnapshot(anchor=HERO, occupied=True, stack=100.0, street_bet=hero_bet, is_hero=True, name=hero_name),
        partner_anchor: SeatSnapshot(
            anchor=partner_anchor, occupied=True, stack=100.0,
            street_bet=partner_bet, folded=partner_folded, name=partner_name,
        ),
        "7": SeatSnapshot(anchor="7", occupied=True, stack=100.0, street_bet=2.0, name="bb"),
    }
    base = dict(
        street="preflop", board_card_count=0, pot=pot, hero_to_act=True,
        action_labels=list(labels), check_call_mode=check_call_mode,
        hero_hole_cards=list(hero_cards), seats=seats, occupied_seat_count=6,
    )
    base.update(kw)
    return HandSnapshot(**base)


def test_premium_limps_when_first():
    act = decide_team_preflop(_snap(), team=_cfg("johnbowerisanit"), fallback=_stub)
    assert act.kind == ActionKind.CALL
    assert act.reason.endswith("_limp_call")


def test_premium_checks_in_bb():
    act = decide_team_preflop(
        _snap(hero_bet=2.0, check_call_mode="check", labels=("FOLD", "CHECK", "RAISE")),
        team=_cfg("johnbowerisanit"), fallback=_stub,
    )
    assert act.kind == ActionKind.CHECK


def test_premium_three_bets_partner_open():
    act = decide_team_preflop(
        _snap(partner_bet=8.0, pot=11.0), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75


def test_premium_falls_back_on_third_party_raise():
    act = decide_team_preflop(
        _snap(third_bet=8.0, pot=11.0), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason.startswith("team_third_party_raise|")


def test_non_premium_is_aggressor_by_default():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d")), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason == "team_aggressor_open_4bb"


def test_aggressor_folds_to_partner_three_bet():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), hero_bet=8.0, partner_bet=26.0, pot=30.0),
        team=_cfg("bobbymack"), fallback=_stub,
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason.endswith("_fold_to_3bet")


def test_aggressor_squeezes_over_third_party_raise():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), partner_bet=2.0, third_bet=8.0, pot=11.0),
        team=_cfg("bobbymack"), fallback=_stub,
    )
    assert act.raise_pot_percent == 50


def test_force_premium_limps_with_trash():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d")),
        team=_cfg("johnbowerisanit", force_premium=True), fallback=_stub,
    )
    assert act.kind == ActionKind.CALL
    assert "forced" in act.reason


def test_force_premium_bb_becomes_aggressor_over_limp():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), hero_bet=2.0, partner_bet=2.0),
        team=_cfg("bobbymack", force_premium=True), fallback=_stub,
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_to_bb == 4.0


def test_force_premium_three_bets_partner():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), partner_bet=8.0, pot=11.0),
        team=_cfg("johnbowerisanit", force_premium=True), fallback=_stub,
    )
    assert act.raise_pot_percent == 75


def test_partner_at_wrong_offset_falls_back():
    act = decide_team_preflop(
        _snap(partner_anchor="4"), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason.startswith("team_no_partner|")


def test_name_mismatch_at_offset_falls_back():
    act = decide_team_preflop(
        _snap(partner_name="someoneelse"), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason.startswith("team_no_partner|")


def test_partner_folded_falls_back():
    act = decide_team_preflop(
        _snap(partner_folded=True), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason.startswith("team_partner_folded|")


def test_postflop_delegates():
    act = decide_team_preflop(
        _snap(street="flop", board_card_count=3, board_cards=["Kh", "7d", "2c"],
              confidence={"board_cards_dom": 1.0}),
        team=_cfg("johnbowerisanit"), fallback=_stub,
    )
    assert act.reason.startswith("team_postflop|")
'''

LAUNCHER = r'''# TEAM — johnbowerisanit on Brave Private :9224.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller · TEAM johnbowerisanit :9224" `
    -LogPath "runs\team_johnbowerisanit.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "team_johnbowerisanit",
    "--dom-config", "config\dom\rebet_brave_private.json",
    "--cdp-url", "http://127.0.0.1:9224",
    "--log", "runs\team_johnbowerisanit.jsonl"
)
'''


def write(path: str, text: str) -> None:
    p = Path(path)
    if p.is_file() and p.stat().st_size > 0:
        print(f"skip (exists): {path}")
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    print(f"wrote: {path}")


write("src/decision/team_preflop.py", MODULE)
write("tests/test_team_preflop.py", TESTS)
write("tools/run_bot_team_johnbowerisanit.ps1", LAUNCHER)

nested = Path("tools/tools")
if nested.is_dir():
    for f in nested.iterdir():
        dest = Path("tools") / f.name
        if f.is_file() and not dest.exists() and f.stat().st_size > 0:
            f.write_bytes(f.read_bytes())
            print(f"moved out: {dest}")
    if not any(p.stat().st_size > 0 for p in nested.iterdir()):
        nested.rmdir()
        print("removed empty tools/tools")

# --- main.py -------------------------------------------------------------
mp = Path("src/main.py")
s = mp.read_text(encoding="utf-8")
if "TEAM_ACCOUNTS" in s:
    print("skip: main.py already patched")
else:
    nl = "\r\n" if "\r\n" in s else "\n"

    def sub(old: str, new: str) -> None:
        global s
        if s.count(old) != 1:
            raise SystemExit(f"anchor not unique in main.py: {old[:60]!r}")
        s = s.replace(old, new, 1)

    sub("from datetime import datetime, timezone",
        "from datetime import datetime, timezone" + nl + "from functools import partial")
    sub("from src.strategy.strategy_names import is_pairs_axs_54s_plus, strategy_log_name",
        nl.join([
            "from src.decision.team_preflop import TeamConfig, decide_team_preflop",
            "from src.strategy.strategy_names import (",
            "    TEAM_ACCOUNTS,", "    is_pairs_axs_54s_plus,",
            "    strategy_log_name,", "    team_account,", ")",
        ]))
    sub("    print_events: bool," + nl + "    strategy: str," + nl + ") -> int:",
        "    print_events: bool," + nl + "    strategy: str," + nl
        + "    team_config_path: Path | None = None," + nl + ") -> int:")
    sub('    elif strategy == "pair":',
        nl.join([
            "    elif strategy in TEAM_ACCOUNTS:",
            "        from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy",
            "",
            '        team_cfg = TeamConfig.load(team_account(strategy) or "", path=team_config_path)',
            "        decide = partial(",
            "            decide_team_preflop,",
            "            team=team_cfg,",
            "            fallback=decide_pairs_ak_strategy,",
            "        )",
            '    elif strategy == "pair":',
        ]))
    sub("    human_delay = uses_human_delay(strategy, watch=watch)",
        nl.join([
            "    if strategy in TEAM_ACCOUNTS:",
            "        print(",
            '            f"TEAM account={team_cfg.account!r} partner={team_cfg.partner_username!r} "',
            '            f"offset={team_cfg.partner_seat_offset} src={team_cfg.source}"',
            "        )",
            "",
            "    human_delay = uses_human_delay(strategy, watch=watch)",
        ]))
    sub('            "pairs_ak",',
        nl.join(['            "pairs_ak",', '            "team_bobbymack",', '            "team_johnbowerisanit",']))
    sub('    parser.add_argument("--log", type=Path, help="Append JSONL events to this file.")',
        nl.join([
            "    parser.add_argument(",
            '        "--team-config",', "        type=Path,",
            '        default=ROOT / "config" / "team" / "team.json",',
            '        help="Two-account team config (partner username, seat offset, sizing).",',
            "    )",
            '    parser.add_argument("--log", type=Path, help="Append JSONL events to this file.")',
        ]))
    sub("        strategy=args.strategy,",
        "        strategy=args.strategy," + nl + "        team_config_path=args.team_config,")
    mp.write_text(s, encoding="utf-8")
    print("patched: src/main.py")

# --- timing.py -----------------------------------------------------------
tp = Path("src/decision/timing.py")
t = tp.read_text(encoding="utf-8")
if "team_bobbymack" in t:
    print("skip: timing.py already patched")
else:
    t = t.replace('        "pairs_Axs_54s+",\n    }',
                  '        "pairs_Axs_54s+",\n        "team_bobbymack",\n'
                  '        "team_johnbowerisanit",\n    }', 1)
    t = t.replace('    if street == "preflop":\n        if kind == ActionKind.FOLD:',
                  '    if street == "preflop":\n'
                  '        if strategy in ("team_bobbymack", "team_johnbowerisanit"):\n'
                  '            if kind == ActionKind.FOLD:\n'
                  '                return random.uniform(0.6, 1.4)\n'
                  '            return random.uniform(1.2, 2.6)\n'
                  '        if kind == ActionKind.FOLD:', 1)
    tp.write_text(t, encoding="utf-8")
    print("patched: src/decision/timing.py")

# --- team.json: test mode on --------------------------------------------
cp = Path("config/team/team.json")
cfg = json.loads(cp.read_text(encoding="utf-8"))
cfg["force_premium"] = True
cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print("config: force_premium = true (test mode)")

print("\ndone. verify with:")
print("  python -m pytest tests\\test_team_preflop.py -q")
print("  python -c \"import src.main\"")
print("  python -m src.main --help")