# 已记录工程的构建与打包方法

这里区分两条路线：**R6** 是使用 5.10.226 厂商内核构建 Ubuntu 启动/initramfs 的记录；**A15 hybrid DT** 脚本是实验性的主线内核/vendor_boot 路线。两者不是可互换的一套刷机方法。

## R6 boot 镜像构建

源码：[init](../../src/boot/r6/init)、[build.py](../../src/boot/r6/build.py)、[verify.py](../../src/boot/r6/verify.py)、[to-fbl.S](../../src/boot/r6/to-fbl.S)。

该构建脚本只在主机离线运行，不刷写、不改槽位、不访问手机。它会核对本地输入固定哈希；从匹配的模块树生成模块加载列表；检查 init 语法和 BusyBox applet；编译返回 Bootloader 的小工具；打包 newc/LZ4 ramdisk 和 header-v4 boot 镜像；重新读取并校验产物；执行主机端/模拟文件系统测试；最后生成 SHA256SUMS。

### 必须自行提供的本地输入与工具

脚本依赖原工作区布局（ra/r6 及同级的 a12_work、a12_fix2_unpack、init_a12_fix2、noble/noble-r6.simg）。这些内核、BusyBox、模块和 Ubuntu 根镜像**没有上传**。固定哈希会让不匹配的输入直接失败，所以仅 clone 仓库不能开箱构建。历史构建使用 Python 3、dash、qemu-aarch64-static、clang/lld、llvm-objdump、lz4、mkbootimg、cpio 和 sha256sum。

只有在合法取得正确输入并恢复脚本要求目录结构后，才可执行：
```sh
python3 build.py
sha256sum -c SHA256SUMS
```

历史 build2.log 记录了离线检查全部通过，并明确说明该次构建没有使用手机。R6 其他说明另有设备启动/USB SSH 验证；不能把离线构建通过说成真机已验证。init 中的根文件系统 UUID 属于特定安装环境，换根文件系统必须修改并重新测试。

## A15 hybrid 设备树 / vendor_boot 工具

工具：[节点片段生成器](../../src/devicetree/generate_ml_nodes.py)、[混合 DTS 生成器](../../src/devicetree/build_hybrid_dts.py)、[vendor_boot DTB 替换器](../../src/devicetree/replace_vendor_boot_dtb.py)。

流程概览：
1. 从本地合法取得且版本匹配的 SM8450 源码生成节点工具需要的数字 DTS；运行 python3 generate_ml_nodes.py <numeric-sm8450.dts> <ml_nodes.inc>。
2. 从本地匹配 stock DTB 反编译结果生成混合 DTS：GT2_ML_NODES=<ml_nodes.inc> python3 build_hybrid_dts.py <stock-dtb0.dts> <hybrid.dts>。显示子树阶段由 GT2_DISP_STAGE 控制。
3. 用兼容版本 dtc 编译，检查 DTB 结构和哈希。
4. 运行 python3 replace_vendor_boot_dtb.py <stock-vendor_boot.img> <new-dtb0.dtb> <output.img>。脚本校验头部、DTB 表、其余 DTB、vendor ramdisk 和 AVB footer，并保持镜像长度。

**重要限制：** 设备树来源于 OEM 数据；对应 stock DTB/vendor_boot 没有再分发到本仓库。仓库公开的是转换工具，不包含厂商基础载荷。另外，当前本地工具输出无法逐字节复现归档的 hybrid DTS/vendor_boot 候选版本；在找回并验证准确输入和对应生成器版本前，不应称其为该已测试工件的可复现构建。此路线仍为实验性，不能只根据本文刷写产物。
