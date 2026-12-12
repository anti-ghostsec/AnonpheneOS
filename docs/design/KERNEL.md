# AnonpheneOS kernels

Every phone gets an AnonpheneOS kernel: its chip family's kernel, forked into anti-ghostsec,
with one shared set of hardening on top. A kernel can't be shared between chip families (a
Qualcomm phone and a Tensor Pixel need different drivers), but the hardening is the same.

| Phone family | Starting kernel | Status |
|---|---|---|
| Moto G Stylus 5G 2023 (genevn, Snapdragon 6 Gen 1) | Motorola's 5.10 as LineageOS keeps it, forked as [anti-ghostsec/AnonpheneOS-kernel-sm7435](https://github.com/anti-ghostsec/AnonpheneOS-kernel-sm7435) (branch `anonphene`) | Hardening ported; full build and boot test next |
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

Ported onto Motorola's 5.10 in our fork (each commit credits its author and names its source):

- **GrapheneOS's process restrictions, whole series:** `grapheneos_flags`, blocking dynamic code
  and ptrace per app, `DISABLE_HARDENED_MALLOC`, auditing (11 commits; the ptrace one rewritten
  for 5.10's SELinux API). Apps get the same per-app protection as on a Pixel.
- **linux-hardened's 5.10 series** (anthraxx/linux-hardened, 5.10.275-hardened1): 88 of its
  commits apply as they are, covering most of GrapheneOS's other changes in their 5.10 form:
  brk and argument-block randomization, stack entropy, `__ro_after_init` and read-only sysctl
  tables, `deny_new_usb`, TIOCSTI and perf restrictions, slab page-type checks, alloc_size
  attributes, safer defaults. Two more ported by hand (slub settings read-only, verifying that
  freed pages were wiped).
- **Random kernel stack offset per system call:** upstream 5.13's, backported, on by default.

- **Random slab canaries,** ported by hand to Android's slub code in GrapheneOS's form (checked
  inside the free hook, skipped for KFENCE objects), and the TIOCSTI restriction's missing
  `tty_struct` field.

Not ported: `init_on_free`/`init_on_alloc` for slab caches with constructors and slab
sanitization checks (linux-hardened only, not in GrapheneOS's kernels; they'd need rewriting
around the canary code), writable function pointer detection and `extra_latent_entropy` (GCC
plugins; the kernel is built with Clang). Next: a full build and a boot test.
If a build won't boot, the first suspect is linux-hardened's intra-object `FORTIFY_SOURCE`
check catching a real overflow in a vendor driver.

Already on in Motorola's config: Clang CFI, shadow call stack, BTI and pointer authentication,
`init_on_alloc`, stack protector, hardened usercopy, slab freelist hardening and randomization,
KFENCE, full LTO, BPF JIT always on.

Not in 5.10 and not backported yet: Clang randomized struct layout (5.19; GCC-plugin only
before, and the kernel is built with Clang).

Can't be had on this hardware: memory tagging (the chip's cores lack MTE, though the config
option is on, it does nothing here).

## Signing

`scripts/build-kernel.py` makes a new module signing key for each build and deletes it when
the build ends, so there's no key to keep or leak, and only the modules built with that kernel
load on it. Unsigned modules, including any prebuilt from the stock firmware, won't load: each
has to be built from source.

## Releases

Each release publishes the exact kernel source (the anti-ghostsec fork at a tag), the merged
config and the patch list, as the GPL requires and so anyone can check it.
