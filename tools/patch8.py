import json
from pathlib import Path


def sub(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    old, new = old.replace("\n", nl), new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"{path}: anchor {s.count(old)}x: {old[:60]!r}")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("ok", path)


sub(
    "src/strategy/strategy_names.py",
    'TEAM_ACCOUNTS = frozenset({"team_bobbymack", "team_johnbowerisanit"})',
    "TEAM_ACCOUNTS = frozenset(\n"
    '    {"team_bobbymack", "team_johnbowerisanit", "team_vishy", "team_robjungle"}\n'
    ")",
)

sub(
    "src/main.py",
    '            "team_johnbowerisanit",',
    '            "team_johnbowerisanit",\n            "team_vishy",\n            "team_robjungle",',
)

sub(
    "src/decision/timing.py",
    '        "team_johnbowerisanit",',
    '        "team_johnbowerisanit",\n        "team_vishy",\n        "team_robjungle",',
)

sub(
    "src/decision/timing.py",
    '        if strategy in ("team_bobbymack", "team_johnbowerisanit"):',
    '        if strategy is not None and strategy.startswith("team_"):',
)

tp = Path("config/team/team.json")
cfg = json.loads(tp.read_text(encoding="utf-8-sig"))
cfg.setdefault("accounts", {})
cfg["accounts"]["vishy"] = {"username": "Vishy", "partner": "robjungle"}
cfg["accounts"]["robjungle"] = {"username": "Robjungle", "partner": "vishy"}
tp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print("ok config/team/team.json")

for dom in ("config/dom/rebet_vivaldi.json", "config/dom/rebet_edge.json"):
    dp = Path(dom)
    d = json.loads(dp.read_text(encoding="utf-8-sig"))
    d["min_players_at_table"] = 0
    d["top_up_auto_reseat_when_unseated"] = False
    dp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
    print("ok", dom)

LAUNCH = '''# TEAM - {name} on {browser} :{port}.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller - TEAM {name} :{port}" `
    -LogPath "runs\\team_{account}.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "team_{account}",
    "--dom-config", "config\\dom\\{dom}",
    "--cdp-url", "http://127.0.0.1:{port}",
    "--log", "runs\\team_{account}.jsonl"
)
'''

for account, name, browser, dom, port in (
    ("vishy", "Vishy", "Vivaldi", "rebet_vivaldi.json", 9225),
    ("robjungle", "Robjungle", "Edge", "rebet_edge.json", 9226),
):
    out = Path(f"tools/run_bot_team_{account}.ps1")
    out.write_text(
        LAUNCH.format(name=name, browser=browser, dom=dom, port=port, account=account),
        encoding="utf-8",
    )
    print("ok", out)

Path("tools/rv.ps1").write_text(
    '& "$PSScriptRoot\\run_bot_team_vishy.ps1"\n', encoding="utf-8"
)
Path("tools/re.ps1").write_text(
    '& "$PSScriptRoot\\run_bot_team_robjungle.ps1"\n', encoding="utf-8"
)
print("ok tools/rv.ps1, tools/re.ps1")