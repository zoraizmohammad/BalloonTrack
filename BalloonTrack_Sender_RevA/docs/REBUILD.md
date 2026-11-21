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
