#!/usr/bin/env python3
"""Round 8: try to break the raw and the markup-stripped run at once. stdin -> stdout.
  dual N   every Nth word: '<!--ء-->' appended (letter only in the raw run);
           every Nth word, offset N/2: word written as a code span `<i WORD>` (GitHub shows '<i WORD>'
           in code font; the stripped run loses the word, the raw run keeps it)"""
import sys, re
n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
k = 0
def sub(m):
    global k; k += 1; w = m.group(0)
    if k % n == 0: return w + "<!--ء-->"
    if k % n == n // 2: return f"`<i {w}>`"
    return w
sys.stdout.write(re.sub(r"[؀-ۿ]+", sub, sys.stdin.read()))
