# Firmware Updates

## Before you start
Firmware updates take 12 to 18 minutes and the controller must stay powered throughout.
Connect the controller to the update server over Ethernet, because the update cannot run over Wi-Fi.
Export the current program set and the safety configuration before starting, since a failed update can erase both.
Confirm that the pack is above 60 percent charge before starting an update.

## Update procedure
Download the update package from the service portal and verify its SHA-256 checksum against the published value.
Copy the package to the root of a FAT32 USB stick and insert it into the controller front port.
Select Service, then Firmware, then Install from USB, and confirm the target version.
The controller reboots twice during the install and shows a progress bar on the pendant.
Do not remove the USB stick until the pendant shows the new version number on the home screen.

## Rollback
The controller keeps one previous firmware image for rollback.
Rollback is available for 30 days after an update and is blocked once a newer safety configuration has been loaded.
A rollback also reverts the safety configuration to the version bundled with that image.

## Version rules
The controller refuses a package signed for a different arm model.
Downgrading more than two minor versions in one step is not supported, so step down one minor version at a time.
Firmware 4.2 and later requires the pendant to be on 2.6 or later.
Check the release notes for changes to error code behaviour before updating a production cell.

## If the update fails
A failed update leaves the controller in recovery mode with the pendant showing a red banner.
Re-run the install from the same USB stick once, because repeated failures usually indicate a corrupt package.
If recovery mode persists, contact support with the log export and the package checksum.
