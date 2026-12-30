# Device-tree and vendor_boot tooling

These scripts are published as transformation tooling. They require matching stock-derived DT text/vendor_boot supplied locally and an appropriate SM8450 source input. No OEM DTB, vendor_boot image, kernel, firmware or generated full DTS is included.

The hybrid DT output is a separate experimental mainline-kernel track, not the R6 Ubuntu boot configuration. The current local generator and saved candidate do not reproduce byte-for-byte; see docs/en/BUILDING.md. Do not treat the scripts as a validated release build or flash output without recovering and checking the exact inputs/revision.
