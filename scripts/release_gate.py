#!/usr/bin/env python3
"""Release gate: decide whether a version tag may be published.

Usage: python3 scripts/release_gate.py v1.0.0 [--skip-github]

Every gate must PASS before the tag is created.  The script prints each gate
with its evidence and exits 1 if any gate fails.  It never creates a tag itself.

Gates
  G1  all validators (including re-derivation from pinned upstream files) and the test suite pass
  G2  required documentation exists and is non-empty
  G3  generated files are reproducible (rebuild gives zero git diff)
  G4  every published work has a defensible redistribution basis: an explicit
      licence from the rights holder, or a completed legal review
  G5  no quarantined work has files in the tree
  G6  CHANGELOG.md has an entry for the version
  G7  known scope limitations (e.g. missing riwayat) are recorded in the register
  G8  the GitHub 'validate' check succeeded on the current commit (GitHub CI,
      not local runs) — use --skip-github only to preview the other gates
"""
from __future__ import annotations

import json
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("ISLAM_ROOT") or Path(__file__).resolve().parent.parent)
PY = sys.executable
VALIDATORS = ["validate_quran.py", "validate_markdown.py", "check_sources.py", "check_duplicates.py",
              "verify_upstream.py"]
DOCS = ["README.md", "SOURCES.md", "LICENSES.md", "CONTENT_STATUS.md", "QUALITY_POLICY.md",
        "CONTRIBUTING.md", "CHANGELOG.md", "ROADMAP.md", "RESEARCH_BACKLOG.md"]
REQUIRED_LIMITATIONS = ["quran-qalun", "quran-warsh"]


def run(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def reproducible(runner=None) -> tuple[bool, str]:
    """G3: both builds must run to the end (a build that stops early also leaves no diff), then the
    whole tree, generated indexes included, must be unchanged."""
    runner = runner or run
    for script in ("build_quran.py", "build_register.py"):
        rc, out = runner([PY, f"scripts/{script}"])
        if rc:
            return False, f"{script} failed: {out.splitlines()[-1] if out else f'exit {rc}'}"
    rc, out = runner(["git", "status", "--porcelain"])
    return rc == 0 and not out, out or ("rebuild gives zero diff" if rc == 0 else f"git status: exit {rc}")


def changelog_has(changelog: str, version: str) -> bool:
    """G6: a level-2 heading '## [X.Y.Z]', not a mention of the version in a sentence, and not
    a heading hidden in a fenced code block or an HTML comment."""
    visible = re.sub(r"<!--.*?(-->|\Z)", "", changelog, flags=re.S)
    visible = re.sub(r"<pre\b.*?(</pre>|\Z)", "", visible, flags=re.S | re.I)
    visible = re.sub(r"^ {0,3}(```|~~~).*?(^ {0,3}\1[^\n]*$|\Z)", "", visible, flags=re.S | re.M)
    return re.search(rf"^## \[{re.escape(version)}\](\s|$)", visible, re.M) is not None


# G8 reads one fixed repository on github.com. Nothing in the environment, the clone's git remote
# or ISLAM_ROOT can point it at another repository (a fork shares SHAs but is not billing-locked,
# so its 'validate' run must never count).
GITHUB_REPO = "othoth77/islam"
GITHUB_HOST = "github.com"
GH_ENV_DROP = ("GH_REPO", "GH_HOST", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")


def gh_run(cmd: list[str]) -> tuple[int, str]:
    env = {k: v for k, v in os.environ.items() if k not in GH_ENV_DROP}
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env)
    return p.returncode, (p.stdout + p.stderr).strip()


def github_ci(skip_github: bool, runner=None, gh_runner=None) -> tuple[bool, str]:
    """G8, always read from GitHub: the most recent *completed* check run named 'validate' created
    by the GitHub Actions app (app id 15368, the app branch protection requires) on this exact commit
    in othoth77/islam must have succeeded. Runs still in progress (such as the tag run executing this
    gate) are ignored. No environment variable, remote or local run counts, and an older success does
    not outweigh a newer failure."""
    runner = runner or run
    gh_runner = gh_runner or (gh_run if runner is run else runner)
    if skip_github:
        return False, "skipped (--skip-github): not evaluated"
    if runner is run and not shutil.which("gh"):
        return False, "gh not available: not evaluated"
    _, sha = runner(["git", "rev-parse", "HEAD"])
    if not re.fullmatch(r"[0-9a-f]{40}", sha or ""):
        return False, f"cannot read HEAD: {sha[:80]}"
    rc, out = gh_runner(["gh", "api", "--hostname", GITHUB_HOST,
                         f"repos/{GITHUB_REPO}/commits/{sha}/check-runs?check_name=validate&app_id=15368&filter=all",
                         "--jq", '[.check_runs[] | select(.app.id==15368 and .name=="validate" and .status=="completed")] '
                                 '| sort_by(.id) | map(.conclusion) | join(",")'])
    if rc != 0:
        return False, f"{GITHUB_REPO}@{sha[:12]}: GitHub API error: {out[:200]}"
    runs = [r for r in out.split(",") if r]
    latest = runs[-1] if runs else ""
    return latest == "success", f"{GITHUB_REPO}@{sha[:12]}: {out or 'no completed GitHub Actions check run'} (latest completed run decides)"


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    version = args[0]
    skip_github = "--skip-github" in sys.argv
    results: list[tuple[str, bool, str]] = []
    works = json.loads((ROOT / "sources/source-register.json").read_text(encoding="utf-8"))["works"]

    bad = []
    for v in VALIDATORS:
        rc, out = run([PY, f"scripts/{v}"])
        if rc:
            bad.append(f"{v}: {out.splitlines()[-1] if out else 'failed'}")
    rc, out = run([PY, "-m", "unittest", "discover", "-s", "tests", "-q"])
    if rc:
        bad.append("tests: " + (out.splitlines()[-1] if out else "failed"))
    results.append(("G1 validators and tests", not bad, "; ".join(bad) or "all pass"))

    missing = [d for d in DOCS if not (ROOT / d).is_file() or not (ROOT / d).read_text(encoding="utf-8").strip()]
    results.append(("G2 required documentation", not missing, "missing: " + ", ".join(missing) if missing else "all present"))

    if shutil.which("git") and (ROOT / ".git").exists():
        results.append(("G3 reproducible generated files", *reproducible()))
    else:
        results.append(("G3 reproducible generated files", False, "git not available"))

    published = [w for w in works if w["publication"] == "published"]
    undefended = [w["id"] for w in published
                  if w["dimensions"]["licence"] != "explicit-licence"
                  and w["licence_evidence"].get("legal_review") != "done"]
    results.append(("G4 redistribution basis of published works", not undefended,
                    f"{len(published) - len(undefended)}/{len(published)} defended; pending legal review: "
                    + ", ".join(undefended) if undefended else f"all {len(published)} defended"))

    leaked = [w["id"] for w in works if w["publication"] == "quarantined"
              and any((ROOT / p).exists() and any((ROOT / p).rglob("*")) for p in w["paths"])]
    results.append(("G5 quarantine respected", not leaked, ", ".join(leaked) or "no quarantined files in tree"))

    cl = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8") if (ROOT / "CHANGELOG.md").exists() else ""
    v = version.lstrip("v")
    results.append(("G6 changelog entry", changelog_has(cl, v), f"looked for a heading '## [{v}]'"))

    ids = {w["id"]: w for w in works}
    lim = [i for i in REQUIRED_LIMITATIONS if i not in ids]
    for i in REQUIRED_LIMITATIONS:
        mf = ROOT / "quran/riwayat" / i.split("-", 1)[1] / "manifest.json"
        if i in ids and mf.exists():
            mstat = json.loads(mf.read_text(encoding="utf-8")).get("status")
            if (mstat == "not-imported") != (ids[i]["publication"] == "not-imported"):
                lim.append(f"{i} (manifest says {mstat}, register says {ids[i]['publication']})")
    results.append(("G7 scope limitations recorded", not lim, "missing: " + ", ".join(lim) if lim else
                    ", ".join(f"{i}={ids[i]['publication']}" for i in REQUIRED_LIMITATIONS)))

    results.append(("G8 GitHub CI 'validate' succeeded", *github_ci(skip_github)))

    for name, ok, ev in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {ev}")
    passed = all(ok for _, ok, _ in results)
    scope = [w["id"] for w in published if w["id"] not in undefended]
    print(f"\nrelease {version}: {'ALLOWED' if passed else 'BLOCKED'}")
    print("works that individually meet G4: " + (", ".join(scope) or "none"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
