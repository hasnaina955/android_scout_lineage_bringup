#!/bin/bash
# Build only the flashable images (no target-files / OTA zip): images.sh [targets...]
# Default: every image flash_scout.sh can flash.
sudo touch /var/lib/scout-keepalive || exit 1
trap "sudo rm -f /var/lib/scout-keepalive" EXIT
hub=$(cd "$(dirname "$0")/../.." && pwd) || exit 1
cd "${SRC:-$HOME/android/lineage}" || exit 1
mkdir -p ~/scout_build || exit 1
export SCOUT_SCOUTDROP=true
python3 "$hub/tools/prepare_scout.py" "$PWD" --apply || exit 1
export USE_CCACHE=1 CCACHE_EXEC=/usr/bin/ccache
unset WITH_ADB_INSECURE
source build/envsetup.sh || exit 1
IMGS=${*:-bootimage initbootimage vendorbootimage systemimage systemextimage productimage vendorimage vbmetaimage vbmetasystemimage}
echo "$(date -u +%FT%TZ) build started (images: $IMGS)" >> ~/scout_build/BUILD_STATUS
if breakfast scout user && mka -k $IMGS; then
  echo "$(date -u +%FT%TZ) BUILD OK" >> ~/scout_build/BUILD_STATUS
else
  echo "$(date -u +%FT%TZ) BUILD FAILED" >> ~/scout_build/BUILD_STATUS
  exit 1
fi
