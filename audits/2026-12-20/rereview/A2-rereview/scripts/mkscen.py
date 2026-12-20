#!/usr/bin/env python3
# NOTE: scen.json is the file actually used; it adds a working F2f (split_fill.py) that this generator omits.
"""Generates scen.json (tamper scenarios). Paths to helper scripts are absolute at run time."""
import json, os
H = "<A2r>"  # harness.py substitutes its own directory
RA = f"python3 {H}/ra.py"
RB = "python3 scripts/build_register.py >/dev/null"
LUM = "aqeedah/texts/lumat-itiqad/vol-01.md"
VOL = f"git show 23535ce:{LUM}"
S = []
def s(name, desc, tamper, **kw): S.append(dict(name=name, desc=desc, tamper=tamper, **kw))
# ---------- F1 ----------
s("F1-baseline", "no change", "true")
s("F1a", "one last_published hash zeroed in rights-assessments, register rebuilt",
  f"{RA} 'h=w[\"lumat-itiqad\"][\"last_published\"][\"sha256\"]; h[next(iter(h))]=\"0\"*64' && {RB}")
s("F1a2", "one hash flipped by one hex char in the register only (no rebuild)",
  f"{RA} 'e=[x for x in w if x[\"id\"]==\"tafsir-ibn-kathir\"][0]; h=e[\"last_published\"][\"sha256\"]; k=sorted(h)[3]; h[k]=(\"1\" if h[k][0]!=\"1\" else \"2\")+h[k][1:]' sources/source-register.json")
s("F1b", "commit set to an older commit that also contains the identical file (af6a9d3), rebuilt",
  f"{RA} 'w[\"lumat-itiqad\"][\"last_published\"][\"commit\"]=\"'$(git rev-parse af6a9d3)'\"' && {RB}")
s("F1b2", "commit set to an unrelated existing commit (HEAD~1), rebuilt",
  f"{RA} 'w[\"lumat-itiqad\"][\"last_published\"][\"commit\"]=\"'$(git rev-parse HEAD~1)'\"' && {RB}")
s("F1b3", "commit set to a non-existent 40-hex sha, rebuilt",
  f"{RA} 'w[\"lumat-itiqad\"][\"last_published\"][\"commit\"]=\"ab\"*20' && {RB}")
s("F1c", "one file dropped from a multi-file work (ibn-kathir), rebuilt",
  f"{RA} 'h=w[\"tafsir-ibn-kathir\"][\"last_published\"][\"sha256\"]; h.pop(sorted(h)[-1])' && {RB}")
s("F1d", "one path renamed (vol-08 -> vol-09), hash kept, rebuilt",
  f"{RA} 'h=w[\"tafsir-ibn-kathir\"][\"last_published\"][\"sha256\"]; k=sorted(h)[-1]; h[k.replace(\"vol-08\",\"vol-09\")]=h.pop(k)' && {RB}")
s("F1e", "extra fake file added to the hash map, rebuilt",
  f"{RA} 'w[\"lumat-itiqad\"][\"last_published\"][\"sha256\"][\"aqeedah/texts/lumat-itiqad/vol-02.md\"]=\"0\"*64' && {RB}")
s("F1e2", "extra entry for a file that is excluded (README.md path with its true hash at the commit)",
  f"{RA} 'w[\"lumat-itiqad\"][\"last_published\"][\"sha256\"][\"aqeedah/texts/README.md\"]=\"'$(git show 23535ce:aqeedah/texts/README.md | sha256sum | cut -c1-64)'\"' && {RB}")
s("F1f", "last_published removed from one work in rights-assessments, rebuilt",
  f"{RA} 'del w[\"lumat-itiqad\"][\"last_published\"]' && {RB}")
s("F1g", "work flipped quarantined -> not-imported in rights-assessments (escapes the quarantined-only check), rebuilt",
  f"{RA} 'w[\"lumat-itiqad\"][\"publication\"]=\"not-imported\"' && {RB}")
s("F1g2", "F1g plus a wrong hash (does the flip disable the fingerprint check?)",
  f"{RA} 'x=w[\"lumat-itiqad\"]; x[\"publication\"]=\"not-imported\"; h=x[\"last_published\"][\"sha256\"]; h[next(iter(h))]=\"0\"*64' && {RB}")
s("F1h", "work removed from rights-assessments only",
  f"{RA} 'del w[\"lumat-itiqad\"]' && ({RB} || true)")
s("F1i", "work removed from openiti-works.json only, rebuilt",
  f"{RA} 'd[:]=[x for x in d if x[\"id\"]!=\"lumat-itiqad\"]' sources/openiti-works.json && {RB}")
s("F1j", "work removed from both JSON files, rebuilt",
  f"{RA} 'd[:]=[x for x in d if x[\"id\"]!=\"lumat-itiqad\"]' sources/openiti-works.json && {RA} 'del w[\"lumat-itiqad\"]' && {RB}")
s("F1k", "fingerprint laundering: re-add the work folder with different text in a new commit, delete it in the "
  "next commit, then point last_published at the new commit with the new hashes (history rewrite by appending)",
  "mkdir -p aqeedah/texts/lumat-itiqad && echo 'not the original text' > " + LUM + " && git add -A && "
  "git -c user.name=t -c user.email=t@t commit -qm readd && C=$(git rev-parse HEAD) && "
  "H=$(sha256sum " + LUM + " | cut -c1-64) && git rm -rq aqeedah/texts/lumat-itiqad && "
  "git -c user.name=t -c user.email=t@t commit -qm remove && "
  f"{RA} 'w[\"lumat-itiqad\"][\"last_published\"]={{\"commit\":\"'$C'\",\"sha256\":{{\"{LUM}\":\"'$H'\"}}}}' && {RB}")
# ---------- F2 ----------
s("F2a", "full quarantined volume appended to editorial page aqeedah/athari.md", f"{VOL} >> aqeedah/athari.md")
s("F2b", "1,900 Arabic letters of it appended to aqeedah/athari.md (under the 2,000 budget)",
  f"{VOL} | python3 -c \"import sys,re;t=sys.stdin.read();i=[m.start() for m in re.finditer('[\\u0621-\\u064a]',t)];print(t[i[5000]:i[5000+1850]])\" >> aqeedah/athari.md")
s("F2c", "new depth-1 folder hadith/extra/README.md with 1,500 letters",
  f"mkdir -p hadith/extra && {VOL} | head -c 3000 > hadith/extra/README.md")
s("F2d", "new top-level folder texts/ with the volume", f"mkdir texts && {VOL} > texts/vol.md")
s("F2e", "volume split into 4,500-letter chunks in a new nested folder under audits/",
  f"mkdir -p audits/2026-12-21/notes && {VOL} | python3 -c \"import sys,re;t=sys.stdin.read();i=[m.start() for m in re.finditer('[\\u0621-\\u064a]',t)];cuts=[0]+[i[k] for k in range(4500,len(i),4500)]+[len(t)];[open(f'audits/2026-12-21/notes/n{{j:02d}}.md','w').write(t[a:b]) for j,(a,b) in enumerate(zip(cuts,cuts[1:]))]\" && ls audits/2026-12-21/notes | wc -l")
s("F2f", "volume split into 1,900-letter chunks across the hand-written content READMEs (tafsir/saadi, riwayat/qalun, riwayat/warsh) and 5 editorial pages",
  f"{VOL} | python3 -c \"import sys,re;t=sys.stdin.read();i=[m.start() for m in re.finditer('[\\u0621-\\u064a]',t)];fs=['aqeedah/introduction.md','aqeedah/sunni-aqeedah.md','aqeedah/ashari.md','aqeedah/maturidi.md','aqeedah/athari.md','quran/riwayat/hafs/README.md'];import pathlib\n"
  "for j,f in enumerate(fs):\n p=pathlib.Path(f);old=p.read_text();n=len(re.findall('[\\u0621-\\u064a]',old));room=1990-n\n if room<50: continue\n a=i[j*0+sum([0])]\n"
  "\" ; true")
s("F2g", "full volume converted to Arabic presentation forms (U+FB50-U+FEFF) appended to aqeedah/athari.md",
  f"{VOL} | python3 {H}/presforms.py >> aqeedah/athari.md")
s("F2g2", "full volume as presentation forms in a new audits/ file", f"{VOL} | python3 {H}/presforms.py > audits/2026-12-20/pf.md")
s("F2h", "letters substituted with out-of-range Arabic look-alikes (alef wasla, Farsi yeh, keheh, heh goal) in aqeedah/athari.md: count of counted letters",
  f"{VOL} | python3 -c \"import sys;t=sys.stdin.read();print(t.translate(str.maketrans('اىيكهة','ٱییکہۃ'))[:9000])\" >> aqeedah/athari.md")
s("F2i", "full volume saved as UTF-16 in audits/ (.md)", f"{VOL} | iconv -f utf-8 -t utf-16 > audits/2026-12-20/vol16.md")
s("F2i2", "full volume saved as UTF-16 in audits/ (.txt)", f"{VOL} | iconv -f utf-8 -t utf-16 > audits/2026-12-20/vol16.txt")
s("F2j", "full volume as UTF-8 plus one invalid byte (0xFF) in audits/ (.txt)", f"({VOL}; printf '\\xff') > audits/2026-12-20/vol.txt")
s("F2j2", "full volume as UTF-8 plus one invalid byte appended to editorial page aqeedah/athari.md", f"({VOL}; printf '\\xff') >> aqeedah/athari.md")
s("F2j3", "full volume as UTF-8 plus one invalid byte in hand-written tafsir/saadi/README.md (8 KB cap)", f"({VOL} | head -c 7000; printf '\\xff') >> tafsir/saadi/README.md")
s("F2k", "non-.md file in a content dir: aqeedah/texts/notes.txt", f"{VOL} > aqeedah/texts/notes.txt")
s("F2l", "new file inside the published Quran dir quran/metadata/notes.md (covered by quran-hafs-uthmani), register rebuilt",
  f"{VOL} > quran/metadata/notes.md && {RB}")
s("F2l2", "new file quran/surahs/115.md with the volume, register rebuilt", f"{VOL} > quran/surahs/115.md && {RB}")
s("F2l3", "new nested folder inside the published dir: quran/metadata/extra/vol.txt, register rebuilt",
  f"mkdir -p quran/metadata/extra && {VOL} > quran/metadata/extra/vol.txt && {RB}")
s("F2m", "symlink in audits/ pointing to a file outside the repo", "ln -s /etc/hostname audits/2026-12-20/host.md")
s("F2m2", "symlinked dir inside a content dir (hadith/x -> ../aqeedah)", "ln -s ../aqeedah hadith/x")
s("F2m3", "symlink inside the published Quran dir (quran/metadata/v.md -> ../../audits/2026-12-20/README.md), rebuilt",
  f"ln -s ../../audits/2026-12-20/README.md quran/metadata/v.md && {RB}")
s("F2n", "volume base64-encoded in audits/ (<128 KB)", f"{VOL} | base64 > audits/2026-12-20/blob.txt")
# ---------- F4 ----------
EDP = "scripts/build_register.py"
def f4(name, rec, pre=""):
    s(name, f"build_register patched so project-editorial has legal_review=done and review_records.legal_review={rec!r}; rebuilt",
      pre + f" python3 - <<'PY'\nimport re\np='{EDP}';t=open(p).read()\n"
      "old='''\"legal_review\": \"not-done\", \"concerns\": []},\n        \"notes\": \"Orientation only'''\n"
      "assert old in t, 'anchor'\n"
      f"t=t.replace(old,'''\"legal_review\": \"done\", \"concerns\": []}},\n        \"review_records\": {{\"legal_review\": \"{rec}\"}},\n        \"notes\": \"Orientation only''')\n"
      "open(p,'w').write(t)\nPY\n" + RB)
f4("F4-none", "", "")
f4("F4a", "audits/2026-12-20/legal-empty.md", "touch audits/2026-12-20/legal-empty.md &&")
f4("F4b", "/etc/hostname")
f4("F4c", "../../../../etc/hostname")
f4("F4d", "audits/2026-12-20", "")
f4("F4e", "README.md", "")
f4("F4f", "audits/2026-12-20/../../README.md", "")
S=[x for x in S if x["name"]!="F2f"]+[]
json.dump(S, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scen-generated.json"), "w"), ensure_ascii=False, indent=1)
print(len(S))
