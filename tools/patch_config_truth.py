from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TP = ROOT / "src" / "actuation" / "top_up.py"


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


t = TP.read_text(encoding="utf-8")

t = sub_once(
    t,
    '    def table_buy_in(self, reader: RebetDomReader | None = None) -> float:\n'
    '        """Table max buy-in: learned at sit, then live dialog, else config fallback."""\n',
    '    def table_buy_in(self, reader: RebetDomReader | None = None) -> float:\n'
    '        """Table max buy-in: config wins when set, else learned/dialog."""\n'
    "        if self.cfg.buy_in_chips > 0:\n"
    "            return self.cfg.buy_in_chips\n",
    "table_buy_in",
)

t = sub_once(
    t,
    "    def remember_table_buy_in(\n"
    "        self, value: float | None, *, reader: RebetDomReader | None = None\n"
    "    ) -> None:\n"
    "        if value is None or value <= 0:\n",
    "    def remember_table_buy_in(\n"
    "        self, value: float | None, *, reader: RebetDomReader | None = None\n"
    "    ) -> None:\n"
    "        if self.cfg.buy_in_chips > 0:\n"
    "            return\n"
    "        if value is None or value <= 0:\n",
    "remember",
)

t = sub_once(
    t,
    '    def _persist_cap(self) -> None:\n'
    '        """Write the dialog-sourced max for this table. Guesses never call this."""\n',
    '    def _persist_cap(self) -> None:\n'
    '        """Write the dialog-sourced max for this table. Guesses never call this."""\n'
    "        if self.cfg.buy_in_chips > 0:\n"
    "            return\n",
    "persist",
)

t = sub_once(
    t,
    '    def _apply_stored_table_cap(self, reader: RebetDomReader) -> None:\n'
    '        """Stored max for this table outranks the config; a new table clears it."""\n',
    '    def _apply_stored_table_cap(self, reader: RebetDomReader) -> None:\n'
    '        """Stored max for this table outranks the config; a new table clears it."""\n'
    "        if self.cfg.buy_in_chips > 0:\n"
    "            self._cap_key = table_key_from_url(reader.page_url())\n"
    "            return\n",
    "stored cap",
)

TP.write_text(t, encoding="utf-8")
print("config is now the source of truth when top_up_buy_in_chips > 0")
