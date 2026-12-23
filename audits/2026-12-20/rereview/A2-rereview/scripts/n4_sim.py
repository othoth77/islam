#!/usr/bin/env python3
"""N4 round 3: feed crafted check-runs JSON through the gate's exact jq filter (extracted from
release_gate.github_ci) with the real jq binary, then through github_ci via a fake gh runner.
Usage: n4_sim.py <clone>"""
import sys, re, json, subprocess, inspect
sys.path.insert(0, sys.argv[1] + "/scripts"); import release_gate as g
src = inspect.getsource(g.github_ci)
jqf = "".join(re.findall(r"'([^']*)'", re.search(r'"--jq", (.*?)\]\)', src, re.S).group(1)))
def run(name, runs):
    data = json.dumps({"check_runs": runs})
    out = subprocess.run(["jq", "-r", jqf], input=data, capture_output=True, text=True).stdout.strip()
    fake = lambda cmd: (0, "a" * 40) if cmd[0] == "git" else (0, out)
    print(f"{name:75s} jq-> {out!r:28s} G8={g.github_ci(False, runner=fake)[0]}")
R = lambda i, st, c, app=15368, name="validate": {"id": i, "status": st, "conclusion": c, "name": name, "app": {"id": app}}
print("jq filter:", jqf)
run("tag push: branch run success, tag run in progress", [R(1, "completed", "success"), R(2, "in_progress", None)])
run("only the tag run (tag-only commit), in progress", [R(2, "in_progress", None)])
run("success, then a re-run in progress (stale success counts)", [R(1, "completed", "success"), R(3, "queued", None)])
run("success, then newer failure", [R(1, "completed", "success"), R(2, "completed", "failure")])
run("failure, then newer success", [R(1, "completed", "failure"), R(2, "completed", "success")])
run("success, then newer cancelled", [R(1, "completed", "success"), R(2, "completed", "cancelled")])
run("success, then newer skipped", [R(1, "completed", "success"), R(2, "completed", "skipped")])
run("other app's success newest", [R(1, "completed", "failure"), R(2, "completed", "success", app=999)])
run("check named 'validate ' (space) success", [R(1, "completed", "failure"), R(2, "completed", "success", name="validate ")])
run("success with lower id but completed later than a failure (re-run ordering)", [R(5, "completed", "failure"), R(4, "completed", "success")])
