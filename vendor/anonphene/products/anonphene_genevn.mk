# AnonpheneOS for the Moto G Stylus 5G (2023), genevn. Built with:
#   scripts/build.sh genevn <GrapheneOS release tag>
# The device trees are LineageOS's (devices/genevn/local_manifest.xml); the kernel is
# AnonpheneOS's own (scripts/build-kernel.py --install, vendor/anonphene/board/board.mk).

$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit_only.mk)
TARGET_SUPPORTS_OMX_SERVICE := false
# Brings in the handheld product, and with it vendor/anonphene/anonphene.mk.
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)
$(call inherit-product, device/motorola/genevn/device.mk)

PRODUCT_NAME := anonphene_genevn
PRODUCT_DEVICE := genevn
PRODUCT_MANUFACTURER := motorola
PRODUCT_BRAND := motorola
PRODUCT_MODEL := moto g stylus 5G - 2023

# The kernel AnonpheneOS built for this phone.
PRODUCT_COPY_FILES += vendor/anonphene-kernel/Image:kernel

# LineageOS's own apps and settings overlays: LineageOS isn't here to use them.
PRODUCT_PACKAGES_REMOVE += \
    LineageApertureAppCommon \
    LineageSdkCommon \
    LineageSdkResDevice \
    LineageSystemUIResDevice
