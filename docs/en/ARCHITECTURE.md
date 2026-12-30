# System architecture and the zero-to-one bring-up path

This guide explains the target stack and the work needed to turn the current experimental setup into a reproducible port. It separates architecture from proof: a listed component is not necessarily working on-device. This is not a flashing guide.

## 1. System map

```text
Realme GT 2 Pro hardware (SM8450, panel, touch, PMIC, radios, sensors, cameras)
  → Qualcomm/realme boot chain
  → matched boot + vendor_boot + DTB/DTBO + kernel modules
  → Linux kernel drivers + firmware interfaces
  → initramfs locates and mounts Ubuntu ARM64 root
  → Ubuntu + systemd + device services/policies
  → input/network/audio/power/graphics userspace
  → compositor + shell + apps
  → screen, touch, sound, radios, and user-visible behavior
```

A function works end-to-end only when board wiring is described correctly, the kernel binds a compatible driver, firmware loads, userspace has the right interface/configuration, and a real user workflow passes. “Module loaded” or “package installed” is not end-to-end proof.

## 2. Boot and OS foundation

### Device-specific boot artifacts
Local records describe one RMX3300/R6 setup with Ubuntu 24.04.5 ARM64, a 5.10.226 vendor kernel, slot B and a root filesystem UUID. These are historical setup identifiers, not a universal recipe. The exact boot image format and pairing must be checked for each device build.

- **Bootloader and slots:** establish what is actually selected; retain a known-good path and verify slot state before changes.
- **boot/vendor_boot:** carry kernel and early/vendor boot content according to the phone’s image format.
- **DTB/DTBO:** describe addresses, buses, interrupts, clocks, regulators, GPIOs, panel and touch. A valid DTB does not prove a successful device probe.
- **Kernel/modules:** must match ABI, config, symbol versions, dependency order and DT compatible strings.
- **Root handoff:** initramfs must locate the intended Ubuntu root, mount it, hand off /dev, /proc, /sys and /run, then start Ubuntu init/systemd.

A repeatable boot gate includes exact artifact hashes, kernel/root identity, boot ID, mounts, systemd health, a cold-boot test and a separately verified recovery path (USB SSH in the recorded setup). Ubuntu userspace alone does not supply device-specific drivers or OEM firmware. Old deployment scripts may be bound to a prior device state; they are not generic installers.

## 3. Hardware enablement as a vertical slice

For every device, trace:

```text
physical part → board wiring + DT → kernel driver → firmware/kernel interface
             → userspace library/service/policy → real app test → recovery test
```

### Display and touch
The R6 report records a custom DRM/KMS status UI using the vendor kernel’s panel/touch path: 1080×2412, 120 Hz mode, Synaptics S3908 touch. This UI is **not GNOME or a full desktop**. Panel timing, scanout, brightness, touch axes/orientation, keys and virtual keyboard each need their own checks.

The experimental desktop adds a display bridge/compositor and GNOME. Historical R91/R92 notes show that a running shell does not guarantee a correct mode handoff or stable surface lifecycle. A rendered window does not prove the whole chain is GPU-accelerated.

### GPU
Target chain: KGSL/Adreno kernel support + matching firmware + Mesa/Turnip/Vulkan or OpenGL + compositor integration + correct buffer/surface synchronization. R92 recorded temporary Turnip/Zink rendering, not full-chain acceleration; surface-loss/display-session instability was also reported. GPU remains experimental.

### Wi-Fi and Bluetooth
Wi-Fi needs matching WCN firmware, driver/module, wlan interface, regulatory handling, NetworkManager/wpa_supplicant and a protected profile. R90 records network and HTTPS tests using a private phone-side profile; credentials are excluded. GUI profile management and repeatable cold boot need separate validation.

Bluetooth additionally needs controller transport/UART, firmware/config, rfkill and BlueZ. Service start/coexistence does not prove pairing, audio, calls or stable reconnect.

### Audio
The end-to-end path includes DSP/ADSP state and firmware, sound-card/machine config, codecs/amplifiers, the supported audio stack (records mention AudioReach/Graph Services/AGM), routing/calibration, permissions and apps. Cross-compilation is not deployment proof; playback and microphone capture are not established.

### Power and remaining peripherals
- **Battery/charging:** telemetry, charge control, thermal limits, suspend/resume and safe charging are separate acceptance items.
- **Sensors:** driver/transport, SLPI firmware/remoteproc and a userspace sensor service/HAL are needed. Handoff notes say SLPI was offline; usable sensor data is unproven.
- **Camera:** sensor/actuator/flash, CSI/ISP pipeline, userspace components and an actual capture test.
- **Cellular/GNSS/NFC:** radio firmware, board interfaces, services, permissions and RF behavior need independent validation. Complete functionality is not established.

## 4. Desktop composition

```text
DRM/KMS + input
  → display bridge / compositor (experimental layered setup in records)
  → GNOME Shell + Wayland/Xwayland
  → mobile-friendly shell, input method, settings and applications
```

A process being active is not enough. The desktop gate should cover portrait mode, touch, keyboard/input method, launching/switching/closing apps, network controls, supported lock/unlock, session transitions and return to a known-good UI. Existing records do not prove all of these.

## 5. Engineering phases from zero to one

0. **Inventory and baseline:** exact model/revision, bootloader/slot, kernel, root, artifact hashes, boot ID, thermals, visible behavior and recovery channel. No writes until recovery is verified.
1. **Reproducible boot:** pair boot/vendor_boot/DTB/modules, deterministic root discovery, collect logs, prove repeated cold boot and recovery. Publish redistributable inputs and pinned versions only.
2. **Board/core devices:** UFS/root, USB/SSH, clocks/regulators, GPIO/pinctrl, interrupts and PMIC. Record probe and actual operation; DT compilation is not hardware success.
3. **Interactive display/input:** KMS output, timing, brightness, touch mapping, keys and virtual keyboard. Test cold boot and service/compositor restart; keep status UI and full desktop as separate milestones.
4. **Complete desktop:** define mobile UX, compositor/display handoff, rotation, input method, app lifecycle and rollback. Establish software-rendered stability before GPU work; add diagnostics and fallback.
5. **Connectivity/peripherals:** Wi-Fi, Bluetooth, audio, battery/charge, sensors, camera, cellular/GNSS/NFC one by one. For each: firmware provenance/licensing, kernel+userspace integration and real workflow test. Then test coexistence and suspend/resume.
6. **Reliability/release:** repeat cold boots, long sessions, thermal/charge, update/recovery and safe failure tests. Publish source patches, reproducible build steps, evidence, limitations and per-component licensing.

## 6. Evidence and completion gates

Each test should state device/build, boot/session ID, SHA-256, exact command/input, raw output/exit code, observation duration, rollback and classification: **offline analysis**, **build-only**, **deployed**, or **live-device verified**. Redact SSIDs, addresses, serials, keys and private paths.

“Complete adaptation” means every promised subsystem passes an end-to-end test on the named configuration, normal lifecycle transitions work, and build/recovery are reproducible. The current project has not met this bar.

## 7. Source basis
This overview is based on local Stage 3 planning, R6 display/touch, R90 Wi-Fi, R91 GNOME, R92 display/GPU and kernel-audit notes. Raw private logs and OEM payloads are not copied into this public repository. See the [status](STATUS.md), [history](HISTORY.md) and [support matrix](SUPPORT-MATRIX.md).
