# Scout GKI r33 engineering candidate

Local kernel prebuilt branch `scout-gki-r33` at
`bc8062c329a5bc78059bed3acac7901840b0d4ee` is based on
`84d56e27dc82f25a47a1ca81f04d1a842795562a`. The December 13 OTA uses the
stock vendor_dlkm image. Its SHA-256 matches the parent kernel repository.
The optional ScoutDrop image was evaluated separately from vendor revision
`52b7685070cd954da267696ece86d3a10f070220`.

## Build integration

In a clean Lineage 24.0 tree after repo sync, transfer the incremental
`scout-gki-r33.bundle` to the tree root. The kernel project needs the parent
commit above. Run from the Android root before building and signing the OTA.

```sh
git -C device/motorola/scout-kernel bundle verify "$PWD/scout-gki-r33.bundle"
git -C device/motorola/scout-kernel fetch "$PWD/scout-gki-r33.bundle" refs/heads/scout-gki-r33
git -C device/motorola/scout-kernel switch --detach bc8062c329a5bc78059bed3acac7901840b0d4ee
```

The device tree already consumes these files. Repo sync can reset this selection.
Keep the release manifest on its existing revision until qualification.
Use the parent commit for an r29 control build. Preserve the vendor and boot
security dates. The new system_dlkm costs 4,030,464 additional bytes.
Check final dynamic partition allocation and snapshot space during OTA generation.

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
