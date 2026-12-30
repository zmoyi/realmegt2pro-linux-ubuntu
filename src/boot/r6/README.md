# R6 boot/init source

Files here preserve the locally recorded R6 init and host-side boot-image builder, plus their offline test helper and assembly source. These are source files only; no boot image, kernel, vendor module tree, BusyBox or Ubuntu root image is distributed.

The build script is tied to a specific local directory layout and SHA256-pinned inputs. See the English and Chinese build instructions at docs/en/BUILDING.md and docs/zh-CN/BUILDING.md before attempting reproduction. The init includes a filesystem UUID for the documented test setup. This code does not modify the device tree; the recorded R6 path retained the vendor kernel/device setup.
