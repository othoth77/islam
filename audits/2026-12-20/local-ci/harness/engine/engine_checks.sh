#!/bin/bash
# Engine-specific checks, run inside the CI container in /work (a fresh clone at the tested SHA).
set -u
fail=0
before=$(find quran sources -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)
echo "quran/ + sources/ digest before: $before"
python3 -m engine.build_index --check || fail=1
python3 -m engine.build_index --out /tmp/idx/quran-index.sqlite || fail=1
python3 - <<'PY' || fail=1
import sys, json; sys.path.insert(0, '.')
from engine import search
con = search.open_index('/tmp/idx/quran-index.sqlite')
got = {q: search.search(con, q)['total_ayat'] for q in ('يعقلون', 'تعقلون')}
print('reference counts:', got)
n = con.execute('select count(*) from ayah').fetchone()[0]; s = con.execute('select count(*) from surah').fetchone()[0]
print('surahs', s, 'ayat', n)
sys.exit(0 if got == {'يعقلون': 22, 'تعقلون': 24} and (s, n) == (114, 6236) else 1)
PY
echo "-- tamper: one changed character in a COPY of the canonical XML must stop the build"
rm -rf /tmp/t && mkdir -p /tmp/t && cp -r engine quran /tmp/t/ && \
python3 - <<'PY'
p = '/tmp/t/quran/metadata/source/tanzil-quran-uthmani-v1.1.xml'
b = open(p, 'rb').read(); i = b.index('ٱلْحَمْدُ'.encode()); open(p, 'wb').write(b[:i] + 'ٱلْحَمْدِ'.encode() + b[i + len('ٱلْحَمْدُ'.encode()):])
PY
( cd /tmp/t && ISLAM_ROOT=/tmp/t python3 -m engine.build_index --out /tmp/t-out/i.sqlite ); rc=$?
if [ $rc -ne 0 ] && [ ! -e /tmp/t-out/i.sqlite ]; then echo "tamper detected (exit $rc), no index written"; else echo "TAMPER NOT DETECTED"; fail=1; fi
after=$(find quran sources -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)
echo "quran/ + sources/ digest after:  $after"
[ "$before" = "$after" ] || { echo "SOURCE FILES CHANGED"; fail=1; }
echo "-- tracked files under build/ or *.sqlite: '$(git ls-files build '*.sqlite')'"
[ -z "$(git ls-files build '*.sqlite')" ] || fail=1
echo "-- GPL/QAC markers in engine/ code and data (docs may quote the QAC header; they are checked for licence texts/SPDX only):"
if grep -rIlE --exclude='*.md' "GNU (Lesser |Affero )?General Public License|CHANGING IT IS NOT ALLOWED" engine; then fail=1; else echo "none in code/data"; fi
if grep -rIlE --include='*.md' "SPDX-License-Identifier: *[AL]?GPL|^ *GNU (LESSER |AFFERO )?GENERAL PUBLIC LICENSE *$|Version 3, 29 June 2007" engine; then fail=1; else echo "no GPL licence text in docs"; fi
exit $fail
