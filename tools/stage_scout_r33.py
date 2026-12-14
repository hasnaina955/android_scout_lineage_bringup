"""Stage the three Scout kernel inputs from pinned Google build 16965225."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import argparse
import struct


BOOT = "7349a619a4779b02905be1b7988f6c43d656526d50fc5b09b0747aaff7994ac6"
DLKM = "394f1c383a15283fbb13dbaad5d8e75fff9547c93a12a1c4306da0977811cb6b"
KEY = "f44e100b5af685a41d24d1a3a352f84991658834f019c45acaa4d5511687b4b1"


def pinned(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected input: {path}")
    return data


def stage(source, output):
    if output.exists():
        raise FileExistsError(output)
    boot = pinned(source / "boot-6.1-gz.img", BOOT)
    modules = pinned(source / "system_dlkm.flatten.erofs.img", DLKM)
    size = struct.unpack_from("<I", boot, 8)[0]
    kernel = boot[4096:4096 + size]
    pos = 4096 + ((size + 4095) & ~4095)
    with TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        (work / "boot.img").write_bytes(boot)
        (work / "system_dlkm.img").write_bytes(modules)
        (work / "generic_kernel.img").write_bytes(kernel)
        for _ in range(2):
            auth, aux = struct.unpack_from(">QQ", boot, pos + 12)
            offset, length = struct.unpack_from(">QQ", boot, pos + 64)
            start = pos + 256 + auth + offset
            if sha256(boot[start:start + length]).hexdigest() != KEY:
                raise ValueError("GKI signing key differs from Scout r29")
            end = pos + 256 + auth + aux
            cert = work / "cert.img"
            cert.write_bytes(boot[pos:end])
            run(["avbtool", "verify_image", "--image", cert], check=True)
            cert.unlink()
            pos = end
        (work / "generic_kernel.img").rename(work / "kernel")
        run(["avbtool", "resize_image", "--image", work / "boot.img",
             "--partition_size", str(64 * 1024 * 1024)], check=True)
        if (work / "boot.img").read_bytes()[:pos] != boot[:pos]:
            raise ValueError("Resize changed the signed payload")
        for image in ("boot.img", "system_dlkm.img"):
            run(["avbtool", "verify_image", "--image", work / image], check=True)
        work.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage(args.source.resolve(), args.output.resolve())
