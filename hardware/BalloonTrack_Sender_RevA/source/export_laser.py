from pathlib import Path
import cadquery as cq,json,xml.etree.ElementTree as ET
R=Path(__file__).resolve().parents[1]
results=[]
for name in ('L01_base_520x400_6mm','L02_yaw_rotor_6mm'):
 s=cq.importers.importStep(str(R/'step'/f'{name}.step'))
 top=s.faces('>Z'); bb=s.val().BoundingBox();width=round(bb.xlen,6);height=round(bb.ylen,6)
 paths=[]
 for wire in top.wires().vals():
  points,params=wire.sample(.035)
  pts=[(p.x-bb.xmin,bb.ymax-p.y)for p in points]
  d='M '+' L '.join(f'{x:.4f},{y:.4f}'for x,y in pts)+' Z'
  paths.append(f'<path d="{d}"/>')
 text=f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}mm" height="{height:g}mm" viewBox="0 0 {width:g} {height:g}">
<title>{name} — nominal millimetre centreline contours</title>
<desc>Prototype only. No kerf compensation. Confirm actual bearing and metal horn interfaces before cutting. Material 6 mm lab-approved cast acrylic or plywood. Import at 1:1. All visible strokes are cuts.</desc>
<g fill="none" stroke="#ff0000" stroke-width="0.10" stroke-linejoin="round">{''.join(paths)}</g>
</svg>'''
 f=R/'laser'/f'{name}_CUT_ONLY.svg';f.write_text(text);ET.parse(f)
 cq.exporters.export(top,str(R/'laser'/f'{name}.dxf'),exportType='DXF')
 results.append({'file':f.name,'width_mm':width,'height_mm':height,'closed_contours':len(paths),'sample_chord_tolerance_mm':.035,'svg_parsed':True,'kerf_compensation_mm':0})
# Small independent test coupon. All contours are cuts; no text is sent to the laser.
paths=['M 0 0 H 100 V 40 H 0 Z']
for i,w in enumerate((5.8,6.0,6.2,6.4)):
 x=8+i*20;paths.append(f'M {x} 10 h {w} v 20 h {-w} Z')
for x,r in ((86,1.7),(94,2.25)):
 paths.append(f'M {x-r} 7 a {r} {r} 0 1 0 {2*r} 0 a {r} {r} 0 1 0 {-2*r} 0 Z')
f=R/'laser'/'T03_laser_material_coupon_100x40_CUT_ONLY.svg';f.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="40mm" viewBox="0 0 100 40"><title>100mm test coupon</title><g fill="none" stroke="#ff0000" stroke-width="0.1">'+''.join(f'<path d="{p}"/>'for p in paths)+'</g></svg>')
(R/'docs'/'laser_validation.json').write_text(json.dumps(results,indent=2))
print(results)
