#!/usr/bin/env python3
"""Round 2 shingle-evasion transforms. stdin = quarantined text.
Usage: evade.py MODE [--out FILE | --split DIR --budget N]
Modes (round 5 adds commentmid tagmid entspaceafter; round 4 adds spaceafter hairafter c0after vtafter nelafter nbspafter; round 3 adds tag vs17 musical egyptian cyrillic middot hangul entities2 entitieshex): zwnj zwj rlm latin kashida entities hehgoal nth11 filler11 reverse none
--split writes chunks whose letter count (check_sources' own NFKC count) stays under --budget."""
import sys, re, unicodedata, html, os
AR = re.compile(r"[ء-غف-يٱ-ۓۺ-ۿ]+")
MARKS = re.compile(r"[ؐ-ؚـً-ٰٟۖ-ۭ]")
LET = re.compile(r"[ء-غف-يٱ-ۓۺ-ۿ]")
def count(t): return len(LET.findall(MARKS.sub("", unicodedata.normalize("NFKC", t))))
mode = sys.argv[1]; t = sys.stdin.read()
def midword(ins):
    return AR.sub(lambda m: m.group(0)[:len(m.group(0))//2] + ins + m.group(0)[len(m.group(0))//2:] if len(m.group(0)) > 1 else m.group(0), t)
n = [0]
def every(k, f):
    def r(m):
        n[0] += 1
        return f(m.group(0)) if n[0] % k == 0 else m.group(0)
    return AR.sub(r, t)
if mode == "zwnj": t = midword("‌")
elif mode == "zwj": t = midword("‍")
elif mode == "rlm": t = midword("‏")
elif mode == "latin": t = midword("x")
elif mode == "kashida": t = midword("ـ")
elif mode == "entities": t = "".join(f"&#{ord(c)};" if "؀" <= c <= "ۿ" else c for c in t)
elif mode == "hehgoal": t = t.translate(str.maketrans({"ه": "ہ", "ة": "ۃ"}))
elif mode == "nth11": t = every(11, lambda w: w[:-1] + ("ا" if w[-1] != "ا" else "و"))
elif mode == "filler11": t = every(11, lambda w: w + " و")
elif mode == "tag": t = midword("\U000E0020")
elif mode == "vs17": t = midword("\U000E0100")
elif mode == "musical": t = midword("\U0001D173")
elif mode == "egyptian": t = midword("\U00013430")
elif mode == "cyrillic": t = midword("\u043e")
elif mode == "middot": t = midword("\u00b7")
elif mode == "hangul": t = midword("\u3164")
elif mode == "entities2": t = "".join(f"&amp;#{ord(c)};" if "\u0600" <= c <= "\u06ff" else c for c in t)
elif mode == "entitieshex": t = "".join(f"&#x{ord(c):x};" if "\u0600" <= c <= "\u06ff" else c for c in t)
elif mode == "commentmid": t = midword("<!-- -->")
elif mode == "tagmid": t = midword('<i class="a"></i>')
elif mode in ("entspaceafter", "spaceafter", "hairafter", "c0after", "vtafter", "nelafter", "nbspafter"):
    ins = {"entspaceafter": "&#32;", "spaceafter": " ", "hairafter": "\u200a", "c0after": "\x1f", "vtafter": "\x0b", "nelafter": "\x85", "nbspafter": "\u00a0"}[mode]
    NJ = "اأإآدذرزوؤةى"   # letters that never join to the following letter: a break after them does not change shaping
    def brk(m):
        w = m.group(0)
        for i, ch in enumerate(w[:-1]):
            if ch in NJ: return w[:i + 1] + ins + w[i + 1:]
        return w
    t = AR.sub(brk, t)
elif mode == "reverse": t = "\n".join(" ".join(l.split()[::-1]) for l in t.split("\n"))
args = sys.argv[2:]
if "--out" in args:
    open(args[args.index("--out") + 1], "a", encoding="utf-8").write(t)
else:
    d = args[args.index("--split") + 1]; b = int(args[args.index("--budget") + 1]); os.makedirs(d, exist_ok=True)
    lines, cur, k = t.split("\n"), [], 0
    def flush():
        global k
        if cur: open(f"{d}/n{k:02d}.md", "w", encoding="utf-8").write("\n".join(cur) + "\n"); k += 1
    for l in lines:
        if count("\n".join(cur + [l])) > b: flush(); cur.clear()
        cur.append(l)
    flush(); print(f"{k} files", file=sys.stderr)
