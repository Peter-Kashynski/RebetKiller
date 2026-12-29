import pathlib
p = pathlib.Path("src/decision/pairs_ak_strategy.py")
lines = p.read_text(encoding="utf-8").split("\n")
i = 346
assert lines[i].strip() == "if pot > 0.05 and to_call > pot + 0.05:", lines[i]
assert lines[i - 1].strip() == "to_call = snapshot.to_call or 0.0", lines[i - 1]
assert "_fold_over_pot" in lines[i + 1], lines[i + 1]
assert "_call_half_to_pot" in lines[i + 3], lines[i + 3]
lines[i] = "    if pot > 0.05 and to_call > pot * 0.75 + 0.05:"
lines[i + 1] = "        return Action(ActionKind.FOLD, f\"{prefix}_fold_over_75pot\")"
lines[i + 3] = "        return Action(ActionKind.CALL, f\"{prefix}_call_half_to_75pot\")"
p.write_text("\n".join(lines), encoding="utf-8", newline="\n")
print("ok")
