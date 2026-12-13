#!/bin/bash
# Apply only the post-20261206 fixes over an already patched Scout checkout.
# Default is check-only. No repo sync, branch changes or conflict resolution.
set -euo pipefail
tree=$(realpath "${1:?usage: scout-ux-patches.sh SOURCE_TREE [--apply]}")
mode=${2:---check}
[[ $mode == --apply || $mode == --check ]] || exit 2
root=$(cd "$(dirname "$0")/../patches/lineage-24.0" && pwd)
test -f "$tree/device/motorola/scout/lineage_scout.mk" || {
    echo "Expected a Scout LineageOS tree, check the device branch" >&2
    exit 1
}
projects=(packages/apps/Dialer frameworks/base frameworks/native frameworks/av)
patches=(
    packages_apps_Dialer/0001-Dialer-release-recorder-on-unbind.patch
    frameworks_base/0015-Scout-thaw-Photos-provider-on-acquisition.patch
    frameworks_native/0003-libui-check-SMPTE-2094-50-support.patch
    frameworks_av/0013-AudioFlinger-bounded-DAP-prediction.patch
)
pending=()
for i in "${!projects[@]}"; do
    dir="$tree/${projects[i]}"
    file="$root/${patches[i]}"
    [[ -f "$file" && -e "$dir/.git" ]] || { echo "Missing $dir or $file" >&2; exit 1; }
    git -C "$dir" diff --quiet HEAD -- || { echo "Dirty project $dir" >&2; exit 1; }
    if git -C "$dir" apply --reverse --check "$file" 2>/dev/null; then
        echo "Already present: ${projects[i]}"
    else
        git -C "$dir" apply --check "$file"
        pending+=("$i")
        echo "Ready: ${projects[i]} $(git -C "$dir" rev-parse --short HEAD)"
    fi
done
if [[ $mode == --apply ]]; then
    for i in "${pending[@]}"; do
        git -C "$tree/${projects[i]}" am "$root/${patches[i]}"
    done
fi
