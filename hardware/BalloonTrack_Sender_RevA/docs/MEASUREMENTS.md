# Measurement basis and design allowances
All CAD and laser dimensions are millimetres. This is Rev A: an adjustable fit-check prototype, not a measured replica or approved construction drawing.

## Measurements estimated from the user's photographs
| Feature | Estimate | Working allowance | Image basis | Use in design |
|---|---:|---:|---|---|
| Overall length including the pictured removable rear stock | 310 mm | +/-10 mm | IMG_7146.jpeg, IMG_7142.jpeg and other side views with the 12-inch ruler | Payload envelope and end clearances |
| Height with magazine inserted | 280 mm | +/-15 mm | Side views IMG_7142.jpeg, IMG_7144.jpeg and IMG_7148.jpeg | Height of pitch supports and magazine keep-out |
| Body/handle height excluding the protruding magazine | 220 mm | +/-15 mm | Side views and lower-frame ruler | Cradle floor and foam packing |
| Front-face width at the photographed ruler | 44 mm | +/-5 mm | IMG_7149.jpeg, checked against IMG_7150.jpeg | Use 48 mm visual body envelope; use padded wide cradle, not conformal fit |

These are manual visual estimates, not photogrammetric reconstruction, calibrated measurements, or statistical confidence intervals. The ruler and shell are at different heights; perspective and changing reference planes matter. No millimetre-accurate shell screw centres or clamp contours can be recovered reliably from these photographs. Side-view geometry is a simplified silhouette with explicit clearance margins. The widest body and accessories may exceed the width measured at the front face.

The muzzle is at the grip/trigger end. The opposite orange open-loop part is the removable rear stock. The stock remains in the model to match the supplied photos. Verify the sense of pitch and yaw physically before enabling motion.

## Directly provided servo drawing
The supplied image.png gives a 45.23 x 24.73 x 35 mm nominal case envelope, a 12.5 mm output-axis offset from the end, a 25T output and approximately 3.4 mm top projection. The bracket uses a 0.35 mm-per-side case clearance and a separate keeper. It does NOT use an invented M3 body-mount pattern. It does NOT replace case screws. The bottom-axis projection has a relief hole.

The provided listing drawing does not establish the exact electrical variant or supplied horn. Verify the label and voltage on the physical unit. 30 kgf cm is a stall-torque label, not continuous rated working torque.

## Manufacturer reference dimensions
- Raspberry Pi 5 reference drawing: 85 x 56 mm board, 58 x 49 mm mounting grid. Use M2.5 fasteners and check the actual cooler/port clearance. Manufacturer states its drawing is approximate reference data, not production data.
- SEN0581: 23.25 x 40.70 x 10.50 mm supplier dimensions. The sensor tray is oversized and edge-retained; its real connector and controls still require a fit check.
- C270 manual: 72.91 mm width, 31.91 mm height and 66.64 mm depth INCLUDING the clip. The viewer uses simplified separate housing/clip shapes, not that exact complete volume or native CAD.
- ESP32-S3-BOX-3: a 92 x 62 x 38 mm DISPLAY PLACEHOLDER is used; not a measured enclosure/dock model. It is strap-mounted rather than attached through invented shell holes.

## Design decisions, not measured product dimensions
- Base 520 x 400 x 6 mm; yaw rotor 240 x 264 x 6 mm including tower lobes.
- Pitch pivot 330 mm above base underside; uprights 209 mm long, section 20 x 20 mm.
- Cradle inner side gap 84 mm. 48 mm is a visual body estimate, NOT a maximum certified width.
- Bearing reference: yaw 160 mm OD / 100 mm ID / 10 mm height; pitch two 608 bearings 22 x 8 x 7 mm.
- Smooth pitch stub shafts: two 8 mm diameter x 64 mm; two separate shafts do not pass through the blaster.
- Viewing pitch limits -20 to +35 degrees. These are preview/sample-check limits, not approved physical limits.

## Unresolved physical inputs
Loaded mass and balance; maximum body width at support points; stock-control force/travel and release behaviour; actual metal horn holes; turntable ring mounting patterns and thickness; sensor USB clearances; actual BOX-3 enclosure; printer tolerances and laser kerf. The design cannot honestly guarantee these from the photos. Print coupons and verify the listed interfaces before making the large parts.
