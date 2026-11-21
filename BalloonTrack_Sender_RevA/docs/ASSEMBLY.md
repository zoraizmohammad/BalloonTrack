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
