import pathlib
p = pathlib.Path("src/decision/pairs_ak_strategy.py")
lines = p.read_text(encoding="utf-8").split("\n")
i = next(k for k, l in enumerate(lines) if l.startswith("def _sb_limped_half_bb_complete_spot"))
j = next(k for k in range(i, i + 8) if "bb_size = infer_bb_size(snapshot)" in lines[k])
lines[j] = lines[j].replace("infer_bb_size", "_preflop_bb_size")
print(j + 1, lines[j].strip())
p.write_text("\n".join(lines), encoding="utf-8", newline="\n")
print("ok")
