# Realme GT 2 Pro 原生 Ubuntu

[English README](README.md) · 简体中文

这是面向 **Realme GT 2 Pro（RMX3300，高通 SM8450）** 的原生 Ubuntu 移植文档与部分源码仓库。它**不是完整移植成果、安装器或可直接刷入的镜像**。

> **状态：实验性且未完成。** 现有记录来自特定设备和安装环境，不保证其他手机兼容或安全。

## 现有记录中已验证的内容

- Ubuntu 24.04.5 ARM64 曾在特定 RMX3300/R6 环境启动。
- 三星屏幕 1080×2412（120 Hz 模式）和 Synaptics S3908 触控曾驱动自制 DRM/KMS 状态页。该状态页**不是完整桌面**。
- 曾测试实验性的移动版 GNOME 会话与 Wi-Fi 联网。
- 曾观察到 Adreno 730/Turnip 的临时渲染路径，但并非完整显示链路硬件加速，且出现过不稳定；不能视为可用的正式方案。
- 曾使用 USB SSH 作为管理和恢复通道。

以上是历史记录中的测试结果，不代表手机当前状态。音频播放/麦克风、可用的传感器用户态、相机、蜂窝/GNSS/NFC、休眠唤醒、可靠充电管理及完整 GPU 加速均未证明可用。

## 文档与源码

- [系统架构与从零到一适配路线](docs/zh-CN/ARCHITECTURE.md) · [System architecture](docs/en/ARCHITECTURE.md)
- [构建与打包方法](docs/zh-CN/BUILDING.md) · [Build and packaging](docs/en/BUILDING.md)
- [R6 init 与 boot 构建源码](src/boot/r6/) · [实验性设备树/vendor_boot 工具](src/devicetree/)
- [项目状态](docs/zh-CN/STATUS.md) · [English status](docs/en/STATUS.md)
- [适配历程](docs/zh-CN/HISTORY.md) · [Bring-up history](docs/en/HISTORY.md)
- [功能矩阵](docs/zh-CN/SUPPORT-MATRIX.md) · [Support matrix](docs/en/SUPPORT-MATRIX.md)
- [安全、隐私与许可](docs/zh-CN/SAFETY-LICENSE.md) · [Safety, privacy and licensing](docs/en/SAFETY-LICENSE.md)

R6 脚本仅发布源码，构建需要未包含的设备专用内核/模块/根镜像输入。A15 hybrid DT 脚本是实验性转换工具；目前本地生成器无法逐字节复现归档候选版本。使用前请先阅读构建说明。

## 安全与再分发

不要只根据本文档刷写或重新分区设备。保留与具体设备匹配且已验证的恢复途径。未确认再分发许可前，不要上传私钥、Wi-Fi 配置/密码、含设备标识的原始日志、个人备份、完整 OEM 固件或专有 blob。本仓库 MIT 许可仅适用于项目原创文档与脚本，不授予第三方/OEM 材料的权利。

- [归档 hybrid DTS 源码](src/devicetree/a15-hybrid.dts) · [ML 节点片段](src/devicetree/ml_nodes.inc) · [来源与再分发说明](src/devicetree/NOTICE.md)。这些是保存的实验工件，尚未证明可复现或可直接刷写。
