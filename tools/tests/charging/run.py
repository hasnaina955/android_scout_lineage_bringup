# SPDX-License-Identifier: Apache-2.0
"""Run on a prepared tree. Requires a C++17 compiler and JDK 17+."""

import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

fixtures = Path(__file__).resolve().parent
tree = Path(sys.argv[1]).resolve()
hal = tree / "hardware/lineage/interfaces/health/aidl/default"
sdk = tree / "lineage-sdk/lineage/lib/main/java/org/lineageos/platform/internal/health"

with tempfile.TemporaryDirectory() as temp:
    out = Path(temp)
    subprocess.run(
        [
            *shlex.split(os.environ.get("CXX", "c++")),
            "-std=c++17",
            "-Wall",
            "-Werror",
            "-I",
            hal,
            fixtures / "limits.cpp",
            "-o",
            out / "limits",
        ],
        check=True,
    )
    subprocess.run([out / "limits"], check=True)
    print("PASS Motorola limit transitions and fault injection")

    # Flatten package declarations for host-only Android doubles.
    sources = [fixtures / "Scenario.java"]
    for path in [
        "ChargingControlController.java",
        "ccprovider/ChargingControlProvider.java",
        "ccprovider/Limit.java",
    ]:
        src = (sdk / path).read_text()
        src = re.sub(r"^(package |import (?!java\.)).*?;$", "", src, flags=re.MULTILINE)
        src = src.replace("android.app.AlarmManager.", "AlarmManager.")
        dest = out / Path(path).name
        dest.write_text("import static test.Modes.*;\n" + src)
        sources.append(dest)
    modes = out / "Modes.java"
    modes.write_text(
        "package test; public interface Modes {"
        "int MODE_NONE=0, MODE_AUTO=1, MODE_MANUAL=2, MODE_LIMIT=3; }"
    )
    subprocess.run(["javac", "-d", out, modes, *sources], check=True)
    subprocess.run(["java", "-ea", "-cp", out, "Scenario"], check=True)
    print("PASS controller, settings, schedule, cancellation and HAL replacement")
