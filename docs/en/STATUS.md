# Project status

This snapshot summarizes existing local project records. It is not a live device query; historical logs cannot establish what is running on the handset now.

## Demonstrated in records

- Ubuntu 24.04.5 ARM64 booted on one RMX3300 / R6 installation.
- Samsung display at 1080×2412 and 120 Hz mode plus Synaptics S3908 touch drove a custom DRM/KMS status UI. This is not a full desktop.
- An experimental GNOME mobile session and Wi-Fi connection were tested.
- A temporary Adreno 730/Turnip path rendered test content, but the tested path was not full-chain acceleration and showed instability.
- USB SSH served as a management/recovery channel in the documented setup.

## Not established as complete

Reliable full GPU acceleration; speaker playback and microphone capture; sensor data through a working userspace stack; camera; cellular voice/data; GNSS; NFC; suspend/resume; robust charge control; clean-install reproduction; and a general-purpose installer.

The battery being visible through UPower is not proof that charging control, capacity accuracy, thermal management, or long-duration behavior is complete. A loaded kernel module is not proof of a working feature.

## Evidence language

Use these labels in future updates: **offline analysis**, **build-only**, **deployed**, or **live-device verified**. For live tests record model/build, boot ID, exact commands, raw result/exit status, and recovery outcome. Keep failures and limitations visible.
