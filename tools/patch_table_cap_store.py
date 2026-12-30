from pathlib import Path

r = Path("src/dom/rebet_reader.py")
s = r.read_text(encoding="utf-8")
anchor = "    def read(self) -> dict[str, Any] | None:\n"
assert s.count(anchor) == 1, f"reader anchor {s.count(anchor)}"
method = '''    def page_url(self) -> str | None:
        """Live URL of the attached table tab (used as table identity)."""
        if not cdp_available():
            return None
        try:
            session = self._ensure_session()
            url = session.evaluate("location.href")
            return str(url) if url else None
        except Exception:  # noqa: BLE001
            return None

'''
r.write_text(s.replace(anchor, method + anchor), encoding="utf-8", newline="")

p = Path("src/actuation/top_up.py")
t = p.read_text(encoding="utf-8")

imp = "from src.config import ROOT\n"
assert t.count(imp) == 1, f"import anchor {t.count(imp)}"
t = t.replace(
    imp, "from src.actuation.table_caps import TableCapStore, table_key_from_url\n" + imp
)

field_anchor = "    _logged_im_back: bool = field(default=False, repr=False)\n"
assert t.count(field_anchor) == 1, f"field anchor {t.count(field_anchor)}"
t = t.replace(
    field_anchor,
    field_anchor
    + "    _cap_store: TableCapStore = field(default_factory=TableCapStore.default)\n"
    + "    _cap_key: str | None = field(default=None, repr=False)\n",
)

methods = '''    def _persist_cap(self) -> None:
        """Write the dialog-sourced max for this table. Guesses never call this."""
        if self._cap_key and self._table_max_buy_in and self._table_max_buy_in > 0:
            self._cap_store.set(self._cap_key, self._table_max_buy_in)

    def _apply_stored_table_cap(self, reader: RebetDomReader) -> None:
        """Stored max for this table outranks the config; a new table clears it."""
        key = table_key_from_url(reader.page_url())
        if key != self._cap_key:
            self._cap_key = key
            self._table_max_buy_in = None
            self._active_buy_in = None
            self._logged_table_buy_in = False
        if self._table_max_buy_in is not None:
            return
        stored = self._cap_store.get(key)
        if stored is not None:
            self._table_max_buy_in = stored
            self._active_buy_in = stored

'''
remember_anchor = "    def remember_table_buy_in(\n"
assert t.count(remember_anchor) == 1, f"remember anchor {t.count(remember_anchor)}"
t = t.replace(remember_anchor, methods + remember_anchor)

sync_old = '''    def _sync_buy_in_from_dialog(self, reader: RebetDomReader) -> None:
        dom_max = read_intended_stack_max_buy_in(reader)
        if dom_max is not None:
            self.remember_table_buy_in(dom_max)
'''
sync_new = sync_old + "            self._persist_cap()\n"
assert t.count(sync_old) == 1, f"sync anchor {t.count(sync_old)}"
t = t.replace(sync_old, sync_new)

take_old = '''                                self._intended_buy_in = val
                                self.remember_table_buy_in(val)
'''
take_new = take_old + "                                self._persist_cap()\n"
assert t.count(take_old) == 1, f"take a anchor {t.count(take_old)}"
t = t.replace(take_old, take_new)

fb_old = '''                            self._intended_buy_in = float(fallback)
                            self.remember_table_buy_in(float(fallback))
'''
fb_new = fb_old + "                            self._persist_cap()\n"
assert t.count(fb_old) == 1, f"take b anchor {t.count(fb_old)}"
t = t.replace(fb_old, fb_new)

idle_old = '''        if self.phase == "idle":
            self._track_manual_leave_above_threshold(snap, reader)
'''
idle_new = '''        if self.phase == "idle":
            self._apply_stored_table_cap(reader)
            self._track_manual_leave_above_threshold(snap, reader)
'''
assert t.count(idle_old) == 1, f"idle anchor {t.count(idle_old)}"
t = t.replace(idle_old, idle_new)
p.write_text(t, encoding="utf-8", newline="")
print("patched")
