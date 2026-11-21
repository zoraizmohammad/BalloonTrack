# BalloonTrack — Sender Rev A fabrication prototype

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
