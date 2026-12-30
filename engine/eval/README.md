# P4 semantic-search evaluation (`engine/eval/`)

Evaluation harness only. **Nothing here is part of the engine runtime**: `engine/search.py` and the
index are unchanged, lexical search never needs a model, and no model is installed or shipped.
Method, results and the recommendation are in [../SEMANTIC.md](../SEMANTIC.md). Licence: MIT.

| File | Role | Runs where |
|---|---|---|
| `questions_public.json` | 36 Arabic questions, 72 gold ayat, each justified by a verbatim quote. Agent-written, **pending human review**; 6 removed for similarity to Qur'an QA (review P4-1) | committed data |
| `check_qqa_overlap.py` | Local-only check that no public question is close to a Qur'an QA question; prints only PASS/FAIL and counts | host, stdlib, needs the local QQA files |
| `prepare.py` | Exports ayat (verbatim + normalised), Qur'an QA passages rebuilt from our ayat by reference, queries, qrels | host, stdlib |
| `lexical.py` | bm25 OR baselines over the engine's FTS5 index (`text_loose`), plus the engine's own AND mode | host, stdlib |
| `evaluate.py` | Metrics, RRF hybrids, selection on train+dev, aggregate JSON (no per-question rows) | host, stdlib |
| `compare.py` | Compares two lexical retrieval functions on the committed query sets: metrics and paired bootstrap from `evaluate.py`; `python3 -m engine.eval.compare --a word --b ranked` | host, stdlib, writes nothing |
| `requirements.lock` | Exact wheels with sha256 (verified against PyPI) | container |
| `models.json` | Model repos, pinned commits, licences, sha256 of every file used | |
| `fetch_models.sh` | Downloads the files listed in `models.json` (data only) and fails on any sha256 or size mismatch | host, `curl` |
| `run_model.sh`, `run_all.sh` | Run the embedding step in a rootless container, `--network=none`, on the shared heavy lock; arguments validated and passed positionally. The logged runs used equivalent earlier versions (see the script headers) | host, podman |
| `results/2026-12-20-results.json` | Aggregate metrics, resources, versions | committed output |

The embedding step [`container/embed_onnx.py`](container/embed_onnx.py) (numpy, onnxruntime, tokenizers)
runs only inside the container; it is the file whose sha256 is recorded in the results file, and it is the
only directory the engine's standard-library-only test skips (it is never imported by the engine).

## Data that is never committed

The Qur'an QA 2023 Task A files (AyaTEC v1.2 questions, qrels, Thematic QPC; CC BY-NC-ND 4.0) are
downloaded to the scratch area only and read as untrusted data with `python3 -I`. Only aggregate metrics
derived from them are committed. Their passages and answers are mapped to our canonical text by
`surah:ayah` range; their own Arabic text (another Tanzil text type) is not used.

## Reproduce

Scratch area: `/var/tmp/islam-p4/` (models, wheels, venv, data, work, outputs). Never inside the repository.

```bash
S=/var/tmp/islam-p4; [ -e $S ] || [ -L $S ] || mkdir -m 700 $S
# not a symlink, owned by you, not writable by group or others (if it is: check its content, then chmod go-w $S)
[ ! -L $S ] && [ -d $S ] && [ -O $S ] && [ -z "$(find $S -maxdepth 0 -perm /022)" ] || { echo "refusing $S"; exit 4; }
mkdir -p $S/{data,models,venv,wheels,harness,work,out,logs}
python3 -m engine.build_index                                     # build/quran-index.sqlite

# 1. data (network): Qur'an QA 2023 at commit 24bce063cd52087e62e42d0e5cb7abee26aa2845
C=24bce063cd52087e62e42d0e5cb7abee26aa2845; D=$S/data/qqa2023
for f in Task-A/data/QQA23_TaskA_ayatec_v1.2_{train,dev,test}.tsv Task-A/data/Thematic_QPC/QQA23_TaskA_QPC_v1.1.tsv \
         Task-A/data/qrels/QQA23_TaskA_ayatec_v1.2_qrels_{train,dev,test}.gold \
         Task-A/data/qrels/verse_based_answers/ayatec_v1.2_qrels_over_verse_answers_{train,dev,test}.gold; do
  mkdir -p "$D/$(dirname $f)"; curl -sSfL --proto '=https' --proto-redir '=https' -o "$D/$f" "https://gitlab.com/bigirqu/quran-qa-2023/-/raw/$C/$f"; done

# 2. models (network, data only) and wheels (network, inside a container)
cp engine/eval/*.sh engine/eval/requirements.lock engine/eval/container/embed_onnx.py $S/harness/
$S/harness/fetch_models.sh $PWD/engine/eval/models.json > $S/logs/fetch_models.log   # fails on any mismatch
IMG=docker.io/library/python@sha256:c0f2c86bffc717a7b42cb53ff6022ff5f51f25f355ef496fca4b06b316e78fcd
systemd-run --user --wait --pipe --collect -p MemoryMax=4G podman run --rm --userns=keep-id --cap-drop=ALL \
  --security-opt no-new-privileges -v $S/wheels:/wheels:Z -v $S/harness:/harness:ro,Z $IMG \
  pip download --no-deps -d /wheels -r /harness/requirements.lock
systemd-run --user --wait --pipe --collect -p MemoryMax=4G podman run --rm --network=none --userns=keep-id \
  --cap-drop=ALL --security-opt no-new-privileges -e HOME=/tmp -v $S/wheels:/wheels:ro,Z -v $S/venv:/venv:Z \
  -v $S/harness:/harness:ro,Z $IMG sh -c 'python -m venv /venv/p4 && /venv/p4/bin/pip install --no-index \
  --find-links /wheels --require-hashes --no-deps -r /harness/requirements.lock'

# 3. evaluation
python3 -I engine/eval/check_qqa_overlap.py --repo . --qqa $S/data/qqa2023   # must print PASS
python3 -I engine/eval/prepare.py --repo . --work $S/work --qqa $S/data/qqa2023
python3 -I engine/eval/lexical.py --repo . --work $S/work
$S/harness/run_all.sh                         # each model: own container, --network=none, MemoryMax=12G, heavy lock
python3 -I engine/eval/evaluate.py --work $S/work --stats $S/out --meta $S/out/meta.json \
  --out engine/eval/results/2026-12-20-results.json
```

`systemd-run --user --scope` fails from some login sessions on this host (cgroup permission); the scripts
therefore use a transient user service (`systemd-run --user --wait --pipe --collect`).
