# SPDX-License-Identifier: MIT
"""P4 evaluation, step 3: dense retrieval with a pinned ONNX model (runs INSIDE the container, --network=none).

    python embed_onnx.py --model-dir /models/<repo>@<rev> --name e5-small --pooling mean --prefix e5 \
        --work /work --out /out --threads 6

Third-party imports: numpy, onnxruntime, tokenizers (exact versions and hashes in requirements.lock).
Loads only onnx/model.onnx (+ external data) and onnx/tokenizer.json; never pickle weights, no remote code.
Encodes the verbatim and the normalised text of every ayah (and of the Qur'an QA passages, if present),
then every query (raw and normalised), and writes top-100 runs plus resource measurements.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

TOP = 100


def rss_mib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def current_rss_mib() -> float:
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024.0
    return -1.0


class Encoder:
    def __init__(self, model_dir: Path, pooling: str, threads: int, max_len: int):
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        so.inter_op_num_threads = 1
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.sess = ort.InferenceSession(str(model_dir / "onnx" / "model.onnx"), so,
                                         providers=["CPUExecutionProvider"])
        self.tok = Tokenizer.from_file(str(model_dir / "onnx" / "tokenizer.json"))
        self.tok.enable_truncation(max_length=max_len)
        self.inputs = [i.name for i in self.sess.get_inputs()]
        self.outputs = [o.name for o in self.sess.get_outputs()]
        self.pooling = pooling

    def n_tokens(self, texts):
        return [len(e.ids) for e in self.tok.encode_batch(texts)]

    def encode(self, texts: list[str], batch: int) -> np.ndarray:
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        out = np.zeros((len(texts), 0), dtype=np.float32)
        vecs = [None] * len(texts)
        for b in range(0, len(order), batch):
            idx = order[b:b + batch]
            enc = self.tok.encode_batch([texts[i] for i in idx])
            L = max(len(e.ids) for e in enc)
            ids = np.zeros((len(enc), L), dtype=np.int64)
            pad_id = self.tok.token_to_id("<pad>")
            ids[:] = pad_id if pad_id is not None else 1
            mask = np.zeros((len(enc), L), dtype=np.int64)
            for k, e in enumerate(enc):
                ids[k, :len(e.ids)] = e.ids
                mask[k, :len(e.ids)] = 1
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.inputs:
                feed["token_type_ids"] = np.zeros_like(ids)
            # a model that declares its own pooled output (bge-m3: sentence_embedding) is used as is
            name = "sentence_embedding" if "sentence_embedding" in self.outputs else self.outputs[0]
            hidden = self.sess.run([name], feed)[0]
            if hidden.ndim == 2:  # model already pools
                v = hidden
            elif self.pooling == "cls":
                v = hidden[:, 0]
            else:
                m = mask[..., None].astype(np.float32)
                v = (hidden * m).sum(1) / np.clip(m.sum(1), 1e-9, None)
            v = v / np.linalg.norm(v, axis=1, keepdims=True)
            for k, i in enumerate(idx):
                vecs[i] = v[k].astype(np.float32)
        out = np.stack(vecs)
        return out


def topk(scores: np.ndarray, k: int):
    k = min(k, scores.shape[-1])
    part = np.argpartition(-scores, k - 1)[:k]
    return part[np.argsort(-scores[part], kind="stable")]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", type=Path, required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--pooling", choices=("mean", "cls"), required=True)
    ap.add_argument("--prefix", choices=("e5", "none"), required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--max-len", type=int, default=512)
    ap.add_argument("--skip-qpc-direct", action="store_true", help="only MaxP over ayah vectors for passages")
    args = ap.parse_args(argv)
    out = args.out / args.name
    out.mkdir(parents=True, exist_ok=True)
    qp, pp = ("query: ", "passage: ") if args.prefix == "e5" else ("", "")
    stats = {"name": args.name, "pooling": args.pooling, "prefix": args.prefix, "threads": args.threads,
             "batch": args.batch, "max_len": args.max_len, "versions": {
                 "python": sys.version.split()[0], "numpy": np.__version__, "onnxruntime": ort.__version__,
                 "tokenizers": __import__("tokenizers").__version__},
             "cpu_count_visible": os.cpu_count()}
    files = sorted(p for p in (args.model_dir / "onnx").iterdir() if p.is_file())
    stats["model_files"] = {p.name: {"bytes": p.stat().st_size, "sha256": sha256(p)} for p in files}
    stats["model_disk_bytes_used"] = sum(p.stat().st_size for p in files if p.name.startswith(("model.onnx", "Constant", "tokenizer.json")))
    stats["rss_before_load_mib"] = round(current_rss_mib(), 1)
    t = time.perf_counter()
    enc = Encoder(args.model_dir, args.pooling, args.threads, args.max_len)
    stats["load_s"] = round(time.perf_counter() - t, 2)
    stats["rss_after_load_mib"] = round(current_rss_mib(), 1)
    stats["onnx_inputs"], stats["onnx_outputs"] = enc.inputs, enc.outputs
    print(json.dumps({k: stats[k] for k in ("load_s", "rss_after_load_mib", "onnx_inputs", "onnx_outputs")}), flush=True)

    ayat = [json.loads(x) for x in (args.work / "ayat.jsonl").read_text(encoding="utf-8").splitlines()]
    queries = [json.loads(x) for x in (args.work / "queries.jsonl").read_text(encoding="utf-8").splitlines()]
    qpc_path = args.work / "qpc.jsonl"
    qpc = [json.loads(x) for x in qpc_path.read_text(encoding="utf-8").splitlines()] if qpc_path.exists() else []
    ayah_ids = np.array([a["id"] for a in ayat])
    id_pos = {a["id"]: i for i, a in enumerate(ayat)}
    runs_dir = args.work / "runs"
    for variant in ("orig", "norm"):
        qfield = "text" if variant == "orig" else "text_norm"
        texts = [pp + a[variant] for a in ayat]
        ntok = enc.n_tokens(texts)
        stats[f"ayah_{variant}_tokens"] = {"mean": round(statistics.mean(ntok), 1), "max": max(ntok),
                                           "truncated": sum(1 for n in ntok if n >= args.max_len)}
        t = time.perf_counter()
        A = enc.encode(texts, args.batch)
        stats[f"encode_ayah_{variant}_s"] = round(time.perf_counter() - t, 2)
        np.save(out / f"ayah_{variant}.npy", A)
        print(args.name, variant, "ayat encoded", stats[f"encode_ayah_{variant}_s"], "s", flush=True)
        P = None
        if qpc and not args.skip_qpc_direct:
            ptexts = [pp + p[variant] for p in qpc]
            ntok = enc.n_tokens(ptexts)
            stats[f"qpc_{variant}_tokens"] = {"mean": round(statistics.mean(ntok), 1), "max": max(ntok),
                                              "truncated": sum(1 for n in ntok if n >= args.max_len)}
            t = time.perf_counter()
            P = enc.encode(ptexts, max(1, args.batch // 4))
            stats[f"encode_qpc_{variant}_s"] = round(time.perf_counter() - t, 2)
            np.save(out / f"qpc_{variant}.npy", P)
            print(args.name, variant, "passages encoded", stats[f"encode_qpc_{variant}_s"], "s", flush=True)
        run_a, run_p, run_m, lat_enc, lat_total = {}, {}, {}, [], []
        for q in queries:
            t0 = time.perf_counter()
            qv = enc.encode([qp + q[qfield]], 1)[0]
            t1 = time.perf_counter()
            s = A @ qv
            top = topk(s, TOP)
            t2 = time.perf_counter()
            lat_enc.append((t1 - t0) * 1000)
            lat_total.append((t2 - t0) * 1000)
            run_a[q["qid"]] = [[int(ayah_ids[i]), round(float(s[i]), 6)] for i in top]
            if qpc:
                mx = np.array([max(s[id_pos[i]] for i in p["ids"]) for p in qpc])
                run_m[q["qid"]] = [[qpc[i]["pid"], round(float(mx[i]), 6)] for i in topk(mx, TOP)]
                if P is not None:
                    ps = P @ qv
                    run_p[q["qid"]] = [[qpc[i]["pid"], round(float(ps[i]), 6)] for i in topk(ps, TOP)]
        for col, sysname, run in (("ayah", f"{args.name}_{variant}", run_a),
                                  ("qpc", f"{args.name}_{variant}", run_p),
                                  ("qpc", f"{args.name}_{variant}_maxp", run_m)):
            if run:
                (runs_dir / col).mkdir(parents=True, exist_ok=True)
                (runs_dir / col / f"{sysname}.json").write_text(json.dumps(run), encoding="utf-8")
        lat_enc.sort()
        lat_total.sort()
        stats[f"query_{variant}_ms"] = {
            "n": len(lat_total),
            "encode_p50": round(statistics.median(lat_enc), 2),
            "encode_p95": round(lat_enc[int(0.95 * (len(lat_enc) - 1))], 2),
            "encode_plus_search_6236_p50": round(statistics.median(lat_total), 2),
            "encode_plus_search_6236_p95": round(lat_total[int(0.95 * (len(lat_total) - 1))], 2)}
    stats["index_bytes_float32_6236"] = int(A.nbytes)
    stats["embedding_dim"] = int(A.shape[1])
    stats["peak_rss_mib"] = round(rss_mib(), 1)
    (out / "stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    print(json.dumps(stats, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
