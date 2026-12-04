from pathlib import Path
import importlib.util,json,math
import numpy as np
R=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('model',R/'source/build.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
checks=[]
def get(name):return [x for x in m.INST if name in x['name']]
def overlap(a,b):
 s=a['shape'].val();t=b['shape'].val();bb=s.BoundingBox();bc=t.BoundingBox()
 if any([bb.xmax<=bc.xmin,bc.xmax<=bb.xmin,bb.ymax<=bc.ymin,bc.ymax<=bb.ymin,bb.zmax<=bc.zmin,bc.zmax<=bb.zmin]):return 0
 try:return max(0,s.intersect(t).Volume())
 except Exception:return None
for patternA,patternB in [('Sender','cradle'),('Sender','Pitch support'),('Sender','608'),('servo body clamp','Servo'),('Pitch servo body clamp','Pitch support'),('Pitch servo keeper','Pitch horn'),('Yaw servo keeper','Yaw horn adapter'),('Yaw rotor plate','ESP32'),('Yaw rotor plate','Electronics'),('Yaw rotor plate','Raspberry')]:
 for a in get(patternA):
  for b in get(patternB):
   if a is b:continue
   v=overlap(a,b)
   checks.append({'a':a['name'],'b':b['name'],'overlap_mm3':round(v,3)if v is not None else None})
# Mesh-vertex sweep is only an envelope check, not continuous collision proof.
data=json.loads((R/'source/assembly.json').read_text());payload=[p for p in data['parts']if p['kind']=='payload'];vertices=np.concatenate([np.array(p['vertices'])for p in payload]);pivot=np.array([0,0,330]);a=vertices-pivot
sweep=[]
for deg in range(-20,36):
 t=math.radians(deg);rot=np.array([[math.cos(t),0,-math.sin(t)],[0,1,0],[math.sin(t),0,math.cos(t)]])
 v=a@rot.T+pivot
 sweep.append({'pitch_degrees':deg,'minimum_payload_z_mm':round(float(v[:,2].min()),3),'above_rotor_top_mm':round(float(v[:,2].min()-73),3)})
broad=[]
for i,a in enumerate(m.INST):
 if a['kind'] not in ('printed','laser'):continue
 for j,b in enumerate(m.INST):
  if j<=i or b['kind'] not in ('printed','laser','hardware'):continue
  v=overlap(a,b)
  if v and v>1:broad.append({'a':a['name'],'b':b['name'],'overlap_mm3':round(v,3)})
print('STRUCTURE INTERSECTIONS',broad)
r={'structure_intersections':broad,'scope':'Selected nominal-pose solid intersections and sampled payload-to-horizontal-rotor clearance only. Not a complete interference, structural, cable, safety or physical fit validation.','intersections':checks,'payload_vertical_sweep':sweep,'minimum_clearance_to_rotor_top_mm':min(x['above_rotor_top_mm']for x in sweep),'physical_validation':False}
(R/'docs/clearance_checks.json').write_text(json.dumps(r,indent=2))
print('POSITIVE CHECKS',[x for x in checks if x['overlap_mm3'] and x['overlap_mm3']>1])
print('MIN PAYLOAD ROTOR GAP',r['minimum_clearance_to_rotor_top_mm'])
