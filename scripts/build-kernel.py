#!/usr/bin/env python3
"""Builds a phone's AnonpheneOS kernel: kernel, device trees and every driver module.

    scripts/build-kernel.py <source dir> <device dir>     e.g. ~/anonphene-src device/motorola/genevn

Works for any phone whose device tree uses LineageOS's kernel variables (TARGET_KERNEL_SOURCE,
TARGET_KERNEL_CONFIG, TARGET_KERNEL_EXT_MODULE_ROOT, TARGET_KERNEL_EXT_MODULES), so adding a phone
is adding its trees, not writing a new build. Reads them from the device's BoardConfig.mk and the
board configs it includes.

The config is the phone's own, then kernel/anonphene-hardening.config, then
kernel/<codename>.config if there is one. Every module (the kernel's own and the out-of-tree
Qualcomm and phone-maker drivers) is signed with a key made for this build alone and deleted at
the end: the kernel only loads modules signed by it, so only the modules built here can ever load,
and there's no signing key to keep or leak.

Output: out/kernel-<codename>/dist/ (Image, dtbs, modules/<release>/...).
Runs make with -j$JOBS (default 3); run it through the build launcher to keep its limits.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
VARS = ("TARGET_KERNEL_SOURCE", "TARGET_KERNEL_CONFIG", "TARGET_KERNEL_EXT_MODULE_ROOT",
        "TARGET_KERNEL_EXT_MODULES", "TARGET_KERNEL_CLANG_VERSION", "BOARD_KERNEL_IMAGE_NAME")


def board_vars(tree, device):
    """The kernel variables, from BoardConfig.mk and the board configs it includes (in order)."""
    values = {}

    def read(path, seen):
        if path in seen or not path.is_file():
            return
        seen.add(path)
        lines = path.read_text().replace("\\\n", " ").splitlines()
        for line in lines:
            line = line.split("#", 1)[0].strip()
            inc = re.match(r"-?include\s+(\S+)$", line)
            if inc and "$" not in inc.group(1).replace("$(COMMON_PATH)", "").replace("$(DEVICE_PATH)", ""):
                target = inc.group(1).replace("$(COMMON_PATH)", str(path.parent.relative_to(tree)))
                target = target.replace("$(DEVICE_PATH)", str(path.parent.relative_to(tree)))
                read(tree / target, seen)
                continue
            m = re.match(r"([A-Z_]+)\s*(:=|\+=|\?=|=)\s*(.*)$", line)
            if not m or m.group(1) not in VARS:
                continue
            name, op, value = m.groups()
            words = value.split()
            if op == "+=":
                values[name] = values.get(name, []) + words
            elif op == "?=":
                values.setdefault(name, words)
            else:
                values[name] = words

    read(tree / device / "BoardConfig.mk", set())
    return values


def run(cmd, cwd, env):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, check=True)


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    tree, device = Path(argv[1]).resolve(), argv[2].strip("/")
    codename = device.rsplit("/", 1)[-1]
    v = board_vars(tree, device)
    for need in ("TARGET_KERNEL_SOURCE", "TARGET_KERNEL_CONFIG"):
        if not v.get(need):
            print(f"build-kernel: {device} doesn't set {need}", file=sys.stderr)
            return 1
    src = tree / v["TARGET_KERNEL_SOURCE"][0]
    out = tree / "out" / f"kernel-{codename}"
    obj, dist = out / "obj", out / "dist"
    tools = out / "tools-bin"
    tools.mkdir(parents=True, exist_ok=True)
    py = tools / "python"
    if not py.exists():
        py.symlink_to(shutil.which("python3"))   # 5.10's scripts call `python`

    clangs = sorted((tree / "prebuilts/clang/host/linux-x86").glob("clang-r*"))
    want = v.get("TARGET_KERNEL_CLANG_VERSION", [None])[0]
    clang = next((c for c in clangs if want and c.name == f"clang-{want}"), clangs[-1])
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([str(tools), str(clang / "bin"),
                                   str(tree / "prebuilts/build-tools/linux-x86/bin"), env["PATH"]])
    jobs = env.get("JOBS", "3")
    flags = ["ARCH=arm64", "LLVM=1", "LLVM_IAS=1", f"-j{jobs}"]
    kmake = ["make", "-C", src, f"O={obj}"] + flags

    # Config: the phone's own, then ours.
    obj.mkdir(parents=True, exist_ok=True)
    configs = v["TARGET_KERNEL_CONFIG"]
    run(kmake + [configs[0]], src, env)
    fragments = [src / "arch/arm64/configs" / c for c in configs[1:]]
    fragments.append(HERE / "kernel/anonphene-hardening.config")
    own = HERE / "kernel" / f"{codename}.config"
    if own.is_file():
        fragments.append(own)
    missing = [str(f) for f in fragments if not f.is_file()]
    if missing:
        print("build-kernel: missing config fragments:\n  " + "\n  ".join(missing), file=sys.stderr)
        return 1
    menv = dict(env, KCONFIG_CONFIG=str(obj / ".config"))
    run([src / "scripts/kconfig/merge_config.sh", "-m", "-O", obj, obj / ".config"] + fragments, src, menv)
    run(kmake + ["olddefconfig"], src, env)

    # A signing key for this build only (CONFIG_MODULE_SIG_KEY's default path in O=).
    certs = obj / "certs"
    for f in ("signing_key.pem", "signing_key.x509"):
        (certs / f).unlink(missing_ok=True)

    image = v.get("BOARD_KERNEL_IMAGE_NAME", ["Image"])[0]
    try:
        run(kmake + [image, "modules"], src, env)
        if (src / "arch/arm64/boot/dts").is_dir():
            run(kmake + ["dtbs"], src, env)
        if dist.exists():
            shutil.rmtree(dist)
        (dist / "modules").mkdir(parents=True)
        install = [f"INSTALL_MOD_PATH={dist / 'modules'}", "INSTALL_MOD_STRIP=1"]
        run(kmake + install + ["modules_install"], src, env)

        root = v.get("TARGET_KERNEL_EXT_MODULE_ROOT", [None])[0]
        for entry in v.get("TARGET_KERNEL_EXT_MODULES", []):
            name, _, kind = entry.partition(":")
            rpath = os.path.relpath(tree / root, src)
            if kind == "kbuild":
                cmd = ["make", "-C", src, f"M={rpath}/{name}", f"O={obj}"] + flags
            else:
                cmd = ["make", "-C", tree / root / name, f"M={rpath}/{name}", f"KERNEL_SRC={src}",
                       f"OUT_DIR={obj}", f"O={obj}"] + flags
            run(cmd, src, env)
            run(cmd + install + [f"KERNEL_UAPI_HEADERS_DIR={obj}", "modules_install"], src, env)
    finally:
        # The private key never outlives the build.
        (certs / "signing_key.pem").unlink(missing_ok=True)

    shutil.copy2(obj / "arch/arm64/boot" / image, dist / image)
    dtbs = obj / "arch/arm64/boot/dts"
    if dtbs.is_dir():
        for d in dtbs.rglob("*.dtb*"):
            dst = dist / "dtbs" / d.relative_to(dtbs)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(d, dst)
    unsigned = [str(k) for k in (dist / "modules").rglob("*.ko")
                if b"~Module signature appended~\n" not in k.read_bytes()[-64:]]
    count = len(list((dist / "modules").rglob("*.ko")))
    if unsigned:
        print(f"build-kernel: {len(unsigned)} of {count} modules aren't signed:\n  " + "\n  ".join(unsigned[:20]),
              file=sys.stderr)
        return 1
    print(f"build-kernel: {codename}: {image}, {count} signed modules in {dist}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
