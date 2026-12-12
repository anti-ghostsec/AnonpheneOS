# Third-party files

Kept unchanged, with their own licenses.

| File | From | License |
|---|---|---|
| `merge_dtbs.py` | Qualcomm (The Linux Foundation), as LineageOS keeps it: `LineageOS/android_vendor_lineage`, `build/tools/merge_dtbs.py` at `64513aab516029bfb4ed3f2994ebf7a6df409983` | BSD-3-Clause (header in the file) |

`scripts/build-kernel.py` runs `merge_dtbs.py` to merge a Qualcomm phone's device trees with
their overlays, as the phone's own firmware expects.
