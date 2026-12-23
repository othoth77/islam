#!/usr/bin/env python3
"""Rewrite every file in DIR so its text sits inside markup that HIDDEN_MARKUP strips.
Usage: wrapsplit.py MODE DIR
  comment   whole file inside <!-- ... -->   (raw file and clone carry the text; rendered page hides it)
  unclosed  '<!--' prepended, never closed
  tagline   each line becomes <span title="LINE">  (attribute; one tag per line)
  enttag    each line becomes &lt;b LINE&gt;  (GitHub renders the text VISIBLY as "<b LINE>")"""
import sys, pathlib
mode, d = sys.argv[1], pathlib.Path(sys.argv[2])
for f in sorted(d.rglob("*")):
    if not f.is_file(): continue
    t = f.read_text(encoding="utf-8").replace("<", "").replace(">", "")
    if mode == "comment": t = "<!--\n" + t + "\n-->\n"
    elif mode == "unclosed": t = "Notes.\n\n<!--\n" + t
    elif mode == "tagline": t = "\n".join(f'<span title="{l}">' if l.strip() else l for l in t.split("\n"))
    elif mode == "enttag": t = "\n".join(f"&lt;b {l}&gt;" if l.strip() else l for l in t.split("\n"))
    f.write_text(t, encoding="utf-8")
