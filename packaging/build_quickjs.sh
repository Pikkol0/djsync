#!/usr/bin/env bash
# 1.5.1 (B166, C354): QuickJS-NG (qjs) built for the machine running the script. Used for the two Mac builds: the
# published qjs-darwin-* follow the macOS of the machine that built them (26 for v0.18.0), these run from the macOS
# given in MACOSX_DEPLOYMENT_TARGET (14 on Apple silicon, 11 on Intel).
#   MACOSX_DEPLOYMENT_TARGET=11.0 packaging/build_quickjs.sh out/      # -> out/qjs
set -euo pipefail
OUT="$(mkdir -p "${1:-out}" && cd "${1:-out}" && pwd)"
WORK="$(mktemp -d)"
QUICKJS_TAG="${QUICKJS_TAG:-v0.18.0}"
git clone -q --depth 1 --branch "$QUICKJS_TAG" https://github.com/quickjs-ng/quickjs "$WORK/quickjs"
cmake -S "$WORK/quickjs" -B "$WORK/build" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_OSX_DEPLOYMENT_TARGET="${MACOSX_DEPLOYMENT_TARGET:-}" >/dev/null
cmake --build "$WORK/build" --target qjs_exe -j"$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)" >/dev/null
cp "$WORK/build/qjs" "$OUT/qjs"
strip "$OUT/qjs"
echo 'console.log(6 * 7)' > "$WORK/t.js"
test "$("$OUT/qjs" "$WORK/t.js")" = 42
ls -la "$OUT/qjs"
