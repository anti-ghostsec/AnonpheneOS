# AnonpheneOS board layer: included right after a phone's BoardConfig.mk (scripts/apply.py,
# hook_board). It does nothing for Pixels and the GSI.
#
# For phones built from LineageOS's device trees, it stands in for the parts of LineageOS's own
# build machinery those trees expect (vendor/lineage isn't in AnonpheneOS's tree):
# - the kernel: the trees ask for it to be built from source (TARGET_KERNEL_SOURCE); AnonpheneOS
#   builds its own hardened kernel first with scripts/build-kernel.py --install, which leaves the
#   kernel, device trees, modules and headers in vendor/anonphene-kernel/, used here;
# - Qualcomm boards: hardware/qcom-caf/common's BoardConfigQcom.mk and the project path map.
#
# project-set-path and project-path-for are from LineageOS's build/core/pathmap.mk
# (Copyright (C) 2015 The CyanogenMod Project, (C) 2017-2018 The LineageOS Project,
# Apache-2.0), and the Qualcomm path choices from its build/core/qcom_target.mk.

ifneq ($(TARGET_KERNEL_SOURCE),)

define project-set-path
$(eval pathmap_PROJ += $(1):$(2))
endef

define project-path-for
$(foreach n,$(1),$(patsubst $(n):%,%,$(filter $(n):%,$(pathmap_PROJ))))
endef

# The kernel: AnonpheneOS's own build of it, never a stock or prebuilt one.
ifeq ($(wildcard vendor/anonphene-kernel/kernel.mk),)
  $(error $(TARGET_DEVICE) needs its kernel built first: scripts/build-kernel.py <source dir> $(TARGET_DEVICE_DIR) --install)
endif
include vendor/anonphene-kernel/kernel.mk
ifneq ($(ANONPHENE_KERNEL_DEVICE),$(TARGET_DEVICE))
  $(error vendor/anonphene-kernel holds $(ANONPHENE_KERNEL_DEVICE)'s kernel, not $(TARGET_DEVICE)'s: run scripts/build-kernel.py for $(TARGET_DEVICE_DIR) --install)
endif
TARGET_KERNEL_VERSION ?= $(ANONPHENE_KERNEL_VERSION)
ifneq ($(wildcard $(ANONPHENE_KERNEL_DIR)/dtb),)
  BOARD_PREBUILT_DTBIMAGE_DIR := $(ANONPHENE_KERNEL_DIR)/dtb
endif
ifneq ($(wildcard $(ANONPHENE_KERNEL_DIR)/dtbo.img),)
  BOARD_PREBUILT_DTBOIMAGE := $(ANONPHENE_KERNEL_DIR)/dtbo.img
endif
# A module named twice in a load list (LineageOS's sm7435 lists have qcom_wdt_core.ko twice)
# would get two copy rules; keep only its first place, since the order is the load order.
define anonphene-uniq
$(if $(1),$(firstword $(1)) $(call anonphene-uniq,$(filter-out $(firstword $(1)),$(1))))
endef
BOOT_KERNEL_MODULES := $(strip $(call anonphene-uniq,$(BOOT_KERNEL_MODULES)))
BOARD_VENDOR_KERNEL_MODULES_LOAD := $(strip $(call anonphene-uniq,$(BOARD_VENDOR_KERNEL_MODULES_LOAD)))
BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD := $(strip $(call anonphene-uniq,$(BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD)))
BOARD_VENDOR_RAMDISK_RECOVERY_KERNEL_MODULES_LOAD := $(strip $(call anonphene-uniq,$(BOARD_VENDOR_RAMDISK_RECOVERY_KERNEL_MODULES_LOAD)))

# Modules the vendor ramdisk needs to boot (LineageOS: BOOT_KERNEL_MODULES); every module also
# goes to vendor_dlkm (BOARD_VENDOR_KERNEL_MODULES, from kernel.mk).
ifneq ($(BOOT_KERNEL_MODULES),)
  BOARD_VENDOR_RAMDISK_KERNEL_MODULES := $(addprefix $(ANONPHENE_KERNEL_DIR)/vendor_modules/,$(BOOT_KERNEL_MODULES))
  $(foreach m,$(BOARD_VENDOR_RAMDISK_KERNEL_MODULES),\
    $(if $(wildcard $(m)),,$(error $(notdir $(m)) is in BOOT_KERNEL_MODULES but the kernel build made no such module)))
endif

# Less kernel logging than the device trees ask for: user space can't flood the kernel log
# (printk.devkmsg back to its rate-limited default) and the log buffer stays the kernel's
# default size instead of 1 MB of history.
BOARD_KERNEL_CMDLINE := $(filter-out printk.devkmsg=% log_buf_len=%,$(BOARD_KERNEL_CMDLINE))

ifeq ($(BOARD_USES_QCOM_HARDWARE),true)
  include hardware/qcom-caf/common/BoardConfigQcom.mk
  $(call project-set-path,qcom-audio,hardware/qcom-caf/$(QCOM_HARDWARE_VARIANT)/audio)
  $(call project-set-path,qcom-display,hardware/qcom-caf/$(QCOM_HARDWARE_VARIANT)/display)
  $(call project-set-path,qcom-media,hardware/qcom-caf/$(QCOM_HARDWARE_VARIANT)/media)
  $(call project-set-path,qcom-bt-vendor,hardware/qcom-caf/bt)
  $(call project-set-path,qcom-data-ipa-cfg-mgr,vendor/qcom/opensource/data-ipa-cfg-mgr)
  $(call project-set-path,qcom-dataservices,vendor/qcom/opensource/dataservices)
  $(call project-set-path,qcom-wlan,hardware/qcom-caf/wlan)
  # Wi-Fi comes from hardware/qcom-caf/wlan; AOSP's older hardware/qcom/wlan would build a
  # second wpa_supplicant.conf the Makefile way, which this base refuses.
  TARGET_USES_HARDWARE_QCOM_WLAN := false
endif

endif # TARGET_KERNEL_SOURCE
