#!/usr/bin/env bash
# Build AnonpheneOS.
#
#   scripts/build.sh <target> <GrapheneOS release tag> [source dir]
#
# <target> is one of:
#   a Pixel codename (e.g. tokay)  the full build, for that phone only (strongest)
#   gsi                            a generic arm64 system image for most other phones
#                                  with an unlockable bootloader (see docs/DEVICES.md)
#   emulator                       an x86_64 image for the Android emulator on a PC
#   genevn                         Moto G Stylus 5G (2023): its own build with AnonpheneOS's
#                                  hardened kernel (docs/design/PORT-GENEVN.md); needs the
#                                  stock firmware's files extracted first (see below)
#
# Needs a Linux PC with about 32 GB of RAM (64 GB is comfortable) and 350 GB of free
# disk, plus the `repo` tool. It runs 4 jobs at once so the PC stays usable; set JOBS to change
# that (more jobs also need more RAM). Use the newest tag from GrapheneOS's releases page that
# supports your device. The build itself never uploads anything.
set -euo pipefail

target=${1:?a Pixel codename, gsi, emulator or genevn}
# OFFICIAL_BUILD adds GrapheneOS's updater, which checks GrapheneOS's release server; an
# AnonpheneOS phone never contacts it.
unset OFFICIAL_BUILD
# The release number this build carries (ro.anonphene.release); publish it on GitHub as the tag
# release-$ANONPHENE_RELEASE so phones on older releases are told about it.
export ANONPHENE_RELEASE=${ANONPHENE_RELEASE:-$(date -u +%Y%m%d%H)}
[[ $ANONPHENE_RELEASE =~ ^[0-9]{10}$ ]] || { echo "build.sh: ANONPHENE_RELEASE must be YYYYMMDDHH" >&2; exit 1; }
tag=${2:?GrapheneOS release tag}
src=${3:-$HOME/anonphene-src}
here=$(cd "$(dirname "$0")/.." && pwd)
jobs=${JOBS:-4}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || { echo "build.sh: JOBS must be a positive number" >&2; exit 1; }

mem_gb=$(awk '/MemTotal/ {print int($2/1048576)}' /proc/meminfo)
if (( mem_gb < 28 )); then
    echo "build.sh: this PC has ${mem_gb} GB of RAM; an Android build needs about 32 GB." >&2
    exit 1
fi

if [[ $target == gsi && ! -d "$src/keys/gsi" ]]; then
    # Checked before hours of building: a GSI must be signed with your own keys.
    echo "build.sh: a GSI needs your signing keys in $src/keys/gsi first." >&2
    echo "          After the sync, make them once: cd $src && script/generate-keys gsi" >&2
    echo "          (or run this once to sync, make the keys, then run it again)." >&2
    [[ -d "$src/.repo" ]] && exit 1
    gsi_keys_missing=1
fi

mkdir -p "$src"
cd "$src"
# Run every time, not only the first: on an existing tree this switches it to the tag asked for
# (otherwise a new tag would be verified while the old one is what gets synced and built).
repo init -u https://github.com/GrapheneOS/platform_manifest.git -b "refs/tags/$tag"
# The manifest must be exactly the tag, signed by GrapheneOS, before any code is synced.
(
    cd .repo/manifests
    # GrapheneOS signs its tags with SSH keys; theirs, from grapheneos.org/allowed_signers, is
    # pinned in config/grapheneos-allowed-signers.
    git -c gpg.ssh.allowedSignersFile="$here/config/grapheneos-allowed-signers" verify-tag "$tag"
    [[ $(git rev-parse HEAD) == $(git rev-parse "refs/tags/$tag^{commit}") ]] \
        || { echo "build.sh: the manifest isn't at $tag" >&2; exit 1; }
)
# Phones built from LineageOS's device trees add their pinned repos (devices/<codename>/).
mkdir -p .repo/local_manifests
for m in .repo/local_manifests/anonphene-*.xml; do [[ -e $m ]] && rm -- "$m"; done
if [[ -f "$here/devices/$target/local_manifest.xml" ]]; then
    cp "$here/devices/$target/local_manifest.xml" ".repo/local_manifests/anonphene-$target.xml"
fi
repo sync -j"$jobs" --force-sync --no-clone-bundle --no-tags

# Folders of shared repos that a phone's build skips (devices/<codename>/skip-dirs, one path
# per line): Soong ignores a folder holding a .find-ignore file. Markers from other phones'
# lists are cleared first.
for list in "$here"/devices/*/skip-dirs; do
    [[ -f $list ]] || continue
    while read -r d; do
        [[ -z $d || $d == \#* ]] && continue
        [[ -f "$d/.find-ignore" ]] && rm -- "$d/.find-ignore"
    done < "$list"
done
if [[ -f "$here/devices/$target/skip-dirs" ]]; then
    while read -r d; do
        [[ -z $d || $d == \#* ]] && continue
        [[ -d $d ]] || { echo "build.sh: skip-dirs: $d isn't in the tree" >&2; exit 1; }
        : > "$d/.find-ignore"
    done < "$here/devices/$target/skip-dirs"
fi

# A phone's own changes to the repos it syncs: devices/<codename>/patches/<path>/*.patch, applied
# in name order to <path>. A patch that's already in is skipped, so this can run again.
if [[ -d "$here/devices/$target/patches" ]]; then
    while read -r patch; do
        rel=${patch#"$here/devices/$target/patches/"}
        proj=${rel%/*}
        if git -C "$proj" apply --reverse --check "$patch" 2>/dev/null; then
            echo "build.sh: $rel is already applied"
        else
            git -C "$proj" apply --index "$patch"
            echo "build.sh: applied $rel"
        fi
    done < <(find "$here/devices/$target/patches" -name '*.patch' | sort)
fi

# The built-in apps (Wisp, Files, Inkwell, PawKey, Enclave): pinned releases, each checked
# against its SHA-256 and signing certificate before it's used.
APKSIGNER_JAR="$src/prebuilts/sdk/tools/linux/lib/apksigner.jar" \
JAVA="$src/prebuilts/jdk/jdk21/linux-x86/bin/java" \
    python3 "$here/scripts/fetch-apps.py"
python3 "$here/scripts/apply.py" "$src"

if [[ ${gsi_keys_missing:-0} == 1 ]]; then
    echo "build.sh: synced. Make your GSI keys now: cd $src && script/generate-keys gsi" >&2
    echo "          then run this again to build and sign." >&2
    exit 1
fi

source build/envsetup.sh
case "$target" in
    gsi)
        # One system image; the phone keeps its own kernel, vendor and firmware.
        # Target files, then re-signed with your keys: an unsigned image carries AOSP's public
        # test keys, which would let anyone sign a fake update to a system app.
        lunch gsi_arm64-cur-user
        m -j"$jobs" target-files-package otatools-package
        "$here/scripts/sign-gsi.sh" "$src"
        echo
        echo "Flashing it on a phone: see docs/DEVICES.md."
        ;;
    emulator)
        # userdebug so the emulator can be driven over adb for tests and screenshots.
        lunch sdk_phone64_x86_64-cur-userdebug
        m
        echo
        echo "Built. Start it with: emulator -no-snapshot"
        echo "This image is signed with AOSP's public test keys: for testing only, never for a phone."
        ;;
    genevn)
        # The phone's proprietary files (camera, modem, IMS and other Qualcomm and Motorola
        # parts) are never in this repo: extract them from the stock firmware package for build
        # U1TGNS34.42-86-2-38, with the device tree's own script, before building:
        #   cd device/motorola/genevn && ./extract-files.py <stock firmware dump>
        for d in vendor/motorola/genevn vendor/motorola/sm7435-common; do
            [[ -d $d ]] || { echo "build.sh: $d is missing: extract the stock files first (see build.sh)" >&2; exit 1; }
        done
        # AnonpheneOS's own kernel and every driver, signed with a key made for this build alone.
        python3 "$here/scripts/build-kernel.py" "$src" device/motorola/genevn --install
        lunch anonphene_genevn-cur-user
        m -j"$jobs" target-files-package otatools-package
        echo
        echo "Built. Sign it with your own genevn keys next (never the GSI's): see docs/BUILDING.md."
        ;;
    *)
        # Vendor files from Google's factory image, as GrapheneOS builds do.
        lunch "${target}-cur-user"
        m -j"$jobs" aapt2
        adevtool generate-all -d "$target"
        m -j"$jobs" vendorbootimage vendorkernelbootimage target-files-package
        echo
        echo "Built. Sign it with your own keys next: see docs/BUILDING.md."
        ;;
esac
