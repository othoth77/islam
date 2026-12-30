#!/usr/bin/env python3
"""Benchmark and soak test of the local API (rows D-11, D-12 and part of D-20 of deferred-tests.md). Standard library only.

    python3 api_load.py bench            time per route, first request apart, and memory
    python3 api_load.py soak SECONDS     mixed requests; watches memory, threads, open files and every answer

Run it in a checkout with a built index. Starts its own server on a free loopback port and stops it with SIGTERM.
Exit code 0: every answer as expected and, for soak, no growth beyond the limits below.
"""
import collections, hashlib, http.client, json, os, random, re, signal, statistics, subprocess, sys, threading, time
from urllib.parse import quote

ROUTES = {  # name: (path, expected status)
    "page": ("/", 200), "health": ("/health", 200), "surahs": ("/surahs", 200), "openapi": ("/openapi.json", 200),
    "stats": ("/stats", 200), "ayah": ("/ayah/2:255", 200), "surah 112": ("/surah/112", 200),
    "surah 2 whole": ("/surah/2", 200), "surah 2 range": ("/surah/2?from=255&to=257", 200),
    "word": ("/search?q=" + quote("يعقلون"), 200), "phrase": ("/search?mode=phrase&q=" + quote("هو الله احد"), 200),
    "prefix": ("/search?mode=prefix&q=" + quote("يعقل"), 200),
    "exact": ("/search?mode=exact&q=" + quote("قُلْ هُوَ"), 200),
    "modern": ("/search?mode=modern&q=" + quote("الصلاة"), 200),
    "ranked": ("/search?mode=ranked&q=" + quote("ما قصة أصحاب الكهف؟"), 200),
    "assistant": ("/assistant?q=" + quote("2:255 الصبر"), 200),
    "bad mode": ("/search?mode=x&q=a", 400), "no ayah": ("/ayah/2:999", 404), "bad range": ("/surah/2?from=9&to=1", 400),
}
RSS_GROWTH_MIB, FD_GROWTH, THREAD_GROWTH = 20, 4, 4


class Server:
    def __init__(self):
        t = time.monotonic()
        self.p = subprocess.Popen([sys.executable, "-B", "-m", "engine.api", "--port", "0", "--quiet"],
                                  stderr=subprocess.PIPE, text=True)
        for line in self.p.stderr:
            m = re.search(r"serving read-only on http://127\.0\.0\.1:(\d+)/", line)
            if m:
                break
        else:
            sys.exit("server did not start")
        self.port, self.start = int(m[1]), time.monotonic() - t
        self.errors = []
        threading.Thread(target=lambda: self.errors.extend(self.p.stderr), daemon=True).start()

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            t = time.monotonic(); c.request("GET", path); r = c.getresponse(); b = r.read()
            return r.status, b, time.monotonic() - t
        finally:
            c.close()

    def usage(self):
        s = open(f"/proc/{self.p.pid}/status").read()
        v = {k: int(re.search(rf"^{k}:\s+(\d+)", s, re.M)[1]) for k in ("VmRSS", "VmHWM", "Threads")}
        return {"rss": v["VmRSS"] / 1024, "peak": v["VmHWM"] / 1024, "threads": v["Threads"],
                "fds": len(os.listdir(f"/proc/{self.p.pid}/fd"))}

    def stop(self):
        t = time.monotonic(); self.p.send_signal(signal.SIGTERM); rc = self.p.wait(30)
        return rc, time.monotonic() - t


def show(u):
    return f"rss {u['rss']:.1f} MiB, peak {u['peak']:.1f} MiB, threads {u['threads']}, open files {u['fds']}"


def bench():
    s = Server(); ok = True
    print(f"start-up {s.start:.2f} s; {show(s.usage())}")
    print("| Route | Bytes | First ms | Median ms | p95 ms | Max ms |\n|---|---|---|---|---|---|")
    for name, (path, want) in ROUTES.items():
        runs = [s.get(path) for _ in range(101)]
        if {r[0] for r in runs} != {want} or len({r[1] for r in runs}) != 1:
            ok = False; print("UNEXPECTED", name, collections.Counter(r[0] for r in runs), len({r[1] for r in runs}), "bodies")
        ms = sorted(r[2] * 1000 for r in runs[1:])
        print(f"| {name} | {len(runs[0][1])} | {runs[0][2]*1000:.1f} | {statistics.median(ms):.1f} | {ms[94]:.1f} | {ms[-1]:.1f} |")
    print("after:", show(s.usage())); rc, t = s.stop(); print(f"SIGTERM: exit {rc} after {t:.2f} s; server errors: {s.errors}")
    return ok and rc == 0 and not s.errors


def soak(seconds):
    s = Server(); ref = {}; bad = collections.Counter(); count = collections.Counter(); lock = threading.Lock()
    for name, (path, want) in ROUTES.items():
        st, b, _ = s.get(path); ref[name] = hashlib.sha256(b).digest()
        if st != want: bad[f"{name} {st}"] += 1
    end = time.monotonic() + seconds
    def client(seed):
        rnd = random.Random(seed)
        while time.monotonic() < end:
            name = rnd.choice(list(ROUTES)); path, want = ROUTES[name]
            try:
                st, b, _ = s.get(path)
                key = "ok" if st == want and hashlib.sha256(b).digest() == ref[name] else \
                    "busy" if st == 503 and b'"busy"' in b else f"BAD {name} {st}"
            except OSError as e:
                key = f"BAD {name} {type(e).__name__}"
            with lock:
                count[key] += 1
                if key.startswith("BAD"): bad[key] += 1
            time.sleep(rnd.uniform(0, 0.2))
    ts = [threading.Thread(target=client, args=(i,)) for i in range(4)]
    [t.start() for t in ts]
    time.sleep(min(60, seconds / 10)); base = s.usage(); print("baseline:", show(base), flush=True)
    while any(t.is_alive() for t in ts):
        time.sleep(min(600, max(1, end - time.monotonic() + 1)))
        with lock: print(f"{seconds - max(0, end - time.monotonic()):.0f} s: {show(s.usage())}; {dict(count)}", flush=True)
    [t.join() for t in ts]; time.sleep(12); last = s.usage(); print("idle at end:", show(last))
    grown = last["rss"] - base["rss"] > RSS_GROWTH_MIB or last["fds"] - base["fds"] > FD_GROWTH or \
        last["threads"] - base["threads"] > THREAD_GROWTH
    st, _, _ = s.get("/health"); rc, t = s.stop()
    print(f"health {st}; SIGTERM: exit {rc} after {t:.2f} s; grown: {grown}; bad: {dict(bad)}; server errors: {s.errors[:5]}")
    return not (grown or bad or rc or st != 200 or s.errors)


if __name__ == "__main__":
    good = bench() if sys.argv[1] == "bench" else soak(int(sys.argv[2]))
    print("RESULT", "PASS" if good else "FAIL"); sys.exit(0 if good else 1)
