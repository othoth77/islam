#!/usr/bin/env python3
"""F5: run release_gate.changelog_has (the exact G6 function) on crafted CHANGELOG texts."""
import sys; sys.path.insert(0, sys.argv[1] + "/scripts")
import release_gate as g
cases = {
 "real heading": "# Changelog\n\n## [1.0.0] — 2026-12-20\n",
 "sentence mention": "- Planned for a later [1.0.0]: nothing released yet.\n",
 "## [1.0.0-rc]": "## [1.0.0-rc] — x\n",
 "### [1.0.0]": "### [1.0.0]\n",
 "## 1.0.0 (no brackets)": "## 1.0.0\n",
 "## [1.0.01]": "## [1.0.01]\n",
 "heading inside ``` fenced code block": "# C\n\n```\n## [1.0.0]\n```\n",
 "heading inside ~~~ fence": "~~~md\n## [1.0.0]\n~~~\n",
 "heading inside HTML comment": "<!--\n## [1.0.0]\n-->\n",
 "heading inside <details>": "<details>\n\n## [1.0.0]\n\n</details>\n",
 "indented 4 spaces (code block)": "    ## [1.0.0]\n",
 "CRLF line ending": "## [1.0.0]\r\n",
 "inside a quoted string at line start in a list continuation": "- x\n## [1.0.0]\n",
}
for name, text in cases.items():
    print(f"{'PASS' if g.changelog_has(text, '1.0.0') else 'fail'}  {name}")
