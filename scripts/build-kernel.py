#!/usr/bin/env python3
"""Builds a phone's AnonpheneOS kernel: kernel, device trees and every driver module.

    scripts/build-kernel.py <source dir> <device dir> [--install]
        e.g. ~/anonphene-src device/motorola/genevn --install

Works for any phone whose device tree uses LineageOS's kernel variables (TARGET_KERNEL_SOURCE,
TARGET_KERNEL_CONFIG, TARGET_KERNEL_EXT_MODULE_ROOT, TARGET_KERNEL_EXT_MODULES), so adding a phone
is adding its trees, not writing a new build. Reads them from the device's BoardConfig.mk and the
board configs it includes.

The config is the phone's own, then kernel/anonphene-hardening.config, then
kernel/<codename>.config if there is one. Every module (the kernel's own and the out-of-tree
Qualcomm and phone-maker drivers) is signed with a key made for this build alone and deleted at
the end: the kernel only loads modules signed by it, so only the modules built here can ever load,
and there's no signing key to keep or leak.

Output: out/kernel-<codename>/dist/:
    Image                the kernel
    dtbs/                every device tree as the kernel built it
    modules/             modules_install's tree
    vendor_modules/      every module, flat, for BOARD_VENDOR_KERNEL_MODULES (names are unique)
    dtb/, dtbo.img       for Qualcomm boards (BOARD_USES_QCOM_MERGE_DTBS_SCRIPT): the merged
                         device trees for vendor_boot (BOARD_PREBUILT_DTBIMAGE_DIR) and the dtbo
                         image (BOARD_PREBUILT_DTBOIMAGE), made as LineageOS makes them

    headers/usr/include  the kernel's user-space headers (headers_install)

--install then puts it where the Android build reads it, vendor/anonphene-kernel/ in the source
dir (replaced each time: it holds one phone's kernel), with an Android.bp for the headers
(generated_kernel_headers, the name the phone trees use) and kernel.mk, which the AnonpheneOS
board layer includes to set the boot, vendor_boot and vendor_dlkm contents.

Merging needs fdtoverlaymerge, which only Qualcomm's dtc fork has: it's built from LineageOS's
copy at a pinned commit, in out/kernel-tools/, outside the source tree.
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
        "TARGET_KERNEL_EXT_MODULES", "TARGET_KERNEL_CLANG_VERSION", "BOARD_KERNEL_IMAGE_NAME",
        "BOARD_USES_QCOM_MERGE_DTBS_SCRIPT", "TARGET_MERGE_DTBS_WILDCARD",
        "TARGET_MERGE_DTBOS_WILDCARD", "TARGET_NEEDS_DTBOIMAGE", "BOARD_KERNEL_PAGESIZE")
DTC_REPO = "https://github.com/LineageOS/android_external_dtc"
DTC_COMMIT = "c1197f56b8f468effbbf5e79feae353c4280e2ea"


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


def dtc_tools(tree, env):
    """fdtget, fdtput, fdtoverlay and fdtoverlaymerge, built from the pinned dtc fork."""
    src = tree / "out" / "kernel-tools" / "dtc"
    tools = ("fdtget", "fdtput", "fdtoverlay", "fdtoverlaymerge")
    if not src.is_dir():
        src.mkdir(parents=True)
        run(["git", "init", "-q"], src, env)
        run(["git", "fetch", "-q", "--depth", "1", DTC_REPO, DTC_COMMIT], src, env)
        run(["git", "checkout", "-q", "FETCH_HEAD"], src, env)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=src, capture_output=True, text=True).stdout.strip()
    if head != DTC_COMMIT:
        raise SystemExit(f"build-kernel: {src} is at {head}, not {DTC_COMMIT}; delete it to fetch again")
    if not all((src / t).is_file() for t in tools):
        host = dict(env, PATH=os.environ["PATH"])     # the host's own gcc, not the kernel's clang
        run(["make", f"-j{env.get('JOBS', '3')}", "NO_PYTHON=1", "NO_YAML=1", "NO_VALGRIND=1",
             "EXTRA_CFLAGS=-Wno-error",   # Qualcomm's additions warn on newer compilers
             *tools], src, host)
    return src


def merge_qcom_dtbs(tree, v, obj, dist, env):
    """dist/dtb/*.dtb and dist/dtbo.img, as LineageOS's kernel.mk makes them for Qualcomm boards."""
    work = obj.parent / "dtb-merge"
    if work.exists():
        shutil.rmtree(work)
    techpack, base, merged = work / "vendor", work / "base", work / "out"
    shutil.copytree(obj / "arch/arm64/boot/dts/vendor", techpack, symlinks=False)
    base.mkdir()
    merged.mkdir()
    for f in list(techpack.glob("*/*.dtb")) + list(techpack.glob("*/*.dtbo")):
        shutil.move(str(f), base / f.name)
    tools = dtc_tools(tree, env)
    menv = dict(env, PATH=os.pathsep.join([str(tools), str(tree / "prebuilts/misc/linux-x86/libufdt"),
                                          env["PATH"]]))
    run([sys.executable, HERE / "scripts/third_party/merge_dtbs.py", "--base", base,
         "--techpack", techpack, "--out", merged], work, menv)

    dtb_glob = v.get("TARGET_MERGE_DTBS_WILDCARD", ["*"])[0] + ".dtb"
    dtbs = sorted(merged.glob(dtb_glob))
    if not dtbs:
        raise SystemExit(f"build-kernel: no merged device tree matches {dtb_glob}")
    (dist / "dtb").mkdir()
    with open(dist / "dtb" / "dtb.dtb", "wb") as out:     # one file: the build concatenates *.dtb
        for d in dtbs:
            out.write(d.read_bytes())

    if v.get("TARGET_NEEDS_DTBOIMAGE", ["false"])[0] == "true":
        dtbo_glob = v.get("TARGET_MERGE_DTBOS_WILDCARD", ["*"])[0] + ".dtbo"
        dtbos = sorted(merged.glob(dtbo_glob))
        if not dtbos:
            raise SystemExit(f"build-kernel: no merged overlay matches {dtbo_glob}")
        page = v.get("BOARD_KERNEL_PAGESIZE", ["4096"])[0]
        run([sys.executable, tree / "system/libufdt/utils/src/mkdtboimg.py", "create",
             dist / "dtbo.img", f"--page_size={page}", *dtbos], work, menv)
    print(f"build-kernel: merged {len(dtbs)} device trees into dtb/dtb.dtb"
          + (" and made dtbo.img" if (dist / "dtbo.img").exists() else ""))


def flat_modules(dist):
    """dist/vendor_modules/: every module once, by name, as the Android build wants them."""
    flat = dist / "vendor_modules"
    flat.mkdir()
    seen = {}
    for k in sorted((dist / "modules").rglob("*.ko")):
        if k.name in seen:
            raise SystemExit(f"build-kernel: two modules named {k.name}:\n  {seen[k.name]}\n  {k}")
        seen[k.name] = k
        shutil.copy2(k, flat / k.name)


INSTALL_BP = """// Made by AnonpheneOS scripts/build-kernel.py --install for {codename}; replaced each build.
cc_library_headers {{
    name: "generated_kernel_headers",
    export_include_dirs: ["headers/usr/include"],
    vendor_available: true,
    recovery_available: true,
}}

// What Qualcomm's header modules (hardware/qcom-caf/common) build on. It re-exports the library
// above: include dirs set in defaults would be read relative to each module using them.
cc_defaults {{
    name: "generated_kernel_header_defaults",
    header_libs: ["generated_kernel_headers"],
    export_header_lib_headers: ["generated_kernel_headers"],
    vendor_available: true,
    recovery_available: true,
}}
"""

INSTALL_MK = """# Made by AnonpheneOS scripts/build-kernel.py --install for {codename}; replaced each build.
ANONPHENE_KERNEL_DEVICE := {codename}
ANONPHENE_KERNEL_DIR := vendor/anonphene-kernel
ANONPHENE_KERNEL_IMAGE := $(ANONPHENE_KERNEL_DIR)/{image}
ANONPHENE_KERNEL_VERSION := {version}
BOARD_VENDOR_KERNEL_MODULES := $(wildcard $(ANONPHENE_KERNEL_DIR)/vendor_modules/*.ko)
"""


def install_kernel(tree, codename, image, dist):
    dst = tree / "vendor" / "anonphene-kernel"
    if dst.exists():
        if not (dst / "kernel.mk").is_file():
            raise SystemExit(f"build-kernel: {dst} exists and isn't ours; move it away first")
        shutil.rmtree(dst)
    shutil.copytree(dist, dst, ignore=shutil.ignore_patterns("modules", "dtbs"))
    (dst / "Android.bp").write_text(INSTALL_BP.format(codename=codename))
    release = next((dist / "modules" / "lib" / "modules").iterdir()).name     # e.g. 5.10.272-...
    version = ".".join(release.split(".")[:2])
    (dst / "kernel.mk").write_text(INSTALL_MK.format(codename=codename, image=image, version=version))
    print(f"build-kernel: installed {codename}'s kernel in {dst}")


def main(argv):
    do_install = "--install" in argv
    argv = [a for a in argv if a != "--install"]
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
        run(kmake + [f"INSTALL_HDR_PATH={dist / 'headers' / 'usr'}", "headers_install"], src, env)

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
    flat_modules(dist)
    if v.get("BOARD_USES_QCOM_MERGE_DTBS_SCRIPT", ["false"])[0] == "true":
        merge_qcom_dtbs(tree, v, obj, dist, env)

    unsigned = [str(k) for k in (dist / "modules").rglob("*.ko")
                if b"~Module signature appended~\n" not in k.read_bytes()[-64:]]
    count = len(list((dist / "modules").rglob("*.ko")))
    if unsigned:
        print(f"build-kernel: {len(unsigned)} of {count} modules aren't signed:\n  " + "\n  ".join(unsigned[:20]),
              file=sys.stderr)
        return 1
    print(f"build-kernel: {codename}: {image}, {count} signed modules in {dist}")
    if do_install:
        install_kernel(tree, codename, image, dist)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
