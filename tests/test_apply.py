"""scripts/apply.py on a small fake source tree."""

import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("apply", ROOT / "scripts/apply.py")
apply = importlib.util.module_from_spec(spec)
spec.loader.exec_module(apply)

FILES = {
    "build/make/target/product/handheld_product.mk": "PRODUCT_PACKAGES += Launcher3\n",
    "frameworks/base/core/java/android/provider/Settings.java": (
        "public final class Settings {\n"
        "    public static final class Secure extends NameValueTable {\n"
        "        public static final String ANDROID_ID = \"android_id\";\n"
        "    }\n"
        "}\n"),
    "frameworks/base/services/core/java/com/android/server/pm/ShortcutService.java": (
        "public class ShortcutService {\n"
        "    final Context mContext;\n"
        "    @Override\n"
        "    public ParceledListSlice<ShareShortcutInfo> getShareTargets(String packageName,\n"
        "            IntentFilter filter, @UserIdInt int userId) {\n"
        "        return real(packageName, filter, userId);\n"
        "    }\n"
        "}\n"),
    "frameworks/base/services/core/java/com/android/server/pm/UserManagerService.java": (
        "public class UserManagerService {\n"
        "    private final Context mContext;\n"
        "    @Override\n"
        "    public boolean requestQuietModeEnabled(@NonNull String callingPackage, boolean enableQuietMode,\n"
        "            @UserIdInt int userId, @Nullable IntentSender target, @QuietModeFlag int flags) {\n"
        "        return realCheck(callingPackage, enableQuietMode, userId, target, flags);\n"
        "    }\n"
        "    private void setQuietModeEnabled(int userId, boolean enable, IntentSender target, String pkg) {}\n"
        "}\n"),
    "frameworks/base/services/core/java/com/android/server/pm/permission/LegacyPermissionManagerService.java": (
        "public class LegacyPermissionManagerService {\n"
        "    public int checkPhoneNumberAccess(@Nullable String packageName, @Nullable String message,\n"
        "            @Nullable String callingFeatureId, int pid, int uid) {\n"
        "        int result = PackageManager.PERMISSION_DENIED;\n"
        "        if (preR) {\n"
        "            result = checkPermissionAndAppop(packageName,\n"
        "                    android.Manifest.permission.READ_PHONE_STATE,\n"
        "                    AppOpsManager.OPSTR_READ_PHONE_STATE, callingFeatureId, message, pid, uid);\n"
        "            if (result == PackageManager.PERMISSION_GRANTED) {\n"
        "                return result;\n"
        "            }\n"
        "        }\n"
        "        if (checkPermissionAndAppop(packageName, android.Manifest.permission.READ_PHONE_NUMBERS,\n"
        "                AppOpsManager.OPSTR_READ_PHONE_NUMBERS, callingFeatureId, message, pid, uid)\n"
        "                == PackageManager.PERMISSION_GRANTED) {\n"
        "            return PackageManager.PERMISSION_GRANTED;\n"
        "        }\n"
        "        if (checkPermissionAndAppop(packageName, android.Manifest.permission.READ_SMS,\n"
        "                AppOpsManager.OPSTR_READ_SMS, callingFeatureId, message, pid, uid)\n"
        "                == PackageManager.PERMISSION_GRANTED) {\n"
        "            return PackageManager.PERMISSION_GRANTED;\n"
        "        }\n"
        "        return result;\n"
        "    }\n"
        "}\n"),
    "frameworks/base/telephony/common/com/android/internal/telephony/TelephonyPermissions.java": (
        "import android.os.Binder;\n"
        "public final class TelephonyPermissions {\n"
        "    public static boolean checkReadPhoneNumber(\n"
        "            Context context, int subId, int pid, int uid,\n"
        "            String callingPackage, @Nullable String callingFeatureId, String message) {\n"
        "        return real();\n"
        "    }\n"
        "}\n"),
    "frameworks/base/services/core/java/com/android/server/net/NetworkPolicyManagerService.java": (
        "public class NetworkPolicyManagerService {\n"
        "    final Handler mHandler;\n"
        "    final Object mUidRulesFirstLock = new Object();\n"
        "    public void systemReady(CountDownLatch initCompleteSignal) {\n"
        "        try {\n"
        "            mMultipathPolicyTracker.start();\n"
        "        } catch (InterruptedException e) {}\n"
        "    }\n"
        "    private void updateRulesForRestrictBackgroundUL() {}\n"
        "    private boolean isRestrictedByAdminUL(int uid) {\n"
        "        final Set<Integer> restrictedUids = mMeteredRestrictedUids.get(UserHandle.getUserId(uid));\n"
        "        return restrictedUids != null && restrictedUids.contains(uid);\n"
        "    }\n"
        "}\n"),
    "frameworks/base/services/core/java/com/android/server/connectivity/Vpn.java": (
        "import com.android.internal.net.VpnConfig;\n"
        "public class Vpn {\n"
        "    private boolean isSettingsVpnLocked() { return mVpnRunner != null; }\n"
        "    protected final Context mContext;\n"
        "    @GuardedBy(\"this\") protected String mPackage;\n"
        "    private int mOwnerUID;\n"
        "    protected VpnConfig mConfig;\n"
        "    protected NetworkAgent mNetworkAgent;\n"
        "    protected NetworkCapabilities mNetworkCapabilities;\n"
        "    protected boolean mLockdown = false;\n"
        "    private final int mUserId;\n"
        "    // uses VpnConfig.LEGACY_VPN\n"
        "    protected void updateState(DetailedState detailedState, String reason) {\n"
        "        mState = detailedState;\n"
        "    }\n"
        "    Set<Range<Integer>> createUserAndRestrictedProfilesRanges(@UserIdInt int userId,\n"
        "            @Nullable List<String> allowedApplications,\n"
        "            @Nullable List<String> disallowedApplications) {\n"
        "        final Set<Range<Integer>> ranges = new ArraySet<>();\n"
        "        addUserToRanges(ranges, userId, allowedApplications, disallowedApplications);\n"
        "        return ranges;\n"
        "    }\n"
        "    private void setVpnForcedLocked(boolean enforce) {}\n"
        "    private static void doSendNetworkCapabilities(NetworkAgent a, NetworkCapabilities nc) {}\n"
        "}\n"),
    "frameworks/base/services/core/java/com/android/server/VpnManagerService.java": (
        "public class VpnManagerService {\n"
        "    private void onUserStarted(int userId) {\n"
        "            mVpns.put(userId, userVpn);\n"
        "    }\n"
        "    private void onUserStopped(int userId) {\n"
        "            mVpns.delete(userId);\n"
        "    }\n"
        "}\n"),
    "frameworks/base/services/core/java/com/android/server/pm/AppsFilterBase.java": (
        "import android.annotation.Nullable;\n"
        "import com.android.server.pm.pkg.PackageStateInternal;\n"
        "public abstract class AppsFilterBase implements AppsFilterSnapshot {\n"
        "    public boolean shouldFilterApplication(PackageDataSnapshot snapshot, int callingUid,\n"
        "            @Nullable Object callingSetting, PackageStateInternal targetPkgSetting, int userId) {\n"
        "        try {\n"
        "            if (callingAppId < Process.FIRST_APPLICATION_UID) {\n"
        "                return false;\n"
        "            }\n"
        "            // use cache\n"
        "            return cached();\n"
        "        } finally {\n"
        "        }\n"
        "    }\n"
        "}\n"),
    "frameworks/base/services/usage/java/com/android/server/usage/UsageStatsService.java": (
        "import java.io.File;\n"
        "public class UsageStatsService extends SystemService implements\n"
        "        UserUsageStatsService.StatsUpdatedListener {\n"
        "    void a(int userId) { deleteRecursively(new File(Environment.getDataSystemDeDirectory(userId), \"usagestats\")); }\n"
        "    void b(int userId) { final File usageStatsDir = new File(Environment.getDataSystemCeDirectory(userId),\n"
        "                \"usagestats\"); }\n"
        "    void c(int userId) { final File usageStatsDir = new File(Environment.getDataSystemCeDirectory(userId),\n"
        "                \"usagestats\"); }\n"
        "    void d(int userId) {\n"
        "        final File deDir = Environment.getDataSystemDeDirectory(userId);\n"
        "        final File usageStatsDeDir = new File(deDir, \"usagestats\");\n"
        "    }\n"
        "}\n"),
    "packages/modules/Connectivity/service/src/com/android/server/ConnectivityService.java": (
        "import android.os.UserHandle;\n"
        "public class ConnectivityService {\n"
        "    public int getConnectionOwnerUid(ConnectionInfo connectionInfo) {\n"
        "        final int uid = lookup();\n"
        "        if (hasNetworkStackPermission()) return uid;\n"
        "        final NetworkAgentInfo vpn = getVpnForUid(uid);\n"
        "        if (vpn == null || !isVpnServiceVpn(vpn)\n"
        "                || vpn.networkCapabilities.getOwnerUid() != mDeps.getCallingUid()) {\n"
        "            return INVALID_UID;\n"
        "        }\n"
        "\n"
        "        return uid;\n"
        "    }\n"
        "}\n"),
    "frameworks/base/services/core/java/com/android/server/pm/UserTypeFactory.java": (
        "public final class UserTypeFactory {\n"
        "    private static UserTypeDetails.Builder getDefaultTypeProfileManaged() {\n"
        "        return new UserTypeDetails.Builder()\n"
        "                .setDefaultUserProperties(new UserProperties.Builder()\n"
        "                        .setAllowStoppingUserWithDelayedLocking(true));\n"
        "    }\n"
        "\n"
        "    private static UserTypeDetails.Builder getDefaultTypeProfilePrivate() {\n"
        "        return new UserTypeDetails.Builder()\n"
        "                .setDefaultUserProperties(new UserProperties.Builder()\n"
        "                        .setStartWithParent(true)\n"
        "                        .setAllowStoppingUserWithDelayedLocking(true)\n"
        "                        .setMediaSharedWithParent(false));\n"
        "    }\n"
        "}\n"),
    "branding/Android.bp": (
        "prebuilt_media {\n"
        "    name: \"bootanimation_zip\",\n"
        "    src: \"bootanimation/1080.zip\",\n"
        "}\n"),
    "bootable/recovery/recovery.cpp": (
        "  title_lines.insert(std::begin(title_lines), \"GrapheneOS Recovery\");\n"),
    "packages/apps/SetupWizard2/res/drawable/grapheneos_icon.xml": "<vector android:tint=\"x\"/>\n",
    "packages/apps/SetupWizard2/res/values/strings.xml": (
        "<resources>\n"
        "    <string name=\"welcome_to_grapheneos\">Welcome to GrapheneOS</string>\n"
        "    <string name=\"nl_desc\">Sent to an Apple server through a GrapheneOS proxy only.</string>\n"
        "</resources>\n"),
    "packages/apps/Settings/res/values/strings_ext.xml": (
        "<resources>\n"
        "    <!-- GrapheneOS: a comment stays -->\n"
        "    <string name=\"conn_checks_grapheneos_server\">GrapheneOS server</string>\n"
        "    <string name=\"loc_grapheneos_apple_proxy\">GrapheneOS Apple proxy</string>\n"
        "    <string name=\"aep\">Disables some of the GrapheneOS exploit protections</string>\n"
        "</resources>\n"),
    "packages/apps/Settings/res/values-de/strings_ext.xml": (
        "<resources>\n"
        "    <string name=\"aep\">Einige GrapheneOS-Schutzmaßnahmen</string>\n"
        "</resources>\n"),
    "frameworks/base/core/res/res/values/strings.xml": (
        "<resources>\n"
        "    <string name=\"deprecated_abi_message_grapheneos\">Not compatible with GrapheneOS.</string>\n"
        "    <string name=\"ok\">OK</string>\n"
        "    <string name=\"tag\">Use <xliff:g id=\"x\">%s</xliff:g> on GrapheneOS</string>\n"
        "    <string-array name=\"providers\">\n"
        "        <!-- The GrapheneOS provider -->\n"
        "        <item>app.grapheneos.networklocation</item>\n"
        "    </string-array>\n"
        "</resources>\n"),
    "packages/apps/DocumentsUI/src/com/android/documentsui/picker/LastAccessedStorage.java": (
        "class LastAccessedStorage {\n"
        "        @Override\n"
        "        public void setLastAccessed(Activity activity, DocumentStack stack) {\n"
        "            String packageName = Shared.getCallingPackageName(activity);\n"
        "            LastAccessedProvider.setLastAccessed(activity.getContentResolver(), packageName, stack);\n"
        "        }\n"
        "\n"
        "        @Override\n"
        "        public void setLastAccessedToExternalApp(Activity activity) {\n"
        "            final String packageName = Shared.getCallingPackageName(activity);\n"
        "            final ContentValues values = new ContentValues();\n"
        "        }\n"
        "}\n"),
    "system/netd/server/FwmarkServer.cpp": (
        "#include <android-base/properties.h>\n"
        "namespace android {\n"
        "namespace net {\n"
        "int FwmarkServer::processClient(SocketClient* client, int* socketFd) {\n"
        "                } else if (!mNetworkController->isVirtualNetwork(fwmark.netId)) {\n"
        "                    fwmark.netId = mNetworkController->getDefaultNetwork();\n"
        "                }\n"
        "            if (!fwmark.explicitlySelected && mNetworkController->isVirtualNetwork(fwmark.netId)) {\n"
        "                fwmark.netId = mNetworkController->getDefaultNetwork();\n"
        "            }\n"
        "            fwmark.protectedFromVpn = true;\n"
        "                fwmark.explicitlySelected = true;\n"
        "                fwmark.protectedFromVpn =\n"
        "                        mNetworkController->canProtect(client->getUid(), command.netId);\n"
        "            break;\n"
        "    return client->getUid();\n"
        "}\n"
        "}  // namespace net\n"
        "}  // namespace android\n"),
    "packages/apps/Launcher3/src/com/android/launcher3/allapps/PrivateProfileManager.java": (
        "public class PrivateProfileManager {\n"
        "    public boolean isPrivateSpaceHidden() {\n"
        "        return getCurrentState() == STATE_DISABLED;\n"
        "    }\n"
        "}\n"),
    "packages/modules/IntentResolver/java/src/com/android/intentresolver/domain/interactor/UserInteractor.kt": (
        "class UserInteractor(private val userRepository: UserRepository, val launchedAs: UserHandle) {\n"
        "    val profiles: Flow<List<Profile>> =\n"
        "        userRepository.users.map { users ->\n"
        "            users.mapNotNull { it.toProfile() }\n"
        "        }\n"
        "    val availability: Flow<Map<Profile, Boolean>> =\n"
        "        combine(profiles, userRepository.availability) { profiles, availability ->\n"
        "            profiles.associateWith { availability.getOrDefault(it.primary, false) }\n"
        "        }\n"
        "}\n"),
    "packages/modules/IntentResolver/java/src/com/android/intentresolver/ResolverListController.java": (
        "public class ResolverListController {\n"
        "    private final Context mContext;\n"
        "    private final int mLaunchedFromUid;\n"
        "    public ArrayList<ResolvedComponentInfo> filterIneligibleActivities(\n"
        "            List<ResolvedComponentInfo> inputList, boolean returnCopy) {\n"
        "        for (int i = inputList.size()-1; i >= 0; i--) {\n"
        "            ActivityInfo ai = inputList.get(i).getResolveInfoAt(0).activityInfo;\n"
        "            if (granted != PackageManager.PERMISSION_GRANTED\n"
        "                    || isComponentFiltered(ai.getComponentName())) {\n"
        "                inputList.remove(i);\n"
        "            }\n"
        "        }\n"
        "        return null;\n"
        "    }\n"
        "}\n"),
    "device/generic/common/gsi_product.mk": (
        "$(call inherit-product, $(SRC_TARGET_DIR)/product/media_product.mk)\n"
        "PRODUCT_PACKAGES += \\\n"
        "    Browser2 \\\n"
        "    Camera2 \\\n"
        "    Dialer \\\n"
        "    messaging \\\n"
        "    frameworks-base-overlays \\\n"),
    "device/generic/common/gsi_arm64.mk": (
        "PRODUCT_NAME := gsi_arm64\n"
        "PRODUCT_SOONG_DEFINED_SYSTEM_IMAGE := android_gsi\n"
        "USE_SOONG_DEFINED_SYSTEM_IMAGE := true\n"),
    "build/make/target/product/gsi/Android.bp": (
        "android_filesystem_defaults {\n"
        "    deps: [\n"
        "        \"Browser2\",\n"
        "        \"Camera2\",\n"
        "        \"Dialer\",\n"
        "        \"messaging\",\n"
        "        \"QuickSearchBox\", // handheld\n"
        "    ],\n"
        "}\n"),
    "build/make/target/product/generic/Android.bp": (
        "android_filesystem_defaults {\n"
        "    deps: [\n"
        "        \"webview\",\n"
        "        \"preinstalled-packages-media-product.xml\",\n"
        "    ],\n"
        "}\n"),
    "external/selinux/libselinux/src/android/android_device.c": (
        "#include <errno.h>\n"
        "int selinux_android_setcontext2(void) {\n"
        "\tif (grapheneos_flags != 0) {\n"
        "\t\trc = setgrapheneos_flags(buf_for_hex_uint64);\n"
        "\t\tif (rc < 0)\n"
        "\t\t\tgoto err;\n"
        "\t}\n"
        "}\n"),
    "build/make/core/product.mk": (
        "_product_list_vars += PRODUCT_HOST_PACKAGES\n"
        "_product_list_vars += PRODUCT_PACKAGES\n"
        "_product_list_vars += PRODUCT_PACKAGES_DEBUG\n"
        "_readonly_late_variables += \\\n"
        "  PRODUCT_COPY_FILES \\\n"
        "  PRODUCT_DEX_PREOPT_BOOT_FLAGS \\\n"
        "\n"
        "_readonly_early_variables := $(filter-out $(_readonly_late_variables),$(_product_var_list))\n"),
    "build/make/core/product_config.mk": (
        "$(call strip-product-vars)\n"
        "PRODUCT_PACKAGES := $(sort $(PRODUCT_PACKAGES))\n"),
    "build/soong/android/namespace.go": (
        "func (r *NameResolver) addNamespace(namespace *Namespace) (err error) {\n"
        "\tr.sortedNamespaces.add(namespace)\n"
        "}\n"),
    "build/soong/cc/library.go": (
        "type FlagExporterProperties struct {\n"
        "\tExport_system_include_dirs []string `android:\"arch_variant,variant_prepend\"`\n"
        "}\n"
        "// exportIncludesAsSystem registers the include directories\n"
        "func (library *libraryDecorator) link() {\n"
        "\tlibrary.exportIncludes(ctx)\n"
        "}\n"),
    "build/make/core/board_config.mk": (
        "ifndef RBC_PRODUCT_CONFIG\n"
        "include $(board_config_mk)\n"
        "else\n"
        "endif\n"),
}


def make_tree(d, skip=()):
    for rel, text in FILES.items():
        if rel in skip:
            continue
        p = Path(d) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def snapshot(d):
    return {str(p.relative_to(d)): p.read_bytes() for p in Path(d).rglob("*")
            if p.is_file() and ".git" not in p.relative_to(d).parts}


class Apply(unittest.TestCase):
    def test_hooks_go_in(self):
        with tempfile.TemporaryDirectory() as d:
            make_tree(d)
            apply.apply(d)
            t = Path(d)
            mk = (t / "build/make/target/product/handheld_product.mk").read_text()
            self.assertIn("inherit-product-if-exists, vendor/anonphene/anonphene.mk", mk)
            st = (t / "frameworks/base/core/java/android/provider/Settings.java").read_text()
            self.assertLess(st.index("class Secure"), st.index("ANON_SHARE_TARGETS"))
            self.assertLess(st.index("ANON_SHARE_TARGETS"), st.index("ANDROID_ID"))
            ss = (t / "frameworks/base/services/core/java/com/android/server/pm/ShortcutService.java").read_text()
            self.assertIn('"anon_share_hide_people", 1, userId)', ss)
            self.assertLess(ss.index("anon_share_hide_people"), ss.index("return real("))
            rl = next(t.rglob("ResolverListController.java")).read_text()
            self.assertIn("|| isComponentFiltered(ai.getComponentName())\n", rl)
            self.assertIn("|| com.android.intentresolver.AnonShareFilter.blocks(\n"
                          "                            mContext, mLaunchedFromUid, ai.getComponentName())) {", rl)
            um = (t / "frameworks/base/services/core/java/com/android/server/pm/UserManagerService.java").read_text()
            self.assertIn("AnonSecureFolderGate.allows(mContext, callingPackage,", um)
            self.assertIn("setQuietModeEnabled(userId, false, target, callingPackage);", um)
            self.assertIn("(flags & UserManager.QUIET_MODE_DISABLE_DONT_ASK_CREDENTIAL)", um)
            self.assertLess(um.index("AnonSecureFolderGate"), um.index("return realCheck("))
            self.assertTrue((t / "frameworks/base/services/core/java/com/android/server/pm/AnonSecureFolderGate.java").is_file())
            ppm = next(t.rglob("PrivateProfileManager.java")).read_text()
            self.assertLess(ppm.index("if (true) return true;"), ppm.index("return getCurrentState()"))
            ui = next(t.rglob("UserInteractor.kt")).read_text()
            self.assertIn("userRepository.users.map { all -> anonOwnSide(all, launchedAs) }.map { users ->", ui)
            self.assertIn("(availability.anonById(it.primary) ?: false)", ui)
            self.assertTrue(next(t.rglob("UserInteractor.kt")).with_name("AnonOwnSide.kt").is_file())
            lp = next(t.rglob("LegacyPermissionManagerService.java")).read_text()
            self.assertNotIn("return result;\n            }", lp)  # READ_PHONE_STATE no longer returns GRANTED
            self.assertEqual(lp.count("result = AppOpsManager.MODE_IGNORED;"), 2)
            self.assertIn("READ_PHONE_NUMBERS", lp)
            self.assertIn("            return PackageManager.PERMISSION_GRANTED;\n        }\n        // ANONPHENE", lp)
            tp = next(t.rglob("TelephonyPermissions.java")).read_text()
            self.assertLess(tp.index('"anon_phone_number_blank"'), tp.index("return real();"))
            np_ = next(t.rglob("NetworkPolicyManagerService.java")).read_text()
            self.assertIn("|| AnonMobileData.blocks(uid);", np_)
            self.assertLess(np_.index("mMultipathPolicyTracker.start();"), np_.index("AnonMobileData.start("))
            self.assertTrue(next(t.rglob("NetworkPolicyManagerService.java")).with_name("AnonMobileData.java").is_file())
            vpn = next(t.rglob("Vpn.java")).read_text()
            self.assertLess(vpn.index("synchronized String[] anonPackages()"), vpn.index("protected final Context mContext"))
            self.assertLess(vpn.index("AnonVpnRoute.changed();"), vpn.index("mState = detailedState;"))
            self.assertLess(vpn.index("AnonVpnRoute.folderVpnPackage(userId)"), vpn.index("final Set<Range<Integer>> ranges"))
            self.assertLess(vpn.index("AnonVpnRoute.carriedFolders(mContext, userId)"), vpn.index("        return ranges;"))
            self.assertNotIn("mPackage != null && AnonVpnRoute", vpn)  # guarded field read only under the lock
            vms = next(t.rglob("VpnManagerService.java")).read_text()
            self.assertIn("mVpns.put(userId, userVpn);\n            com.android.server.connectivity.AnonVpnRoute.register(", vms)
            self.assertIn("mVpns.delete(userId);\n            com.android.server.connectivity.AnonVpnRoute.unregister(", vms)
            self.assertTrue(next(t.rglob("Vpn.java")).with_name("AnonVpnRoute.java").is_file())
            self.assertIn("isSettingsVpnLocked() ? VpnConfig.LEGACY_VPN", vpn)
            cs = next(t.rglob("ConnectivityService.java")).read_text()
            # Checked after the VPN-owner check, before the uid is returned.
            self.assertLess(cs.index("getOwnerUid() != mDeps.getCallingUid()"), cs.index("getUserHandleForUid(uid)"))
            self.assertLess(cs.index("getUserHandleForUid(uid)"), cs.index("        return uid;\n    }"))
            dev = (t / "external/selinux/libselinux/src/android/android_device.c").read_text()
            self.assertIn("if (rc < 0 && errno == ENOENT)\n\t\t\trc = 0;\n\t\tif (rc < 0)\n\t\t\tgoto err;", dev)
            self.assertIn("_product_list_vars += PRODUCT_PACKAGES_REMOVE\n",
                          (t / "build/make/core/product.mk").read_text())
            self.assertIn("_readonly_late_variables += PRODUCT_CFI_INCLUDE_PATHS PRODUCT_SOONG_NAMESPACES\n\n"
                          "_readonly_early_variables", (t / "build/make/core/product.mk").read_text())
            self.assertIn("if namespace.exportToKati {\n\t\tr.rootNamespace.visibleNamespaces = append(",
                          (t / "build/soong/android/namespace.go").read_text())
            lib = (t / "build/soong/cc/library.go").read_text()
            self.assertIn("Export_cflags proptools.Configurable[[]string]", lib)
            self.assertIn("library.exportIncludes(ctx)\n\tlibrary.exportExtraFlags(ctx)", lib)
            self.assertIn("func (f *flagExporter) exportExtraFlags", lib)
            pc = (t / "build/make/core/product_config.mk").read_text()
            self.assertLess(pc.index("$(filter-out $(PRODUCT_PACKAGES_REMOVE),$(PRODUCT_PACKAGES))"),
                            pc.index("PRODUCT_PACKAGES := $(sort"))
            self.assertIn("include $(board_config_mk)\n# ANONPHENE-HOOK: AnonpheneOS board layer\n"
                          "-include vendor/anonphene/board/board.mk\nelse",
                          (t / "build/make/core/board_config.mk").read_text())
            gsi = (t / "device/generic/common/gsi_product.mk").read_text()
            self.assertIn("product/aosp_product.mk)", gsi)
            for app in ("Browser2", "Camera2", "messaging", "media_product"):
                self.assertNotIn(app, gsi)
            self.assertIn("Dialer", gsi)
            self.assertIn("# USE_SOONG_DEFINED_SYSTEM_IMAGE := true", (t / "device/generic/common/gsi_arm64.mk").read_text())
            bp = (t / "build/make/target/product/gsi/Android.bp").read_text()
            self.assertEqual([x for x in ("Browser2", "Camera2", "messaging", "QuickSearchBox") if x in bp], [])
            self.assertIn('"Dialer"', bp)
            self.assertNotIn('"webview"', (t / "build/make/target/product/generic/Android.bp").read_text())
            last = (t / "packages/apps/DocumentsUI/src/com/android/documentsui/picker/LastAccessedStorage.java").read_text()
            self.assertEqual(last.count('if ("app.anonphene.securefolder".equals(packageName)) return;'), 2)
            self.assertLess(last.index("String packageName ="), last.index('"app.anonphene.securefolder"'))
            # Branding: the boot animation module, recovery, the wizard's logo, and text.
            self.assertIn('name: "grapheneos_bootanimation_zip"', (t / "branding/Android.bp").read_text())
            self.assertIn("enabled: false", (t / "branding/Android.bp").read_text())
            self.assertIn('"AnonpheneOS Recovery"', (t / "bootable/recovery/recovery.cpp").read_text())
            self.assertEqual((t / "packages/apps/SetupWizard2/res/drawable/grapheneos_icon.xml").read_text(),
                             (apply.HERE / "vendor/anonphene/branding/setupwizard_icon.xml").read_text())
            wiz = (t / "packages/apps/SetupWizard2/res/values/strings.xml").read_text()
            self.assertIn(">Welcome to AnonpheneOS<", wiz)
            self.assertIn("through a privacy proxy only", wiz)
            self.assertIn('name="welcome_to_grapheneos"', wiz)
            ext = (t / "packages/apps/Settings/res/values/strings_ext.xml").read_text()
            self.assertIn(">Privacy server<", ext)
            self.assertIn(">Apple privacy proxy<", ext)
            self.assertIn("some of the AnonpheneOS exploit", ext)
            self.assertIn("<!-- GrapheneOS: a comment stays -->", ext)
            self.assertIn("Einige AnonpheneOS-Schutz", (t / "packages/apps/Settings/res/values-de/strings_ext.xml").read_text())
            fw = (t / "frameworks/base/core/res/res/values/strings.xml").read_text()
            self.assertIn("compatible with AnonpheneOS.", fw)
            self.assertIn('name="deprecated_abi_message_grapheneos"', fw)
            self.assertIn('</xliff:g> on AnonpheneOS</string>', fw)
            self.assertIn("<!-- The GrapheneOS provider -->", fw)
            self.assertIn("<item>app.grapheneos.networklocation</item>", fw)
            ut = next(t.rglob("UserTypeFactory.java")).read_text()
            # Only the private profile changes; other profile types keep their setting.
            priv = ut[ut.index("getDefaultTypeProfilePrivate"):]
            self.assertIn(".setAllowStoppingUserWithDelayedLocking(false)", priv)
            self.assertNotIn("DelayedLocking(true)", priv)
            self.assertEqual(ut.count("DelayedLocking(true)"), 1)
            fw = next(t.rglob("FwmarkServer.cpp")).read_text()
            self.assertEqual(fw.count("anonCarrierNetId(client->getUid())"), 3)
            # An explicit network choice by a carried folder VPN app goes through the owner's VPN.
            sel = fw.index("anon-select-network")
            self.assertLess(fw.index("canProtect(client->getUid(), command.netId);"), sel)
            self.assertLess(sel, fw.index("            break;"))
            self.assertIn("!mNetworkController->isVirtualNetwork(command.netId)", fw)
            self.assertEqual(fw.count("fwmark.netId = mNetworkController->getDefaultNetwork();"), 2)  # kept as the fallback
            self.assertLess(fw.index("static unsigned anonCarrierNetId"), fw.index("namespace net {"))
            self.assertIn("#include <android-base/strings.h>", fw)
            af = next(t.rglob("AppsFilterBase.java")).read_text()
            # Hidden before the cache is consulted, and only from callers that aren't system apps.
            self.assertLess(af.index("ANON_HIDDEN_PACKAGE.equals(targetPkgSetting"), af.index("// use cache"))
            self.assertLess(af.index("return false;\n            }\n"), af.index("ANON_HIDDEN_PACKAGE.equals"))
            self.assertIn('ANON_HIDDEN_PACKAGE = "app.anonphene.securefolder"', af)
            self.assertIn("return false;  // unknown caller: hidden", af)
            us = next(t.rglob("UsageStatsService.java")).read_text()
            # No per-user usage history left on disk; "usagestats" only in the old-history cleanup.
            cleanup = us[us.index("private static void anonDropDiskHistory"):]
            cleanup = cleanup[: cleanup.index("\n    }\n") + 7]
            self.assertNotIn('"usagestats"', us.replace(cleanup, ""))
            self.assertEqual(cleanup.count('"usagestats"'), 2)
            self.assertEqual(us.count('anonUsageDir(userId, "ce")'), 2)
            self.assertIn('usageStatsDeDir = anonUsageDir(userId, "de")', us)
            self.assertIn('"/data/system/anon-usagestats"', us)
            ir = t / "packages/modules/IntentResolver/java/src"
            self.assertTrue((ir / "com/android/intentresolver/AnonShareFilter.java").is_file())
            self.assertTrue((ir / "app/anonphene/sharelist/ShareList.java").is_file())
            self.assertTrue((t / "vendor/anonphene/anonphene.mk").is_file())
            self.assertTrue((t / "packages/apps/AnonSecureFolder/AndroidManifest.xml").is_file())
            self.assertTrue((t / "packages/apps/AnonPrivacy/.anonphene-copy").is_file())

    def test_second_run_changes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            make_tree(d)
            apply.apply(d)
            before = snapshot(d)
            self.assertEqual(apply.apply(d), [])
            self.assertEqual(snapshot(d), before)

    def test_missing_anchor_touches_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            make_tree(d)
            rl = Path(d) / "packages/modules/IntentResolver/java/src/com/android/intentresolver/ResolverListController.java"
            rl.write_text("public class ResolverListController { }\n")
            before = snapshot(d)
            with self.assertRaises(apply.HookError) as e:
                apply.apply(d)
            self.assertIn("filterIneligibleActivities", str(e.exception))
            self.assertEqual(snapshot(d), before)

    def test_foreign_folder_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as d:
            make_tree(d)
            mine = Path(d) / "vendor/anonphene/keep.txt"
            mine.parent.mkdir(parents=True)
            mine.write_text("someone else's")
            with self.assertRaises(apply.HookError):
                apply.apply(d)
            self.assertEqual(mine.read_text(), "someone else's")
            self.assertNotIn("ANONPHENE-HOOK", (Path(d) / "build/make/target/product/handheld_product.mk").read_text())

    def _git_tree(self, d):
        make_tree(d)
        git = ["git", "-c", "user.name=test", "-c", "user.email=", "-C", d]
        subprocess.run(git + ["init", "-q"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-qm", "synced"], check=True)

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_newer_hooks_replace_older_ones(self):
        with tempfile.TemporaryDirectory() as d:
            self._git_tree(d)
            apply.apply(d)
            t = Path(d)
            st = next(t.rglob("Settings.java"))
            route = next(t.rglob("AnonVpnRoute.java"))
            npm = next(t.rglob("NetworkPolicyManagerService.java"))
            # As an older AnonpheneOS left them: an older hook, and a file it added.
            st.write_text(st.read_text().replace("ANON_FOLDER_WIPE_AFTER", "ANON_OLD_KEY"))
            route.write_text("old copy\n")
            stale = route.with_name("AnonOldHelper.java")
            stale.write_text("no longer used\n")
            rec = t / apply.RECORD
            rec.write_text(rec.read_text() + f"A {stale.relative_to(t)}\n")
            os.utime(npm, ns=(1, 1))
            changed = apply.apply(d)
            self.assertIn("ANON_FOLDER_WIPE_AFTER", st.read_text())
            self.assertNotIn("ANON_OLD_KEY", st.read_text())
            self.assertEqual(st.read_text().count("ANONPHENE-HOOK: AnonpheneOS settings."), 1)
            self.assertNotEqual(route.read_text(), "old copy\n")
            self.assertFalse(stale.exists())
            self.assertEqual(sorted(changed), sorted([str(st.relative_to(t)), str(route.relative_to(t)),
                                                      str(stale.relative_to(t))]))
            # An unchanged hook keeps its file as it was, timestamp too.
            self.assertEqual(npm.stat().st_mtime_ns, 1)
            self.assertNotIn("AnonOldHelper", rec.read_text())

    def test_changed_copies_are_newer_than_the_last_build(self):
        with tempfile.TemporaryDirectory() as d:
            make_tree(d)
            apply.apply(d)
            t = Path(d)
            rc = t / "vendor/anonphene/init/anonphene.rc"
            same = t / "vendor/anonphene/Android.bp"
            os.utime(same, ns=(5, 5))
            # As if this AnonpheneOS were older: the build output is newer than the copy...
            rc.write_text("older rc\n")
            os.utime(rc, ns=(5, 5))
            stale = t / "vendor/anonphene/gone.txt"
            stale.write_text("no longer in the repo\n")
            apply.apply(d)
            # ...so the new copy must be fresh, whatever the repo file's own timestamp.
            self.assertEqual(rc.read_text(), (apply.HERE / "vendor/anonphene/init/anonphene.rc").read_text())
            self.assertGreater(rc.stat().st_mtime_ns, 5)
            self.assertEqual(same.stat().st_mtime_ns, 5)  # unchanged: left alone
            self.assertFalse(stale.exists())

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_failed_anchor_leaves_older_hooks(self):
        with tempfile.TemporaryDirectory() as d:
            self._git_tree(d)
            apply.apply(d)
            t = Path(d)
            st = next(t.rglob("Settings.java"))
            st.write_text(st.read_text().replace("ANON_FOLDER_WIPE_AFTER", "ANON_OLD_KEY"))
            # A newer sync where upstream code moved: an anchor no longer matches.
            fw = next(t.rglob("FwmarkServer.cpp"))
            hooked = fw.read_text()
            fw.write_text("moved upstream\n")
            subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=", "-C", d, "commit",
                            "-qm", "newer sync", "--", str(fw.relative_to(t))], check=True)
            fw.write_text(hooked)
            before = snapshot(d)
            with self.assertRaises(apply.HookError):
                apply.apply(d)
            self.assertEqual(snapshot(d), before)


if __name__ == "__main__":
    unittest.main()
