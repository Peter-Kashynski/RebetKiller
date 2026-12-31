"""Add per-account profit charts (bobbymack, johnbowerisanit, vishy, robjungle2)."""

from __future__ import annotations

import json
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

PNL = Path("src/stats/strategy_pnl.py")
TOOL = Path("tools/strategy_profitability.py")
DASH = Path("tools/dashboard.py")

if "account_breakdown" in PNL.read_text(encoding="utf-8"):
    raise SystemExit("account breakdown already present")

backups = []
for p in (PNL, TOOL, DASH):
    b = p.with_suffix(p.suffix + ".bak")
    shutil.copy2(p, b)
    backups.append((p, b))

try:
    # --- stats: carry accounts through the payload -------------------------
    s = PNL.read_text(encoding="utf-8")

    s = s.replace(
        "    _seen_hands: set[tuple] = field(default_factory=set)",
        "    _seen_hands: set[tuple] = field(default_factory=set)\n"
        "    accounts: dict[str, Any] = field(default_factory=dict)",
        1,
    )
    s = s.replace(
        '            "daily_top_wins": self.daily_top_wins(),',
        '            "daily_top_wins": self.daily_top_wins(),\n'
        '            "accounts": self.accounts,',
        1,
    )
    s += '''

# Log stem -> display name (the on-disk name predates the account rename).
ACCOUNT_DISPLAY_NAMES = {"robjungle": "robjungle2"}


def _account_name(path: Path) -> str | None:
    stem = path.stem
    if not stem.startswith("team_"):
        return None
    return ACCOUNT_DISPLAY_NAMES.get(stem[5:], stem[5:])


def account_breakdown(
    runs_dir: Path, *, chip_usd_per_chip: float = 1.0
) -> dict[str, Any]:
    """Per-account daily series, one entry per team_<account> log."""
    out: dict[str, Any] = {}
    for path in sorted(runs_dir.glob("team_*.jsonl")):
        name = _account_name(path)
        if not name or not path.is_file():
            continue
        report = aggregate_strategy_pnl_paths(
            [path], chip_usd_per_chip=chip_usd_per_chip
        )
        days: list[dict[str, Any]] = []
        total = 0.0
        for day in report.sorted_daily():
            total += day.profit_bb
            start, end = _day_time_window(day.times, day.date)
            days.append(
                {
                    "date": day.date,
                    "hands": day.hands,
                    "profit_bb": round(day.profit_bb, 2),
                    "cumulative_bb": [round(x, 4) for x in day.cumulative_bb],
                    "times": day.times,
                    "time_start": start,
                    "time_end": end,
                }
            )
        out[name] = {
            "hands": report.hand_pnl_rows,
            "total_bb": round(total, 2),
            "days": days,
        }
    return dict(sorted(out.items()))
'''
    PNL.write_text(s, encoding="utf-8")

    # --- tool: fill the accounts key ---------------------------------------
    t = TOOL.read_text(encoding="utf-8")
    t = t.replace(
        "from src.stats.strategy_pnl import (\n    aggregate_strategy_pnl_paths,",
        "from src.stats.strategy_pnl import (\n    account_breakdown,\n    aggregate_strategy_pnl_paths,",
        1,
    )
    t = t.replace(
        "        chip_usd_per_chip=args.chip_usd,\n    )\n",
        "        chip_usd_per_chip=args.chip_usd,\n    )\n"
        "    report.accounts = account_breakdown(\n"
        "        ROOT / \"runs\", chip_usd_per_chip=args.chip_usd\n"
        "    )\n",
        1,
    )
    TOOL.write_text(t, encoding="utf-8")

    # --- dashboard: render the cards ---------------------------------------
    d = DASH.read_text(encoding="utf-8")

    block = '''

def account_block(accounts: dict) -> str:
    """One card per account per day; the day picker toggles them."""
    if not accounts:
        return ""
    blocks: list[str] = []
    for name, acct in accounts.items():
        total = acct.get("total_bb", 0.0)
        cls = "pos" if total >= 0 else "neg"
        parts = [
            '<div class="acc">',
            f'<h3 class="acc-name">{html.escape(name)}',
            f'<span class="acc-total {cls}">{total:+.1f} bb all-time</span></h3>',
        ]
        for day in acct.get("days") or []:
            net = day.get("profit_bb", 0.0)
            dcls = "pos" if net >= 0 else "neg"
            date = html.escape(day.get("date", ""))
            hands = day.get("hands", 0)
            parts.append(
                f'<section class="card acc-card" data-acc-day="{date}" hidden>'
                f'<h4>{date} <span class="{dcls}">{net:+.1f} bb</span></h4>'
                f'<div class="stats"><span>{hands} hands</span></div>'
                f"{chart(day)}</section>"
            )
        parts.append("</div>")
        blocks.append("".join(parts))
    return '<h2 class="sec">By account</h2><div class="accs">' + "".join(blocks) + "</div>"


def main() -> int:'''
    d = d.replace("\n\ndef main() -> int:", block, 1)

    d = d.replace(
        '    body = "".join(day_block(d, wins.get(d["date"], [])) for d in days)\n',
        '    body = "".join(day_block(d, wins.get(d["date"], [])) for d in days)\n'
        '    account_html = account_block(data.get("accounts") or {})\n',
        1,
    )
    d = d.replace("{body}\n", "{body}\n{account_html}\n", 1)

    d = d.replace(
        "#day-label{{color:#d8dde4}}",
        "#day-label{{color:#d8dde4}}\n"
        ".sec{{font-size:15px;margin:22px 0 10px}}\n"
        ".accs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));"
        "gap:16px;margin-bottom:20px}}\n"
        ".acc{{background:#171a20;border:1px solid #272c34;border-radius:10px;padding:12px}}\n"
        ".acc-name{{font-size:13px;margin:0 0 10px;display:flex;justify-content:space-between;"
        "gap:10px;color:#d8dde4}}\n"
        ".acc-total{{font-size:12px;font-weight:400}}\n"
        ".acc h4{{font-size:12px;margin:0 0 6px;color:#8b95a3;font-weight:500}}\n"
        ".acc .card{{margin:0 0 10px}}",
        1,
    )

    d = d.replace(
        '    label.textContent = hit ? date : date + " - no hands";',
        '    label.textContent = hit ? date : date + " - no hands";\n'
        '    document.querySelectorAll(".acc-card").forEach(function (card) {\n'
        "      card.hidden = card.dataset.accDay !== date;\n"
        "    });",
        1,
    )
    DASH.write_text(d, encoding="utf-8")

    for p in (PNL, TOOL, DASH):
        py_compile.compile(str(p), doraise=True)
    print("patched stats, tool and dashboard")
except Exception:
    for p, b in backups:
        shutil.copy2(b, p)
    print("reverted")
    raise

print("rebuilding data ...")
proc = subprocess.run(
    [sys.executable, "tools/strategy_profitability.py", "--update-canvas"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-600:])
if proc.returncode:
    print(proc.stderr[-1500:])
    raise SystemExit(proc.returncode)

data = json.loads(Path("runs/strategy_pnl_dashboard.json").read_text(encoding="utf-8"))
accts = data.get("accounts") or {}
print(f"accounts in payload: {list(accts)}")
for name, acct in accts.items():
    print(f"  {name}: {acct['hands']} hands, {acct['total_bb']:+.1f} bb, {len(acct['days'])} days")

print("rebuilding page ...")
proc = subprocess.run([sys.executable, "tools/dashboard.py"], capture_output=True, text=True)
if proc.returncode:
    print(proc.stderr[-1500:])
    raise SystemExit(proc.returncode)

page = Path("runs/dashboard.html").read_text(encoding="utf-8")
print(f"account cards rendered: {page.count('acc-card')}")
print(f"all four named: {all(n in page for n in ('bobbymack', 'johnbowerisanit', 'vishy', 'robjungle2'))}")
