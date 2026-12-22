# Sourced by the Local CI harnesses after scripts/release_gate.py has run on the host.
# g8_classify <release_gate output file> <full sha>
# Reads the gate's own PASS/FAIL lines; changes no result. Prints one state for the gate:
#   PASS     exactly one line per gate G1-G8, all PASS, and the gate exited 0
#   BLOCKED  G1-G7 pass and G8 is not met ONLY because GitHub Actions did not start: there is at least
#            one 'validate' check run from the GitHub Actions app (id 15368) on this commit, every one
#            has conclusion 'failure', and every annotation on every one is GitHub's billing-lock message
#   FAIL     anything else (a G1-G7 failure, a missing or duplicated gate line, no GitHub check run at
#            all, another failure reason, an unreadable GitHub API)
# BLOCKED is not a pass: the release stays refused. A Local CI run never satisfies G8.
G8_BILLING_MSG="The job was not started because your account is locked due to a billing issue."
g8_classify() {
  local out=$1 sha=$2 g n bad="" runs r id concl anns a all=1
  for g in G1 G2 G3 G4 G5 G6 G7 G8; do
    n=$(grep -cE "^(PASS|FAIL)  $g " "$out")
    [ "$n" = 1 ] || bad="$bad $g(lines=$n)"
  done
  for g in G1 G2 G3 G4 G5 G6 G7; do grep -qE "^PASS  $g " "$out" || bad="$bad $g"; done
  echo "gate lines: $(grep -cE '^(PASS|FAIL)  G[1-8] ' "$out") (PASS $(grep -cE '^PASS  G[1-8] ' "$out"), FAIL $(grep -cE '^FAIL  G[1-8] ' "$out"))"
  if [ -n "$bad" ]; then RG_STATE=FAIL; RG_WHY="not passed or malformed:$bad"; return; fi
  if grep -qE "^PASS  G8 " "$out" && [ "${RC[release_gate]}" = 0 ]; then RG_STATE=PASS; RG_WHY="G1-G8 pass"; return; fi
  runs=$(gh api "repos/othoth77/islam/commits/$sha/check-runs?check_name=validate&app_id=15368" \
           --jq '[.check_runs[] | select(.app.id==15368) | "\(.id):\(.conclusion // "pending")"] | join(" ")' 2>&1) \
    || { RG_STATE=FAIL; RG_WHY="G8 not met and GitHub API unreadable: ${runs:0:120}"; return; }
  echo "GitHub Actions 'validate' check runs on ${sha:0:12}: '${runs:-none}'"
  if [ -z "$runs" ]; then RG_STATE=FAIL; RG_WHY="G8 not met: no GitHub Actions check run on this commit (cause not attributable to the billing lock)"; return; fi
  for r in $runs; do id=${r%%:*}; concl=${r#*:}
    anns=$(gh api "repos/othoth77/islam/check-runs/$id/annotations" --jq '.[].message' 2>/dev/null) || anns=""
    echo "  run $id ($concl): annotations: '$(echo "$anns" | tr '\n' '|')'"
    [ "$concl" = failure ] && [ -n "$anns" ] || { all=0; continue; }
    while IFS= read -r a; do [ "$a" = "$G8_BILLING_MSG" ] || all=0; done <<< "$anns"
  done
  if [ $all = 1 ]; then RG_STATE=BLOCKED; RG_WHY="G1-G7 pass; G8 BLOCKED: GitHub Actions job not started (account billing lock)"
  else RG_STATE=FAIL; RG_WHY="G8 not met for a reason other than the billing lock alone"; fi
}
