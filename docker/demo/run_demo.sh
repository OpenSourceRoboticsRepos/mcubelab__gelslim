#!/bin/bash
# Headless offline demo of the GelSlim 3.0 processing pipeline (see Dockerfile header).
set -o pipefail
SRC=/opt/gelslim/Software/GUI/GelSlim
WORK=${DEMO_WORK:-/tmp/gelslim_work}
OUT=${DEMO_OUT:-/out}
mkdir -p "$OUT"
echo "[demo] python: $(python --version 2>&1); OpenCV $(python -c 'import cv2;print(cv2.__version__)')"
echo "[demo] .pyc files in the repo (magic 03f3 = CPython 2.7), sources present for all:"
for f in "$SRC"/*.pyc; do
  printf '[demo]   %s magic=%s source=%s\n' "$(basename "$f")" "$(head -c2 "$f" | od -An -tx1 | tr -d ' ')" \
    "$( [ -f "${f%c}" ] && echo yes || echo MISSING)"
done
cd /opt/gelslim/docker/demo
timeout "${DEMO_TIMEOUT:-3600}" python -u gelslim_offline.py "$SRC" "$WORK" "$OUT" 2>&1 \
  | grep -v -E "^\[INFO\] (Plotting|Ball Diameter)"
rc=$?
[ $rc -eq 124 ] && echo "[demo] RESULT: FAIL (timeout)"
exit $rc
