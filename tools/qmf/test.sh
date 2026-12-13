#!/usr/bin/env bash
# Read-only audio experiment. Uses the installed private ABI in a separate process.
set -euo pipefail
cd "$(dirname "$0")"
expected=fb52af60aee34ef749f6ff5994000b53b5fc83ed3b32e4ef0b1c78fe27357b61
actual=$(adb -d shell sha256sum /vendor/lib64/libcodec2_soft_ddpdec.so)
[[ ${actual%% *} == "$expected" ]] || { echo "Unrecognized Dolby build" >&2; exit 1; }
tmp=$(mktemp -d)
remote=/data/local/tmp/scout-qmf-$$
trap 'rm -f "$tmp/test"; rmdir "$tmp"; adb -d shell rm -f "$remote"' EXIT
aarch64-linux-android35-clang++ -O2 -static-libstdc++ ScoutQmf.cpp -ldl -o "$tmp/test"
adb -d push "$tmp/test" "$remote"
adb -d shell "LD_LIBRARY_PATH=/vendor/lib64:/system/lib64:/apex/com.android.media.swcodec/lib64 timeout 6 $remote"
