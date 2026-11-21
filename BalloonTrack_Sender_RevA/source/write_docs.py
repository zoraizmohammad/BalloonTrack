from pathlib import Path
import json,csv,html,hashlib,shutil,importlib.metadata
R=Path(__file__).resolve().parents[1]
D=R/'docs';D.mkdir(exist_ok=True)
def put(name,body): (D/name).write_text(body.strip()+'\n')
put('MEASUREMENTS.md',r'''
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
''')
put('PRINTING.md',r'''
# Printing and cutting
## Do first
Print T01_holes_and_bearing_coupon and T02_servo_case_coupon at 100% scale. STLs are already positioned in positive coordinates with suggested build orientation. Dimensions are millimetres. Do not apply a global scaling factor to fix one tight hole.

T01 has nine test bores. Viewed with its 145 mm dimension horizontal: first row (Y=17.5 mm after STL normalisation), left to right: 2.9, 3.4, 4.5, 8.0, 8.2 mm. Second row (Y=47.5), left to right: 8.4, 22.0, 22.2, 22.4 mm. Confirm the STL in your slicer. This is a bore coupon, not an interference/strength qualification. T02 tests the case pocket only, not the horn.

## Core parts
Print P01 x2, P02 x2, P04 x1, P05 x2, P06 x2, P07 x1, P08 x1, P09 x1, P10 x1, P12 x1, P13 x1, P14 x1 and P17 x2. That is 13 unique core designs and 18 physical printed pieces when lab metal bearing standoffs and stock feet are used.

P03 x4 is a fallback when suitable 51 mm metal bearing standoffs are unavailable. P11 x4 is a fallback for base feet. The 51 mm height depends on the assumed bearing/horn stack and must be rechecked. P15/P16 are optional control-fixture STUDIES, not a completed firing mechanism. Do not include them in the first loaded build.

L01 and L02 have STL equivalents for inspection, but exceed the assumed 220 x 220 mm build plate. Laser-cut them instead. Do not shrink them to fit a printer.

## Suggested starting slicer settings — not a strength guarantee
Use PETG for functional fit-test adapters after checking your lab's material/printer process; PLA is useful for unloaded coupons. Start with 0.20 mm layers, 5-6 perimeters and 35-45% infill. Increase local solid regions around bearing seats and bolts as the lab recommends. P05's compound socket/bearing carrier and P01's case relief may need supports; inspect every layer preview. The provided orientations are suggestions, not optimized support-free production setups.

Use metal fasteners, washers and nuts. Never rely on printed 25T splines, plastic bearing races, or friction-only snap joints for this load. The model retains real metal horns and bearings. Through-holes are nominal clearances, not tapped plastic threads. Deburr/finish holes to a measured slip fit; do not hammer bearings or smooth shafts into printed parts. Replace any part that shows cracking, delamination, slipping or thermal distortion.

## Laser workflow
The CUT_ONLY SVGs have physical mm units and closed red cut contours. Import at 1:1. No text or decoration is on the cut layer. No kerf compensation has been applied. The matching DXFs are an alternative for the lab operator.

L01 is 520 x 400 mm, with 25 closed contours. L02 is 240 x 264 mm, with 18 closed contours. Nominal stock thickness is 6 mm. Use lab-approved cast acrylic (PMMA) or a reviewed plywood alternative. Use only a material and cutting process approved by the shop; never substitute PVC or unidentified plastic. Acrylic is a prototype plate option, not a structural certification. Use broad washers and avoid overtightening. Clamp the base to the bench.

T03 is a 100 x 40 mm test coupon. Its slots, left to right, are 5.8, 6.0, 6.2 and 6.4 mm; the two small holes are 3.4 and 4.5 mm. Verify overall length is 100 mm before cutting the large plates. Kerf compensation belongs in the operator's workflow. Recheck the horn and bearing stack before cutting L01/L02.
''')
put('ASSEMBLY.md',r'''
# Assembly guide — prototype build sequence
Use the disabled, unloaded blaster for all fitting. This file is an assembly sequence, not authorization to run a live automated demonstration. Keep the stock blaster internals, darts, power configuration and safety devices unchanged.

## 1. Verify the interfaces before full fabrication
Print T01/T02. Confirm the two actual STS3215 cases and real 25T metal horns. Check the chosen turntable bearing: the assembly assumes a 160/100/10 mm ring with usable fixing positions inside the supplied radial slots. The rotor slots span roughly 54-82 mm radius; the lower slots roughly 58-82 mm. A generic lazy-Susan bearing is NOT guaranteed to match. Record both ring hole patterns and thickness, and change the CAD if necessary.

The supplied horn screw locations are intentionally slotted. The default reference uses two opposed yaw holes near 10 mm radius and pitch holes around 15-21 mm radius. These are not measured manufacturer horn patterns. Use a horn whose actual pattern fits, or transfer its verified pattern into the source. Retain the manufacturer's central horn screw. Never print a replacement spline or drive long screws into the servo case.

## 2. Make the fixed base
Cut L01 from approved 6 mm stock. Add four lab feet or P11 at the corner holes, using washers. Secure the base to the bench. Mount the electronics deck P14 on four 6 mm standoffs. Mount P13 at the fixed sensor-pedestal position. Leave wiring routes clear of moving hardware.

## 3. Build the yaw stack
Fit the yaw servo into P01, output centred on the base yaw axis, and retain with P02. The four M4 through-bolts retain the keeper, bracket and base; do not crush the plastic servo shell.

Default stack, measured from base underside: base top 6; servo case top 50; keeper 51-56; metal horn approximately 53-55; 6 mm horn spacers 55-61; printed adapter P04 61-67; rotor L02 67-73. Four 51 mm bearing standoffs run from 6 to 57; the assumed 10 mm bearing runs from 57 to 67.

This stack only works if the actual horn and bearing match the assumed heights. Use metal M3 spacers at the horn, fasten P04 to L02 with four M4 bolts and fasten the rotating bearing ring to L02. Connect the lower ring to the four spacers. Verify that no central fastener rubs the keeper, shaft or fixed structure. Turn the unloaded stage by hand before applying power. If anything binds, change the stack rather than force it.

## 4. Add the pitch supports
Attach two P17 sockets to the rotor lobes with four M4 bolts each. Insert two 20 x 20 mm extrusion uprights, 209 mm cut length in the nominal design. The uprights start at Z=81 and end at 290. Use compatible M4 T-nuts/through-bolts to secure the socket sides; do not rely on press-fit friction.

Install the two P05 heads at the tops. They are the same file, with the right head rotated 180 degrees. Secure each integrated head socket to the extrusion. Place one 608 bearing in each pocket and use P06 plus four M3 through-bolts and nuts per side to retain the outer race. Do not clamp the inner race with the bearing cap. Pitch-axis height is nominally Z=330.

## 5. Assemble the cradle and shaft interfaces
Join P07 and P08 to P09 with four M4 bolts through the floor bosses. The floor uses nuts/through-bolts, not self-tapping threads. Insert an 8 mm smooth stub shaft from each side; these are separate 64 mm shafts, not one shaft passing through the toy. Lightly tighten the M4 pinch feature on each cradle hub after alignment. Fit two 8 mm shaft collars per side adjacent to the bearing inner race. Keep axial endplay low without binding the bearings.

Mount the pitch servo in the other P01/P02 on the left head's backplate, using four 10 mm metal M4 spacers. Attach its actual 25T metal horn. P10 connects that horn to the smooth left stub shaft; use its M3 pinch bolt and the real horn's matched hole pattern. Add thin metal horn spacers if needed to bridge the model's approximately 2 mm gap. Confirm the clamping slit actually contracts on the shaft without bottoming. Failure to grip is a failed fit test, not permission to overtighten.

The two axes are direct-drive in this concept, not reduction geared. Do not silently insert a 3:1 drive and continue assuming 360-degree positional yaw travel.

## 6. Fit the Sender without altering it
Trim firm EVA/rubber packing to support the lower-frame underside. The pictured foam wedge is a cut-to-fit reference, not a precisely reconstructed blaster contour. Use two nonelastic adjustable 20 mm straps through the cradle/floor slots at the nominal X positions 30 and 90 mm. Both straps retain the body without pressing the trigger, rev control, access door or magazine release.

Keep the muzzle and the magazine insertion/removal path open. The battery compartment is serviced by lifting the blaster out of the removable cradle; do not claim in-place battery access through the floor. Check the entire magazine withdrawal path, not just its inserted position. Check that the original controls and safety remain usable.

The fixed pivot is a starting point derived from the envelope, not the loaded centre of mass. Shift the toy within the padded supports only while preserving its clearances, then recheck the whole pitch sweep. If the loaded assembly cannot be balanced near the pivot, revise the cradle/pivot geometry before running it. Geometry clearance is not evidence of adequate motor torque.

## 7. Mount the fixed camera pair
Insert a 92 mm 2020 post into P13; it runs from Z=14 to 106. P12 has an underside socket engaging the same post. Secure the two sockets using their side bolts and suitable extrusion nuts. The camera bridge remains fixed; it does not rotate with the blaster.

Clip the Logitech C270 to the printed fence using its original hinge/clip. Fit the SEN0581 in the loose edge cradle and retain it with a slim strap/elastic without blocking lens, display, buttons or USB. The imported SLDASM was NOT converted; this mount intentionally avoids needing exact C270 screw holes. Verify that the fixed sensor viewpoint can see the full intended target region without the structure or toy blocking it. Calibration is required after final clamping.

## 8. Fit computing and route cables
Use four M2.5 screws to mount the actual Pi 5 on the integral standoffs. Keep its cooler and ports clear. Strap the enclosed BOX-3 and actual serial-bus adapter to P14; their mesh shapes are placement references, not measured housings.

Use the cable map in WIRING.md. Most cables stay fixed. Only the pitch-servo bus uses the bounded yaw service loop. Anchor it with strain relief at both ends. The viewer's full-turn slider does not prove that this loop allows every rotation or repeated turns. Start with a small unloaded sector; set limits from the actual cable clearance. Endless rotation is not implemented and would require an engineered, rated solution.

## 9. Test without darts and without automatic firing
Verify free movement first. Then test at conservative speed, with current limiting, while checking loosening, flex, heating, overshoot and cables. The nominal sampled pitch range -20 to +35 degrees is not automatically a safe operating range. Establish actual software limits during the bench check. Test power interruption and communication loss with the toy disabled.

## 10. Optional stock-control fixtures are a separate development task
P15/P16 provide slotted study parts only. Your two STS3215 servos are already used by yaw and pitch. Separate stock rev and firing controls require two additional positional actuators or another independently validated mechanism. Their force, travel, location, return action, wiring and power-off release have NOT been measured from these photos. No firmware, firing timing or validated control linkage is supplied here. Keep this layer disabled until reviewed and tested unloaded. A physical held authorization input, restricted target area, stock darts and appropriate eyewear remain part of the supervised project plan.
''')
put('WIRING.md',r'''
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
''')
put('RELEASE_CHECKLIST.md',r'''
# Before fabrication and operation
## Confirm before cutting large plates
- [ ] Physical servo variant, case coupon, horn projection and metal horn hole pattern checked.
- [ ] Turntable bearing both ring hole patterns/height measured; default slots and 51 mm risers validated or revised.
- [ ] Printer bed and material confirmed; no accidental inch/mm scaling.
- [ ] Laser coupon measures 100 mm, material thickness/kerf confirmed and lab operator approves stock.
## Confirm before fitting payload
- [ ] 608 pockets, shafts, collars and through-bolts fit without force or rubbing.
- [ ] Rotating ring and motor horn adapter are not constrained by a mismatched stack.
- [ ] Side heads and metal uprights are secure; base clamped to bench.
## Confirm with disabled, unloaded Sender
- [ ] Loaded mass and balance checked using the actual batteries/magazine configuration, then unloaded before motion tests.
- [ ] Straps/foam cannot press controls or obstruct the muzzle.
- [ ] Full magazine insertion/removal path clears; battery service by cradle removal is acceptable.
- [ ] Mechanical pitch/yaw limits and camera sight lines checked by hand.
- [ ] All cables remain slack, restrained and clear over the permitted sector.
## Confirm before integration
- [ ] All power rails and interface pinouts reviewed; 12 V isolated from 5 V electronics.
- [ ] Encoder values are calibrated to the real mechanism; no unreviewed wrap-through-zero jumps.
- [ ] Conservative unloaded movement, power-loss and stale-command tests passed.
- [ ] No claim of firing readiness is made from optional P15/P16 geometry alone.
## Results supplied with this package
Valid CAD solids, watertight STLs, selected nominal interference checks, a sampled payload-to-rotor vertical-clearance check, SVG parse/unit checks and browser rendering tests. Not supplied: finite-element analysis, physical fit/load/thermal tests, full motion collision proof, laser material qualification, a manufacturer native Sender/C270 model, pin-accurate wiring, or a validated trigger mechanism.
''')
put('C270_IMPORT_REPORT.md',r'''
# Logitech native-assembly source report
Input: Logitech c270 Assembly.SLDASM, 458992 bytes. The uploaded file was inspected as a proprietary binary native SolidWorks assembly. This environment did not provide a SolidWorks-compatible translator or a connected CAD service capable of converting it. No exact component geometry was extracted or reconstructed from that file. We have not established whether its parts are embedded or externally referenced.

The viewer therefore uses a labeled C270 housing/clip approximation informed by Logitech's public manual. The mounting design uses the ORIGINAL adjustable clip on a printed fence, so it does not pretend to know native screw centres. The 66.64 mm public depth includes the clip and is not a body-only dimension. Confirm fit and clipping force on the actual camera.

For a later precise replacement, an exported STEP or Parasolid assembly, with all components included, would be a suitable input. The current prototype does not depend on having that conversion.
''')
put('SOURCES.md',r'''
# Sources and provenance
Primary user inputs: image.png (servo drawing), IMG_7142.jpeg through IMG_7150.jpeg (ruler photographs), Logitech c270 Assembly.SLDASM (inspected, not translated).

- Waveshare ST3215 specifications and dimensional references: https://docs.waveshare.com/ST3215_Servo
- Waveshare STEP/2D resources: https://docs.waveshare.com/ST3215_Servo/Resources-And-Documents (official model link offered; native actuator STEP was not imported in this package).
- Hasbro Sender instructions: https://instructions.hasbro.com/en-us/instruction/nerf-pro-sender
- Hasbro Sender PDF: https://assets-us-01.kc-usercontent.com/500e0a65-283d-00ef-33b2-7f1f20488fe2/3f79931f-f0ce-4825-8231-8a170390bd7e/G0355US20_INST_530539_NER_PRO_SENDER_FAR_RC1.pdf
- Raspberry Pi 5 reference drawing: https://pip.raspberrypi.com/documents/RP-008347-DS-1-raspberry-pi-5-mechanical-drawing.pdf
- C270 manual: https://secure.logitech.com/assets/46735/4/hd-webcam-c270.pdf
- SEN0581 physical dimensions and interfaces: https://www.dfrobot.com/product-2741.html
- ESP32-S3-BOX-3 reference: https://docs.espressif.com/projects/esp-board-manager/en/latest/references/boards/esp32_s3_box_3.html

Photo estimates, CAD choices and reference-only envelopes are separately labeled in MEASUREMENTS.md. CAD renders are generated from the actual supplied geometry, not presented as photographs of a working prototype. AI assistance produced the estimates, CAD scripts, viewer and documentation; the team must review, verify and acknowledge assistance according to course policy. No physical tests were conducted by this generation process.
''')
put('REBUILD.md',r'''
# Rebuilding the model
Run from a Python environment with CadQuery, numpy and trimesh installed. See requirements-build.txt for the tested package versions. No online assets are needed for the HTML viewer.

```
python source/build.py
python source/check_assembly.py
python source/export_laser.py
python source/make_viewer.py
```

check_assembly.py imports build.py and therefore regenerates the exports. Optional browser testing requires Playwright plus an available Chromium executable; test_viewer.py currently uses /usr/bin/chromium. The script uses page.set_content and tests the offline HTML directly. A desktop user can instead open the HTML normally in a browser.

parameters.json contains primary dimensions and reference metadata. Some geometry and placements remain explicit in build.py. Changing a metadata field alone does not guarantee dependent geometry updates: inspect the script, regenerate, rerun checks and review the resulting assembly before fabrication. This is a parametric source model, not an automatic general-purpose configurator or fully constrained commercial CAD feature tree.

Individual STEP files preserve CAD solids. STL files have been translated to positive build coordinates and suggested print orientations, so do not align an STL to the assembly by assuming its coordinates match the STEP assembly.

The viewer supports orbit, zoom, pan, yaw/pitch previews, exploded view, component inspection and layer toggles. It includes WebGL rendering and a built-in 2D-canvas 3D-projection fallback for environments without WebGL. No CDN libraries or remote images are required. Viewing controls never connect to hardware.
''')
# Hardware allocation and preliminary lengths. Geometry stack qualification is explicitly required.
rows=[
['STS3215 positional servo',2,'Exact physical variant and metal 25T horns','Axis actuation','Only two axis servos; check variant/voltage'],
['Compatible half-duplex serial bus adapter',1,'ST-series TTL bus adapter','ESP32-to-servo interface','Not PCA9685; actual adapter and GPIOs to verify'],
['Turntable bearing',1,'REFERENCE 160 OD / 100 ID / 10 high mm','Yaw load support','Both mounting rings must match slots; otherwise revise CAD'],
['608 bearing',2,'22 OD x 8 ID x 7 mm','Pitch supports','Verify fit with coupon'],
['Steel smooth stub shaft',2,'8 mm diameter x 64 mm','Separate left/right pitch shafts','No shaft through the blaster'],
['Split shaft collar',4,'8 mm bore; <=15 mm OD; 5 mm width assumed','Axial shaft retention','Larger collars require cap/spacing review'],
['2020 aluminium extrusion',2,'209 mm nominal cut length','Yawing upright supports','Confirm end height from real bearing stack before cutting'],
['2020 aluminium extrusion',1,'92 mm nominal cut length','Fixed camera support','One post with top and bottom sockets'],
['Metal M4 standoff OR P03',4,'51 mm nominal length, 4.5 mm bore or appropriate fixing','Bearing rise above servo','Actual bearing/horn determines height'],
['Metal M4 spacer',4,'10 mm','Pitch clamp to head backplate','Through-bolt compatible'],
['Metal M4 deck standoff',4,'6 mm','Electronics deck','Top/bottom fixing choice may change screw length'],
['Metal M3 horn spacer',2,'6 mm nominal for yaw','Yaw horn to adapter','Actual matched horn pattern; add two more if horn permits'],
['Thin M3 washers/spacers',4,'~2 mm total for pitch horn gap','Pitch horn flange','Measure final stack; do not shim to induce misalignment'],
['M4 socket bolt',4,'M4 x 70 starting length','Yaw servo bracket stack','56 mm stack plus washers/nut; verify screw ends clear'],
['M4 socket bolt',4,'M4 x 80 starting length','Pitch servo bracket/backplate stack','68 mm nominal stack plus washers/nut; check clearance'],
['M4 bolt',8,'M4 x 20','Two tower socket feet to rotor','Broad washers both sides of acrylic'],
['M4 bolt',4,'M4 x 35','Cradle floor to sides','Nuts accessible at inner bosses'],
['M4 bolt',2,'M4 x 45','Cradle shaft pinch bolts','Trim length if needed; avoid over-tightening plastic'],
['M4 bolt',6,'M4 x 12 or 16 to match slot nut','Extrusion side sockets (2 heads, 2 feet, 2 sensor sockets)','Confirm slot nut engagement; do not bottom'],
['M4 bolt',4,'M4 x 20','Yaw adapter to rotor','Actual stack 6+6 plus washers/nut'],
['M4 bolt',4,'M4 x 25','Sensor socket to base','8+6 mm stack plus nut/washer may require25mm'],
['M4 bolt',4,'M4 x 25','Electronics deck/base standoffs','Choose according to threaded or through standoff'],
['M4 bearing fixing set',8,'Supplier-compatible lengths; reserve 4x70 and4x20','Yaw bearing lower/upper rings','Do not force M4 if bearing manufacturer requires another size'],
['M4 foot fixing bolt',4,'M4 x 25','Optional printed feet to base','6+12 mm plus washers/nut'],
['M4 nuts and wide washers',1,'Assortment about50 nuts and100 washers','Structure','Stock allowance rather than exact installed total'],
['M4 2020 T-nuts',6,'Match actual extrusion slot','Socket connections','Extrusion variants differ'],
['M3 bolt',8,'M3 x 25','Pitch bearing caps','Outer race retained; verify nut access'],
['M3 bolt',1,'M3 x 25','P10 shaft pinch','Separate from servo central screw'],
['M3 horn fasteners',1,'Assortment M3x10/12/16/20; matching nuts/washers','Two real metal horns','Do not assume all horns use M3 threaded holes'],
['M2.5 bolt and nut',4,'M2.5 x 16 starting length','Pi board to deck posts','Insulating washers and no contact with components'],
['Stock rubber feet or P11',4,'Suitable lab feet','Base clearance','Base must also be clamped'],
['Nonelastic adjustable straps',2,'20 mm wide, >=600 mm','Sender retention','Place clear of controls/access door'],
['EVA/rubber packing',1,'Trim from actual support profile','Payload seating','Not dimensionally generated from photos'],
['Enclosure/cable straps and ties',1,'Lab assortment','BOX3/adapter/sensor and strain relief','Do not block ports/lens/cooling'],
['Raspberry Pi 5 and cooling',1,'Existing board; model is simplified','Host compute','Actual ports/cooler checked before mounting'],
['ESP32-S3-BOX-3',1,'Existing main unit','Embedded controller','Enclosure in viewer is approximate'],
['Logitech C270',1,'Use original clip','RGB sensing','No native SLDASM translation'],
['DFRobot SEN0581',1,'23.25x40.70x10.50mm supplier envelope','Depth sensing','Two-sensor calibration still required'],
['USB-A to USB-C data cable',2,'One BOX3, one SEN0581','Fixed data links','C270 has its own cable'],
['Reviewed power and protection hardware',1,'Separate Pi supply and servo supply; fuse/current limiting','Power distribution','No 12V onto low-voltage electronics'],
['Lab physical authorize/stop/status controls',1,'Reviewed existing project panel','Supervised operation','Exact pinout and housing not supplied'],
['Optional positional control actuators',2,'NOT selected or included','Stock rev/trigger mechanism study','P15/P16 alone are not a functioning or validated firing assembly']]
with open(D/'HARDWARE_BOM.csv','w',newline='')as f:
 w=csv.writer(f);w.writerow(['Item','Quantity','Specification / candidate length','Purpose','Verification required']);w.writerows(rows)
# Reader-friendly BOM in Markdown.
put('HARDWARE_BOM.md','# Hardware and fasteners\n\nCandidate bolt lengths are starting selections from the nominal CAD stack, not guarantees. Confirm engagement and clearance during dry assembly. Use flat washers and nuts; do not tap the blaster shell.\n\n| Item | Qty | Specification / candidate length | Purpose | Verification |\n|---|---:|---|---|---|\n'+'\n'.join('| '+' | '.join(str(v).replace('|','/')for v in row)+' |'for row in rows))
# Source provenance hashes, without copying all large personal photos into the deliverable.
inputs=[]
for f in [Path('/mnt/data/image.png'),*sorted(Path('/mnt/data').glob('IMG_71*.jpeg')),Path('/mnt/data/Logitech c270 Assembly.SLDASM')]:
 if f.exists():inputs.append({'name':f.name,'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
(D/'input_provenance.json').write_text(json.dumps(inputs,indent=2))
req=[]
for p in('cadquery','numpy','trimesh'):
 req.append(p+'=='+importlib.metadata.version(p))
(R/'requirements-build.txt').write_text('\n'.join(req)+'\n')
# Root readme.
(R/'README.md').write_text('''# BalloonTrack — Sender Rev A fabrication prototype

Open **BalloonTrack_Sender_Assembly_Viewer.html** in a desktop browser. It is self-contained and works offline. Open **Assembly_Guide.html** for the readable build guide.

This package contains actual CAD solids, STL meshes and laser contours generated around your Sender photos and servo drawing. It is a **fit-check prototype**, not a guaranteed-fit, load-validated or safety-certified finished machine. The photo-derived payload is an envelope, not a native product model. Read docs/RELEASE_CHECKLIST.md before printing large parts.

## Folder map
- `stl/` — 17 numbered design files, two coupons and two oversized plate equivalents (21 STL files total). P15/P16 are optional stock-control studies.
- `step/` — individual CAD solids plus the combined reference assembly.
- `laser/` — 1:1 millimetre base/rotor SVG and DXF, plus the small laser coupon.
- `source/` — editable CadQuery source, primary parameters, viewer template and validation scripts.
- `docs/` — measurement provenance, print list, hardware BOM, instructions, wiring map and machine-readable test results.
- `previews/` — rendered screenshots from the actual interactive model.

## Minimum practical build
Use the two acrylic/plywood plates, two stock 2020 uprights, a short sensor post, real bearings/shafts/horns and lab standoffs/feet. With stock standoffs and feet, the core uses 13 unique printed designs (18 printed pieces); four optional printed bearing risers and four feet are supplied as fallbacks. No printed gears or splines are required. Bolts are preferred over load-bearing snap fits.

## The four largest fit gates
1. The chosen yaw bearing and supplied metal servo horns have not been physically measured. Their stack height and hole patterns must match or be revised.
2. Sender dimensions are approximate; foam/straps and the open cradle accommodate error, but mass/balance and complete clearances still need checking.
3. The uploaded C270 SLDASM was inspected but not translated. Use the original clip. The BOX-3 and adapter are strap-mounted layout envelopes.
4. Two axis servos do not also operate both stock controls. Optional P15/P16 are study parts; additional actuators and unloaded release testing are unresolved. No complete firing mechanism is claimed.

The viewer shows yaw -180..180 and pitch -20..35 as geometric previews. This is not unlimited cable rotation or permission to use those limits physically. Wiring is logical routing only, not a pin-accurate electrical design. Keep stock toy internals, darts and power unmodified.
''')
# Remove one-time patch script from distributed sources.
(R/'source/final_patch.py').unlink(missing_ok=True)
print('Documentation written',len(rows),'BOM rows')
