from pathlib import Path

p = Path("tests/test_team_preflop.py")
s = p.read_text(encoding="utf-8")
s = s.replace(
    '_snap(hero_cards=("7c", "2d"), third_bet=6.0),\n'
    "        team=_cfg(), fallback=_stub, peer=[\"8h\", \"3s\"],",
    '_snap(hero_cards=("7c", "2d"), third_bet=6.0),\n'
    "        team=_cfg(), fallback=_stub, peer=[\"Ah\", \"Ad\"],",
)
s = s.replace(
    '_snap(hero_cards=("7c", "2d"), third_bet=3.0, pot=5.0),\n'
    "        team=_cfg(), fallback=_stub, peer=[\"8h\", \"3s\"],",
    '_snap(hero_cards=("7c", "2d"), third_bet=3.0, pot=5.0),\n'
    "        team=_cfg(), fallback=_stub, peer=[\"Ah\", \"Ad\"],",
)
p.write_text(s, encoding="utf-8")
print("ok")