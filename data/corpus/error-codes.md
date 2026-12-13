# Error Codes

## Drive and motion faults
- E-101: Drive overcurrent on the joint named in the detail field; clear the obstruction and reset.
- E-102: Drive overtemperature above 75 °C; let the joint cool for 15 minutes before resetting.
- E-103: Position following error beyond 3 degrees; check for a collision and re-run calibration.
- E-104: Encoder communication lost; inspect the joint cable and reseat both connectors.
- E-107: Collision detected by the torque watchdog; inspect the tool and re-run calibration.
- E-112: Payload model rejected because the measured inertia is outside the allowed band; re-run payload calibration.

## Power and battery faults
- E-115: DC bus undervoltage below 42 V; charge the pack before restarting.
- E-116: Charger communication timeout; check the charger cable and retry.
- E-118: Battery pack not paired with this controller; run the pack pairing routine.

## Safety faults
- E-120: Safety stop zone entered; clear the zone and perform a manual restart.
- E-121: Enable switch released during motion; this is logged as an event and not as a fault.
- E-122: Protective zone configuration checksum mismatch; reload the zone file from the last backup.

## Network faults
- E-130: Fieldbus cycle time exceeded 4 ms for more than 10 consecutive cycles.
- E-131: EtherCAT slave not responding; check the cable between the controller and the first slave.
- E-132: Time synchronisation lost; verify that the NTP server is reachable.

## Reading the log
The controller keeps the last 5,000 events in non-volatile memory.
Export the log before clearing it, because clearing is irreversible.
Each entry records a timestamp, a code, the active program line, and the joint temperatures.
