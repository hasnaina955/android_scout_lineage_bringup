# Scout GKI r33 engineering candidate

The manifest pins kernel repository commit e57cdde. This includes the paired
r33 kernel and system_dlkm from bc8062c plus the rebuilt CMDQ module. The
r29 control remains at 84d56e2. The device tree selects the ScoutDrop WLAN
image from vendor 52b7685 by default. No bundle or local checkout override
is needed. Preserve vendor and boot security dates. Check dynamic partition
and snapshot space during OTA generation.

The module was built from Motorola device modules with
[the CMDQ patch](../../patches/scout-mt6878-cmdq.patch). Its stripped build ID
matches the build output. Against r33 and ScoutDrop the updated audit found
9,926 early, 10,471 recovery and 28,808 normal imports with zero conflicts.
The table below records the earlier control with the stock CMDQ module.

## Inputs and checks

Extract [Google's certified gzip archive](https://dl.google.com/android/gki/gki-certified-boot-android14-6.1-2025-12_r33-gz.zip)
and obtain system_dlkm.flatten.erofs.img and vmlinux.symvers from
[arm64 build 16965225](https://ci.android.com/builds/submitted/16965225/kernel_aarch64/latest).
The symvers SHA-256 is `f862881980f9fc6c836dddc4fd075ad8c63ea95874c666c3d7400f22a615016c`.
From the bring-up repository, use Python 3, avbtool, erofs-utils and kmod.

```sh
python3 tools/stage_scout_r33.py "$INPUT" "$WORK/staged"
fsck.erofs --extract="$WORK/system" "$WORK/staged/system_dlkm.img"
fsck.erofs --extract="$WORK/vendor" "$VENDOR_DLKM_IMAGE"
python3 tools/scout_kmi.py "$INPUT/vmlinux.symvers" "$KERNEL_REPO/modules/vendor_ramdisk" \
  "$KERNEL_REPO/modules/vendor_dlkm" "$WORK/vendor/lib/modules" "$WORK/system/lib/modules"
```

Both embedded RSA4096 certificates verified with the same key as r29.
The 64 MiB boot resize preserved the signed payload. The system_dlkm hashtree
verified. All 60 system modules use the new key ID found in the kernel.
The module load list matches byte for byte. Dependencies match after resolving
Scout's /system/lib/modules symlink to /system_dlkm/lib/modules and ignoring
line order. Alias ordering differs. The old softdep file contained only a comment.

| Module set | Files | Versioned imports | Conflicts |
| --- | ---: | ---: | ---: |
| Early boot | 217 | 9,925 | 0 |
| Recovery including touch | 225 | 10,470 | 0 |
| Normal with stock WLAN | 511 | 28,791 | 0 |
| Normal with ScoutDrop WLAN, backup excluded | 511 | 28,807 | 0 |

Static CRC coverage cannot establish load order, module acceptance or runtime
behavior. Package both images together because module keys changed. Verify
final OTA descriptors and signatures, recovery touch, boot and module logs,
Wi-Fi, Bluetooth calls, USB audio, camera, suspend and rollback on hardware.
The candidate does not confer a new vendor security patch level.
