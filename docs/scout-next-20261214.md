# Scout release baseline · 14 December 2026

Target Motorola Edge 60 Fusion (scout), LineageOS 24.0. PixelOS is deferred as a ROM. Keep the previously ported framework changes. Morphy and server provisioning are out of scope.

## What the phone runs

Slot A reports 24.0-20261213-UNOFFICIAL-scout, platform patch 2026-12-01,
vendor patch 2026-10-01. The live kernel ends in gb683c07673ad-ab16965225
(r33), newer than the kernel in the ZIP. The user reports excellent smoothness
at 90 Hz. Use this phone as the performance baseline.

Both framework.jar and services.jar match the December 13 OTA by SHA-256.
The extracted framework JARs lack PixelPropsUtils, PixelDeviceRepository,
PlayIntegritySpoofService and TrickyStoreService. The local UX manifest
omitted the integration. No Play Integrity verdict was measured.

The ScoutDrop WLAN image was flashed separately. The WLAN module is loaded.
The latest ADB check found no local.scout.drop package, scoutdropd binary or
socket. The earlier debug APK installation is no longer present. Cause unknown.
The DAP predictor reports 60 ms. This setting alone does not establish the
audio path used by Apple Music.

## Next build in dependency order

1. Start with scout-next-20261214, combining UX a5c3c41 and main 1a75856.
   Use manifest/scout.xml including the Scout framework, core, Settings,
   policy, vendor/lineage and MediaTek branches. Preserve GApps, signing
   identity and OTA continuity. Record resolved revisions before building.
2. Stage the local r33 bundle at bc8062c per [kernel notes](scout-gki-r33.md).
   The manifest alone selects the older parent. Ship matched boot and
   system_dlkm, retain Motorola firmware and check the ScoutDrop WLAN image.
   Only include the CMDQ duplicate registration and mailbox fix after a
   matching module rebuild, import checks and vendor_boot validation.
3. Use device a6f52ec, vendor 52b7685 and ScoutDrop c2f0752. Keep ScoutDrop
   enabled. Include the privileged app, radio queue, send/receive lifecycle
   fixes, daemon, helpers, init, configs, group and permission mappings,
   SELinux policy and patched vendor_dlkm. Verify discovery, send, receive,
   cancellation, Wi-Fi recovery and persistence after reboot.
4. Retain 90 Hz, lock screen fingerprint clearance, small AOD clock and
   burn-in movement. Include PowerHAL panel queries, mount-aware UFS read-ahead
   and release of expedited RCU after boot. Compare frame pacing and idle drain.
5. Apply tools/scout-ux-patches.sh to the synced tree after checking for
   conflicts. Verify Dialer recorder cleanup on unbind, Photos provider thaw,
   the SMPTE 2094-50 capability check and bounded DAP prediction. Keep
   MotColorTone for Natural and Signature. Test calls, camera-to-gallery
   transitions, actual HDR playback and both color modes.
6. Retain USB DAC multichannel spatialization and the shared 48 kHz preference.
   Recheck TWISTURA after calls and reconnects for stale 8 kHz routing.
   Preserve direct playback and microphone capture. Keep the 60 ms stereo
   predictor and conditional DD+ QMF pose forwarding. Test AAC and other
   Bluetooth routes separately. Verify active decoder input and exclude
   double tracking before claiming native Apple Music tracking.
7. Inspect the signed OTA contents against this list before sideload.
   Verify the framework classes, privileged APK, daemon, policy, kernel and
   modules in the artifact. Confirm recovery, boot, current kernel in Settings,
   hardware behavior and rollback readiness. Keep platform and vendor patch
   dates separate. Publish only the verified artifact.

The branch combines bring-up sources. It does not by itself stage the local
kernel bundle, apply platform patches or produce an OTA.
