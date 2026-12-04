# Hardware and fasteners

Candidate bolt lengths are starting selections from the nominal CAD stack, not guarantees. Confirm engagement and clearance during dry assembly. Use flat washers and nuts; do not tap the blaster shell.

| Item | Qty | Specification / candidate length | Purpose | Verification |
|---|---:|---|---|---|
| STS3215 positional servo | 2 | Exact physical variant and metal 25T horns | Axis actuation | Only two axis servos; check variant/voltage |
| Compatible half-duplex serial bus adapter | 1 | ST-series TTL bus adapter | ESP32-to-servo interface | Not PCA9685; actual adapter and GPIOs to verify |
| Turntable bearing | 1 | REFERENCE 160 OD / 100 ID / 10 high mm | Yaw load support | Both mounting rings must match slots; otherwise revise CAD |
| 608 bearing | 2 | 22 OD x 8 ID x 7 mm | Pitch supports | Verify fit with coupon |
| Steel smooth stub shaft | 2 | 8 mm diameter x 64 mm | Separate left/right pitch shafts | No shaft through the blaster |
| Split shaft collar | 4 | 8 mm bore; <=15 mm OD; 5 mm width assumed | Axial shaft retention | Larger collars require cap/spacing review |
| 2020 aluminium extrusion | 2 | 209 mm nominal cut length | Yawing upright supports | Confirm end height from real bearing stack before cutting |
| 2020 aluminium extrusion | 1 | 92 mm nominal cut length | Fixed camera support | One post with top and bottom sockets |
| Metal M4 standoff OR P03 | 4 | 51 mm nominal length, 4.5 mm bore or appropriate fixing | Bearing rise above servo | Actual bearing/horn determines height |
| Metal M4 spacer | 4 | 10 mm | Pitch clamp to head backplate | Through-bolt compatible |
| Metal M4 deck standoff | 4 | 6 mm | Electronics deck | Top/bottom fixing choice may change screw length |
| Metal M3 horn spacer | 2 | 6 mm nominal for yaw | Yaw horn to adapter | Actual matched horn pattern; add two more if horn permits |
| Thin M3 washers/spacers | 4 | ~2 mm total for pitch horn gap | Pitch horn flange | Measure final stack; do not shim to induce misalignment |
| M4 socket bolt | 4 | M4 x 70 starting length | Yaw servo bracket stack | 56 mm stack plus washers/nut; verify screw ends clear |
| M4 socket bolt | 4 | M4 x 80 starting length | Pitch servo bracket/backplate stack | 68 mm nominal stack plus washers/nut; check clearance |
| M4 bolt | 8 | M4 x 20 | Two tower socket feet to rotor | Broad washers both sides of acrylic |
| M4 bolt | 4 | M4 x 35 | Cradle floor to sides | Nuts accessible at inner bosses |
| M4 bolt | 2 | M4 x 45 | Cradle shaft pinch bolts | Trim length if needed; avoid over-tightening plastic |
| M4 bolt | 6 | M4 x 12 or 16 to match slot nut | Extrusion side sockets (2 heads, 2 feet, 2 sensor sockets) | Confirm slot nut engagement; do not bottom |
| M4 bolt | 4 | M4 x 20 | Yaw adapter to rotor | Actual stack 6+6 plus washers/nut |
| M4 bolt | 4 | M4 x 25 | Sensor socket to base | 8+6 mm stack plus nut/washer may require25mm |
| M4 bolt | 4 | M4 x 25 | Electronics deck/base standoffs | Choose according to threaded or through standoff |
| M4 bearing fixing set | 8 | Supplier-compatible lengths; reserve 4x70 and4x20 | Yaw bearing lower/upper rings | Do not force M4 if bearing manufacturer requires another size |
| M4 foot fixing bolt | 4 | M4 x 25 | Optional printed feet to base | 6+12 mm plus washers/nut |
| M4 nuts and wide washers | 1 | Assortment about50 nuts and100 washers | Structure | Stock allowance rather than exact installed total |
| M4 2020 T-nuts | 6 | Match actual extrusion slot | Socket connections | Extrusion variants differ |
| M3 bolt | 8 | M3 x 25 | Pitch bearing caps | Outer race retained; verify nut access |
| M3 bolt | 1 | M3 x 25 | P10 shaft pinch | Separate from servo central screw |
| M3 horn fasteners | 1 | Assortment M3x10/12/16/20; matching nuts/washers | Two real metal horns | Do not assume all horns use M3 threaded holes |
| M2.5 bolt and nut | 4 | M2.5 x 16 starting length | Pi board to deck posts | Insulating washers and no contact with components |
| Stock rubber feet or P11 | 4 | Suitable lab feet | Base clearance | Base must also be clamped |
| Nonelastic adjustable straps | 2 | 20 mm wide, >=600 mm | Sender retention | Place clear of controls/access door |
| EVA/rubber packing | 1 | Trim from actual support profile | Payload seating | Not dimensionally generated from photos |
| Enclosure/cable straps and ties | 1 | Lab assortment | BOX3/adapter/sensor and strain relief | Do not block ports/lens/cooling |
| Raspberry Pi 5 and cooling | 1 | Existing board; model is simplified | Host compute | Actual ports/cooler checked before mounting |
| ESP32-S3-BOX-3 | 1 | Existing main unit | Embedded controller | Enclosure in viewer is approximate |
| Logitech C270 | 1 | Use original clip | RGB sensing | No native SLDASM translation |
| DFRobot SEN0581 | 1 | 23.25x40.70x10.50mm supplier envelope | Depth sensing | Two-sensor calibration still required |
| USB-A to USB-C data cable | 2 | One BOX3, one SEN0581 | Fixed data links | C270 has its own cable |
| Reviewed power and protection hardware | 1 | Separate Pi supply and servo supply; fuse/current limiting | Power distribution | No 12V onto low-voltage electronics |
| Lab physical authorize/stop/status controls | 1 | Reviewed existing project panel | Supervised operation | Exact pinout and housing not supplied |
| Optional positional control actuators | 2 | NOT selected or included | Stock rev/trigger mechanism study | P15/P16 alone are not a functioning or validated firing assembly |
