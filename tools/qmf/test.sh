#!/usr/bin/env bash
# Silent test. The optional candidate is loaded only by this test process.
set -euo pipefail
original=fb52af60aee34ef749f6ff5994000b53b5fc83ed3b32e4ef0b1c78fe27357b61
updated=7072b5c226ced3401a99ac6c19002065175bafb18f616803e955887d4f195061
installed=/vendor/lib64/libcodec2_soft_ddpdec.so
tmp=$(mktemp -d)
remote=/data/local/tmp/scout-qmf-$$
trap 'rm -f "$tmp/test"; rmdir "$tmp"; adb -d shell rm -f "$remote" "$remote.so"' EXIT
test_decoder() {
    local digest mode
    digest=$(adb -d shell sha256sum "$1")
    case ${digest%% *} in
        "$original") mode=original ;;
        "$updated") mode=updated ;;
        *) echo "Unrecognized Dolby build" >&2; exit 1 ;;
    esac
    adb -d shell "LD_LIBRARY_PATH=/vendor/lib64:/system/lib64:/apex/com.android.media.swcodec/lib64 timeout 6 $remote $1 $mode"
}
aarch64-linux-android35-clang++ -O2 -static-libstdc++ "$(dirname "$0")/ScoutQmf.cpp" -ldl -o "$tmp/test"
adb -d push "$tmp/test" "$remote"
test_decoder "$installed"
if [[ $# == 1 ]]; then
    [[ $(sha256sum "$1" | cut -d' ' -f1) == "$updated" ]] || exit 2
    adb -d push "$1" "$remote.so"
    test_decoder "$remote.so"
fi
