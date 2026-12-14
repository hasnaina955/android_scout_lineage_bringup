"""Compare versioned symbol requirements for Scout's boot and recovery paths."""
from pathlib import Path
import subprocess
import sys


def symbols(module, flag):
    if flag == "--show-exports" and b"__ksymtab" not in module.read_bytes():
        return {}
    result = subprocess.check_output(["modprobe", flag, module], text=True)
    return {name: int(crc, 16) for crc, name in
            (line.split() for line in result.splitlines())}


def audit(symvers, ramdisk, recovery, vendor, system):
    kernel = {}
    for line in symvers.read_text().splitlines():
        crc, name, owner, *_ = line.split()
        if owner == "vmlinux":
            kernel[name] = int(crc, 16)
    if "module_layout" not in kernel:
        raise ValueError("Missing vmlinux symbol versions")
    groups = {}
    imports, exports = {}, {}
    for path in (ramdisk, recovery, vendor, system):
        # ScoutDrop stores a backup next to its replacement WLAN module.
        # The backup must never supply symbols during the compatibility check.
        groups[path] = sorted(m for m in path.glob("*.ko")
                              if m.name != "wlan_drv_gen4m_6878_stock.ko")
        if not groups[path]:
            raise ValueError(f"No modules in {path}")
        for module in groups[path]:
            imports[module] = symbols(module, "--show-modversions")
            exports[module] = symbols(module, "--show-exports")
            if "module_layout" not in imports[module]:
                raise ValueError(f"Missing module_layout in {module}")
    failed = False
    for stage, paths in (("early", [ramdisk]), ("recovery", [ramdisk, recovery]),
                         ("normal", [ramdisk, system, vendor])):
        modules = [m for p in paths for m in groups[p]]
        available = kernel.copy()
        for module in modules:
            for name, crc in exports[module].items():
                if available.setdefault(name, crc) != crc:
                    raise ValueError(f"Conflicting exports for {name} in {module}")
        errors = []
        count = 0
        for module in modules:
            for name, crc in imports[module].items():
                count += 1
                if available.get(name) != crc:
                    actual = hex(available[name]) if name in available else "missing"
                    errors.append(f"{module.name} {name} wants {crc:#x}, found {actual}")
        print(f"{stage}: {len(modules)} modules, {count} imports, {len(errors)} conflicts")
        if errors:
            failed = True
            print(*errors, sep="\n")
    if failed:
        raise SystemExit("Unresolved module versions")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit("usage: scout_kmi.py vmlinux.symvers ramdisk recovery vendor_modules system_modules")
    audit(*map(Path, sys.argv[1:]))
