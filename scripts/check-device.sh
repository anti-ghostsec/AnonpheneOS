#!/usr/bin/env bash
# Checks AnonpheneOS's privacy claims on a running phone or emulator, over adb.
#
#   scripts/check-device.sh            (one device connected, USB debugging on)
#
# Read only: it changes nothing on the device. On a userdebug build it runs `adb root` first for
# the checks that need it; on a user build those are skipped and say so.
#
# For the "gone after a restart" claims, use the app and phone for a while, run this, restart
# the phone, and run it again: the second run must still pass, and the history counts must
# start again from nothing.
set -uo pipefail

fails=0 skips=0
ok()   { printf '  ok    %s\n' "$1"; }
bad()  { printf '  FAIL  %s\n' "$1"; fails=$((fails + 1)); }
skip() { printf '  skip  %s\n' "$1"; skips=$((skips + 1)); }
sh_()  { adb shell "$@" 2>/dev/null | tr -d '\r'; }

adb get-state >/dev/null 2>&1 || { echo "check-device: no device; plug one in with USB debugging on" >&2; exit 2; }
root=0
if [[ $(sh_ getprop ro.build.type) == userdebug ]]; then
    adb root >/dev/null 2>&1 && adb wait-for-device && root=1
fi
echo "Device: $(sh_ getprop ro.product.model) ($(sh_ getprop ro.build.type)), $( ((root)) && echo root || echo 'no root')"

echo "No logs"
[[ $(sh_ getprop persist.log.tag) == S ]] && ok "persist.log.tag is S" || bad "persist.log.tag isn't S"
[[ $(sh_ getprop log.tag) == S ]] && ok "log.tag is S" || bad "log.tag isn't S"
[[ -z $(sh_ getprop persist.logd.logpersistd) ]] && ok "no persisted logging" || bad "persist.logd.logpersistd is set"
lines=$(adb logcat -d -b main,system,crash 2>/dev/null | grep -vc '^--------- beginning of' || true)
(( lines < 20 )) && ok "logcat holds $lines lines" || bad "logcat holds $lines lines (should be about none)"

echo "Traces and history in RAM"
mounts=$(sh_ cat /proc/mounts)
for d in /data/tombstones /data/anr /data/system/dropbox /data/misc/logd /data/misc/perfetto-traces \
         /data/misc/update_engine_log /data/system/anon-usagestats /data/system/appops \
         /data/system/battery-history /data/system/netstats /data/system/procstats \
         /data/system/graphicsstats /data/system/heapdump /data/misc/bootstat /data/misc/stats-data; do
    grep -q "^tmpfs $d tmpfs" <<<"$mounts" && ok "$d is in RAM" || bad "$d isn't a RAM filesystem"
done
if ((root)); then
    n=$(sh_ "ls /sys/fs/pstore | wc -l")
    [[ $n == 0 ]] && ok "no kernel console kept from the last boot (pstore)" || bad "pstore holds $n files"
    for f in /data/system/batterystats.bin /data/system/batterystats-checkin.bin; do
        [[ -z $(sh_ "ls $f") ]] && ok "$f is gone" || bad "$f exists"
    done
    denials=$(sh_ "dmesg | grep -c 'avc:  denied'")
    (( ${denials:-0} == 0 )) && ok "no SELinux denials since boot" || bad "$denials SELinux denials (adb shell dmesg | grep denied)"
else
    skip "pstore, batterystats files and SELinux denials need a userdebug build"
fi

echo "Built-in apps"
for p in io.github.wisp.browser io.github.files.app io.github.inkwell.viewer io.github.anti_ghostsec.pawkey; do
    [[ -n $(sh_ "pm list packages --user 0 $p") ]] && ok "$p is installed" || bad "$p isn't installed"
done
[[ -z $(sh_ "pm list packages --user 0 app.enclave") ]] && ok "Enclave isn't on the main side (only in the Secure Folder)" \
    || bad "Enclave is installed on the main side"
[[ $(sh_ "cmd role get-role-holders --user 0 android.app.role.BROWSER") == io.github.wisp.browser ]] \
    && ok "Wisp is the browser" || bad "Wisp isn't the default browser"
for p in app.attestation.auditor app.grapheneos.info com.android.gallery3d com.android.music com.android.egg; do
    [[ -z $(sh_ "pm list packages $p") ]] && ok "$p isn't installed" || bad "$p is installed"
done
[[ $(sh_ getprop ro.anonphene.release) =~ ^[0-9]{10}$ ]] && ok "release number $(sh_ getprop ro.anonphene.release)" \
    || bad "ro.anonphene.release isn't a release number (update checks can't compare)"

echo "Secure Folder and the updater"
[[ $(sh_ settings get secure private_space_auto_lock) == 0 ]] && ok "private profile locks with the phone" \
    || bad "private_space_auto_lock isn't 0 (folder wouldn't lock with the phone)"
[[ -z $(sh_ "pm list packages app.seamlessupdate.client") ]] && ok "GrapheneOS's updater isn't installed" \
    || bad "GrapheneOS's updater (app.seamlessupdate.client) is installed"
vbs=$(sh_ getprop ro.boot.verifiedbootstate)
[[ $vbs == green ]] || echo "  note  verified boot is $vbs (bootloader unlocked): Settings → AnonpheneOS privacy explains it (last row)"

echo
echo "$fails failed, $skips skipped."
exit $((fails > 0))
