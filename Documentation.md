# COMPLETE DOCUMENTATION — NusantaraPRJCT Kernel (gs101 / Pixel 6)

> **NUSANTARAPRJCT KERNEL • by JR**
> android14-6.1 kernel for Pixel 6 / 6 Pro (raviole; 6a/bluejay is also supported via AnyKernel3 device-check). Built-in **KernelSU-Next** (`dev`) with **external SUSFS LKM** support, compiled automatically via GitHub Actions.

---

## 0. Credits & Upstream Sources

NusantaraPRJCT is a CI-automated rebrand built on community work. **No core kernel functionality is removed.** Credits:

| Party | Project | Role in NusantaraPRJCT |
|---|---|---|
| **Reinazhard** | `guacamole_sickness` / `scripts` / `AnyKernel3` | Original build script (`scripts/raviole/build.sh`), flash wrapper, and Pixel 6 tuning |
| **simonpunk** | `susfs4ksu` | Root-hiding layer (SUSFS — external LKM) |
| **tiann (Weishu)** | `KernelSU` | Upstream KernelSU project |
| **KernelSU-Next** | `KernelSU-Next` | KernelSU-Next driver fork (`dev` branch) |
| **osm0sis et al.** | AnyKernel3 | Universal flashable zip framework |
| **ravindu644** | `droidspaces-oss` | DroidSpaces kernel config requirements & SYSVIPC kABI reference |
| **AOSP / Google** | Prebuilt Clang | Compiler (`CLANG_SOURCE=aosp`) |
| **jrjmt** | `NusantaraPRJCT` / `linux` / `KernelSU-Next` / `scripts` / `AnyKernel3` | CI automation, `a16`/`dev` maintenance, branding patches (`9004`), and documentation |

License follows upstream (**GPL-2.0**).

## 1. Where NusantaraPRJCT Appears

| Location | Display |
|---|---|
| `uname -r` / `/proc/version` | Contains `-NusantaraPRJCT` |
| `dmesg` at boot | Standard KernelSU-Next log (`9005` skipped pending `KernelSU-Next@dev` alignment) |
| Recovery flash screen | `kernel.string=NusantaraPRJCT Kernel by JR` |
| Zip filename | `NusantaraPRJCT-gs101-ksu-release.zip` |
| Actions artifact name | `nusantaraprjct-gs101-ksu-release-droidspaces` |
| Auto release tag | `nusantaraprjct-gs101-r<N>` |
| Repository / workflow | `jrjmt/NusantaraPRJCT` / `build-nusantaraprjct-droidspaces` |

## 2. Patch Stack (`9001`–`9005`)

| # | Target | Status CI | Purpose |
|---|---|---|---|
| `9001` | `include/linux/sched.h` | **Active** | Moves `sysvsem`/`sysvshm` into `ANDROID_KABI_RESERVE(6..8)` to preserve vendor module ABI |
| `9002` | `raviole_defconfig` | Skipped (archive) | Reference DroidSpaces defconfig patch (superseded by dynamic `configs/droidspaces.requirements`) |
| `9003` | `fs/namespace.c`, `KernelSU/kernel/selinux/selinux.c` | Skipped (archive) | Legacy built-in SUSFS exemption for `u:r:droidspacesd:s0` (not used with LKM) |
| `9004` | `raviole_defconfig` | **Active** | Sets `CONFIG_LOCALVERSION="-NusantaraPRJCT"` |
| `9005` | `KernelSU/kernel/core/init.c` | Skipped (archive) | Optional `dmesg` boot banner rebrand (pending `KernelSU-Next@dev` verification) |

## 3. Known GKI Limits (Not Caused by NusantaraPRJCT)

| Symbol | DroidSpaces Feature | Reason Kept Disabled |
|---|---|---|
| `CONFIG_CFS_BANDWIDTH` | `--cpus` CPU limit | Alters scheduler struct size -> breaks vendor module CRCs (bootloop) |
| `CONFIG_CGROUP_PIDS` | `--pids-limit` | Alters cgroup struct size -> breaks vendor module CRCs (bootloop) |
| `CONFIG_MEMCG` / `MEMCG_SWAP` | Memory limit / `memory.current` | Disabled in stock Pixel 6 `raviole_defconfig` |

Namespaces, IPC, `devtmpfs`, NAT/NAT66, UFW, fail2ban, and tmpfs xattr/ACL are all enabled.

## 4. Flashing & Verification

1. Download `NusantaraPRJCT-gs101-ksu-release.zip` from **Releases** and verify `sha256sum`.
2. Verify branding: `unzip -p NusantaraPRJCT-gs101-ksu-release.zip anykernel.sh | grep kernel.string`
3. Flash via Recovery (TWRP / Lineage Recovery). Device-check allows `oriole`, `raven`, and `bluejay`.
4. After boot, verify kernel identity with `cat /proc/version` (must contain `-NusantaraPRJCT`).