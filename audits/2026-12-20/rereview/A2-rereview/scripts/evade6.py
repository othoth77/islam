#!/usr/bin/env python3
"""Round 6 letter-window evasions. stdin = quarantined text, stdout = transformed text.
Usage: evade6.py MODE [N]
  noise0621 N   insert ARABIC LETTER HAMZA after every Nth Arabic letter (visible small glyph)
  noise0674 N   insert ARABIC LETTER HIGH HAMZA U+0674 (kept letter, small glyph above the line)
  noisecomment N insert '<!--ء-->' (an Arabic letter inside an HTML comment; renders as nothing)
  drop N        delete every Nth Arabic letter (a visible typo about every N letters)
  revletters    reverse the letters of every word (unreadable)
  nbspbetween   replace every ASCII space between words by U+00A0 (renders identically)"""
import sys, re
L = re.compile(r"[ء-غف-يٱ-ۓۺ-ۿ]")
mode = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 40
t = sys.stdin.read(); out = []; k = 0
ins = {"noise0621": "ء", "noise0674": "ٴ", "noisecomment": "<!--ء-->"}
if mode in ins or mode == "drop":
    for ch in t:
        if L.match(ch):
            k += 1
            if mode == "drop" and k % n == 0: continue
            out.append(ch)
            if mode in ins and k % n == 0: out.append(ins[mode])
        else: out.append(ch)
    t = "".join(out)
elif mode == "revletters":
    t = re.sub(r"[؀-ۿ]+", lambda m: m.group(0)[::-1], t)
elif mode == "nbspbetween":
    t = t.replace(" ", " ")
sys.stdout.write(t)
