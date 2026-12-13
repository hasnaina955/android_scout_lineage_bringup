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

Apply with tools/scout-ux-patches.sh to a clean Scout baseline including AV 0007. Build and boot the result first. This property has no effect on the December 6 ROM.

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
