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
