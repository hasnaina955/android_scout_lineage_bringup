> Dated test record. Follow the [release checklist](../release.md) for current work.

# Dolby head tracking on Scout, 13 December 2026

## Where rotation happens

On build 1796567627 with the Moto Buds+ and Spatial Audio profile 4, the active E-AC-3 JOC decoder and the active music track shared PID 16988. At 16:11:24 the decoder logged 12 channels, input mask 0x2D63F and mode 9 stereo output (0x3). The separate global DAP logged changing htEnable=1 values on mask 0x3. That establishes delivery to the stereo effect. It does not establish an audible rotation of individual Atmos objects.

A silent MediaCodec probe also decoded generated 48 kHz 5.1 E-AC-3 to two channels at default, six and eight requested maximum output channels. Device and DAX hints did not move the decoder off A2DP. The installed DD+ library's DdpDynamicConfig::getOutChannelCount returns two outside the HDMI branch. AC-4 and E-AC-3 both listed only active-device, dax-state, dialog-enhancement-gain, output-level and profile-index as vendor controls. Only E-AC-3 was decoded in the probe. An internal setHTParam symbol does not demonstrate a callable Codec2 parameter or a working QMF pose path.

In a live snapshot, AudioTrack held 19,240 ready frames at 48 kHz (401 ms) and reported 514.91 ms track latency. Mixer write latency averaged 114.5 ms. These overlap. The global effect operates downstream of the player queue. Applying current pose before this queue would age it by at least the queued duration in this sample. Do not shrink every player's buffer or extrapolate across half a second.

## Integration order

1. For native Atmos, obtain a Dolby integration exposing the decoded scene and a pose-aware headphone renderer with presentation timestamps. Buffer ahead before rendering. At the output boundary use the newest pose, render once, and bypass downstream rotation for that stream. Verify object movement, recenter and route changes with a controlled JOC test and stereo capture.
2. For a separate channel-based experiment, verify discrete 5.1/7.1 PCM output from an alternate decoder in an isolated player. Confirm channel masks and impulses before routing into Scout's existing spatializer. This loses object semantics. Leave the default Dolby route intact. Avoid the previous vendor multichannel float reconfiguration crash and avoid spoofing HDMI.
3. Independently test the stereo path below. Preserve Bluetooth timing and the existing Android multichannel predictor. Earlier LHDC interval changes stalled sensor delivery.

## AV 0013 trial

The standard Scout preparation step applies AV 0013 to the pinned AV fork. Build and boot the result first. This property has no effect on the December 6 ROM.

```sh
adb -d shell setprop sys.audio.dap_prediction_ms 60
adb -d shell 'dumpsys media.audio_flinger | grep "DAP head tracking:"'
# Disable prediction for comparison
adb -d shell setprop sys.audio.dap_prediction_ms 0
```

The worker reads the setting during existing discovery checks. Check prediction_ms, advancing predicted and rotation counters, and last_error=0. The framework fallback is zero. Scout selects 60 ms in system.prop. Prediction caps at 80 ms and 0.14 rad, and skips small or implausible velocities, recenter events and samples held in the mailbox for 30 ms or longer. The mailbox age excludes upstream sensor delay. No mixer callback, sampling rate, codec or queue size changes.

Compare 0, 40 and 60 ms in randomized order with matched volume, stereo and JOC separately. Test quick stops, reversals, stillness, pause, reconnect and switching to multichannel PCM. Record actual motion-to-ear delay with synchronized movement and ear-coupler capture. Check dropouts, underruns, pose stalls, battery and CPU before release. Confirm global DAP audibly applies pose during JOC playback with content processing disabled.

## Replay evidence

tools/DapReplay.cpp uses the patched header, Eigen and libheadtracking QuaternionUtil.cpp. Feed sorted, deduplicated type-37 rows in seconds, rotation vector, local angular velocity and discontinuity count. The phone ran the ARM64 replay on two rounded sensorservice traces. The target is the first sample 115–135 ms later, approximating measured write latency. This models orientation only. It excludes the mailbox, Bluetooth jitter and acoustic response.

| Trace | Pairs | Mean error 0 → 60 ms | Median | P95 |
|---|---:|---:|---:|---:|
| First | 1678 | 2.126° → 1.611° | 1.392° → 1.347° | 6.271° → 3.829° |
| Second | 2192 | 1.255° → 1.125° | 0.955° → 0.959° | 3.070° → 2.458° |

Private probe, traces, logs and replay results remain in ux-20261213/investigation/dolby under the diagnostics workspace. Worker syntax checked against stub Android services. Full platform build and listening tests on that build remain open.

## Root listening trials on the December 6 build

Two timed HID interval comparisons kept the same A2DP route and did not change the volume. Report 6 changed from 0x1f to 0x03 and returned to 0x1f with readback. The first 10 ms trial felt more responsive. On repeat the listener could not distinguish the two. At the original 20 ms request the buds actually produced 1,470 reports in 15 seconds. At 10 ms they produced 4,463 in 45 seconds. P95 interarrival was 20.71 and 21.39 ms respectively. Keep the existing sensor request.

For prediction a temporary controller took control of the existing global DAP during JOC playback. On this specific firmware mode 0 closed IHT and rejected pose writes. Mode 2 kept IHT open while the framework sender stopped. The helper used the original HID interval and the same DapPrediction.h as AV 0013. It sent 12-byte rotation vectors through AudioEffect. During the trial the normal sender's rotation counter stayed fixed, while vendor logs showed changing htEnable=1 angles. At exit the helper returned mode 1 and released control.

The first 60 ms run delivered 3,075 updates in 60 seconds. The listener described it as magical. The matched zero-prediction comparison delivered 1,273 in 25 seconds. The temporary sender drops closely spaced reports instead of maintaining the framework mailbox. It also recenters at startup. These timing and reference differences require a separate test on the flashed build. Keep the temporary mode switch and direct HID access out of production. The ROM implementation uses the regular routed sensor and DAP owner.

The repeat 60 ms trial delivered 3,815 updates over 75 seconds. The listener preferred 60 ms over the matched zero setting and selected it for the next build. Pair AV 0013 with device commit b71f6ba. Keep the Android multichannel predictor at 150 ms. This choice applies to the stereo DAP path on Scout, including other eligible tracked A2DP devices. Only Moto Buds+ were tested.

Caveat for the repeat trial. The service reasserted mode 1 about 8 seconds before the timed run ended. The framework and temporary sender overlapped during that tail. Cleanup left the vendor HT flag off despite advancing framework counters. Cycling mode 0 then 1 restored the normal worker, report 0x1f, and changing htEnable=1 values. Do not reuse the diagnostic helper unattended. Check ownership continuously in future live tests.

## Follow-up during LHDCv5 playback

The listener reported no obvious lag during another 60 seconds at a 10 ms HID request with the normal ROM sender and no prediction helper. The buds sent 5,719 reports. Readback confirmed restoration to 20 ms. Separate four-second audio traces gave median latest callback to DAP send marker delays of 2.54 ms at 10 ms and 2.86 ms at 20 ms (P95 11.12 and 11.52 ms). These are approximate event pairings. They exclude earbud sensing, Bluetooth input, Dolby processing and audio transport. The shorter interval did not show a clear timing advantage.

LHDCv5 was active at 48 kHz. The buds reported 100 ms delay, included in the roughly 116 ms mixer write latency estimate. The 960-frame mixer quantum spans 20 ms. Measure block alignment and Dolby smoothing separately before attributing more delay. The observed 19,240 queued frames precede the global effect and do not add 401 ms to its response to a new pose. Preserve 20 ms sensor request and 60 ms prediction for the next build.

## Native QMF rendering experiment

The installed DD+ decoder can render a pose-dependent stereo signal from synthetic 5.1 and 7.1.4 QMF inputs. The stock JOC path does not provide that pose. The experiment used a separate process on the phone and left Apple Music and the installed decoder unchanged.

### Evidence

The PCM and QMF entry points converge on a common prepare function in the installed arm64 library. PCM conditionally passes the stored yaw, pitch and roll. The QMF caller supplies null in the corresponding slot. In the isolated process, supplying a three-integer orientation to dap_cpdp_prepare_cqmf followed by dap_cpdp_process changed both the rotation matrix and the output PCM. The signed inputs below are internal units.

| Synthetic center signal | Left energy | Right energy |
|---|---:|---:|
| Absent or zero pose | 18,197,133 | 17,262,272 |
| +4096 yaw | 32,578,297 | 5,841,310 |
| −4096 yaw | 4,862,380 | 31,237,308 |

Run tools/qmf/test.sh with the Android NDK toolchain bin directory on PATH and wired ADB. The silent test checks the exact library digest, two-channel output, matching baseline checksums, nonzero energy and a reversal of at least 6 dB. It passed on Scout. The private layout is inferred. Two early probe processes crashed before the channel and time-slot pointer layout was corrected. Do not load this diagnostic into a system service. No vendor binaries are included.

### Listening results and limits

The first prerecorded sweep was correctly localized center, left, center, right, center. One AudioTrack underrun occurred. The first live trial reached the level ceiling and was stopped. A lower-gain run had two trackers active because the service reasserted mode 1. Starting the track in silence before disabling downstream tracking fixed the overlap in subsequent trials. The buds also stopped reporting intermittently.

With only the pre-downmix path active, a 40-second run recorded 3,855 sensor reports and zero underruns. The listener heard a centered sound. The final trial included eight fixed reference pulses and doubled the live yaw gain, capped at ±4096. It recorded 3,810 reports and zero underruns. The stereo output reached +7.6 and −8.2 dB left versus right before AudioTrack. The listener could not clearly localize either portion. Vendor logs showed downstream htEnable=0 during the trial. Mode 1 was restored and the sensor went idle at the end. The amplified mapping is diagnostic only.

The synthetic cue used yaw only, a 60 ms bounded prediction and a separate AudioTrack. Its queue and Bluetooth delay confound live listening. No actual JOC object metadata was tested. Next compare the same saved stereo blocks before and after the mixer, with downstream content processing held constant. Validate direction, recenter drift, and presentation time before connecting real content. Keep the test harness and any automatic activation outside the ROM build. The stereo prediction candidate remains independent.

### Decoder setter versus direct QMF input

During Apple Music playback the active player PID matched the JOC decoder client, and processQmf counters advanced. The installed library's processQmf passes a null orientation when calling dap_cpdp_prepare_cqmf. Checking for the setter symbol alone overstates support.

The silent tools/qmf/test.sh now runs both routes in separate renderer contexts on the same device. With the wrapper, enabling head tracking and setting yaw via setHTParam succeeded. The stored yaw matched each requested angle. The rotation matrix remained identity and the PCM checksum stayed 094a9239 across absent, neutral and both signed poses on both channel layouts. Supplying orientation directly at QMF preparation changed the matrix and output as above.

A separate replay of 2,250 recorded Buds+ samples yielded 2,240 nonzero yaw inputs. The wrapper produced zero nonzero yaw matrix terms, while direct preparation produced 2,240. This replay used one pose per block to check propagation only. Input was synthetic, and neither test altered Apple Music. Private results are in investigation/dolby/qmf-replay.log. A real-stream implementation needs the decoder component to forward pose at QMF preparation and coordinate with the downstream tracker. The device's MediaCodec parameter list has no pose input.

After a case cycle recovered a stalled tracker, two silent instances consumed live reports beside Apple Music for 12 seconds. Each received 1,123 HID reports and rendered 2,250 synthetic 256-frame blocks. With the setter, 0 of 2,239 blocks with nonzero yaw had a nonzero yaw matrix term. With direct preparation, 2,224 of 2,224 did. The two instances sampled and recentered independently. The song itself stayed on its original decoder and downstream DAP. See investigation/dolby/qmf-comparison.log.

## Lineage 24 build candidate

Device commit e9433e3 and matching private vendor commit 52b7685 change the arm64 DD+ wrapper. The proprietary decoder is available as a prebuilt. After the Movie profile fixup, extraction checks the exact SHA-256 and replaces 44 bytes of argument setup. An enabled instance passes its own yaw, pitch and roll to QMF preparation. A disabled instance passes null even with a previous pose in memory. AC-4 is unchanged. Revert both commits together to roll back the decoder change.

With the NDK LLVM bin directory on PATH, set DEVICE to the Scout device tree, UTILS to Lineage 24 tools/extract-utils, STOCK to the original vendor/lib64/libcodec2_soft_ddpdec.so and VENDOR to the private Scout vendor tree. Run from the bringup repository with wired ADB.

```sh
work=$(mktemp -d)
PYTHONPATH="$UTILS" python3 "$DEVICE/patches/dolby-headtracking/test-qmf.py" "$STOCK" "$work/candidate.so"
cmp "$work/candidate.so" "$VENDOR/proprietary/vendor/lib64/libcodec2_soft_ddpdec.so"
tools/qmf/test.sh "$work/candidate.so"
```

Extraction passed repeat application, assembly comparison and rejection of a modified library. Both installed and candidate builds passed their expected silent tests on Scout. With synthetic 5.1 and 7.1.4 input the candidate wrapper matched direct preparation across a three-axis sweep and returned to baseline on disable. In a separate live Buds+ run the candidate received 514 reports and rotated all 2,214 blocks with nonzero yaw out of 2,250 total. This tests propagation only. The installed library and Apple Music playback were unchanged.

### Remaining activation work in order

1. Obtain a supported per-instance decoder input for the active track and route. Bind enable, timestamped pose, recenter and disable to that instance. Clear stale state on gaps, seeks, route changes and teardown. The current Codec2 interface lacks this input.
2. Place rendering close to presentation. One AAC snapshot had 25,464 ready frames at 48 kHz, about 531 ms ahead of the output stage. Feeding current pose at decode time could introduce that much extra delay. Buffer before the pose-dependent step.
3. Transfer rotation ownership at an acknowledged presentation boundary. Avoid a second rotation downstream and preserve tracking for unrelated streams. Fall back to downstream DAP if activation fails.
4. Validate with known JOC metadata, measured output direction and timing, rapid stops, reconnects and mixed playback before enabling by default.

## AAC listening follow-up

The listener reported steadier tracking with extra delay. On AAC 44.1 kHz the buds reported 150 ms sink delay and AudioFlinger averaged 197 ms write latency. These measurements overlap. The live build requested a 20 ms sensor period. SensorService timestamps showed roughly 22–24 ms gaps with occasional longer gaps.

| Four-second trace | Pose receipts | Median interval | 95th percentile interval | Median latest receipt to send |
|---|---:|---:|---:|---:|
| Earlier LHDC | 377 | 9.83 ms | 21.95 ms | 2.86 ms |
| AAC 1 | 165 | 23.25 ms | 44.94 ms | 0.45 ms |
| AAC 2 | 169 | 22.89 ms | 42.91 ms | 0.41 ms |

The slower input cadence can contribute to lag. These sessions span reconnects and do not isolate codec causality or measure motion-to-ear latency. Keep the selected bounded 60 ms stereo prediction for the next build. Compare both codecs on the same passage with matching buds low-latency mode, sink delay, sensor request and prediction. Check for sensor stalls separately. When tracing is idle, capture each session with a distinct file name.

```sh
adb -d shell 'dumpsys bluetooth_manager | grep -E "^    (mCodecConfig:|Delay Reporting:)"'
adb -d shell 'atrace -t 4 -b 8192 audio | grep "DAP head pose"' > aac.trace
python3 tools/qmf/pose-timing.py aac.trace
```

## Deployment on the December 6 phone build

KernelSU module `scout_qmf` bind-mounts the candidate decoder at boot. Its
`post-fs-data.sh` checks the device codename and both decoder digests, then
applies the stock SELinux file label before mounting. The module is stored in
`/data/adb/modules/scout_qmf`. A different base decoder is skipped, so the
module can coexist with a future ROM that already includes the fixup.

To roll back the module, disable Scout Dolby DD+ QMF pose forwarding in the
KernelSU manager and reboot. From a root ADB shell the equivalent is
`/data/adb/ksud module disable scout_qmf` followed by a reboot.

After reboot, the Dolby Codec2 service mapped the patched library and the
installed-path QMF test passed. A silent MediaCodec check decoded 12 E-AC-3
buffers to two channels through the running Dolby service.
