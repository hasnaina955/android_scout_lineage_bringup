#!/bin/bash
# Sync from the same hub checkout that supplies the manifest and patch series.
set -euo pipefail
hub=$(cd "$(dirname "$0")/.." && pwd)
src=${SRC:-$HOME/android/lineage}
mkdir -p "$src"
cd "$src"
git lfs version
if [[ ! -d .repo ]]; then
    repo init -u https://github.com/LineageOS/android.git -b lineage-24.0 --git-lfs --no-clone-bundle
fi
mkdir -p .repo/local_manifests
cp "$hub/manifest/scout.xml" .repo/local_manifests/scout.xml
repo sync -c -d -j"${JOBS:-8}" --no-tags --optimized-fetch
git -C vendor/motorola/scout lfs pull
python3 "$hub/tools/prepare_scout.py" "$src" --apply
