#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
OUT=${1:-$(mktemp -d /tmp/bilcapture-acquisition.XXXXXX)}
mkdir -p "$OUT"
CXX=${CXX:-clang++}
PYTHON=${PYTHON:-python3}
"$CXX" -std=c++17 -Wall -Wextra -Werror "$ROOT/tests/test_acquisition.cpp" -o "$OUT/test_acquisition"
"$OUT/test_acquisition"
"$CXX" -std=c++17 -Wall -Wextra -Werror -I"$ROOT/tests/arduino_stubs" "$ROOT/tests/test_sketch.cpp" -o "$OUT/test_sketch"
"$OUT/test_sketch"
PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$ROOT/tests/test_capture.py" -v
"$CXX" -std=c++17 -Wall -Wextra -Werror "$ROOT/tests/synthetic_demo.cpp" -o "$OUT/synthetic_demo"
"$OUT/synthetic_demo" > "$OUT/SYNTHETIC_demo.ndjson"
"$PYTHON" "$ROOT/host/capture.py" --source synthetic --input "$OUT/SYNTHETIC_demo.ndjson" --output "$OUT/SYNTHETIC_demo.csv"
"$CXX" -std=c++17 -Wall -Wextra -Werror "$ROOT/tests/fault_stream.cpp" -o "$OUT/fault_stream"
"$OUT/fault_stream" > "$OUT/SYNTHETIC_faults.ndjson"
"$PYTHON" "$ROOT/host/capture.py" --source synthetic --input "$OUT/SYNTHETIC_faults.ndjson" --output "$OUT/SYNTHETIC_faults.csv"
echo "PASS offline entrypoints; synthetic artifacts only: $OUT"
