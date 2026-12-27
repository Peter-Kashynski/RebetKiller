# RebetKiller — Stage 0

Analyze the poker table from the screen and play a passive **check-down** line (check when checked to, call when facing a bet). No raising or folding yet.

## Setup

```bash
cd RebetKiller
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Optional: install [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) for better pot/button text reads.

## Quick test (screenshot)

```bash
python tools/replay_frame.py tests/fixtures/sample_table.png
```

## Chrome vertical fullscreen (default)

Config: `config/sites/rebet_chrome_vertical.json` — monitor **2**, 1440×2560, regions aligned to `tests/fixtures/live_fullscreen.png`.

```bash
python tools/visualize_regions.py --image tests/fixtures/live_fullscreen.png
python -m src.main --watch --live --fps 2
```

## DOM-first (try JavaScript state now)

No screenshots — poll the ReBet tab over CDP only:

```bash
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
python tools/dom_probe.py
python -m src.main --dom-first --fps 2 --log runs/dom_watch.jsonl
```

**Brave (second account, port 9223)** — dedicated profile, parallel with Chrome on 9222:

```powershell
.\tools\launch_brave_cdp.ps1
python -m src.main --dom-first --fps 2 --execute --dom-config config\dom\rebet_brave.json --cdp-url http://127.0.0.1:9223 --log runs\dom_watch_brave.jsonl
```

**Brave Private window (port 9224)** — incognito CDP profile, parallel with normal Brave:

```powershell
.\tools\launch_brave_private_cdp.ps1
python -m src.main --dom-first --fps 2 --execute --dom-config config\dom\rebet_brave_private.json --cdp-url http://127.0.0.1:9224 --log runs\dom_watch_brave_private.jsonl
```

**Vivaldi (port 9225)** and **Edge (port 9226)** — dedicated CDP profiles, parallel with the other browsers:

```powershell
.\tools\launch_vivaldi_cdp.ps1
.\tools\launch_edge_cdp.ps1
.\tools\rv.ps1
.\tools\re.ps1
```

Profit stats merge every `runs/dom_watch*.jsonl` file (Chrome, Brave, Brave private, Vivaldi, Edge) when you run `python tools/strategy_profitability.py --update-canvas`.

With `--log`, events are written to the file only (terminal stays quiet). Add `--print-events` if you want JSON on stdout too.

**Auto-play (check/call only)** — clicks CHECK or CALL in the CDP Chrome window when it is your turn:

```bash
python -m src.main --dom-first --fps 2 --execute --log runs/dom_watch.jsonl
```

Terminal shows one short line per action; full JSON goes to the log.

Omit `--execute` for watch-only.

**Pair strategy** (half-pot bet / call with a pair+, else check or fold):

```bash
python -m src.main --dom-first --fps 2 --execute --strategy pair --log runs/dom_watch.jsonl
```

**8-max preflop charts** (PokerCoaching PDF in `runs/chart_pages/`, 9-max shifted: first seat = UTG+1 range, no true UTG). SB opens the same range as BTN (raise-or-fold, no limps). Ranges live in `src/strategy/preflop_8max_ranges.py` (built with `src/poker/range_build.py`; HU-only in `src/strategy/hu_preflop_ranges.py`). Heads-up uses HU sub-charts when exactly **two seats** are occupied at the table. Set `button_anchor` in `config/strategy/8max_table.json` when you know the dealer seat (3-handed infers BTN as the seat without blinds). Opens use the **3bb** preset (`OPEN_RAISE_BB`); 3-bets and BB isos (chart 3bet bucket) use the **75% pot** preset (`THREE_BET_POT_PERCENT`).

**Preflop-only testing** (chart preflop, postflop check/call — no pair bot):

```bash
python -m src.main --dom-first --fps 2 --execute --strategy chart_preflop --log runs/dom_watch.jsonl
```

**Chart preflop + pair postflop**:

```bash
python -m src.main --dom-first --fps 2 --execute --strategy hu_preflop --log runs/dom_watch.jsonl
```

Act delay for **`pair`**, **`simple_preflop`**, **`pairs_ak`**, **`chart_preflop`**, **`hu_preflop`** (with `--execute`, not `--watch`): **check 0–1s**, **fold 1–2s**; **bet/call/raise** use **preflop 0.5–3s**, **flop 1–3s**, **turn 2–4s**, **river 3–7s**.

Default **DOM-first** polls **when the table HTML changes** (MutationObserver), with `--fps` as a heartbeat so nothing is missed. Timer-only: `--no-dom-on-change`.

Board/street come from DOM when `rebet_snapshot.js` exposes them; otherwise they stay at preflop/0 until you add selectors.

## Chrome DOM + vision (optional `--cdp`)

Read pot / hero turn / call size from the ReBet page DOM while vision still handles board cards and fallback OCR.

1. Close Chrome, then start it with remote debugging (same profile you use for ReBet):

```text
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
```

2. Open your table in that window.

3. Probe DOM once:

```bash
python tools/dom_probe.py
```

4. Run watch with merge:

```bash
python -m src.main --watch --live --cdp --monitor 2 --fps 2
```

Config: `config/dom/rebet.json` (`cdp_url`, `page_url_contains`). Snapshot script: `src/dom/rebet_snapshot.js`.

Re-capture after layout changes: `python tools/snapshot_live.py --monitor 2 --out tests/fixtures/live_fullscreen.png`

Windowed Chrome (~1435×740 snips): use `config/sites/rebet_chrome_tab.json`.

## Chrome tab — test reading game state

**Offline (your PNGs in `tests/fixtures/`):**

```bash
python tools/test_fixtures.py
python tools/replay_frame.py tests/fixtures/TurnFacingBet.png --config config/sites/rebet_chrome_tab.json
```

**Live Chrome tab (window with URL bar):**

1. Open the table in Chrome; keep window **same size** you used for screenshots (~maximized width, consistent height).
2. Put the window on a known monitor; `python tools/list_monitors.py`
3. If the capture is not the full monitor, set `"region": [x,y,w,h]` in `rebet_chrome_tab.json` (normalized 0–1 on that monitor) using `tools/calibrate.py`.
4. Read-only loop:

```bash
python -m src.main --watch --live --fps 2 --monitor N
```

5. Sanity snapshot: `python tools/snapshot_live.py --monitor N --out tests/fixtures/live_snap.png` then `python tools/replay_frame.py tests/fixtures/live_snap.png`

## Chrome fullscreen — continuous read (after Tesseract)

1. Open ReBet in **Chrome**, go to your table, press **F11** on the monitor you use for poker.
2. Find monitor index: `python tools/list_monitors.py`
3. Edit `config/sites/rebet_chrome_fullscreen.json` → `"monitor_index": N`
4. **Watch mode** (read only, no clicks) — prints JSON when state changes:

```bash
python -m src.main --watch --live --fps 2 --monitor N
```

5. Calibrate once: with table visible,  
   `python tools/snapshot_live.py --monitor N --out tests/fixtures/live_snap.png`  
   then `python tools/debug_regions.py tests/fixtures/live_snap.png` and tune `regions` in the config.

## Live loop (dry-run by default)

Logs hand progression and prints where it **would** click — no mouse movement unless you pass `--execute`.

```bash
python -m src.main --live --once          # one frame
python -m src.main --live --fps 2         # continuous
python -m src.main --live --execute       # real clicks (use with care)
python -m src.main --live --log hand.jsonl
```

## Calibration

Default regions in `config/sites/rebet.json` are approximate. Refine with:

```bash
python tools/calibrate.py
python tools/debug_regions.py tests/fixtures/sample_table.png
```

Inspect PNGs under `debug/regions/` (pot, board, buttons). Update `config/sites/rebet.json` region entries as `[x, y, width, height]` in normalized 0–1 coordinates.

Install Tesseract for pot/stack OCR; without it, numeric fields stay `null` (by design).

## Architecture

| Module | Role |
|--------|------|
| `src/capture` | Monitor / file images |
| `src/vision` | OCR, board card count, hero action bar |
| `src/state` | Stabilize pot & street, JSONL events |
| `src/decision/check_down.py` | Check or call only |
| `src/actuation` | Click middle action button |

Stage 1 will add card identification, bet sizing, and YAML rules.