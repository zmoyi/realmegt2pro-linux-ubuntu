# Build and package the documented work

This page separates two different tracks. **R6** is the recorded Ubuntu boot/initramfs build using the vendor 5.10.226 kernel. The **A15 hybrid DT** scripts are an experimental mainline-kernel/vendor_boot track. They are not one interchangeable boot recipe.

## R6 boot image build

Source files: [init](../../src/boot/r6/init), [build.py](../../src/boot/r6/build.py), [verify.py](../../src/boot/r6/verify.py), and [to-fbl.S](../../src/boot/r6/to-fbl.S).

The builder is host-side/offline. It does not flash, change slots, or access a phone. It verifies pinned local input hashes, builds module load lists from a matching extracted module tree, checks init syntax and BusyBox applets, builds the tiny bootloader-return helper, assembles a newc/LZ4 ramdisk, packages header-v4 boot images, re-reads and checks generated images, runs host-side/mock tests, and writes SHA256SUMS.

### Required local inputs and tools

The script expects the original local layout (ra/r6, sibling a12_work, a12_fix2_unpack, init_a12_fix2, and noble/noble-r6.simg). Those kernel, BusyBox, module and Ubuntu root-image payloads are **not included**. Their pinned hashes intentionally make mismatched inputs fail. A clone alone is therefore not a turnkey build environment. Tools used by the recorded run include Python 3, dash, qemu-aarch64-static, clang/lld, llvm-objdump, lz4, mkbootimg, cpio and sha256sum.

Run only after sourcing the correct, legally distributable inputs and recreating the expected directory layout:
```sh
python3 build.py
sha256sum -c SHA256SUMS
```

The historical build2.log reports all offline checks passed and explicitly says no phone was used by that build. Separate R6 notes record a device boot/USB SSH verification. Do not conflate offline build verification with live-device validation. The init contains a root-filesystem UUID for that specific setup; change and retest it for another filesystem.

## A15 hybrid device-tree / vendor_boot tooling

Tools: [node-fragment generator](../../src/devicetree/generate_ml_nodes.py), [hybrid DTS generator](../../src/devicetree/build_hybrid_dts.py), [vendor_boot DTB replacer](../../src/devicetree/replace_vendor_boot_dtb.py).

The pipeline is conceptually:
1. From matching, locally obtained and licensed SM8450 source, produce the numeric DTS input required by the node generator; run python3 generate_ml_nodes.py <numeric-sm8450.dts> <ml_nodes.inc>.
2. From a matching, locally obtained stock DTB decompilation, run GT2_ML_NODES=<ml_nodes.inc> python3 build_hybrid_dts.py <stock-dtb0.dts> <hybrid.dts>. The display injection stage is controlled by GT2_DISP_STAGE.
3. Compile the DTS with a compatible dtc; inspect the DTB and hashes.
4. Run python3 replace_vendor_boot_dtb.py <stock-vendor_boot.img> <new-dtb0.dtb> <output.img>. The script verifies the header, DTB table, preserved other DTBs, vendor ramdisk and AVB footer, and preserves image size.

**Important limitation:** the source tree is OEM-derived and the required stock DTB/vendor_boot are not redistributed here. This repository provides transformation tools, not the vendor base payload. Also, current local tool output does not byte-reproduce the archived hybrid DTS/vendor_boot candidate; this tooling must not be presented as a reproducible build of that tested artifact until the exact source inputs and matching generator revision are recovered and verified. Treat this track as experimental; do not flash output based only on this page.


### Archived device-tree artifacts (not a reproducible release)

The repository now also includes the saved [hybrid DTS](../../src/devicetree/a15-hybrid.dts) and [ML node fragment](../../src/devicetree/ml_nodes.inc). These are archived engineering artifacts, distinct from generated output. The saved DTS is 670,338 bytes; output from the currently published generator was 648,889 bytes and did not match it. A vendor_boot image produced from the saved DTB also did not match the historically validated candidate. Therefore this source is **not established as reproducible, validated for flashing, or safe to deploy**. Do not flash it based on this repository. See the [provenance/redistribution notice](../../src/devicetree/NOTICE.md); OEM-derived content is not automatically covered by the repository MIT license.
