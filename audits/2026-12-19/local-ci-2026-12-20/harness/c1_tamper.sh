#!/bin/bash
# C1 tamper simulation: a committed hand edit to a generated section README must be caught
# by the unit test and by the CI rebuild diff.
set -u
cp -a /work /tmp/t && cd /tmp/t || exit 2
sed -i '0,/محجوز — النص غير منشور/s//منشور/' hadith/README.md
git diff --stat
git -c user.name=t -c user.email=t@t commit -qam tamper
python3 -m unittest tests.test_validators.RepositoryStateTests.test_section_indexes_match_register > /tmp/ut.txt 2>&1
ut=$?
tail -1 /tmp/ut.txt
python3 scripts/build_register.py > /dev/null
git diff --quiet
rd=$?
echo "unit test exit=$ut (expect non-zero); rebuild diff exit=$rd (expect 1, as in CI)"
if [ "$ut" -ne 0 ] && [ "$rd" -eq 1 ]; then echo "tamper detected by both"; else echo "TAMPER NOT DETECTED"; exit 1; fi
