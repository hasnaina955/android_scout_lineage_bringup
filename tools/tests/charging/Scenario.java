// SPDX-License-Identifier: Apache-2.0
// Host fixtures for the actual controller, provider and Limit sources.
import java.io.PrintWriter;
import java.util.HashMap;

class Scenario {
    public static void main(String[] args) {
        var ctx = new Context();
        var hal = ServiceManager.hal;
        var cc = new ChargingControlController(ctx, new Handler());
        cc.onStart();
        assert hal.writes > 0; // Even a legacy 0/100 requires a real reset.
        cc.setEnabled(true);
        cc.setMode(3);
        cc.setLimit(80);
        cc.onSettingsChanged(null);
        assert hal.low == 70 && hal.high == 80;
        hal.low = 0;
        cc.updateChargeControl();
        assert hal.low == 70; // Matching maximum alone is insufficient.
        int writes = hal.writes;
        cc.updateChargeControl();
        assert writes == hal.writes;

        cc.setLimit(2);
        cc.onSettingsChanged(null);
        assert hal.low == 0 && hal.high == 100;
        cc.setLimit(80);
        cc.setMode(1);
        ctx.alarms.target = System.currentTimeMillis() + 3 * DateUtils.HOUR_IN_MILLIS;
        cc.onSettingsChanged(null);
        assert hal.high == 80 && ctx.alarms.when == ctx.alarms.target - DateUtils.HOUR_IN_MILLIS;
        ctx.alarms.target = 0;
        cc.updateChargeControl();
        assert hal.high == 100 && ctx.alarms.when == 0;
        writes = hal.writes;
        cc.updateChargeControl();
        assert hal.writes == writes;
        ctx.alarms.target = System.currentTimeMillis() + 2 * DateUtils.HOUR_IN_MILLIS;
        cc.updateChargeControl();
        assert hal.high == 80;
        ctx.alarms.target = System.currentTimeMillis() + 10000;
        ctx.alarms.fire();
        assert hal.high == 100;

        cc.setMode(2);
        cc.setStartTime(1);
        cc.setTargetTime(2);
        cc.onSettingsChanged(null);
        assert hal.high == 80 && ctx.alarms.when > 0;
        ctx.plug = 0;
        ctx.broadcast();
        assert ctx.alarms.when == 0;
        ctx.plug = 1;
        ctx.broadcast();
        assert ctx.alarms.when > 0;
        hal = ServiceManager.replace();
        assert hal.high == 80 && hal.low == 70;
        cc.setChargingCancelledOnce();
        assert hal.high == 100 && ctx.alarms.when == 0;
        hal.fail = true;
        cc.setEnabled(false);
        cc.onSettingsChanged(null);
        hal.fail = false;
        writes = hal.writes;
        ctx.connected.onReceive(ctx, new Intent(1));
        assert hal.writes == writes + 1;
        hal = ServiceManager.replace();
        assert hal.writes > 0 && hal.high == 100;
    }
}

class IBinder { boolean isBinderAlive() { return true; } }
class RemoteException extends Exception {}
class IServiceCallback {
    abstract static class Stub { public abstract void onRegistration(String n, IBinder b); }
}
class ServiceManager {
    static IChargingControl hal = new IChargingControl();
    static IServiceCallback.Stub callback;
    static IBinder waitForDeclaredService(String name) { return hal; }
    static void registerForNotifications(String n, IServiceCallback.Stub c) throws RemoteException {
        callback = c;
    }
    static IChargingControl replace() {
        hal = new IChargingControl();
        callback.onRegistration("", hal);
        return hal;
    }
}
class ChargingControlSupportedMode { static final int LIMIT = 1, BYPASS = 2; }
class ChargingLimitInfo { int min, max; }
class IChargingControl extends IBinder {
    static final String DESCRIPTOR = "health";
    int low, high = 100, writes;
    boolean fail;
    static class Stub {
        static IChargingControl asInterface(IBinder b) { return (IChargingControl)b; }
    }
    IBinder asBinder() { return this; }
    int getSupportedMode() throws RemoteException { return ChargingControlSupportedMode.LIMIT; }
    ChargingLimitInfo getChargingLimit() {
        var pair = new ChargingLimitInfo();
        pair.min = low;
        pair.max = high;
        return pair;
    }
    void setChargingLimit(ChargingLimitInfo pair) {
        if (fail) throw new IllegalStateException();
        writes++; low = pair.min; high = pair.max;
    }
}
class AlarmManager {
    static final int RTC_WAKEUP = 0;
    static final String ACTION_NEXT_ALARM_CLOCK_CHANGED = "changed";
    interface OnAlarmListener { void onAlarm(); }
    class AlarmClockInfo { long getTriggerTime() { return target; } }
    long when, target;
    OnAlarmListener listener;
    AlarmClockInfo getNextAlarmClock() { return target == 0 ? null : new AlarmClockInfo(); }
    void cancel(OnAlarmListener l) { when = 0; listener = null; }
    void setExact(int t, long w, String s, OnAlarmListener l, Handler h) { when = w; listener = l; }
    void fire() { when = 0; listener.onAlarm(); }
}
class Handler { void post(Runnable r) { r.run(); } }
class Context {
    static final int RECEIVER_EXPORTED = 2;
    int plug = 1;
    AlarmManager alarms = new AlarmManager();
    BroadcastReceiver battery, connected;
    void broadcast() { battery.onReceive(this, registerReceiver(null, null, 0)); }
    AlarmManager getSystemService(Class<AlarmManager> c) { return alarms; }
    ContentResolver getContentResolver() { return new ContentResolver(); }
    Context getResources() { return this; }
    int getInteger(int i) { return i; }
    boolean getBoolean(int i) { return false; }
    Intent registerReceiver(BroadcastReceiver b, IntentFilter f, int flags) { return new Intent(plug); }
    void registerReceiver(BroadcastReceiver b, IntentFilter f, String p, Handler h) {
        if (f.action().equals(Intent.ACTION_BATTERY_CHANGED)) battery = b;
        if (f.action().equals(Intent.ACTION_POWER_CONNECTED)) connected = b;
    }
    void unregisterReceiver(BroadcastReceiver b) { if (battery == b) battery = null; }
}
class BatteryManager {
    static final String EXTRA_STATUS = "s", EXTRA_PLUGGED = "p", EXTRA_LEVEL = "l", EXTRA_SCALE = "m";
    static final int BATTERY_STATUS_FULL = 5, BATTERY_STATUS_DISCHARGING = 3, BATTERY_STATUS_UNKNOWN = 1;
}
record Intent(int plug) {
    static final String ACTION_POWER_CONNECTED = "plug";
    static final String ACTION_BATTERY_CHANGED = "battery", ACTION_POWER_DISCONNECTED = "unplug";
    int getIntExtra(String k, int d) { return k.equals("p") ? plug : k.equals("l") ? 85 : 100; }
}
record IntentFilter(String action) {}
abstract class BroadcastReceiver { public abstract void onReceive(Context c, Intent i); }
class ContentResolver {}
class Uri {}
class DateUtils { static final long HOUR_IN_MILLIS = 3600000L, DAY_IN_MILLIS = 86400000L; }
class Log {
    static void i(Object... a) {}
    static void w(Object... a) {}
    static void e(Object... a) {}
}
class LineageSettings {
    static class System {
        static final String CHARGING_CONTROL_ENABLED = "e", CHARGING_CONTROL_MODE = "m",
                CHARGING_CONTROL_LIMIT = "l", CHARGING_CONTROL_START_TIME = "s",
                CHARGING_CONTROL_TARGET_TIME = "t";
        static HashMap<String, Integer> values = new HashMap<>();
        static int getInt(ContentResolver c, String k, int d) { return values.getOrDefault(k, d); }
        static Uri getUriFor(String k) { return new Uri(); }
    }
}
class R {
    static class bool { static int config_chargingControlEnabled; }
    static class integer {
        static int config_defaultChargingControlMode = 1, config_defaultChargingControlStartTime,
                config_defaultChargingControlTargetTime, config_defaultChargingControlLimit = 80,
                config_chargingControlBatteryRechargeMargin = 10;
    }
}
abstract class LineageHealthFeature {
    static final String TAG = "Health";
    Context mContext;
    Handler mHandler;
    LineageHealthFeature(Context c, Handler h) { mContext = c; mHandler = h; }
    void registerSettings(Uri... settings) {}
    void putBoolean(String k, boolean v) { putInt(k, v ? 1 : 0); }
    void putInt(String k, int v) { LineageSettings.System.values.put(k, v); }
    static String msToString(Context c, long t) { return ""; }
    static long getTimeMillisFromSecondOfDay(int t) {
        return System.currentTimeMillis() + (t == 1 ? -1 : 3) * DateUtils.HOUR_IN_MILLIS;
    }
    public abstract boolean isSupported();
    public abstract void onStart();
    protected abstract void onSettingsChanged(Uri u);
    public abstract void dump(PrintWriter w);
}
class ChargingControlNotification {
    ChargingControlNotification(Context c, ChargingControlController cc) {}
    void cancel() {}
    void post(long t, boolean done) {}
    boolean isPosted() { return false; }
    boolean isDoneNotification() { return false; }
}
class Toggle extends Limit {
    Toggle(IChargingControl h, Context c) { super(h, c); }
    public boolean isSupported() { return false; }
}
class Deadline extends Toggle { Deadline(IChargingControl h, Context c) { super(h, c); } }
