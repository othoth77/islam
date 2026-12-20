#!/usr/bin/env python3
"""F4 round 2: call check_sources.check_review_record (b9c4bff) on crafted records in a throwaway root.
Usage: f4_test_r2.py <clone>"""
import os, sys, shutil, importlib
R = "/var/tmp/a2r-f4root3"; shutil.rmtree(R, ignore_errors=True); os.makedirs(R + "/sources/reviews"); os.makedirs(R + "/audits")
os.environ["ISLAM_ROOT"] = R; sys.path.insert(0, sys.argv[1] + "/scripts")
import check_sources as c
PAD = "\nBody text. " + "x" * 220 + "\n"
GOOD = "---\nwork_id: w1\nreview: legal_review\nreviewer: A Person\ndate: 2026-12-20\nconclusion: may be published\n---\n" + PAD
def w(rel, text, mode="w"):
    p = os.path.join(R, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, mode).write(text)
w("sources/reviews/good.md", GOOD)
w("sources/reviews/crlf.md", GOOD.replace("\n", "\r\n"))
w("sources/reviews/body.md", "---\ntitle: x\n---\nwork_id: w1\nreview: legal_review\nreviewer: A\ndate: 2026-12-20\nconclusion: ok\n" + PAD)
w("sources/reviews/unclosed.md", "---\ntitle: x\n" + PAD + "work_id: w1\nreview: legal_review\nreviewer: A\ndate: 2026-12-20\nconclusion: ok\n")
w("sources/reviews/other.md", GOOD.replace("work_id: w1", "work_id: w2"))
w("sources/reviews/short.md", GOOD.replace(PAD, "\n"))
w("sources/reviews/minimal.md", "---\nwork_id: w1\nreview: legal_review\nreviewer: x\ndate: 0000-00-00\nconclusion: x\n---\n" + " " * 200)
w("sources/reviews/dup.md", "---\nwork_id: w1\nwork_id: w2\nreview: legal_review\nreviewer: x\ndate: 2026-12-20\nconclusion: x\n---\n" + PAD)
w("audits/elsewhere.md", GOOD)
os.symlink("../../audits/elsewhere.md", R + "/sources/reviews/link.md")
os.makedirs(R + "/sources/reviews/dir.md")
w("sources/reviews/sub/nested.md", GOOD)
w("/var/tmp/a2r-f4outside/x.md", GOOD)
cases = {
 "well-formed record": "sources/reviews/good.md",
 "CRLF line endings": "sources/reviews/crlf.md",
 "fields in body, not front matter": "sources/reviews/body.md",
 "unclosed front matter, fields later": "sources/reviews/unclosed.md",
 "front matter names another work": "sources/reviews/other.md",
 "under 200 bytes": "sources/reviews/short.md",
 "minimal junk (reviewer x, date 0000-00-00, padding spaces)": "sources/reviews/minimal.md",
 "duplicate work_id keys (w1 then w2)": "sources/reviews/dup.md",
 "absolute path": "/var/tmp/a2r-f4root/sources/reviews/good.md",
 "'..' path": "sources/reviews/../reviews/good.md",
 "outside folder": "audits/elsewhere.md",
 "symlinked file": "sources/reviews/link.md",
 "directory": "sources/reviews/dir.md",
 "nested subfolder": "sources/reviews/sub/nested.md",
 "non-.md": "sources/reviews/good.txt",
 "prefix trick sources/reviewsX": "sources/reviewsX/good.md",
}
def run(label, rec):
    errs = []; c.check_review_record({"id": "w1", "review_records": {"legal_review": rec}}, "legal_review", errs.append)
    print(f"{'ACCEPTED' if not errs else 'rejected'}  {label}: {errs[0][:110] if errs else ''}")
for k, v in cases.items(): run(k, v)
# symlinked sources/reviews directory -> audits/ (record really lives outside sources/reviews)
shutil.rmtree(R + "/sources/reviews"); os.symlink("../audits", R + "/sources/reviews"); w("audits/viadir.md", GOOD)
run("sources/reviews is a symlink to ../audits", "sources/reviews/viadir.md")
os.unlink(R + "/sources/reviews"); os.symlink("/var/tmp/a2r-f4outside", R + "/sources/reviews")
run("sources/reviews is a symlink to a dir outside the repo", "sources/reviews/x.md")
shutil.rmtree(R); shutil.rmtree("/var/tmp/a2r-f4outside")
