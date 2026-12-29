import json, pathlib
p = pathlib.Path("config/team/team.json")
d = json.loads(p.read_text(encoding="utf-8"))
d["aa_short_caller_bb"] = 100.0
d["aa_short_caller_pct_pot"] = 50
p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8", newline="\n")
print("ok")
