# SPDX-License-Identifier: Apache-2.0
"""Exercise preflash checks and update dry runs without a phone or firmware."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

CHECKER = Path(__file__).resolve().parents[1] / 'preflash_check.py'
BOOT_IMAGES = ('boot.img', 'init_boot.img', 'vendor_boot.img')


class PreflashTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.images = Path(tmp.name) / 'images'
        self.stock = Path(tmp.name) / 'stock'
        self.images.mkdir()
        self.stock.mkdir()

        # Minimal partition table with room for each test image.
        parts = ('boot', 'init_boot', 'vendor_boot', 'dtbo', 'vbmeta', 'vbmeta_system')
        gpt = bytearray(4096)
        gpt[512:520] = b'EFI PART'
        struct.pack_into('<QII', gpt, 512 + 72, 2, len(parts), 128)
        for i, name in enumerate(parts):
            pos = 1024 + i * 128
            gpt[pos] = 1
            struct.pack_into('<QQ8x72s', gpt, pos + 32, 128 * i + 64, 128 * i + 191,
                             (name + '_a').encode('utf-16le'))
        (self.stock / 'PGPT').write_bytes(gpt)
        for name in ('dtbo', 'system', 'system_ext', 'product', 'vendor',
                     'vendor_dlkm', 'system_dlkm'):
            (self.images / (name + '.img')).write_bytes(bytes(4096))
        for name in ('vbmeta.img', 'vbmeta_system.img'):
            (self.images / name).write_bytes(b'AVB0' + bytes(252))

        for name, kernel, ramdisk in [('boot.img', 4096, 0), ('init_boot.img', 0, 4096)]:
            data = bytearray(8192)
            struct.pack_into('<8sIIII16xI', data, 0, b'ANDROID!', kernel, ramdisk, 0, 1584, 4)
            (self.images / name).write_bytes(data)

        # v4 header, ramdisk, DTB and a table with two entries.
        vendor = bytearray(16384)
        struct.pack_into('<8sIIIII2048s', vendor, 0, b'VNDRBOOT', 4, 4096, 0, 0,
                         4096, b'bootopt=64S3,32N2,64N2')
        struct.pack_into('<IIQIIII', vendor, 2096, 2128, 4096, 0, 216, 2, 108, 0)
        for i in range(2):
            struct.pack_into('<III32s', vendor, 12288 + i * 108, 2048, i * 2048, 1,
                             f'fragment{i}'.encode())
        for folder in (self.images, self.stock):
            (folder / 'vendor_boot.img').write_bytes(vendor)

    def check(self, *failed):
        run = subprocess.run([sys.executable, str(CHECKER), str(self.images), str(self.stock)],
                             capture_output=True, text=True, timeout=5)
        self.assertEqual(run.stderr, '')
        self.assertEqual(run.returncode, int(bool(failed)), run.stdout)
        self.assertIn('RESULT: FAILED' if failed else 'RESULT: OK', run.stdout)
        for name in failed:
            self.assertIn('[FAIL] ' + name, run.stdout)
        return run.stdout

    def test_valid_images(self):
        self.check()

    def update(self, *partitions, failed=None):
        work = self.images.parent
        # Even dry runs probe adb. Record any device access without contacting a phone.
        for command in ('adb', 'fastboot'):
            stub = work / command
            stub.write_text('#!/bin/sh\necho "$0 $*" >> "$HOME/probes"\nexit 1\n')
            stub.chmod(0o755)
        env = dict(HOME=str(work), PATH=str(work) + os.pathsep + os.environ['PATH'],
                   LOG=str(work / 'flash.log'))
        run = subprocess.run(['bash', CHECKER.with_name('flash_scout.sh'), 'update',
                              self.images, *partitions], env=env,
                             capture_output=True, text=True, timeout=5)
        if failed:
            self.assertNotEqual(run.returncode, 0, run.stdout)
            self.assertIn('[FAIL] ' + failed, run.stdout)
            self.assertNotIn('fastboot flash', run.stdout)
            self.assertFalse((work / 'probes').exists())
        else:
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            for name in partitions:
                self.assertIn(f'fastboot flash {name}_a ', run.stdout)

    def test_update_checks_only_selected_images(self):
        (self.images / 'init_boot.img').unlink()
        (self.images / 'vendor_boot.img').write_bytes(b'')
        self.update('boot')
        (self.images / 'boot.img').write_bytes(b'')
        self.update('dtbo')

    def test_update_checks_entire_list_before_device_access(self):
        (self.images / 'init_boot.img').write_bytes((self.images / 'boot.img').read_bytes())
        self.update('dtbo', 'boot', 'init_boot', failed='init_boot.img')

    def test_update_valid_boot_images(self):
        self.update('boot', 'init_boot', 'vendor_boot')

    def test_boot_only_requires_an_explicit_selection(self):
        for args in [(), ('--boot-only',), ('--boot-only', 'dtbo'),
                     (self.stock, '--boot-only', 'boot'), ('--boot-only', 'boot', '--user-build')]:
            with self.subTest(args=args):
                run = subprocess.run([sys.executable, CHECKER, self.images, *args],
                                     capture_output=True, text=True, timeout=5)
                self.assertEqual(run.returncode, 2, run.stdout + run.stderr)

    def test_missing_files(self):
        for name in BOOT_IMAGES:
            (self.images / name).unlink()
        self.check(*BOOT_IMAGES)

    def test_all_empty(self):
        for name in BOOT_IMAGES:
            (self.images / name).write_bytes(b'')
        self.check(*BOOT_IMAGES)

    def test_damaged_boot_images(self):
        for name in BOOT_IMAGES:
            path = self.images / name
            original = path.read_bytes()
            for case, data in [('empty', b''), ('bad magic', b'INVALID!' + original[8:]),
                               ('magic only', original[:8]), ('partial header', original[:1000]),
                               ('missing payload', original[:4096])]:
                with self.subTest(image=name, case=case):
                    path.write_bytes(data)
                    self.check(name)
                    self.update(path.stem, failed=name)
            path.write_bytes(original)

    def test_invalid_boot_fields(self):
        path = self.images / 'boot.img'
        original = path.read_bytes()
        for field, offset, value in [('header size', 20, 0), ('version', 40, 3),
                                     ('kernel size', 8, 4097)]:
            with self.subTest(field=field):
                data = bytearray(original)
                struct.pack_into('<I', data, offset, value)
                path.write_bytes(data)
                self.check(path.name)

    def test_signature_follows_padded_kernel(self):
        path = self.images / 'boot.img'
        data = bytearray(path.read_bytes())
        struct.pack_into('<I', data, 8, 4000)
        struct.pack_into('<I', data, 1580, 4096)
        path.write_bytes(data + bytes(4095))
        self.check(path.name)
        path.write_bytes(data + bytes(4096))
        self.check()

    def test_invalid_vendor_layout(self):
        path = self.images / 'vendor_boot.img'
        original = path.read_bytes()
        for field, offset, value in [('page size', 12, 0), ('header size', 2096, 0),
                                     ('entry count', 2116, 3), ('entry size', 2120, 0),
                                     ('bootconfig size', 2124, 1), ('fragment offset', 12292, 4096)]:
            with self.subTest(field=field):
                data = bytearray(original)
                struct.pack_into('<I', data, offset, value)
                path.write_bytes(data)
                self.check(path.name)

    def test_truncated_vendor_table(self):
        path = self.images / 'vendor_boot.img'
        path.write_bytes(path.read_bytes()[:12288 + 108 + 12])
        self.check(path.name)

    def test_optional_stock_header(self):
        path = self.stock / 'vendor_boot.img'
        path.write_bytes(b'VNDRBOOT')
        self.assertIn('[WARN] stock vendor_boot.img', self.check())
        path.unlink()
        self.assertIn('[WARN] stock vendor_boot.img', self.check())
        (self.images / 'vendor_boot.img').write_bytes(b'')
        self.check('vendor_boot.img')


if __name__ == '__main__':
    unittest.main()
