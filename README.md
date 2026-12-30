# Ubuntu on Realme GT 2 Pro / Realme GT2 Pro 原生 Ubuntu

**English | [简体中文](#简体中文)**

Documentation-first public project for bringing Ubuntu to the **Realme GT 2 Pro (RMX3300, Qualcomm SM8450)**. This repository currently documents progress and evidence; it is **not a complete port, installer, or ready-to-flash image**.

> **Status:** experimental and incomplete. The records describe one device/setup and cannot guarantee compatibility or safety on another handset.

## What has been demonstrated in project records

- Ubuntu 24.04.5 ARM64 booted on a specific RMX3300/R6 setup.
- Samsung display at 1080×2412 (120 Hz mode) and Synaptics S3908 touch used by a custom DRM/KMS status UI. That UI is **not a full desktop**.
- An experimental mobile GNOME session and Wi-Fi networking were tested.
- A temporary Adreno 730/Turnip rendering path was observed, but it was not full display-chain acceleration and showed instability. It is not production-ready.
- USB SSH was used as a management/recovery path.

These are historical recorded results, not a guarantee of the phone's current state. Audio playback/microphone, functional sensor userspace, camera, cellular/GNSS/NFC, suspend/resume, robust charging and complete GPU acceleration are not established as working.

## Documentation

- [Status](docs/en/STATUS.md) · [中文状态](docs/zh-CN/STATUS.md)
- [Bring-up history](docs/en/HISTORY.md) · [适配历程](docs/zh-CN/HISTORY.md)
- [Support matrix](docs/en/SUPPORT-MATRIX.md) · [功能矩阵](docs/zh-CN/SUPPORT-MATRIX.md)
- [Safety, privacy and licensing](docs/en/SAFETY-LICENSE.md) · [安全、隐私与许可](docs/zh-CN/SAFETY-LICENSE.md)

## Safety and redistribution

Do not flash or repartition a device based only on this documentation. Preserve a device-specific known-good recovery path. Do not upload private keys, Wi-Fi profiles/passwords, personal backups, raw logs with identifiers, full OEM firmware, or proprietary blobs unless redistribution rights are confirmed. The repository's MIT license applies only to original project documentation; it does not grant rights to third-party/OEM material.

## 简体中文

这是面向 **Realme GT 2 Pro（RMX3300，高通 SM8450）** 的原生 Ubuntu 移植文档项目。目前公开的是进展与证据说明，**不是完整适配成果、安装器或可直接刷入的镜像**。

> **状态：** 实验性且未完成。记录来自特定设备与安装环境，不保证其他手机兼容或安全。

## 现有记录中已验证的内容

- Ubuntu 24.04.5 ARM64 曾在特定 RMX3300/R6 环境启动。
- 三星屏幕 1080×2412（120 Hz 模式）和 Synaptics S3908 触控曾驱动自制 DRM/KMS 状态页。该状态页**不是完整桌面**。
- 曾测试实验性的移动版 GNOME 会话与 Wi-Fi 联网。
- 曾观察到 Adreno 730/Turnip 的临时渲染路径，但并非完整显示链路硬件加速，且出现过不稳定；不能视为可用的正式方案。
- 曾使用 USB SSH 作为管理和恢复通道。

以上是历史记录中的测试结果，不代表手机当前状态。音频播放/麦克风、可用的传感器用户态、相机、蜂窝/GNSS/NFC、休眠唤醒、可靠充电管理及完整 GPU 加速均未证明可用。

## 文档

- [项目状态](docs/zh-CN/STATUS.md) · [English status](docs/en/STATUS.md)
- [适配历程](docs/zh-CN/HISTORY.md) · [Bring-up history](docs/en/HISTORY.md)
- [功能矩阵](docs/zh-CN/SUPPORT-MATRIX.md) · [Support matrix](docs/en/SUPPORT-MATRIX.md)
- [安全、隐私与许可](docs/zh-CN/SAFETY-LICENSE.md) · [Safety, privacy and licensing](docs/en/SAFETY-LICENSE.md)

## 安全与再分发

不要只根据本文档刷写或重新分区设备。保留与具体设备匹配、已验证的恢复途径。未确认再分发许可前，不要上传私钥、Wi-Fi 配置/密码、含设备标识的原始日志、个人备份、完整 OEM 固件或专有 blob。本仓库的 MIT 许可仅适用于项目原创文档，不授予任何第三方/OEM 材料的权利。
