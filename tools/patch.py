from pathlib import Path
import json


def patch(path, guard, pairs):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    if guard in s:
        print("skip", path)
        return
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, lines in pairs:
        old = old.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{path}: anchor {s.count(old)}x: {old[:50]!r}")
        s = s.replace(old, nl.join(lines), 1)
    p.write_text(s, encoding="utf-8")
    print("patched", path)


patch(
    "src/main.py",
    "TEAM_ACCOUNTS",
    [
        (
            "from datetime import datetime, timezone",
            ["from datetime import datetime, timezone", "from functools import partial"],
        ),
        (
            "from src.strategy.strategy_names import is_pairs_axs_54s_plus, strategy_log_name",
            [
                "from src.decision.team_preflop import TeamConfig, decide_team_preflop",
                "from src.strategy.strategy_names import (",
                "    TEAM_ACCOUNTS,",
                "    is_pairs_axs_54s_plus,",
                "    strategy_log_name,",
                "    team_account,",
                ")",
            ],
        ),
        (
            "    print_events: bool,\n    strategy: str,\n) -> int:",
            [
                "    print_events: bool,",
                "    strategy: str,",
                "    team_config_path: Path | None = None,",
                ") -> int:",
            ],
        ),
        (
            '    elif strategy == "pair":',
            [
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
            ],
        ),
        (
            "    human_delay = uses_human_delay(strategy, watch=watch)",
            [
                "    if strategy in TEAM_ACCOUNTS:",
                "        print(",
                '            f"TEAM account={team_cfg.account!r} partner={team_cfg.partner_username!r} "',
                '            f"offset={team_cfg.partner_seat_offset} src={team_cfg.source}"',
                "        )",
                "",
                "    human_delay = uses_human_delay(strategy, watch=watch)",
            ],
        ),
        (
            '            "pairs_ak",',
            ['            "pairs_ak",', '            "team_bobbymack",', '            "team_johnbowerisanit",'],
        ),
        (
            '    parser.add_argument("--log", type=Path, help="Append JSONL events to this file.")',
            [
                "    parser.add_argument(",
                '        "--team-config",',
                "        type=Path,",
                '        default=ROOT / "config" / "team" / "team.json",',
                '        help="Two-account team config (partner username, seat offset, sizing).",',
                "    )",
                '    parser.add_argument("--log", type=Path, help="Append JSONL events to this file.")',
            ],
        ),
        (
            "        strategy=args.strategy,",
            ["        strategy=args.strategy,", "        team_config_path=args.team_config,"],
        ),
    ],
)

patch(
    "src/decision/timing.py",
    "team_bobbymack",
    [
        (
            '        "pairs_Axs_54s+",\n    }',
            ['        "pairs_Axs_54s+",', '        "team_bobbymack",', '        "team_johnbowerisanit",', "    }"],
        ),
        (
            '    if street == "preflop":\n        if kind == ActionKind.FOLD:',
            [
                '    if street == "preflop":',
                '        if strategy in ("team_bobbymack", "team_johnbowerisanit"):',
                "            if kind == ActionKind.FOLD:",
                "                return random.uniform(0.6, 1.4)",
                "            return random.uniform(1.2, 2.6)",
                "        if kind == ActionKind.FOLD:",
            ],
        ),
    ],
)

cp = Path("config/team/team.json")
cfg = json.loads(cp.read_text(encoding="utf-8"))
cfg["force_premium"] = True
cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print("force_premium = true")