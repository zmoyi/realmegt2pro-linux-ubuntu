# Support matrix

“Recorded” means a result is described in project evidence; it does not guarantee the feature is currently active, reliable, or usable by everyone.

| Subsystem | Evidence-bounded status | Remaining gap |
|---|---|---|
| Ubuntu boot/root | Booted on one RMX3300/R6 setup | No public clean-install procedure or general installer |
| Display | Custom DRM/KMS status UI recorded; 1080×2412, 120 Hz mode | Not a complete desktop; broad stability not established |
| Touch | Synaptics S3908 input recorded | Full gesture and desktop coverage not established |
| GNOME | Experimental mobile session recorded | Reliability, polish and recovery behavior need more validation |
| Wi-Fi | NetworkManager connection and HTTPS tests recorded | Depends on private device-side configuration; GUI network management not established |
| USB/SSH | Management/recovery route recorded | Host/device setup-specific |
| GPU | Temporary Adreno 730/Turnip rendering recorded | Not full-chain acceleration; instability reported |
| Bluetooth | Service/UART and coexistence checks reported | No verified headset/audio use |
| Battery | Battery readings observed through UPower | Charging, capacity accuracy and long-term thermal behavior incomplete |
| Audio | Graph Services/AGM build work recorded | No verified deployment plus speaker/microphone end-to-end tests |
| Sensors | Kernel module and firmware inspection recorded | SLPI offline in handoff; usable sensor data/HAL unproven |
| Camera | Not established | No end-to-end capture evidence |
| Cellular/GNSS/NFC | Not established | No end-to-end functional evidence |
| Suspend/resume/power | Not established | Requires controlled repeated real-device tests |

Do not upgrade a status based solely on compilation, module loading, a device node, or a service showing “active”.
