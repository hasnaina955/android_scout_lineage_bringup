// SPDX-License-Identifier: Apache-2.0
#include "MotorolaLimits.h"
#include <cassert>

// Model qpnp_adaptive_charge.ko, including the single-threshold intermediate
// state, not a charger simulator. Only the two adaptive votes are modelled.
struct Driver {
    int soc = 80, low = 70, high = 80;
    bool suspend = true, stop = true;
    int writes = 0, fail = 0, ignore = 0;
    bool unreadable = false;

    void update(int capacity) {
        soc = capacity;
        if (high == -1) suspend = stop = false;
        else if (low == -1) {
            if (soc >= high) {
                suspend = soc > high;
                stop = true;
            } else if (soc < high - 1) suspend = stop = false;
        } else if (soc >= high) suspend = stop = true;
        else if (soc <= low) suspend = stop = false;
    }

    bool lower(int v) {
        if (++writes == fail) return false;
        if (writes != ignore) low = v >= -1 && v < high ? v : -1;
        update(soc);
        return true;
    }

    bool upper(int v) {
        if (++writes == fail) return false;
        if (writes != ignore)
            high = (v == -1 && low == -1) || (v > low && v >= 1 && v <= 100) ? v : 100;
        update(soc);
        return true;
    }

    bool read(int& l, int& u) {
        l = low;
        u = high;
        return !unreadable;
    }

    bool released() const { return !suspend && !stop; }
    bool disabled() const { return low == -1 && high == -1 && released(); }
};

int main() {
    Driver d;
    d.upper(100);
    d.lower(0);
    d.update(22);
    assert(d.suspend && d.stop);  // Old reset reproduces the failure.
    d.upper(-1);
    assert(d.high == 100);        // Wrong order silently clamps.
    assert(motorola::apply(d, 0, 100) && d.disabled());
    d.update(20);
    assert(d.disabled());
    assert(motorola::apply(d, 70, 80) && d.released());
    d.update(80);
    assert(d.suspend && d.stop);
    d.update(75);
    int writes = d.writes;
    assert(motorola::apply(d, 70, 80) && d.writes == writes && d.stop);
    d.update(70);
    assert(d.released());
    d.update(85);
    assert(motorola::apply(d, 80, 90) && d.released());
    d.update(90);
    assert(d.stop);
    assert(motorola::apply(d, 60, 70) && d.high == 70 && d.stop);
    assert(motorola::apply(d, 0, 100) && d.disabled());
    for (int soc = 0; soc <= 100; ++soc) {
        Driver held;
        held.soc = soc;
        assert(motorola::apply(held, 0, 100) && held.disabled());
    }
    for (int step = 1; step <= 4; ++step) {
        Driver broken;
        broken.fail = step;
        assert(!motorola::apply(broken, 80, 90) && broken.disabled());
        Driver silent;
        silent.ignore = step;
        assert(!motorola::apply(silent, 80, 90) && silent.disabled());
        if (step <= 2) {
            Driver retry;
            retry.fail = step;
            assert(motorola::apply(retry, 0, 100) && retry.disabled());
        }
    }
    Driver bad;
    bad.unreadable = true;
    assert(!motorola::apply(bad, 0, 100) && bad.disabled());
    assert(!motorola::apply(bad, 0, 80));
}
