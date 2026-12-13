# Network Configuration

## Addressing
The controller ships with the static address 192.168.1.50 and a subnet mask of 255.255.255.0.
Set a static address for production cells, because DHCP lease expiry can drop the fieldbus connection.
The controller supports one Ethernet port and one Wi-Fi interface, and the two cannot be bridged.

## Ports
The remote monitoring service uses TCP port 8443.
The teach pendant connects over TCP port 9000.
The fieldbus gateway listens on UDP port 5010.
Block all other inbound ports at the cell firewall.

## Latency and jitter
The fieldbus requires a cycle time of 4 ms or faster.
Network jitter above 1 ms causes missed cycles and eventually error E-130.
Use a managed switch with quality of service enabled and keep the control network separate from the office network.

## Wi-Fi
Wi-Fi is intended for commissioning and diagnostics only.
The Wi-Fi interface supports 5 GHz only and does not support WPA2-TKIP.
Signal strength below minus 67 dBm causes pendant disconnects during manual guidance.

## Security
Change the default administrator password on first boot.
Disable the remote monitoring service if the cell has no internet access.
Remote access requires a VPN tunnel, and direct port forwarding is not supported.
Rotate the API token every 180 days.
