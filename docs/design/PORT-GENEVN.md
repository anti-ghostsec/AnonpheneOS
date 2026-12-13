# Port plan: Moto G Stylus 5G (2023), genevn

**Status (2026-12-13):** the kernel is AnonpheneOS's own and hardened
([KERNEL.md](KERNEL.md)) and builds in full: full LTO, CFI, 384 signed modules, merged device
trees. The proprietary files extract from genevn's own stock firmware (U1TGNS34.42-86-2-38),
and `m nothing` passes: Soong and Make accept the whole product. Soong's analysis of it needs
about 19 GB of RAM. Next: compiling, then the full build. Nothing has been flashed.

## How the build is wired

- `devices/genevn/local_manifest.xml`: every repo, pinned: LineageOS's device trees, our kernel
  fork, the Qualcomm sm8450-family repos (audio, display, data, Wi-Fi, boot control, thermal,
  USB, vibrator, sepolicy), LineageOS's HAL interfaces and policy, `tools/extract-utils`.
- `vendor/anonphene/products/anonphene_genevn.mk`: the product. LineageOS's device tree, the
  handheld product (so all of AnonpheneOS comes in), minus LineageOS's own apps and overlays.
- `vendor/anonphene/board/board.mk` (hooked in after `BoardConfig.mk`): stands in for the parts
  of `vendor/lineage` the trees use: our kernel instead of LineageOS's kernel build, the vendor
  ramdisk's boot modules, Qualcomm's `BoardConfigQcom.mk` and the path map.
- `scripts/build-kernel.py --install`: the kernel, every module signed with a throwaway key,
  the merged device trees and dtbo image (Qualcomm's `merge_dtbs.py`, as LineageOS runs it) and
  the kernel headers, into `vendor/anonphene-kernel/`.
- `scripts/build.sh genevn <tag>`: all of the above, after the proprietary files are extracted
  from the stock firmware.
- `devices/genevn/skip-dirs`: folders of shared repos the build skips. genevn uses only
  `power-libperfmgr` from `hardware/google/pixel`, and QSPA comes from the stock files.
- Build-system hooks in `scripts/apply.py`, each a small port of what LineageOS's build adds:
  `PRODUCT_PACKAGES_REMOVE`, Soong namespaces settable by board config, exported namespaces
  visible from the root namespace (Wi-Fi's driver library), `export_cflags`; plus the `mkdir`
  module type in `vendor/anonphene/build/soong`.

- `devices/genevn/patches/<path>/*.patch`: changes to the pinned repos, applied by
  `scripts/build.sh` after sync (skipped when already applied).

Proprietary files: `scripts/build-host-tools.sh` builds what extraction needs (lz4,
fsck.erofs, protoc) from the tree's source. LineageOS's shared sm7435 list is pinned to
avatrn's Android 16 firmware; the patch in `patches/device/motorola/sm7435-common` adapts it to
genevn's own Android 14 firmware, so nothing comes from another phone's firmware:

- genevn's 44 emergency-number files for the radio database instead of avatrn's single one,
  and the files genevn's firmware doesn't have are left out.
- IMS: LineageOS's four `ims-patches/` stay as they are (credited in their headers); genevn's
  IMS app is older, so ours go in `ims-patches-genevn/`, redone for that version.
- Blobs that link `libgui_vendor` are pointed at the system `libgui` (also for
  `libmot_chi_desktop_helper.so` in the genevn tree).

Left out on purpose, for privacy:

- **QCC**, Qualcomm's upload and diagnostics agent (upload requests, stats dropbox, crash
  microdumps), with its HAL and protobuf library.
- **XTRA**: `xtra-daemon` downloads GPS assistance data from Qualcomm's servers; it's not
  shipped, `izat.conf` disables it, and `gps.conf` no longer takes time from Qualcomm's NTP
  server. GPS works without it; a cold first fix takes longer.
- **Wi-Fi Display (Miracast)**: its system and vendor parts, HALs and the framework settings.
- **eSIM**: Google's eSIM manager (EuiccGoogle), Motorola's wrapper for it and the eSIM
  feature flag. It needs Google Play services and would run Google's code with privileged
  phone access. Physical SIMs work; an open-source eSIM manager (such as OpenEUICC) is the
  way to bring eSIM back.
- QSPA, and the framework manifest that declared the removed services.

Built from source where LineageOS uses prebuilts (in `vendor/anonphene/compat/` or pinned in
the local manifest): tinyxml2 9.0.0 as `libtinyxml2-v34` and protobuf 3.9.1 (both from AOSP),
json-c, the ANT+ HIDL interfaces, and three shims from LineageOS's compat sources
(`libbase_shim`, `libhidlbase_shim`, `libgui_buffer_shim_vendor`). protobuf 3.9.1 is old and is
only there because the stock blobs link it; it goes when they no longer need it.

Not done yet: compiling the compat libraries, the full build, and finding what
GrapheneOS's stricter build and SELinux policy reject. The board layer drops the device tree's `printk.devkmsg=on` and 1 MB
kernel log buffer.

---

The original plan follows. Goal: AnonpheneOS on phones LineageOS supports,
starting with genevn (XT2315-1/-4/-5, Snapdragon 6 Gen 1 / SM6450 "parrot"), using LineageOS's
device support instead of the generic GSI.

## Why not the GSI here

genevn's stock vendor side is Android 12 level (`ro.board.api_level=31`, vendor manifest
`target-level="6"`). GrapheneOS's current base has framework compatibility matrices only from level
7 up, and carrier calls (VoLTE) need Qualcomm's IMS stack, which a GSI can't carry. The GSI stays the route
for phones whose vendor is level 7 or newer.

## What LineageOS uses (lineage-24.0)

From `lineage.dependencies` in each tree:

| Path | Repo (github.com/LineageOS) |
|---|---|
| device/motorola/genevn | android_device_motorola_genevn |
| device/motorola/sm7435-common | android_device_motorola_sm7435-common |
| kernel/motorola/sm7435 | android_kernel_motorola_sm7435 (Linux 5.10) |
| kernel/motorola/sm7435-modules | android_kernel_motorola_sm7435-modules (Qualcomm out-of-tree drivers) |
| kernel/motorola/sm7435-devicetrees | android_kernel_motorola_sm7435-devicetrees |
| hardware/motorola | android_hardware_motorola |

Pulled in through the trees' makefiles (part of LineageOS's own manifest, not the dependency files):
`hardware/qcom-caf/common`, `hardware/qcom-caf/sm8450` (audio, display, media HALs for parrot),
`device/qcom/sepolicy_vndr`, `vendor/qcom/opensource/*` (usb, vibrator, data and others),
`hardware/lineage/interfaces` (power-libperfmgr, health, livedisplay, touch),
`device/lineage/sepolicy`, and `vendor/lineage` build machinery: building the kernel from source
(`TARGET_KERNEL_SOURCE`, `TARGET_KERNEL_EXT_MODULES`), choosing the qcom-caf variant, reserved
sizes. Proprietary files: `vendor/motorola/genevn` and `vendor/motorola/sm7435-common`
(TheMuppets mirrors them; we extract them ourselves instead, see Licensing).

**Both blockers have a route:**
- **FCM level:** LineageOS builds its own vendor image with `vintf/manifest.xml`
  `target-level="7"` and qcom-caf's compatibility matrices, so the Android 12 stock vendor isn't
  used. Level 7 is the lowest this base supports, so it fits with no matrix changes.
- **IMS (VoLTE, Wi-Fi calling):** the common tree ships Moto's and Qualcomm's IMS stack from the
  stock firmware (ImsService, qcril IMS modules, `ims-ext-common`) with four small patches
  (`ims-patches/`). Whether VoLTE, SMS and Wi-Fi calling work on official LineageOS for
  genevn isn't confirmed anywhere public: that's test step 2 below, before any porting.

## Where it meets GrapheneOS

- **Build machinery.** GrapheneOS has no `vendor/lineage`. Kernel-from-source, the qcom-caf
  variant choice and Lineage's soong config namespaces need porting into `vendor/anonphene`
  (a small subset of vendor/lineage), or the kernel is built on its own with its scripts and
  dropped in as a prebuilt. The second is simpler to start with.
- **Lineage-only parts.** The trees reference `LineageSdk*`, `LineageSystemUIResDevice`,
  `LineageApertureAppCommon` and vendor.lineage.* HALs (livedisplay, touch, powershare,
  health charging control). The HALs are vendor-side and can stay (with their small interface
  repo); the SDK and app overlays are dropped.
- **Kernel: AnonpheneOS's own.** Motorola's 5.10 kernel (5.10.272 in LineageOS's tree) is the only
  source with this phone's Qualcomm and Moto drivers, so it's the starting point, forked into
  anti-ghostsec and owned from then on. On top of it:
  - GrapheneOS's kernel hardening (their `kernel_common-6.1` changes), backported to 5.10 where
    5.10 lacks the underlying feature;
  - Google's `android12-5.10` security backports, merged as they land;
  - a hardened config: Clang CFI, shadow call stack, `init_on_alloc`/`init_on_free`, randomized
    kernel stack offset, no unprivileged BPF, no io_uring, debugfs that can't be mounted, kernel
    lockdown, and every module signed with our own key with signatures enforced (every module is
    built from source here; any prebuilt module from the stock firmware has to be replaced first).
  Moving this phone to a newer kernel would mean porting every Qualcomm driver for the chip; that
  stays a long-term goal, not a first step.
- **hardened_malloc.** It's the system allocator for every process, including vendor ones that
  run Qualcomm and Moto blobs (camera, IMS, RIL). Blobs with memory bugs that stock tolerates
  will crash; GrapheneOS handles this on Pixels with per-binary compatibility exceptions, and the
  same will be needed here, found by testing.
- **Memory tagging.** SM6450's Cortex-A78/A55 cores have no MTE. GrapheneOS's MTE protections
  don't exist on this phone.
- **SELinux.** GrapheneOS's policy is stricter than AOSP's; Qualcomm's `sepolicy_vndr` and the
  device policy will hit neverallow rules and denials. Expect several build and boot rounds.
- **Framework.** GrapheneOS's framework changes stay; LineageOS's framework additions mostly
  aren't needed. Qualcomm audio/display extensions (`TARGET_USES_QCOM_MM_AUDIO`, perf hints)
  may need small framework bits; those show up as build errors or missing features.

## What can't carry over (for the docs)

- **Verified boot with our key.** Motorola's bootloader can't be relocked with a custom key, so
  the bootloader stays unlocked: someone with the phone can flash a changed system unnoticed.
  Never relock it with AnonpheneOS on it.
- **No memory tagging** (hardware lacks MTE).
- **No secure element.** Keys and passphrase throttling rely on Qualcomm's TEE, weaker than a
  Pixel's Titan chip. The Secure Folder's Argon2id passphrase and keyfiles carry the weight.
- **Firmware and vendor blobs stay at stock's last release** (here: May 2026 patch level), and
  end when Motorola stops updating the phone. Modem and TEE fixes can't come from us.
- **The kernel is 5.10**, as Qualcomm's drivers for this chip are: our hardening goes on top, but
  features that only exist in newer kernels can't all be backported.
- **Hardware attestation (Auditor)** can't vouch for the OS.
- **Old libraries for the blobs.** Stock vendor blobs link protobuf 3.9.1 (2019), so it's built
  from source for them alone; bugs in it reach only those blobs, but it gets no upstream fixes.
- **Slower first GPS fix** without XTRA's downloaded assistance data.

## Licensing

- Keep every copyright header and NOTICE in LineageOS's trees (Apache-2.0); our changes go in
  our own commits or forks, credited.
- The kernel is GPL-2.0: each release publishes the exact kernel source, config and our changes
  (a tagged fork), linked from the release notes.
- Proprietary files are never committed. A build extracts them with the tree's own
  `extract-files.py` from the stock firmware package for build U1TGNS34.42-86-2-38. Images that contain them follow the same practice as LineageOS.

## Testing order and safety limits

1. On stock: save the full stock firmware for U1TGNS34.42-86-2-38 first, then
   check calls, SMS and VoLTE as the reference.
2. Official LineageOS for genevn (its own install guide): check calls, SMS, VoLTE,
   Wi-Fi calling, camera, fingerprint. If calls fail here, stop: the port can't fix it.
3. Our build of the device with LineageOS's trees on the GrapheneOS base.

Limits for every flash: genevn images only; never flash or erase `xbl`, `abl`, `persist`,
`modemst1`, `modemst2` or `fsg`; no firmware downgrade; never relock on custom software; back to
stock with Motorola's Software Fix / Rescue and Smart Assistant from the saved firmware.

## Build plan

- One tree: add the LineageOS repos to the GrapheneOS tree with a local manifest
  (`.repo/local_manifests/genevn.xml`), pinned to commits, instead of a second ~150 GB tree.
  Disk: about 10 GB of repos, and the GSI's `out/` must be removed first (the device build needs
  its own ~100 GB).
- Order: (a) kernel and modules alone with LineageOS's build scripts, to prove the toolchain;
  (b) `m nothing` for genevn to clear Soong and Make errors (missing Lineage pieces) in small
  rounds; (c) full build: about a day on 3 jobs the first time, hours after that; (d) sign with
  separate genevn keys (never the GSI's).
- `apply.py` gets a genevn product (`anonphene_genevn`) that inherits LineageOS's device tree,
  our product, and GrapheneOS's handheld product, so all AnonpheneOS hooks apply unchanged.
