# Scout running ROM investigation · 14 December 2026

Start with **Dialer resume**, then **idle video decoding**, then **Buds+ timing**.
These are the three issues worth reproducing on the current phone before
changing the software. The [release checklist](../release.md) tracks what
ships. This record explains what to measure and which conclusions remain open.

## Which build produced the evidence?

The evening capture ran from 22:22 to 22:26 IST and includes earlier events
retained since boot. A subsequent ADB check confirmed slot A,
`24.0-20261213-UNOFFICIAL-scout`, kernel
`6.1.157-android14-11-gb683c07673ad-ab16965225` (r33), SELinux enforcing and a
90 Hz peak. The phone reports a December 1 platform patch and October 1 vendor
patch. The December 13 ZIP contained r29. The phone received r33 and a separate
ScoutDrop WLAN image afterwards. Neither the ZIP alone nor the next source
revision describes this exact installation.

Raw evidence stays local under
`Scout/Diagnostics/device/ux-20261214-222243/`. Filenames below refer to this
directory. Keep personal data out of shared traces. The [first boot record](scout-r33-live-20261214.md)
and [earlier UX trials](scout-ux-20261213.md) cover different windows.
Do not add counts from overlapping logs.

## Reproduce on the running phone first

### 1. Dialer exits when Contacts dies during resume

At 14:21:26.228 Dialer became foreground. At .251 the frozen Contacts process
(`android.process.acore`, PID 2763) died following a synchronous Binder
transaction. At .254 Dialer (PID 2816) exited because it depended on
ContactsProvider2. Three Contacts records describe one incident. Similar
Contacts deaths occurred December 7 and 11. The sender is unknown. There is
no evidence that an active call dropped. The cached Dialer reclaim seen
during morning camera use was a separate low-memory event.

- Let Contacts freeze, then resume a warm Dialer, open recents, search and
  place and receive test calls. Capture Binder sender, target, method,
  provider acquisition and thaw timing. Compare with Contacts already awake.
- Determine whether a newly acquired provider is still frozen or Dialer
  reused a cached reference. Address only the failing dependency. The queued
  recorder unbind and Photos changes cover separate paths.
- **Close when** repeated resumes and calls preserve both processes during
  use, search results, call UI and two-way audio. Record trial counts and
  compare resume latency. Keep process freezing enabled.

Evidence in `exit.txt`, `report.txt` and `../ux-20261213/raw/exits.txt`.

### 2. MediaTek AVC worker keeps waiting for buffers

Before the bugreport, 4,838 fence timeouts appeared in 349 seconds. Thread
19783 emitted 4,610. A callback remained registered nearly three hours after
the last reported codec request. The initial sample showed doze. This suggests
work may outlive playback. Battery impact remains unmeasured.

A separate event at 22:23:21.593 complicates interpretation. Dumpstate finished
inspecting PID 1025 just 9 ms before a client reported decoder death. The
service returned as PID 4572. No matching native tombstone was captured.
The follow-up had 45 warnings in 81 seconds under different conditions.

- Start with a quiet control, play AVC, pause, background the player and lock
  for five minutes. Repeat after fully stopping playback. Collect lightweight
  logs without dumpstate, then run a separate bugreport control.
- Track owner, outstanding buffers, thread CPU, suspend residency, warning
  rate and service PID. Test resume and seek. **Close when** resources return
  to the idle baseline and playback resumes reliably. Investigate independent
  restarts separately from those seen only during diagnostics.

Evidence in `logs.txt`, `resources.txt`, `threads.txt`, `power.txt`, `post.txt`
and `followup.txt`.

### 3. Moto Buds+ timing and tracking state

LHDCv5 ran at 48 kHz, 24-bit stereo, with a 20 ms encoder interval and low
latency disabled. There were 49 HAL presentation timeouts in about a minute.
A2DP timestamp errors stayed at zero, underflows stayed at two and reported
dropouts were zero. The 150 ms sink delay and roughly 181 ms mixer write
statistic can overlap. Adding them would give a misleading latency estimate.

The type 37 sensor was registered, but tracking and desired mode were disabled
and Dolby DAP recorded zero rotations. This sample cannot establish that
a preference was lost or that Apple Music used decoder-level tracking.

- Explicitly select spatial audio and tracking. Replay the same material on
  AAC and LHDC before and after reconnect. Check saved mode, route owner,
  actual sensor reports, pose age and presentation timeouts. Record perceived
  turn, stop and reversal delay alongside dropouts. The listener reported
  steadier but slower AAC tracking.
- Keep the 20 ms sensor request and preferred 60 ms stereo prediction as the
  control. Compare 10 ms separately. Align timestamps before measuring
  median and p95 sensor-to-render age. Check whether reports stall after reconnect.
- For DD+ verify the active decoder receives poses before downmix and that
  downstream DAP does not rotate the same signal again. Test stereo separately.
  **Close when** the selected mode survives reconnect, movement is measurable
  at one intended stage and the codec comparison is repeatable.

Evidence in `bt.txt`, `bt2.txt`, `tailtiming.txt`, `active*.txt`, `sensors.txt`,
`spatial.txt` and the [Dolby experiments](dolby-headtracking-20261213.md).

## Follow-up by subsystem

These checks combine supporting observations and earlier issues still awaiting
a controlled retest. A prior symptom alone does not establish a current regression.

| Area | Evidence and next test |
|---|---|
| Call setup | Earlier Buds+ calls showed 304 ms between MediaTek audio patches. Trace request and acknowledgement timing against first audible speech in both directions on handset, speaker and Bluetooth, with and without media. Check recorder unbind and return to UI separately. |
| TWISTURA USB DAC | Earlier HAL state showed 8 kHz before the 48 kHz spatializer opened. Capture the last writer across offload close, call teardown, unplug and reconnect without restarting audio. Verify shared 44.1/48 kHz negotiation, multichannel playback, high-rate direct output, microphone and voice. |
| Camera and Photos | One morning handoff succeeded. Run 30 capture, Home, freeze and reopen cycles. Measure first preview, saved images and gallery return. Distinguish frozen Binder deaths from unstable provider exits. Identify individual camera HAL property denials. |
| Color Tone | ADB resolves the companion under `/data/app`. The earlier trial restored Natural and Signature controls. Check product installation on clean boot and upgrade, persistence after relaunch, same-scene image output and Customise with user-selected permissions. |
| Display and lock screen | An older sample had 321 mapper error 7 messages. Neither December 14 sample showed recurrence. Check real HDR playback and SMPTE 2094-50 handling. Test shade pacing, fingerprint clearance, AOD minute updates, movement and wake. Measure first doze frame before changing the existing 100 ms wait. |
| Bluetooth and Dolby properties | Reads of `persist.mot_bt.lhdc_lowlatency` and `ro.vendor.dolby.no_custom_profile` were denied. Check whether each exists, who reads it and whether the value affects the route. The Bluetooth trial used a different key. Avoid broad property grants. |
| Logging | PQ and REG_SHP produced 6,709 debug entries in 81 seconds. Measure lost log history and CPU cost. Evaluate filtering just these debug tags while retaining warnings and errors. |
| PixelBoard | Its boot-time certificate exception recurred. Check installed app version, signer and user impact separately. A data app exception alone does not justify changing platform trust. |
| Wired ADB | Repeat cable reconnect and a large pull with checksum comparison. Capture transport errors before considering an adbd change. |

## Installation gaps and candidate verification

- **ScoutDrop.** ADB confirmed the WLAN driver is loaded but found neither
  `local.scout.drop` nor `/system_ext/bin/scoutdropd`. The evening capture
  also lacked the socket. Why the prior debug APK disappeared remains unknown.
  Check package state per user and install history. On the integrated build
  verify drawer entry, daemon, socket, permissions and discovery after reboot.
  Exercise failed searches, backgrounding, concurrent receive, cancellation
  and Wi-Fi recovery. Check that picker BLE retries stop after exit.
- **Framework.** The live framework and services JARs matched the December 13
  OTA. The UX manifest omitted the framework integration. The four classes
  listed in the [release checklist](../release.md) were absent. Verify the
  signed artifact and installed JARs independently. No integrity verdict was
  measured. Retest sign-in, notifications and fingerprint use.
- **Kernel and boot.** Compare Settings with `uname -r` and the active slot.
  Earlier r29 logs showed duplicate CMDQ registrations and absent mailbox
  requests. Verify the rebuilt module, four proc entries, recovery, camera
  and display on a cold boot. The retained kernel tail misses early boot.
  Check PowerHAL GETCRTC and GETENCODER denials, mount-specific read-ahead
  after boot and during OTA merge, and release of expedited RCU. See the
  [r33 test plan](../reference/scout-gki-r33.md).
- **Patch levels.** Track vendor coverage against matching Motorola sources
  and firmware separately from Android and GKI updates. Require evidence
  for any date change.
- **Emoji.** A candidate-only change. Temporary fonts rendered eight test
  glyphs on the phone. Verify the signed image, OTA snapshot space for the
  roughly 215 MiB uncompressed increase and system text after boot.

## Performance and battery comparison

| Evening process sample | Janky frames / total | Share | p99 frame time |
|---|---:|---:|---:|
| Launcher | 420 / 55,239 | 0.76% | 22 ms |
| Settings | 56 / 9,075 | 0.62% | 21 ms |
| SystemUI | 1,906 / 91,288 | 2.09% | 31 ms |
| Dialer | 121 / 2,192 | 5.52% | 109 ms |
| Moto Camera | 36 / 496 | 7.26% | 150 ms |

Process lifetimes and workloads differ. Trace Dialer resume and camera first
preview first. Keep 90 Hz and match brightness, temperature and workloads.
The user reported unusually smooth operation. No ANR appeared since boot.
All 61 retained low-memory exits since boot were at importance 400.

BatteryStats recorded 13 h 15 min on battery, 6 h 18 min screen on and 12
percentage points discharged with the screen off. The phone was USB charging
at capture, battery 28°C, with thermal status zero at both checks. Nearly
46-minute proximity and DozePulse holds were comparable to the longest call
in roughly two hours of calls. Run a call-free unplugged night and compare
suspend residency, wakeups and discharge per hour before attributing idle
drain. Keep CPU, thermal, LMKD and ZRAM settings fixed for the comparison.

Use `gfx.txt`, `battery.txt`, `power.txt`, `exit.txt`, `thermal.txt` and
`thermalAfter.txt`. For each retest record build, kernel, route, workload,
trial count, observed failures and trace location. Add dated results alongside
this record and update the release checklist only when the evidence changes.
