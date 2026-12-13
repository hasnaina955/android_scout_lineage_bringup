#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the DAP audio atrace markers across Bluetooth listening trials."""
import re
import statistics
import sys
from pathlib import Path


def describe(label, samples):
    if len(samples) < 2:
        raise ValueError(f'Insufficient {label} samples')
    p95 = statistics.quantiles(samples, n=20, method='inclusive')[18]
    print(f'{label} (n={len(samples)}) median {statistics.median(samples):.2f}, '
          f'p95 {p95:.2f}, max {max(samples):.2f} ms')


def report(path):
    events = {'received': [], 'sent': []}
    waits = []
    latest = None
    for line in path.read_text().splitlines():
        marker = re.search(r'(\d+\.\d+): tracing_mark_write: B\|\d+\|DAP head pose (received|sent)\b', line)
        if not marker:
            continue
        time = float(marker[1]) * 1000
        events[marker[2]].append(time)
        if marker[2] == 'received':
            latest = time
        elif latest is not None:
            waits.append(time - latest)
            latest = None
    print(path)
    for name, times in events.items():
        describe(name + ' intervals', [b - a for a, b in zip(times, times[1:])])
    describe('latest receipt to send', waits)


if __name__ == '__main__':
    if not sys.argv[1:]:
        sys.exit('Supply one or more audio atrace text files')
    for filename in sys.argv[1:]:
        report(Path(filename))
