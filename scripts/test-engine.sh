#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KOTLINC="${KOTLINC:-kotlinc}"
JAVA="${JAVA:-java}"
command -v "$KOTLINC" >/dev/null 2>&1 || {
  echo "ERROR: kotlinc was not found. Install Kotlin or set KOTLINC." >&2
  exit 127
}
command -v "$JAVA" >/dev/null 2>&1 || {
  echo "ERROR: java was not found. Install a JDK or set JAVA." >&2
  exit 127
}
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT
"$KOTLINC" \
  "$ROOT/app/src/main/java/dev/americosimoes/vega/CalculatorEngine.kt" \
  "$ROOT/scripts/CalculatorEngineSmoke.kt" \
  -include-runtime -d "$TMP_DIR/vega-engine-tests.jar"
"$JAVA" -jar "$TMP_DIR/vega-engine-tests.jar"
