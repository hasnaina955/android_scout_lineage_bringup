# SPDX-License-Identifier: Apache-2.0
"""Offline replay of the r33 qpnp setters and update() with stubbed kernel calls."""

import hashlib
import io
import sys
from pathlib import Path

from elftools.elf.descriptions import describe_reloc_type
from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm64_const import (
    UC_ARM64_REG_LR,
    UC_ARM64_REG_PC,
    UC_ARM64_REG_SP,
    UC_ARM64_REG_X0,
    UC_ARM64_REG_X1,
    UC_ARM64_REG_X2,
)

module = Path(sys.argv[1]).read_bytes()
if (
    hashlib.sha256(module).hexdigest()
    != "85cba54d52441fc1f2389984621dc2118f468a4654c44a2c08b9fe72b82d5637"
):
    raise SystemExit(
        "Expected the Scout r33 module. Recheck offsets and ABI before updating."
    )
e = ELFFile(io.BytesIO(module))
u = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
u.mem_map(0, 0x1000000)


def write(a, x, n=4):
    u.mem_write(a, (x % (1 << (8 * n))).to_bytes(n, "little"))


def read(a, s=False):
    return int.from_bytes(u.mem_read(a, 4), "little", signed=s)


# Give each ELF section a distinct page-aligned base. Relocate only .text.
base = {i: (i + 1) * 0x10000 for i in range(e.num_sections())}
for i, sec in enumerate(e.iter_sections()):
    if sec.name in (".text", ".data", ".rodata.str1.1", ".bss"):
        u.mem_write(base[i], sec.data())
sym = e.get_section_by_name(".symtab")


def addr(s):
    return base[s["st_shndx"]] + s["st_value"]


def at(n):
    return addr(sym.get_symbol_by_name(n)[0])


calls = {}
for r in e.get_section_by_name(".rela.text").iter_relocations():
    a = base[e.get_section_index(".text")] + r["r_offset"]
    s = sym.get_symbol(r["r_info_sym"])
    k = describe_reloc_type(r["r_info_type"], e).split("R_AARCH64_")[-1]
    if k == "CALL26":
        calls[a] = s.name
        write(a, 0xD503201F)
        continue
    if s["st_shndx"] == "SHN_UNDEF":
        assert s.name == "system_wq"  # Only used by the notifier, outside this replay.
        continue
    v = addr(s) + r["r_addend"]
    if k.startswith("ADR"):
        d = ((v >> 12) - (a >> 12)) & 0x1FFFFF
        write(a, read(a) | ((d & 3) << 29) | ((d >> 2) << 5))
    else:
        scale = {"LDST64": 8, "LDST32": 4, "LDST8": 1, "ADD": 1}[k.split("_")[0]]
        write(a, read(a) | (((v & 4095) // scale) << 10))

# Intercept external calls at the call instruction. Internal calls execute normally.
# INPUT_POWER_LIMIT (40) and CURRENT_MAX (16) are the two adaptive votes.
votes = {40: 0, 16: 0}


def hook(u, a, size, ctx):
    if a not in calls:
        return
    name = calls[a]
    p = u.reg_read(UC_ARM64_REG_X2)
    prop = u.reg_read(UC_ARM64_REG_X1)
    if name == "kstrtoll":
        write(p, value, 8)
    elif name == "power_supply_get_property":
        assert prop == 47
        write(p, soc)
    elif name == "power_supply_set_property":
        assert prop in votes
        votes[prop] = read(p)
    else:
        assert name == "_printk", name
    u.reg_write(UC_ARM64_REG_X0, 0)


u.hook_add(UC_HOOK_CODE, hook)

# Stand in for init with non-null battery and charger pointers and ready=true.
data = at("adap_chg_data")
write(data, 1, 8)
write(data + 16, 2, 8)
write(data + 104, 1, 1)


def run(name, val=0):
    global value
    value = val
    u.reg_write(UC_ARM64_REG_X0, data)
    u.reg_write(UC_ARM64_REG_SP, 0xE00000)
    u.reg_write(UC_ARM64_REG_LR, 0xF00000)
    u.emu_start(at(name), 0xF00000, count=5000)
    assert u.reg_read(UC_ARM64_REG_PC) == 0xF00000
    print(
        soc,
        name,
        val,
        "pair",
        read(at("lower_limit"), True),
        read(at("upper_limit"), True),
        "votes",
        votes,
    )


def low(v):
    run("set_lower_limit", v)


def high(v):
    run("set_upper_limit", v)


def reset():
    low(-1)
    high(-1)
    assert not any(votes.values())


# Hold, legacy reset, discharge and incorrect upper-first sentinel sequence.
soc = 80
high(80)
low(70)
assert all(votes.values())
high(100)
low(0)
soc = 22
run("update")
assert all(votes.values())
high(-1)
assert read(at("upper_limit"), True) == 100
reset()

# Active limits, inclusive recharge edge and raising the cap while held.
soc = 20
high(80)
low(70)
assert not any(votes.values())
soc = 80
run("update")
assert all(votes.values())
soc = 71
run("update")
assert all(votes.values())
soc = 70
run("update")
assert not any(votes.values())
soc = 85
run("update")
assert all(votes.values())
reset()
high(90)
low(80)
assert not any(votes.values())
