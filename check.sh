#!/usr/bin/env bash
# 不用建映像就能跑的檢查。
set -euo pipefail
cd "$(dirname "$0")"
bash -n files/usr/libexec/bootc-care/boot-test files/usr/lib/bootguard/check/required.d/*.sh
node --check files/usr/share/cockpit/bootc-care/app.js
python3 -m json.tool files/usr/share/cockpit/bootc-care/manifest.json >/dev/null
python3 -B -m unittest discover -s tests
