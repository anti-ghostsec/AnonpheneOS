#!/usr/bin/env python3
"""Run scripts/apply.py against the real upstream files it changes, fetched from AOSP.

    scripts/check-hooks-upstream.py [ref] [GrapheneOS tag]   (default: refs/heads/main, none)

Downloads only those few files, from android.googlesource.com, into a temporary tree and
applies every hook there. It shows whether each anchor still matches upstream code without a
full source sync. GrapheneOS is based on AOSP but changes some files, so a full sync of the
GrapheneOS tag is still the final word. Nothing is written outside the temporary tree.

Some hooks change files only GrapheneOS has (its branding, setup wizard and Settings texts).
Those are fetched from GrapheneOS's GitHub at the tag given (e.g. 2026111800), and skipped
without one.
"""

import base64
import importlib.util
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "https://android.googlesource.com/platform"
FILES = {
    "build/make/target/product/handheld_product.mk": "build/+/{ref}/target/product/handheld_product.mk",
    "frameworks/base/core/java/android/provider/Settings.java":
        "frameworks/base/+/{ref}/core/java/android/provider/Settings.java",
    "frameworks/base/services/core/java/com/android/server/pm/ShortcutService.java":
        "frameworks/base/+/{ref}/services/core/java/com/android/server/pm/ShortcutService.java",
    "frameworks/base/services/core/java/com/android/server/pm/UserManagerService.java":
        "frameworks/base/+/{ref}/services/core/java/com/android/server/pm/UserManagerService.java",
    "packages/modules/IntentResolver/java/src/com/android/intentresolver/ResolverListController.java":
        "packages/modules/IntentResolver/+/{ref}/java/src/com/android/intentresolver/ResolverListController.java",
    "packages/modules/IntentResolver/java/src/com/android/intentresolver/domain/interactor/UserInteractor.kt":
        "packages/modules/IntentResolver/+/{ref}/java/src/com/android/intentresolver/domain/interactor/UserInteractor.kt",
    "frameworks/base/services/core/java/com/android/server/pm/permission/LegacyPermissionManagerService.java":
        "frameworks/base/+/{ref}/services/core/java/com/android/server/pm/permission/LegacyPermissionManagerService.java",
    "frameworks/base/telephony/common/com/android/internal/telephony/TelephonyPermissions.java":
        "frameworks/base/+/{ref}/telephony/common/com/android/internal/telephony/TelephonyPermissions.java",
    "frameworks/base/services/core/java/com/android/server/net/NetworkPolicyManagerService.java":
        "frameworks/base/+/{ref}/services/core/java/com/android/server/net/NetworkPolicyManagerService.java",
    "frameworks/base/services/core/java/com/android/server/pm/AppsFilterBase.java":
        "frameworks/base/+/{ref}/services/core/java/com/android/server/pm/AppsFilterBase.java",
    "frameworks/base/services/usage/java/com/android/server/usage/UsageStatsService.java":
        "frameworks/base/+/{ref}/services/usage/java/com/android/server/usage/UsageStatsService.java",
    "frameworks/base/services/core/java/com/android/server/connectivity/Vpn.java":
        "frameworks/base/+/{ref}/services/core/java/com/android/server/connectivity/Vpn.java",
    "frameworks/base/services/core/java/com/android/server/VpnManagerService.java":
        "frameworks/base/+/{ref}/services/core/java/com/android/server/VpnManagerService.java",
    "packages/modules/Connectivity/service/src/com/android/server/ConnectivityService.java":
        "packages/modules/Connectivity/+/{ref}/service/src/com/android/server/ConnectivityService.java",
    "frameworks/base/services/core/java/com/android/server/pm/UserTypeFactory.java":
        "frameworks/base/+/{ref}/services/core/java/com/android/server/pm/UserTypeFactory.java",
    "packages/apps/DocumentsUI/src/com/android/documentsui/picker/LastAccessedStorage.java":
        "packages/apps/DocumentsUI/+/{ref}/src/com/android/documentsui/picker/LastAccessedStorage.java",
    "system/netd/server/FwmarkServer.cpp": "system/netd/+/{ref}/server/FwmarkServer.cpp",
    "packages/apps/Launcher3/src/com/android/launcher3/allapps/PrivateProfileManager.java":
        "packages/apps/Launcher3/+/{ref}/src/com/android/launcher3/allapps/PrivateProfileManager.java",
    # The build-system hooks. A path starting with / isn't under platform/ on the server.
    "device/generic/common/gsi_product.mk": "/device/generic/common/+/{ref}/gsi_product.mk",
    "device/generic/common/gsi_arm64.mk": "/device/generic/common/+/{ref}/gsi_arm64.mk",
    "build/make/target/product/gsi/Android.bp": "build/+/{ref}/target/product/gsi/Android.bp",
    "build/make/target/product/generic/Android.bp": "build/+/{ref}/target/product/generic/Android.bp",
    "build/make/core/product.mk": "build/+/{ref}/core/product.mk",
    "build/make/core/product_config.mk": "build/+/{ref}/core/product_config.mk",
    "build/make/core/board_config.mk": "build/+/{ref}/core/board_config.mk",
    "build/soong/cc/library.go": "build/soong/+/{ref}/cc/library.go",
    "build/soong/android/namespace.go": "build/soong/+/{ref}/android/namespace.go",
}

GRAPHENEOS_BASE = "https://raw.githubusercontent.com/GrapheneOS"
GRAPHENEOS_FILES = {
    "branding/Android.bp": "branding/{tag}/Android.bp",
    "bootable/recovery/recovery.cpp": "platform_bootable_recovery/{tag}/recovery.cpp",
    "packages/apps/SetupWizard2/res/drawable/grapheneos_icon.xml":
        "platform_packages_apps_SetupWizard2/{tag}/res/drawable/grapheneos_icon.xml",
    "packages/apps/SetupWizard2/res/values/strings.xml":
        "platform_packages_apps_SetupWizard2/{tag}/res/values/strings.xml",
    "packages/apps/Settings/res/values/strings_ext.xml":
        "platform_packages_apps_Settings/{tag}/res/values/strings_ext.xml",
    "frameworks/base/core/res/res/values/strings.xml":
        "platform_frameworks_base/{tag}/core/res/res/values/strings.xml",
    "external/selinux/libselinux/src/android/android_device.c":
        "platform_external_selinux/{tag}/libselinux/src/android/android_device.c",
}
GRAPHENEOS_HOOKS = {"hook_bootanimation", "hook_recovery_title", "hook_setupwizard_icon",
                    "hook_branding_text", "hook_flags_without_kernel_support"}


def fetch_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "anonphene-hook-check"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def fetch(path):
    url = BASE.rsplit("/", 1)[0] + path if path.startswith("/") else f"{BASE}/{path}"
    req = urllib.request.Request(f"{url}?format=TEXT", headers={"User-Agent": "anonphene-hook-check"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return base64.b64decode(r.read())


def main(argv):
    ref = argv[1] if len(argv) > 1 else "refs/heads/main"
    tag = argv[2] if len(argv) > 2 else None
    spec = importlib.util.spec_from_file_location("apply", HERE / "apply.py")
    apply = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(apply)
    with tempfile.TemporaryDirectory() as d:
        tree = Path(d)
        for dst, src in FILES.items():
            try:
                data = fetch(src.format(ref=ref))
            except OSError as e:
                print(f"couldn't fetch {dst}: {e}", file=sys.stderr)
                return 2
            (tree / dst).parent.mkdir(parents=True, exist_ok=True)
            (tree / dst).write_bytes(data)
        for dst, src in (GRAPHENEOS_FILES.items() if tag else ()):
            try:
                data = fetch_url(f"{GRAPHENEOS_BASE}/{src.format(tag=tag)}")
            except OSError as e:
                print(f"couldn't fetch {dst}: {e}", file=sys.stderr)
                return 2
            (tree / dst).parent.mkdir(parents=True, exist_ok=True)
            (tree / dst).write_bytes(data)
        ok = True
        for hook in apply.HOOKS:
            if hook.__name__ in GRAPHENEOS_HOOKS and not tag:
                print(f"skip  {hook.__name__}: GrapheneOS-only (give a GrapheneOS tag)")
                continue
            try:
                changed = hook(tree)
                print(f"ok    {hook.__name__}: {len(changed)} file(s)")
            except apply.HookError as e:
                ok = False
                print(f"FAIL  {hook.__name__}: {e}")
    print("All hooks match upstream." if ok else "Some hooks need updating for upstream.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
