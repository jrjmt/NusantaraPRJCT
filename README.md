<div align="center">

# ⚡ NusantaraPRJCT Kernel — gs101 (`android14-6.1`)

[![Build NusantaraPRJCT](https://github.com/jrjmt/NusantaraPRJCT/actions/workflows/build-kernel-a16.yml/badge.svg)](https://github.com/jrjmt/NusantaraPRJCT/actions/workflows/build-kernel-a16.yml)
[![Latest Release](https://img.shields.io/github/v/release/jrjmt/NusantaraPRJCT?label=Latest%20Release&color=00b4d8)](https://github.com/jrjmt/NusantaraPRJCT/releases/latest)
![Kernel Base](https://img.shields.io/badge/Linux-6.1%20(android14--6.1)-blue?logo=linux)
![Device](https://img.shields.io/badge/Device-Pixel%206%20%2F%206%20Pro%20%2F%206a-success?logo=google)
![Root](https://img.shields.io/badge/Root-KernelSU--Next%20(%40dev)-blueviolet?logo=android)
![SUSFS](https://img.shields.io/badge/SUSFS-External%20LKM-purple)
![Compiler](https://img.shields.io/badge/Compiler-AOSP%20Clang-orange?logo=llvm)

**Custom `android14-6.1` kernel for Google Pixel 6 (`oriole`), Pixel 6 Pro (`raven`), and Pixel 6a (`bluejay`) — built automatically via GitHub Actions from `jrjmt/linux@a16` with KernelSU-Next (`dev`), external SUSFS LKM support, and kABI-safe DroidSpaces.**

[📥 **Download Latest Release**](https://github.com/jrjmt/NusantaraPRJCT/releases/latest) · [⚙️ **CI Workflow**](https://github.com/jrjmt/NusantaraPRJCT/actions/workflows/build-kernel-a16.yml) · [📖 **Full Documentation**](Documentation.md) · [🔧 **CI Guide**](Readme-CI.md)

</div>

> [!NOTE]
> **SUSFS uses the external LKM approach.** Built-in `CONFIG_KSU_SUSFS` is intentionally not enabled in this kernel. Legacy built-in SUSFS patches (`9003`, `9005`) are archived and skipped in CI.

---

## ✨ Key Features

### 🔥 Core, Root, & Toolchain
- **Base Tree:** `jrjmt/linux` branch **`a16`** (`android14-6.1` for Tensor `gs101`).
- **KernelSU-Next (`dev`):** Integrated from `jrjmt/KernelSU-Next@dev` with external **SUSFS LKM** compatibility.
- **Compiler:** Prebuilt **AOSP Clang** (`CLANG_SOURCE=aosp`) with `RELEASE=1` build flags.
- **Kernel Identity:** `LOCALVERSION` set to `-NusantaraPRJCT` (`uname -r` / `/proc/version`) and recovery banner **`NusantaraPRJCT Kernel by JR`**.

### 🌐 Networking, Memory, & Battery
- **TCP BBR + FQ + CAKE:** `CONFIG_TCP_CONG_BBR=y`, `CONFIG_DEFAULT_TCP_CONG="bbr"`, `CONFIG_DEFAULT_NET_SCH="fq"`, and `CONFIG_NET_SCH_CAKE=y` for lower latency and bufferbloat.
- **MGLRU & RCU Lazy:** Multi-Gen LRU enabled by default (`CONFIG_LRU_GEN_ENABLED=y`), RCU Lazy active for lower idle drain (`# CONFIG_RCU_LAZY_DEFAULT_OFF is not set`), and **`CONFIG_HZ_250=y`**.
- **Storage & Extra Networking:** `CONFIG_MPTCP=y` and native **Paragon NTFS3** (`CONFIG_NTFS3_FS=y`, `CONFIG_NTFS3_LZX_XPRESS=y`).
- **USB LAN & Gamepad:** Built-in Realtek `RTL8152` / ASIX `AX88179` Ethernet drivers and Xbox Force Feedback (`CONFIG_JOYSTICK_XPAD_FF=y`).

### 📦 DroidSpaces & kABI Safety
- **kABI-Safe SYSVIPC (`patch 9001`):** Moves `sysvsem`/`sysvshm` into `ANDROID_KABI_RESERVE(6..8)` on `task_struct` to preserve vendor module offsets.
- **Auto-Synced Requirements:** 20 GKI container symbols automatically synced daily from `ravindu644/droidspaces-oss` (`configs/droidspaces.requirements`).
- **Vendor Module Protection:** `CONFIG_CFS_BANDWIDTH` and `CONFIG_CGROUP_PIDS` remain disabled to prevent prebuilt vendor module CRC mismatches (bootloop).

---

## 📱 Supported Devices

| Device | Codename | SoC | Status |
| :--- | :--- | :--- | :--- |
| **Pixel 6** | `oriole` | Tensor (`gs101`) | ✅ Supported |
| **Pixel 6 Pro** | `raven` | Tensor (`gs101`) | ✅ Supported |
| **Pixel 6a** | `bluejay` | Tensor (`gs101`) | ✅ Supported |

AnyKernel3 enforces `do.devicecheck=1`, `do.modules=0`, and `flash_generic dtbo` so vendor modules are never overwritten and unsupported devices are rejected.

---

## 📦 Flashing Instructions

> [!IMPORTANT]
> Always back up your stock `boot`, `vendor_boot`, and `dtbo` images before flashing any custom kernel.

1. Download the latest **`NusantaraPRJCT-gs101-ksu-release.zip`** from [**Releases**](https://github.com/jrjmt/NusantaraPRJCT/releases/latest).
2. Verify the SHA-256 checksum against `checksums.txt`.
3. Flash the `.zip` via Custom Recovery (TWRP / Lineage Recovery) or a kernel flasher app.
4. Reboot and confirm the kernel version with `cat /proc/version` (must contain **`-NusantaraPRJCT`**).

---

## 🙏 Credits & Acknowledgments

- **Reinazhard** (`scripts` / `AnyKernel3`) — Original build script and Pixel 6 tuning
- **tiann (Weishu)** & **KernelSU-Next** — KernelSU & KernelSU-Next (`dev`)
- **simonpunk** (`susfs4ksu`) — SUSFS root-hiding layer (LKM)
- **osm0sis et al.** — AnyKernel3 flashable zip framework
- **ravindu644** (`droidspaces-oss`) — DroidSpaces kernel requirements & SYSVIPC kABI reference
- **AOSP / Google** — Prebuilt Clang toolchain

For technical CI workflow details, see [`Readme-CI.md`](Readme-CI.md). For full patch and kABI notes, see [`Documentation.md`](Documentation.md).