# Scout charging control on r33

## Why disabling could leave charging suspended

On December 15 the December 13 user build reported charging control disabled,
automatic mode, an 80% preference and the Limit provider. Eight consecutive
charger samples showed both adaptive inhibits asserted and the power path
forced off. At 22% the input was 4937 mV with zero bus current, negative
battery current and a 31 °C battery. The user reported recovery on selecting
an 80% limit. The shell lacked permission to read the thresholds. The exact
pair at failure and the original event that asserted the hold remain unknown.

The pinned vendor image at bdd7b79 contains the same qpnp_adaptive_charge.ko
as the r33 staging tree. Its SHA-256 is
`85cba54d52441fc1f2389984621dc2118f468a4654c44a2c08b9fe72b82d5637`.
The module is prebuilt. Disassembly and offline execution of its ARM64
setters and update function establish the following behavior. Pairs below
are written as (lower, upper).

| Condition | Driver behavior |
| --- | --- |
| Upper is -1 | Clear both adaptive votes on a valid capacity sample. Initial pair is (-1, -1). |
| Both thresholds active, capacity >= upper | Suspend input and stop battery charging. |
| Both active, capacity <= lower | Release both votes. |
| Strictly between thresholds | Keep the prior votes. |
| Only upper active | Above upper assert both, at upper stop only, one point below retain state, further below release both. |

Each setter reevaluates immediately. The upper setter accepts -1 only
when lower is -1. Invalid upper values become 100 and invalid lower
values become -1. Successful writes can therefore silently change the
requested pair. The notifier worker skips reevaluation when capacity
has not changed. Reconnecting a cable need not clear a hold.

In the offline replay, starting held at 80 with (70, 80), the old HAL wrote
upper 100 then lower 0. Both votes remained asserted at 22. Writing upper
-1 first still produced 100. Lower -1 followed by upper -1 released both.
The same test stopped at 80, held at 71, resumed at 70 and released a hold
at 85 when the cap increased to 90. This reproduces a sufficient cause
without assuming the incident's unreadable thresholds.

## Integration and failure handling

LineageParts writes LineageSettings. LineageHealth starts at boot completion
and observes those settings. Scout advertises LIMIT without toggle or bypass.
The SDK at 7c63fd7 plus Scout patch 0002 routes automatic, manual and
percentage modes to Limit. The default recharge margin is ten points.
Patch 0002 handles scheduled callbacks but previously left the old window
installed when an alarm vanished. A maximum-only comparison also hid
incomplete updates.

Patch 0003 forces explicit resets, compares both endpoints for normal
updates, and treats values outside the LineageParts slider range of 70–100
as unrestricted. It releases a missing alarm's hold and uses a one-shot
alarm while plugged in for the next scheduled start or final hour of top-up.
Battery broadcasts handle reconnects. A failed disabled reset can retry on
power connection. HAL registration triggers rebinding and reconciliation.
There is no periodic timer or additional service.

The existing single-threaded Lineage health HAL at 17defbd translates the
logical (0, 100) reset only for the two exact Motorola paths. Generic devices
retain their node handling. A changed window first clears lower then upper,
verifies (-1, -1), then programs upper followed by lower and checks both.
An unchanged active window retains its hysteresis. On an I/O failure or
clamp the HAL makes one bounded attempt to return to native disabled state.
A failed active update returns an error even when cleanup succeeds. The
two sysfs writes cannot be atomic. Readback verifies thresholds only.
Persistent I/O failure, a missing capacity sample or a failed power-supply
callback still requires investigation.

The device init overlay loads the module in early-init and assigns both
nodes to system at boot. The HAL runs as system. The sysfs_charging_control
label and hal_lineage_health_default search and read/write rules already
cover these nodes. The observed denials were for shell. Keep enforcing.

In mtk_device_modules a3c2254, drivers/power/supply/mtk_charger.c around
7539 maps INPUT_POWER_LIMIT to adaptive_charging_disable_ichg and CURRENT_MAX
to adaptive_charging_disable_ibat and wakes the charger. Around 2601 and
2636 these inhibit charging and the input path respectively. The HAL never
writes these properties directly. Thermal, voltage, current, health, demo
and power-path policy remain under the native charger. No kernel, charging
current, TurboPower, SELinux or signing changes are needed.

## Offline checks

From the hub, use a prepared Android checkout and a host C++17 compiler
and JDK 17 or later. The second test accepts a locally extracted module
from the pinned ScoutDrop vendor_dlkm image. Keep vendor files and raw
diagnostics local.

```sh
python3 tools/tests/charging/run.py "$ANDROID_BUILD_TOP"
uv run --with unicorn==2.1.4 --with pyelftools==0.33 python tools/tests/charging/replay.py "$MODULE"
```

The first test compiles the HAL transition helper against a fault-injecting
driver model and runs the patched controller and providers with Android
test doubles. The second executes the hash-checked module with simulated
capacity, parser, logging and power-supply calls. Neither exercises Binder
transport, physical power delivery, notification timing or device safety
limits.

## Hardware release gate

Use an approved test build and the Settings UI. Keep the phone supervised.
Record current direction and charge-counter trend, source type, battery
temperature, thermal state, adaptive votes and provider state. Check the
following with USB and TurboPower under comparable conditions.

- [ ] With control disabled, connect near 20%. Verify sustained charging.
- [ ] Enable 80% below the cap. Verify charging, suspension at 80%, retention
      in the band and resumption at or below the configured lower threshold.
- [ ] Disable while held. Verify both adaptive votes clear and charging
      resumes when permitted without reconnecting. Repeat after reconnect.
- [ ] At 85% with an 80% cap, raise to 90%. Verify charging resumes.
- [ ] Cycle automatic, manual and percentage modes. Remove the next alarm
      while held. Check overnight windows, final-hour top-up with the screen
      off, cancellation once, unplug and reconnect.
- [ ] Verify HAL restart and boots with control both enabled and disabled.
      Check for permission errors and stale limits after each transition.
- [ ] Compare TurboPower negotiation and charging rate against r33. Verify
      native throttling and recovery under approved thermal test conditions.
      Never override protection or deliberately overheat the phone.
- [ ] Compare unplugged idle, wakeups and UI smoothness with r33.
