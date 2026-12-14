#!/usr/bin/env python3
#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#
"""Sanity-check built scout images before anything is flashed.

Usage: preflash_check.py <image_dir> <stock_firmware_dir> [--stock-super-dir DIR]
       preflash_check.py <image_dir> --boot-only <partition> [<partition> ...]

<image_dir>: out/target/product/scout (or a pulled copy) with boot.img, init_boot.img,
             vendor_boot.img, dtbo.img, vbmeta.img, vbmeta_system.img and the logical images.
<stock_firmware_dir>: unpacked stock fastboot package (PGPT, vendor_boot.img, servicefile.xml).
--boot-only: check selected boot images without stock firmware or unrelated outputs.
Exit code 0 = all checks passed, 1 = at least one FAIL. WARN does not fail.
"""
import argparse, os, struct, sys

BOOT_PARTITIONS = ('boot', 'init_boot', 'vendor_boot')

# Android boot image layouts from system/tools/mkbootimg/include/bootimg/bootimg.h.
BOOT_V4_HEADER_SIZE = 1584
BOOT_PAGE_SIZE = 4096
VENDOR_HEADER_SIZES = {3: 2112, 4: 2128}
VENDOR_V4_ENTRY_SIZE = 108

ok = True
def res(level, msg):
    global ok
    if level == 'FAIL': ok = False
    print(f'[{level}] {msg}')

def gpt_sizes(pgpt):
    d = open(pgpt, 'rb').read()
    for ss in (4096, 512):
        if d[ss:ss + 8] == b'EFI PART': break
    else:
        raise SystemExit('PGPT: no GPT header')
    lba, = struct.unpack('<Q', d[ss + 72:ss + 80]); n, esz = struct.unpack('<II', d[ss + 80:ss + 88])
    out = {}
    for i in range(n):
        e = d[lba * ss + i * esz:lba * ss + (i + 1) * esz]
        if e[:16] == b'\0' * 16: continue
        first, last = struct.unpack('<QQ', e[32:48])
        out[e[56:128].decode('utf-16le').rstrip('\0')] = (last - first + 1) * ss
    return out

def img_size(path):
    with open(path, 'rb') as f:
        h = f.read(28)
    if len(h) >= 28 and struct.unpack('<I', h[:4])[0] == 0xED26FF3A:  # sparse
        blk_sz, total_blks = struct.unpack('<II', h[12:20])
        return blk_sz * total_blks, True
    return os.path.getsize(path), False

def aligned(size, page):
    return (size + page - 1) // page * page

def boot_hdr(path):
    with open(path, 'rb') as f:
        d = f.read(BOOT_V4_HEADER_SIZE)
        length = os.fstat(f.fileno()).st_size
    if not d: raise ValueError('empty image')
    if d[:8] != b'ANDROID!': raise ValueError('invalid ANDROID! magic')
    if len(d) < BOOT_V4_HEADER_SIZE: raise ValueError('truncated v4 boot header')
    ks, rs, _, hs = struct.unpack_from('<IIII', d, 8)
    hv, = struct.unpack_from('<I', d, 40)
    if hv != 4 or hs != BOOT_V4_HEADER_SIZE:
        raise ValueError(f'invalid boot header (version {hv}, size {hs}, expected v4/{BOOT_V4_HEADER_SIZE})')
    signature, = struct.unpack_from('<I', d, 1580)
    # Each section starts on a page boundary. Allow padding and AVB data at the end.
    end = hs
    for size in (ks, rs, signature):
        if size:
            end = aligned(end, BOOT_PAGE_SIZE) + size
    if end > length:
        raise ValueError(f'truncated boot payload (need {end} bytes, got {length})')
    return dict(kernel=ks, ramdisk=rs, header_version=hv)

def vboot_hdr(path):
    with open(path, 'rb') as f:
        d = f.read()
    if not d: raise ValueError('empty image')
    if d[:8] != b'VNDRBOOT': raise ValueError('invalid VNDRBOOT magic')
    if len(d) < VENDOR_HEADER_SIZES[3]: raise ValueError('truncated vendor boot header')
    hv, page, kaddr, raddr, vrsize = struct.unpack('<IIIII', d[8:28])
    if hv not in VENDOR_HEADER_SIZES: raise ValueError(f'unsupported vendor boot header v{hv}')
    if not page or page & (page - 1): raise ValueError(f'invalid page size {page}')
    cmdline = d[28:2076].split(b'\0')[0].decode()
    tags, = struct.unpack('<I', d[2076:2080])
    hsize, dtbsz = struct.unpack('<II', d[2096:2104]); dtbaddr, = struct.unpack('<Q', d[2104:2112])
    if hsize != VENDOR_HEADER_SIZES[hv]: raise ValueError(f'invalid vendor header size {hsize}')
    if len(d) < hsize: raise ValueError('truncated vendor boot header')
    dtb_offset = aligned(hsize, page) + aligned(vrsize, page)
    if dtb_offset + dtbsz > len(d):
        raise ValueError('truncated vendor ramdisk or DTB')
    h = dict(header_version=hv, page=page, kernel_addr=kaddr, ramdisk_addr=raddr, tags_addr=tags,
             dtb_addr=dtbaddr, dtb_size=dtbsz, vendor_ramdisk_size=vrsize, cmdline=cmdline)
    if hv >= 4:
        tsize, tnum, tesz, bcsize = struct.unpack('<IIII', d[2112:2128])
        if tsize != tnum * tesz or (tnum and tesz != VENDOR_V4_ENTRY_SIZE):
            raise ValueError('inconsistent vendor ramdisk table dimensions')
        toff = dtb_offset + aligned(dtbsz, page)
        boff = toff + aligned(tsize, page)
        if tsize and toff + tsize > len(d):
            raise ValueError('truncated vendor ramdisk table')
        if bcsize and boff + bcsize > len(d):
            raise ValueError('truncated vendor bootconfig')
        frags = []
        for i in range(tnum):
            e = d[toff + i * tesz:toff + (i + 1) * tesz]
            size, off, typ = struct.unpack('<III', e[:12])
            if off + size > vrsize:
                raise ValueError(f'fragment {i} exceeds the vendor ramdisk')
            frags.append((e[12:44].split(b'\0')[0].decode(), typ, size))
        h['fragments'] = frags
        h['bootconfig'] = d[boff:boff + bcsize].decode(errors='replace')
    return h

def read_header(path, parser, *, stock=False):
    if not os.path.exists(path):
        if stock: res('WARN', 'stock vendor_boot.img not found; header comparison skipped')
        else: res('FAIL', f'{os.path.basename(path)} missing')
        return None
    try:
        return parser(path)
    except (OSError, ValueError) as exc:
        if stock:
            res('WARN', f'stock vendor_boot.img: {exc}; header comparison skipped')
        else:
            res('FAIL', f'{os.path.basename(path)}: {exc}')
        return None

def vbmeta_flags(path):
    d = open(path, 'rb').read(256)
    if d[:4] != b'AVB0': return None
    return struct.unpack('>I', d[120:124])[0]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('image_dir')
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('stock_dir', nargs='?')
    mode.add_argument('--boot-only', nargs='+', choices=BOOT_PARTITIONS,
                      help='check just the selected boot images for a partial update')
    ap.add_argument('--stock-super-dir', help='dir with stock *_a.img logical images (to estimate slot b usage)')
    ap.add_argument('--user-build', action='store_true', help='require user build properties')
    ap.add_argument('--group-size', type=int)
    a = ap.parse_args()
    if a.boot_only:
        if a.stock_super_dir is not None or a.user_build or a.group_size is not None:
            ap.error('--boot-only cannot be combined with full install options')
        check_boot_headers(a.image_dir, a.boot_only)
    else:
        if a.group_size is None: a.group_size = 14493417472
        check_full(a)
    print('RESULT:', 'OK' if ok else 'FAILED')
    sys.exit(0 if ok else 1)

def check_boot_headers(image_dir, partitions, stock_dir=None):
    def selected(name, parser):
        if name in partitions:
            return read_header(os.path.join(image_dir, name + '.img'), parser)

    b = selected('boot', boot_hdr)
    if b:
        res('PASS', f"boot.img header v{b['header_version']} (stock 4)")
        res('PASS' if b['kernel'] > 0 and b['ramdisk'] == 0 else 'FAIL', f"boot.img kernel-only (kernel {b['kernel']}, ramdisk {b['ramdisk']})")
    ib = selected('init_boot', boot_hdr)
    if ib:
        res('PASS', f"init_boot.img header v{ib['header_version']} (stock 4)")
        res('PASS' if ib['kernel'] == 0 and ib['ramdisk'] > 0 else 'FAIL', f"init_boot.img ramdisk-only (ramdisk {ib['ramdisk']})")
    vb = selected('vendor_boot', vboot_hdr)
    svb = None
    if stock_dir is not None:
        svb = read_header(os.path.join(stock_dir, 'vendor_boot.img'), vboot_hdr, stock=True)
    if vb and svb:
        for k in ('header_version', 'page', 'kernel_addr', 'ramdisk_addr', 'tags_addr', 'dtb_addr'):
            res('PASS' if vb[k] == svb[k] else 'FAIL', f'vendor_boot {k}: {vb[k]:#x} (stock {svb[k]:#x})')
    if vb:
        res('PASS' if vb['dtb_size'] > 0 else 'FAIL', f"vendor_boot DTB present ({vb['dtb_size']} bytes)")
        res('PASS' if 'bootopt=64S3,32N2,64N2' in vb['cmdline'] else 'FAIL', f"vendor_boot cmdline '{vb['cmdline']}'")
        names = [f[0] for f in vb.get('fragments', [])]
        stock_info = f' (stock {svb.get("fragments")})' if svb else ''
        res('PASS' if len(names) >= 2 else 'WARN', f'vendor_boot ramdisk fragments: {vb.get("fragments")}{stock_info}')
        bc = vb.get('bootconfig', '')
        res('FAIL' if 'androidboot.selinux=permissive' in bc else 'PASS', 'vendor_boot SELinux bootconfig')

def check_full(a):
    I = lambda n: os.path.join(a.image_dir, n)
    gpt = gpt_sizes(os.path.join(a.stock_dir, 'PGPT'))

    # 1. physical images fit their partitions
    for name in BOOT_PARTITIONS + ('dtbo', 'vbmeta', 'vbmeta_system'):
        p = I(f'{name}.img')
        if not os.path.exists(p):
            # Missing boot images are reported by check_boot_headers in both modes.
            if name not in BOOT_PARTITIONS: res('FAIL', f'{name}.img missing')
            continue
        size, _ = img_size(p); part = gpt.get(f'{name}_a')
        if part is None: res('FAIL', f'{name}_a not in stock GPT'); continue
        res('PASS' if size <= part else 'FAIL', f'{name}.img {size} <= {name}_a {part}')
    for name in ('vbmeta_vendor', 'recovery', 'odm', 'super_empty'):
        if os.path.exists(I(f'{name}.img')) and f'{name}_a' not in gpt and name != 'super_empty' and name != 'odm':
            res('WARN', f'{name}.img built but the device has no {name} partition (will not be flashed)')

    # 2. boot headers
    check_boot_headers(a.image_dir, BOOT_PARTITIONS, a.stock_dir)

    # 3. vbmeta flags (bit0 hashtree disabled, bit1 verification disabled)
    for name in ('vbmeta', 'vbmeta_system'):
        if os.path.exists(I(f'{name}.img')):
            fl = vbmeta_flags(I(f'{name}.img'))
            if fl is None: res('FAIL', f'{name}.img is not a vbmeta image'); continue
            res('FAIL' if fl & ~1 or (name != 'vbmeta' and fl) else 'PASS',
                f'{name}.img flags={fl} (hashtree disabled={bool(fl & 1)})')

    # 4. logical images fit the super group (with and without stock slot b kept)
    logical = ['system', 'system_ext', 'product', 'vendor', 'vendor_dlkm', 'system_dlkm', 'odm']
    total = 0
    for n in logical:
        if os.path.exists(I(f'{n}.img')):
            s, sparse = img_size(I(f'{n}.img')); total += s
            print(f'       {n}.img {s} ({"sparse" if sparse else "raw"})')
        elif n not in ('odm',):
            res('FAIL', f'{n}.img missing')
    res('PASS' if total <= a.group_size else 'FAIL', f'logical total {total} <= group main {a.group_size}')
    if a.stock_super_dir:
        stock = sum(os.path.getsize(os.path.join(a.stock_super_dir, f)) for f in os.listdir(a.stock_super_dir) if f.endswith('_a.img'))
        fits = total + stock <= a.group_size
        res('PASS' if fits else 'WARN',
            f'with stock slot b kept: {total} + {stock} = {total + stock} vs {a.group_size} '
            + ('(fits; stock stays as fallback)' if fits else '(does NOT fit: slot b logical partitions would have to be deleted; fallback = full stock flash)'))

    # 5. build props
    bp = I('system/build.prop')
    if os.path.exists(bp):
        props = dict(l.strip().split('=', 1) for l in open(bp, errors='ignore') if '=' in l and not l.startswith('#'))
        variant = props.get('ro.system.build.type')
        debuggable = props.get('ro.debuggable')
        res('FAIL' if a.user_build and (variant != 'user' or debuggable != '0') else 'PASS',
            f'ro.system.build.type={variant} ro.debuggable={debuggable}')
        print(f"       fingerprint {props.get('ro.system.build.fingerprint') or props.get('ro.build.fingerprint')}")
    elif a.user_build:
        res('FAIL', 'system/build.prop missing')

if __name__ == '__main__':
    main()
