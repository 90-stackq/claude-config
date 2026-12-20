#!/bin/bash
# Runs every offline check for this repo. Exit code 0 only if all pass.
cd "$(dirname "$0")/.." || exit 1
fail=0
for t in tests/test_install.py tests/test_guard.py tests/test_telemetry.py; do
  echo "== $t"; python3 "$t" 2>&1 | tail -4; [ "${PIPESTATUS[0]}" = 0 ] || fail=1
done
echo "== shell syntax"; for f in install.sh setup-script.sh hooks/update.sh tests/run.sh; do bash -n "$f" || fail=1; done
[ $fail = 0 ] && echo "ALL PASS" || echo "FAILED"
exit $fail
