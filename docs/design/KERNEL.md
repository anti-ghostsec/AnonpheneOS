# AnonpheneOS kernels

Every phone gets an AnonpheneOS kernel: its chip family's kernel, forked into anti-ghostsec,
with one shared set of hardening on top. A kernel can't be shared between chip families (a
Qualcomm phone and a Tensor Pixel need different drivers), but the hardening is the same.

| Phone family | Starting kernel | Status |
|---|---|---|
| Moto G Stylus 5G 2023 (genevn, Snapdragon 6 Gen 1) | Motorola's 5.10 as LineageOS keeps it (`kernel/motorola/sm7435`, 5.10.272) | Config checked; first build next |
| Pixels | GrapheneOS's Pixel kernels (6.1 / 6.18), already hardened | Later |

## The shared hardening

1. **Config:** `kernel/anonphene-hardening.config`, merged last onto the phone's own config.
   Checked on genevn: every setting applies (18 changes).
2. **Patches:** GrapheneOS's kernel changes (`GrapheneOS/kernel_common-6.1`, about 60 commits
   on Google's kernel), ported to each kernel. Grouped:
   - **Memory:** random slab canaries (`slub: add multi-purpose random canaries`, and their bulk
     allocation fix), zeroing memory in early boot, KFENCE respecting `BUG_ON_DATA_CORRUPTION`.
   - **Process restrictions (SELinux):** per-process flags set by the zygote: blocking dynamic
     code, blocking ptrace, `DISABLE_HARDENED_MALLOC` for apps that need it. AnonpheneOS's
     system (from GrapheneOS) relies on these, so they're needed on every phone.
   - **Defaults:** BPF JIT hardening on, random kernel stack offset on by default, raised
     `mmap_min_addr`, forced module signing with SHA-256 and BoringSSL `sign-file` support,
     lockdown in confidentiality mode, randomized struct layout with a fixed seed.
   - **Attack surface:** no TIPC, POSIX message queues, memory hotplug or binfmt_misc; sysrq
     limited; `deny_new_usb` also covering USB gadget mode; an option to ignore USB-C alternate
     modes.
   - **Address space:** 48-bit address space with more mmap randomization (ARMv8 only; checked
     per chip).

## On genevn (Linux 5.10)

Already on in Motorola's config: Clang CFI, shadow call stack, BTI and pointer authentication,
`init_on_alloc`, stack protector, hardened usercopy, slab freelist hardening and randomization,
KFENCE, full LTO, BPF JIT always on.

Needs backporting (not in 5.10): random kernel stack offset per system call (5.13), Clang
randomized struct layout (5.19: GCC-plugin only before; the kernel is built with Clang), and
parts of the process-restriction patches written against 6.1's SELinux code.

Can't be had on this hardware: memory tagging (the chip's cores lack MTE, though the config
option is on, it does nothing here).

## Signing

Modules are signed with an AnonpheneOS key per phone family, made with the other release keys
and never committed; `CONFIG_MODULE_SIG_KEY` points at it at build time. Unsigned modules,
including any prebuilt from the stock firmware, won't load: each has to be built from source.

## Releases

Each release publishes the exact kernel source (the anti-ghostsec fork at a tag), the merged
config and the patch list, as the GPL requires and so anyone can check it.
