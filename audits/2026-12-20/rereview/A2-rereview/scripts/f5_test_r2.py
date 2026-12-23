#!/usr/bin/env python3
"""F5 round 2: release_gate.changelog_has on crafted inputs (b9c4bff). Usage: f5_test_r2.py <clone>"""
import sys, time; sys.path.insert(0, sys.argv[1] + "/scripts")
import release_gate as g
H = "## [1.0.0] — x\n"
cases = {
 "real heading": "# C\n\n" + H,
 "inside ``` fence": "```\n" + H + "```\n",
 "inside ~~~ fence": "~~~md\n" + H + "~~~\n",
 "inside HTML comment": "<!--\n" + H + "-->\n",
 "inside fence indented 2 spaces (still a code block in CommonMark)": "  ```\n" + H + "  ```\n",
 "inside fence with 4 backticks, closed by 4": "````\n" + H + "````\n",
 "inside fence opened ``` closed by ```` (valid CommonMark close)": "```\n" + H + "````\n",
 "inside <pre> block": "<pre>\n" + H + "</pre>\n",
 "inside a > blockquote": "> " + H,
 "real heading AFTER an inline `<!--` in a code span (false negative?)": "Use `<!--` to comment.\n\n" + H,
 "real heading after an unclosed stray ``` (false negative?)": "text ```\n```\n\n" + H,
 "real heading after a closed fence": "```\ncode\n```\n\n" + H,
 "CRLF heading": "## [1.0.0]\r\n",
 "CRLF fence around heading": "```\r\n## [1.0.0]\r\n```\r\n",
}
for name, text in cases.items():
    print(f"{'PASS' if g.changelog_has(text, '1.0.0') else 'fail'}  {name}")
for n in (10_000, 100_000):
    t0 = time.time(); g.changelog_has("<!--" * n + "\n" + "```\n" * n, "1.0.0"); print(f"{n} unclosed comment/fence markers: {time.time()-t0:.2f}s")
print("real CHANGELOG:", g.changelog_has(open(sys.argv[1] + "/CHANGELOG.md").read(), "1.0.0"))
