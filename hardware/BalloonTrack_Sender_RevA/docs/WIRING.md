# Logical wiring and placement map
The colored lines in the 3D viewer are signal/power-route illustrations. They are NOT pin-accurate harness drawings or checks of cable bend radius, current rating, USB power budget, grounding, isolation or rotation capability.

| Link | Proposed connection | Important boundary |
|---|---|---|
| C270 -> Raspberry Pi | Captive USB-A cable to Pi USB-A | Fixed camera mount; keep cable outside moving stage |
| SEN0581 -> Raspberry Pi | USB-A to USB-C DATA cable | This sensor is a USB virtual-serial device, not a second UVC webcam |
| Pi -> ESP32-S3-BOX-3 | USB-A to USB-C data cable | Connect to the main BOX-3 data connector, not the dock power-only input |
| BOX-3 -> bus adapter | UART through a compatible half-duplex TTL servo adapter | Exact exposed GPIOs, voltage compatibility, direction handling and adapter pinout remain unselected |
| Adapter -> yaw servo -> pitch servo | Compatible serial-servo bus harness | Verify ID, polarity and actual connector pinout; cable colors in viewer are conceptual |
| Separate supply -> actuator rail | Rated, fused/current-limited supply for exact servo variant | 12 V is only for the confirmed 12 V STS variant; never feed it to Pi/BOX3 or the previous Miuzei/INJORA servos |
| Separate supply -> Pi | Proper Pi USB-C power arrangement | Account for sensors/BOX3 on USB; never drive servos from Pi USB |
| Stock Sender | Original battery compartment and manufacturer-specified cells | No power upgrade or internal rewiring is included |
| Physical authorize / stop / status | Existing reviewed project controls to ESP32 | Panel, pins, contact logic and tests remain hardware-specific; browser software cannot replace the held input |

The yaw servo remains fixed to the base. Its horn/rotor turn. The pitch motor is attached to the yaw structure. The only displayed moving harness is a slack, anchored service loop to the pitch actuator. Unlimited rotation is NOT implemented. Ordinary USB cables do not pass through the yaw centre in this design.

If the exact BOX-3 expansion arrangement cannot expose the required serial interface while retaining USB data, use a supported adapter/profile and resolve the pin allocation before wiring. The package does not invent an expansion pinout.

Optional stock-control servo connections, power rails and release mechanisms are not shown as a completed circuit. They depend on the two additional actuators selected. Do not assume interrupting control power releases a mechanically held trigger. Perform unloaded release/fault checks before any supervised dart trial.
