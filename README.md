# Ubuntu on Realme GT 2 Pro

[简体中文 README](README.zh-CN.md) · English

Documentation and selected source for bringing Ubuntu to the **Realme GT 2 Pro (RMX3300, Qualcomm SM8450)**. This repository is **not a complete port, installer, or ready-to-flash image**.

> **Status: experimental and incomplete.** The records describe one device/setup and cannot guarantee compatibility or safety on another handset.

## What has been demonstrated in project records

- Ubuntu 24.04.5 ARM64 booted on a specific RMX3300/R6 setup.
- Samsung display at 1080×2412 (120 Hz mode) and Synaptics S3908 touch used by a custom DRM/KMS status UI. That UI is **not a full desktop**.
- An experimental mobile GNOME session and Wi-Fi networking were tested.
- A temporary Adreno 730/Turnip rendering path was observed, but it was not full display-chain acceleration and showed instability. It is not production-ready.
- USB SSH was used as a management/recovery path.

These are historical recorded results, not a guarantee of the phone's current state. Audio playback/microphone, functional sensor userspace, camera, cellular/GNSS/NFC, suspend/resume, robust charging and complete GPU acceleration are not established as working.

## Documentation and source

- [System architecture and bring-up path](docs/en/ARCHITECTURE.md) · [系统架构与适配路线](docs/zh-CN/ARCHITECTURE.md)
- [Build and packaging methods](docs/en/BUILDING.md) · [构建与打包方法](docs/zh-CN/BUILDING.md)
- [R6 init and boot builder source](src/boot/r6/) · [Experimental DT/vendor_boot tooling](src/devicetree/)
- [Status](docs/en/STATUS.md) · [中文状态](docs/zh-CN/STATUS.md)
- [Bring-up history](docs/en/HISTORY.md) · [适配历程](docs/zh-CN/HISTORY.md)
- [Support matrix](docs/en/SUPPORT-MATRIX.md) · [功能矩阵](docs/zh-CN/SUPPORT-MATRIX.md)
- [Safety, privacy and licensing](docs/en/SAFETY-LICENSE.md) · [安全、隐私与许可](docs/zh-CN/SAFETY-LICENSE.md)

The R6 scripts are source-only and require device-specific kernel/module/root inputs that are not included. The A15 hybrid DT scripts are experimental transformation tools; the current local generator does not reproduce the archived candidate byte-for-byte. See the build notes before attempting either track.

## Safety and redistribution

Do not flash or repartition a device based only on this documentation. Preserve a device-specific known-good recovery path. Do not upload private keys, Wi-Fi profiles/passwords, personal backups, raw logs with identifiers, full OEM firmware, or proprietary blobs unless redistribution rights are confirmed. The repository's MIT license applies only to original project documentation and scripts; it does not grant rights to third-party/OEM material.

- [Archived hybrid DTS source](src/devicetree/a15-hybrid.dts) · [ML node fragment](src/devicetree/ml_nodes.inc) · [provenance and redistribution notice](src/devicetree/NOTICE.md). These are saved experimental artifacts, not proven reproducible or ready-to-flash outputs.
