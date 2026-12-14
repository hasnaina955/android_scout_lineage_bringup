> Dated test record. Follow the [release checklist](../release.md) for current work.

# Scout LineageOS 24.0 review · 14 December 2026

## Update the kernel independently of UX experiments

I extracted boot and system_dlkm from lineage-24.0-20261213-UNOFFICIAL-scout.zip
(SHA-256 `a657c308f244a0aaf3a922ff4090a9eed4116f8311f3dcaa062f3717b252b14e`).
The embedded kernel is 6.1.157-android14-11-g14047afecd8b-ab16012876.
Its compressed bytes match the local stock boot kernel, SHA-256
`cf0de7380c317db223e834df07f04d683d87b4c1a314d5a6742f7c5349c04c6d`.
The complete boot images have different hashes. Compare the kernel payload separately.
The December 6 phone capture reports this same kernel and Lineage version 24.0.
The Motorola fingerprint alone cannot establish which OS was running.
After sideload, ADB confirmed boot completion on slot A, Lineage
24.0-20261213-UNOFFICIAL-scout, the exact kernel above, December 1 platform
and October 1 vendor patches, and 60 ms DAP prediction. The running module
list includes bluetooth, rfcomm, nfc and wlan_drv_gen4m_6878.

The OTA feed advertises December 1. Device BoardConfig.mk lines 170–171
set vendor and boot security patch dates to October 1. These dates describe
different components. Keep them tied to verified coverage.

Motorola's matching tag is MMI-A171VCH.41-15 in both repositories.
The local checkouts match the peeled tags. No newer VCH tag appeared in either listing.

| Component | Revision | Role |
| --- | --- | --- |
| [Motorola kernel-mtk](https://github.com/MotorolaMobilityLLC/kernel-mtk/tree/MMI-A171VCH.41-15) | c20e0c308 | Source baseline merged with Google r29 |
| [Motorola device modules](https://github.com/MotorolaMobilityLLC/kernel-kernel_device_modules-6.1/tree/MMI-A171VCH.41-15) | 200d6a2 | MediaTek driver baseline |
| [Google GKI releases](https://source.android.com/docs/core/architecture/kernel/gki-android14-6_1-release-builds) | android14-6.1-2025-12_r33, b683c07673ad, November 20, build 16965225 | First candidate for a separate engineering build |

The [r29 to r33 log](https://android.googlesource.com/kernel/common/+log/android14-6.1-2025-12_r29..android14-6.1-2025-12_r33)
contains 78 commits. These include Binder lifetime fixes f5c04893 and d2f104a5,
memory cgroup cleanup b683c076, dm-bow 532996c0, and Bluetooth SCO, RFCOMM
and L2CAP changes. The extracted configuration enables Binder, MEMCG and
DM_BOW in the kernel. BT and BT_RFCOMM are modules. The OTA system_dlkm
contains bluetooth.ko and rfcomm.ko. Both loaded on the phone after reboot.
The commit count includes nonsecurity work and changes outside arm64.
These fixes do not establish the cause of the observed call or audio symptoms.

1. Pin the current private scout-kernel revision, vendor image, ScoutDrop WLAN
   build and signed rollback artifacts. BoardConfig.mk lines 43–87 prefer
   device/motorola/scout-kernel over local prebuilts. Editing kernel-mtk alone
   has no effect on this build.
2. Stage Google's production arm64 gzip GKI and matching system modules from
   the same build. Keep boot.img and the standalone kernel consistent.
   Check KMI, symbol CRCs, module signatures, dependencies and partition sizes
   against both vendor ramdisk and vendor_dlkm, including ScoutDrop's WLAN override.
   Keep Motorola DTB, DTBO and firmware paired with the device baseline.
3. Verify the GKI certificate and OTA signing chain. On a recoverable test unit
   check recovery touch, boot, module load errors, storage, calls, Bluetooth,
   Wi-Fi, ScoutDrop, camera, suspend and rollback. Recheck the final OTA contents.
   Track newer Motorola driver and firmware drops independently. Do not infer
   full December coverage from the GKI update.

## UX experiments in order

Use the verified December 13 OTA as the control.
The [previous observations](scout-ux-20261213.md) came from December 6 software.
Record the exact framework revisions and local patches in each build. Alternate
control and candidate on the same route, brightness, temperature and workload.
Change one behavior at a time. Keep 90 Hz peak and anti-flicker on for the control.

| Priority | Evidence and next change | Decision measure |
| --- | --- | --- |
| 1. Calls | Check Dialer 0001 unbind handling first. Trace the separate 304 ms interval between MTK audio patches on answer. Identify which request or acknowledgement occupies it before changing waits. | Answer to two-way audio and UI return on handset, speaker and Buds+, with and without media. Reject lost audio or frozen exits. |
| 2. Camera | Check framework base 0015 against Photos provider callbacks. Separate seven frozen transactions from five unstable-provider kills. | 30 capture, Home, freeze and reopen cycles. Compare first preview median and worst case, saved files and gallery return. |
| 3. USB DAC | AV 0009 prefers 48 kHz on shared USB. A TWISTURA trace shows 8 kHz cached before the spatializer opened. Trace the last rate writer across call teardown, offload close and unplug. If stale, invalidate only that route's stale state. | First attach and reconnect without a service restart. Preserve 44.1/48 kHz, high-rate direct playback and voice capture. |
| 4. ScoutDrop | ShareActivity.java lines 9–19 and 34–35 leave a 20 s BLE restart scheduled after start failure, exhausted empty searches or backgrounding. Release the picker's own BLE reference and cancel its callbacks when discovery ends. Guard late callbacks and reacquire on visible retry. | No picker kicks after exit or failed search. Preserve late Mac discovery, concurrent receiving and active transfers. No evidence this explains historical idle drain. |
| 5. Buds+ | In AV 0013 freshness starts at callback receipt. Carry the sensor timestamp through DapPoseForwarder, align clock domains and measure sample age at send and output presentation. Compare AAC and LHDC separately. | Compare p50/p95 age, dropouts and turn-stop overshoot. Keep 20 ms sensor and 60 ms stereo prediction as control. Isolate DD+ QMF from downstream DAP to avoid double rotation. |
| 6. Display | Native 0001 sleeps 100 ms after scheduling a repaint on ON to DOZE_SUSPEND. Trial a bounded wait for the correct display's first presented doze frame with the existing timeout as fallback. Prior trials required a retained frame. | Compare transition time and wake energy. Reject blank AOD, missed minute ticks or fingerprint regressions. Measure shade p99 separately from HDR log volume. |

The [Dolby notes](dolby-headtracking-20261213.md) show callback-to-send p95
of 11.12 vs 11.52 ms at 10 vs 20 ms requests. The player queue precedes stereo
DAP. Avoid adding that queue to downstream effect latency. The same queue
can age a pose applied earlier in the decoder.

Battery reference from the December 13 capture was 2,878 mAh over 22 h 48 min
with 6 h 13 min screen on. Compare matched unplugged nights and active mAh/hour
separately. Keep CPU, thermal, LMKD and ZRAM policies fixed until traces show
a repeatable bottleneck. No candidate speedup or battery gain has been measured yet.
