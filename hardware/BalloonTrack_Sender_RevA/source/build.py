"""BalloonTrack Sender Rev A. Units are millimetres.
Photo-derived envelopes are not metrology. See docs/MEASUREMENTS.md.
Generate fit-check prototypes; this is not a certified or physically validated assembly.
"""
from pathlib import Path
import json, math, csv
import cadquery as cq
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
P = json.loads((ROOT/'source/parameters.json').read_text())
for d in ('stl','step','laser','docs','previews'):
    (ROOT/d).mkdir(exist_ok=True)
PARTS = {}; INST = []; WIRES=[]; WARN=[]
PITCH_LIFT = P['pitch_axis_z'] - 300.0
COL={'print':'#128c93','print2':'#206e83','acrylic':'#abc4d0','metal':'#aab4bf','servo':'#293743','orange':'#f45d20','white':'#e8ecef','black':'#343d44','pcb':'#216754','pad':'#717879'}

def box(x,y,z,at=(0,0,0)):
    return cq.Workplane('XY').box(x,y,z).translate(at)
def cyl(r,h,at=(0,0,0)):
    return cq.Workplane('XY').circle(r).extrude(h).translate(at)
def ring(ro,ri,h,at=(0,0,0)):
    return cq.Workplane('XY').circle(ro).circle(ri).extrude(h).translate(at)
def hole_z(s,x,y,d,z0=-100,h=600):
    return s.cut(cyl(d/2,h,(x,y,z0)))
def hole_y(s,x,z,d,y0=-200,length=400):
    tool=cyl(d/2,length).rotate((0,0,0),(1,0,0),-90).translate((x,y0,z))
    return s.cut(tool)
def hole_x(s,y,z,d,x0=-200,length=400):
    tool=cyl(d/2,length).rotate((0,0,0),(0,1,0),90).translate((x0,y,z))
    return s.cut(tool)
def slot_z(s,x,y,length,width,angle=0,z0=-100,h=600):
    t=cq.Workplane('XY').slot2D(length,width,angle).extrude(h).translate((x,y,z0))
    return s.cut(t)
def rr(x,y,z,r=3):
    return cq.Workplane('XY').rect(x,y).extrude(z).edges('|Z').fillet(r)
def poly_xz(points,width):
    # XZ plane extrudes along negative Y; translate to centre on Y=0.
    return cq.Workplane('XZ').polyline(points).close().extrude(width).translate((0,width/2,0))
def orient(s,rot=None,at=(0,0,0)):
    if rot:
        for axis,angle in rot:
            s=s.rotate((0,0,0),axis,angle)
    return s.translate(at)
def record(key,shape,qty=1,material='PETG',notes='',print_rot=None):
    shape=shape.combine().clean()
    PARTS[key]={'shape':shape,'qty':qty,'material':material,'notes':notes,'print_rot':print_rot or []}
    return shape

def add(name,shape,color='print',group='fixed',kind='printed',key=None,explode=(0,0,0),detail=''):
    if group == 'pitch': shape = shape.translate((0,0,PITCH_LIFT))
    INST.append({'name':name,'shape':shape,'color':COL.get(color,color),'group':group,'kind':kind,'part':key,'explode':explode,'detail':detail})

def pose(key,at=(0,0,0),rot=None):
    return orient(PARTS[key]['shape'],rot,at)

# 01 + 02 Standard-size body clamp. No printed 25T splines or self-tapping case holes.
L,W,H=P['servo_length'],P['servo_width'],P['servo_body_height']
cl=P['servo_case_clearance']; ox=L/2-P['servo_shaft_offset_from_end']
a=rr(76,58,6)
a=a.union(rr(L+8,W+8,H+3).translate((0,0,6)))
a=a.cut(box(L+2*cl,W+2*cl,H+8,(0,0,6+3+(H+8)/2)))
a=hole_z(a,ox,0,8,z0=-1,h=16)  # Back-axis projection relief; verify on actual servo.
# Open cable relief at rear; inset floor remains.
a=a.cut(box(9,16,16,(-L/2-2,0,20)))
for x in (-31,31):
    for y in (-20,20): a=hole_z(a,x,y,4.5)
# Separate screw columns take keeper load, not the servo case screws.
for x in (-31,31):
    for y in (-20,20):
        a=a.union(cyl(6,39,(x,y,6)))
        a=hole_z(a,x,y,4.5)
a=record('P01_servo_body_clamp',a,2,notes='Fit coupon first. Four M4 through-bolts retain the keeper and mount. Body pocket allows 0.35 mm per side. Do not overtighten onto case.')
b=rr(76,58,5)
for x in (-31,31):
    for y in (-20,20): b=hole_z(b,x,y,4.5)
b=hole_z(b,ox,0,50)
b=record('P02_servo_keeper',b,2,notes='Clearance around supplied metal output horn; confirm horn and case projection.')

# 03 bearing stand-off. Four repeats are intentional for laser-cut base clearance.
r=ring(9,2.25,P['bearing_riser_height'])
record('P03_yaw_bearing_riser',r,4,notes='Height is bearing-stack dependent; use measured bearing thickness and supplied horn. Default 51 mm; 6 mm horn spacing and 10 mm bearing stack assumed.')

# 04 universal horn-to-rotor plate. Metal horn remains mandatory.
a=ring(46,4.5,6)
for ang in (0,90,180,270):
    ar=math.radians(ang)
    a=slot_z(a,12.8*math.cos(ar),12.8*math.sin(ar),16,3.4,ang)
for x in (-25,25):
    for y in (-25,25): a=hole_z(a,x,y,4.5)
record('P04_yaw_horn_adapter',a,1,notes='Slotted prototype requires matching 25T metal horn. Use >=2 opposed bolts; transfer actual pattern if not aligned. Never print a spline.')

# 05 tower head. The same part is rotated 180 degrees for the other side.
# Axis local at x=0,y=46.3,z=40; tower centred x=0,y=0 and stops at z=0.
a=rr(102,112,8).translate((0,-3,0))
# Integrated downward extrusion socket. Side bolt fixes into the extrusion slot nut.
a=a.union(box(36,36,30,(0,0,-15)))
a=a.cut(box(20.6,20.6,34,(0,0,-17)))
a=hole_x(a,0,-18,4.5)
# Plate slots retained for supplementary brackets; not end-face extrusion mounting.
for x in (-12,12): a=slot_z(a,x,0,20,4.5,90)
# Broad gusseted neck to inward bearing boss.
a=a.union(box(42,15,62,(0,42.5,31)))
a=a.union(poly_xz([(-38,0),(38,0),(21,30),(-21,30)],10).translate((0,35,0)))
# Clearance around the outboard coupling; leave the bearing boss/seat intact.
a=hole_y(a,0,40,40,y0=15,length=20)
# back plate for optional servo clamp
back=box(102,8,78,(0,-55,39))
for x in (-31-ox,31-ox):
    for z in (20,60): back=hole_y(back,x,z,4.5)
a=a.union(back)
# bearing centre, hole axis Y; pocket opens inward (positive Y)
a=hole_y(a,0,40,16,y0=34,length=24)
t=cyl(11.1,7.2).rotate((0,0,0),(1,0,0),-90).translate((0,42.8,40))
a=a.cut(t)
# counterbore toward inner face; leave 2mm retaining shoulder on outer face
a=a.cut(cyl(11.1,8).rotate((0,0,0),(1,0,0),-90).translate((0,42.8,40)))
for x in (-16,16):
    for z in (28,52): a=hole_y(a,x,z,3.4,y0=32,length=28)
record('P05_tower_head',a,2,notes='For 2020 uprights with verified M4 T-nuts. 608 bearing pocket 22.2 mm. Same part on both sides. Socket/retainer coupon required.')
# bearing retaining plate in XZ, normal Y
cap=box(42,3,44,(0,0,0));cap=hole_y(cap,0,0,16)
for x in(-16,16):
    for z in(-12,12):cap=hole_y(cap,x,z,3.4)
record('P06_bearing_retainer',cap,2,print_rot=[((1,0,0),90)],notes='Four M3 bolts retain outer race only. Clearance bore must not rub rotating 8mm shaft/collar.')

# 07 cradle side frame (two handed members supplied).
# Build in XZ and extrude symmetrically in Y.
outline=[(-70,-160),(130,-160),(130,20),(115,35),(-55,35),(-70,20)]
a=poly_xz(outline,8)
a=a.cut(box(150,40,115,(30,0,-87.5)))
# Lightweight rounded upper window away from pitch-hub load path.
a=a.cut(box(55,40,16,(85,0,13)))
# Shaft hub projects inward, plus radial clamp slit.
a=a.union(box(34,20,34,(0,6,0)))
a=hole_y(a,0,0,8.2)
a=a.cut(box(23,32,1.2,(12,6,0)))
a=hole_z(a,12,6,4.5,z0=-25,h=50)
# Floor fasteners
for x in (0,70): a=hole_y(a,x,-148,4.5)
# Strap slots: 20 mm straps pass through side frames and over body.
for x in (30,90):
    a=a.cut(box(24,40,5,(x,0,24)))
# Adjustment fixture mounting slots at nose end.
for z in (-15,-45,-75):
    a=a.cut(cq.Workplane('XZ').slot2D(30,4.5,0).extrude(40).translate((110,20,z)))
record('P07_cradle_side_left',a,1,print_rot=[((1,0,0),90)],notes='Inward hub and open-bottom geometry; 8 mm shaft clamping bolt M4. Straps and foam establish fit, not shell screws.')
ar=a.mirror('XZ',union=False)
record('P08_cradle_side_right',ar,1,print_rot=[((1,0,0),90)],notes='Mirror of left side. Do not force fit 8mm shaft; ream to measured slip fit.')
# 09 flat floor with lateral threaded-nut-access bosses.
a=rr(130,84,8).translate((45,0,-160))
for x in (0,70):
    for y in(-34,34):
        a=a.union(box(20,16,16,(x,y,-148)))
        a=hole_y(a,x,-148,4.5)
for x in(30,90):
    for y in(-38,38):a=slot_z(a,x,y,24,5,0,z0=-180,h=60)
record('P09_cradle_floor',a,1,notes='130 x 84 mm floor; cut EVA packing to support battery-frame underside. Stock battery removal requires lifting blaster out of cradle.')

# 10 Shaft coupling. Uses real metal horn and smooth steel 8mm stub shaft.
a=ring(25,4.1,5)
a=a.union(ring(12,4.1,19,(0,0,5)))
a=a.cut(box(28,1.2,20,(14,0,17)))
# bosses either side of slit, transverse M3 pinch bolt
for y in(-6,6):a=a.union(box(10,9,12,(10,y,18)))
a=hole_y(a,10,18,3.4)
for angle in(45,135,225,315):
    arad=math.radians(angle)
    a=slot_z(a,18*math.cos(arad),18*math.sin(arad),10,3.4,angle)
record('P10_pitch_horn_shaft_coupler',a,1,notes='8mm smooth shaft split clamp and slotted 25T METAL horn flange. Horn fastener pattern remains a mandatory fit check. M3x25 pinch bolt.')

# 11 Base/equipment standoff feet; 4 repeats. Optional if clamp directly to bench spacers.
a=rr(26,26,12);a=hole_z(a,0,0,4.5)
record('P11_base_foot',a,4,notes='Rubber pad underneath; clamp base to bench. Not a substitute for table clamps.')

# 12 sensor bridge with original C270 clip fence and loose SEN0581 pouch.
a=rr(150,70,6)
for x in(-60,60):
    for y in(-24,24):a=hole_z(a,x,y,4.5)
a=a.union(box(78,5,38,(-30,0,25)))
# Camera clip shelf at top of fence; original clip does the clamping.
# Depth sensor shallow tray: nominal body 23.25x40.7; retained by non-occluding edge strap.
tray=box(32,8,49,(52,0,30)).cut(box(24.5,12,42,(52,2,31)))
tray=tray.union(box(32,12,5,(52,1,7.5)))
a=a.union(tray)
for z in(15,45): a=a.cut(box(38,3,4,(52,-2,z)))
# Integrated underside socket engages the fixed 2020 post.
a=a.union(box(32,32,20,(0,0,-10)))
a=a.cut(box(20.6,20.6,22,(0,0,-11)))
a=hole_x(a,0,-10,4.5)
record('P12_fixed_sensor_bridge',a,1,notes='Clip C270 to fence using its stock hinge. SEN0581 tray is an edge cradle; retain without blocking lens, LCD or USB. Field-align only after both fixtures are tight.')
# 13 sensor pedestal uses stock 2020 (no huge printed tower).
a=rr(100,70,8)
for x in(-35,35):
    for y in(-24,24):a=hole_z(a,x,y,4.5)
a=a.union(box(32,32,32,(0,0,24)))
a=a.cut(box(20.6,20.6,35,(0,0,25.5)))
a=hole_x(a,0,22,4.5)
record('P13_sensor_post_socket',a,1,notes='Accepts 2020 post. M4 through-bolt/slot-nut fixation; do not rely on a friction snap.')

# 14 unified electronics plate 200x150, Pi standoffs and strap slots for BOX-3.
a=rr(200,150,5)
for x in(-86,86):
    for y in(-60,60):a=hole_z(a,x,y,4.5)
# Pi actual 58x49 mm hole rectangle, model located left of plate.
pi_holes=[(-86,-57),(-28,-57),(-86,-8),(-28,-8)]
for x,y in pi_holes:
    a=a.union(cyl(4.5,6,(x,y,5)));a=hole_z(a,x,y,2.9)
# Existing enclosed BOX-3 mounted by removable bands, not invented screw holes.
for x in(26,82):
    for y in(-52,40):a=slot_z(a,x,y,18,4.5,0)
# Extra adapter strap slots
for x in(-75,-35):
    for y in(24,54):a=slot_z(a,x,y,18,4.5,0)
record('P14_electronics_deck',a,1,notes='Pi uses M2.5, not M3. BOX-3 and bus adapter mount with straps. Actual BOX-3 dock and adapter envelope must be checked.')

# 15 optional stock-control carriage. Universal slotted external support, no force / throw implied.
a=rr(68,48,6)
for y in(-16,16):a=slot_z(a,0,y,46,4.5,0)
a=a.union(box(68,6,44,(0,21,28)))
for x in(-22,22):a=a.cut(cq.Workplane('XZ').slot2D(28,4.5,90).extrude(20).translate((x,31,28)))
record('P15_optional_control_carriage',a,2,notes='Unloaded fit-check fixture only. Requires TWO additional positional actuators and verified release/return geometry. Not an approved firing linkage.')
# 16 adjustable contact finger flat print; attaches to supplied metal horn, not printed spline.
a=rr(68,15,5,3).translate((20,0,0));a=slot_z(a,9,0,35,3.4)
a=a.union(cyl(6,11,(48,0,5)))
record('P16_optional_padded_finger',a,2,notes='Add soft cap. Verify throw, force and spring-return on physical controls unloaded. This part does not establish single-shot/fail-safe operation.')

# 17 universal foot brackets for 2020 towers; bolts and slot nuts, no threads cut in printed part.
a=rr(66,48,8)
for x in(-24,24):
    for y in(-16,16):a=hole_z(a,x,y,4.5)
a=a.union(box(32,32,32,(0,0,24)))
a=a.cut(box(20.6,20.6,40,(0,0,28)))
a=hole_x(a,0,24,4.5)
record('P17_tower_socket',a,2,notes='For 2020 vertical supports, use M4 compatible T-nuts/through-bolt. Clamp to laser rotor with four M4 bolts per socket.')

# Fit coupon covers clearances to test before large parts.
a=rr(145,65,5)
for i,d in enumerate((2.9,3.4,4.5,8.0,8.2,8.4,22.0,22.2,22.4)):
    x=-60+(i%5)*28;y=-15+(i//5)*30
    a=hole_z(a,x,y,d)
# actual case footprint, open ring as a separate coupon to avoid huge bed use.
record('T01_holes_and_bearing_coupon',a,1,notes='Hole order in docs/PRINTING.md. No automatic shrink scaling.')
a=rr(L+8,W+8,8).cut(box(L+2*cl,W+2*cl,20,(0,0,5)))
record('T02_servo_case_coupon',a,1,notes='Test on your physical STS3215 before printing P01 and P02.')

# Laser-cut base and rotor. Use nominal centreline cuts with kerf compensation set by operator.
base=rr(P['base_x'],P['base_y'],6,12)
# Universal radial bearing-support slots
for angle in(0,90,180,270):
    q=math.radians(angle);base=slot_z(base,70*math.cos(q),70*math.sin(q),28,4.5,angle)
# servo mount pattern offset to align shaft with yaw axis.
for x in(-31-ox,31-ox):
    for y in(-20,20):base=hole_z(base,x,y,4.5)
for x in(-220,220):
    for y in(-180,180):base=hole_z(base,x,y,4.5)
# electronics deck at (-150,85) and sensor pedestal at (180,95)
for x in(-86,86):
    for y in(-60,60):base=hole_z(base,x-150,y+85,4.5)
for x in(-35,35):
    for y in(-24,24):base=hole_z(base,x+180,y+95,4.5)
# hold-down table clamp slots
for x in(-205,205):
    for y in(-155,155):base=slot_z(base,x,y,28,6.5,0)
record('L01_base_520x400_6mm',base,1,'6 mm cast PMMA or plywood',notes='Laser-cut or CNC. Clamp to bench. 6mm acrylic needs review for load/stability. Do not laser-cut PVC or unknown plastic.')
rotor=cyl(120,6)
for angle in(45,135,225,315):
    q=math.radians(angle);rotor=slot_z(rotor,68*math.cos(q),68*math.sin(q),32,4.5,angle)
for x in(-25,25):
    for y in(-25,25):rotor=hole_z(rotor,x,y,4.5)
rotor=hole_z(rotor,0,0,12)
for yy in(-105,105):
    for x in(-24,24):
        for y in(-16,16):rotor=hole_z(rotor,x,yy+y,4.5)
# tower footprint extends outside circular rotor: integrated lobes
for yy in(-105,105):
    lobe=rr(76,54,6,5).translate((0,yy,0));rotor=rotor.union(lobe)
for yy in(-105,105):
    for x in(-24,24):
        for y in(-16,16):rotor=hole_z(rotor,x,yy+y,4.5)
record('L02_yaw_rotor_6mm',rotor,1,'6 mm cast PMMA or plywood',notes='240mm disc with 76x54mm tower lobes. Overall Y 264mm. Required bearing and horn stack fit check before cutting.')

# Assembly instances -----------------------------------------------------------------
add('Acrylic base',base,'acrylic',kind='laser',key='L01_base_520x400_6mm',explode=(0,0,-20))
for x in(-220,220):
    for y in(-180,180):add('Base foot',pose('P11_base_foot',(x,y,-12)),'print',key='P11_base_foot',explode=(0,0,-35))
add('Yaw servo body clamp',pose('P01_servo_body_clamp',(-ox,0,6)),'print',key='P01_servo_body_clamp')
add('Yaw servo keeper',pose('P02_servo_keeper',(-ox,0,51)),'print2',key='P02_servo_keeper',explode=(0,0,15))
for angle in(0,90,180,270):
    t=math.radians(angle);add('Bearing support spacer',pose('P03_yaw_bearing_riser',(72*math.cos(t),72*math.sin(t),6)),'print',key='P03_yaw_bearing_riser')
# stock reference bearing and servo envelopes (no fit claim)
add('Yaw turntable bearing REFERENCE',ring(80,50,10,(0,0,57)),'metal',kind='reference',detail='160/100/10 envelope only; verify actual bearing bolt pattern and thickness')
add('Yaw horn adapter',pose('P04_yaw_horn_adapter',(0,0,61)),'print2',group='yaw',key='P04_yaw_horn_adapter')
add('Yaw rotor plate',pose('L02_yaw_rotor_6mm',(0,0,67)),'acrylic',group='yaw',kind='laser',key='L02_yaw_rotor_6mm',explode=(0,0,35))

# Servo envelope with shaft centred at x=0. Position always specified at shaft/case-top.
def servo_shape():
    s=box(L,W,H,(-ox,0,-H/2))
    s=s.union(cyl(2.95,3.4,(0,0,0)))
    s=s.union(cyl(3,1.4,(0,0,-H-1.4)))
    return s
add('Yaw STS3215 12V reference envelope',servo_shape().translate((0,0,50)),'servo',kind='reference')
add('Yaw supplied METAL 25T horn',ring(16,1.6,2,(0,0,53)),'metal',group='yaw',kind='hardware',detail='Verify actual horn; CAD ring is envelope only')

for xx in (-10,10):
    add('Yaw 6mm metal horn spacer',ring(3.5,1.7,6,(xx,0,55)),'metal',group='yaw',kind='hardware',detail='Reference hole location only; match supplied metal horn before cutting')

for side in(-1,1):
    yy=side*105
    add('Tower socket',pose('P17_tower_socket',(0,yy,73)),'print2',group='yaw',key='P17_tower_socket')
    # Open 2020 square extrusion proxy, exact slot cross section intentionally not claimed
    ext=box(20,20,209,(0,yy,185.5)).cut(box(12,12,213,(0,yy,185.5)))
    add('2020 upright 209mm',ext,'metal',group='yaw',kind='hardware',detail='Lab supplied 2020, verify end height/slot nuts; 209mm cut length')
    head=pose('P05_tower_head',(0,yy,290), None if side==-1 else [((0,0,1),180)])
    add('Pitch support and bearing carrier',head,'print',group='yaw',key='P05_tower_head',explode=(0,side*25,15))
    # CAD head bearing centre at y=-60 / +60
    bearing=ring(11,4,7).rotate((0,0,0),(1,0,0),-90).translate((0,side*58.7-3.5,330))
    add('608 bearing',bearing,'metal',group='yaw',kind='hardware')
    cap=pose('P06_bearing_retainer',(0,side*53.5,330))
    add('608 retainer',cap,'print2',group='yaw',key='P06_bearing_retainer')
    shaft=cyl(4,64).rotate((0,0,0),(1,0,0),-90).translate((0, -94 if side==-1 else 30,300))
    add('8mm smooth pitch stub shaft',shaft,'metal',group='pitch',kind='hardware',detail='Separate stub shafts; no shaft through blaster')
    # collars adjacent to bearing inner races
    for d in(52.5,65):
        col=ring(7.5,4.05,5).rotate((0,0,0),(1,0,0),-90).translate((0,side*d-2.5,300))
        add('8mm shaft collar',col,'metal',group='pitch',kind='hardware')

# Pitch motor points inward +Y; axis top at y=-102.
pservo=servo_shape().rotate((0,0,0),(1,0,0),-90).translate((0,-102,330))
add('Pitch STS3215 12V reference envelope',pservo,'servo',group='yaw',kind='reference')
add('Pitch servo body clamp',pose('P01_servo_body_clamp',(-ox,-146,330),[((1,0,0),-90)]),'print',group='yaw',key='P01_servo_body_clamp')
add('Pitch servo keeper',pose('P02_servo_keeper',(-ox,-101,330),[((1,0,0),-90)]),'print2',group='yaw',key='P02_servo_keeper')
add('Pitch metal 25T horn',ring(22,1.6,2).rotate((0,0,0),(1,0,0),-90).translate((0,-99,300)),'metal',group='pitch',kind='hardware',detail='Reference metal horn; match actual pattern')
add('Pitch horn to shaft coupling',pose('P10_pitch_horn_shaft_coupler',(0,-95,300),[((1,0,0),-90)]),'print2',group='pitch',key='P10_pitch_horn_shaft_coupler')
add('Left cradle frame',pose('P07_cradle_side_left',(0,-46,300)),'print',group='pitch',key='P07_cradle_side_left',explode=(0,-30,40))
add('Right cradle frame',pose('P08_cradle_side_right',(0,46,300)),'print',group='pitch',key='P08_cradle_side_right',explode=(0,30,40))
add('Cradle floor',pose('P09_cradle_floor',(0,0,300)),'print2',group='pitch',key='P09_cradle_floor',explode=(0,0,-30))
foam=poly_xz([(-20,-150),(110,-150),(110,-143),(-20,-105)],50).translate((0,0,300))
add('Trim-to-fit EVA packing',foam,'pad',group='pitch',kind='reference',detail='Trim foam to actual underside; no photo-derived conformal fit is claimed')

# Metal spacers keep the servo-clamp foot clear of the tower backplate.
for xx in (-31-ox,31-ox):
    for zz in (310,350):
        ss=ring(4.5,2.25,10).rotate((0,0,0),(1,0,0),-90).translate((xx,-156,zz))
        add('Pitch clamp 10mm M4 spacer',ss,'metal',group='yaw',kind='hardware')

# Photo-derived simplified Sender silhouette, not printable product reproduction.
def sender_poly(raw,width):
    return poly_xz([(155-s,70-v) for s,v in raw],width).translate((0,0,300))
body=[(0,25),(8,12),(75,8),(170,0),(193,10),(210,17),(275,21),(285,30),(285,123),(203,123),(195,85),(90,82),(73,91),(20,85),(0,78)]
add('Sender upper body PHOTO ESTIMATE',sender_poly(body,48),'white',group='pitch',kind='payload',detail='310 x 280 x 48mm design envelope; photo estimates, not OEM CAD')
loop=[(37,90),(80,80),(184,82),(196,97),(198,178),(82,220),(45,140)]
handle=sender_poly(loop,44)
window=sender_poly([(93,111),(170,107),(176,155),(105,184)],70)
handle=handle.cut(window)
add('Sender handle and battery frame PHOTO ESTIMATE',handle,'orange',group='pitch',kind='payload')
grip=sender_poly([(33,89),(73,91),(98,190),(78,201),(44,137)],45)
add('Sender grip envelope',grip,'black',group='pitch',kind='payload')
stock=sender_poly([(277,22),(310,30),(309,115),(278,125)],46)
stock=stock.cut(sender_poly([(288,67),(300,48),(301,94),(288,106)],65))
add('Sender removable stock shown in photos',stock,'orange',group='pitch',kind='payload',detail='Stock retained in envelope; remove normally only if desired and remeasure balance')
mag=sender_poly([(202,123),(243,123),(264,274),(226,280)],24)
add('Sender magazine PHOTO ESTIMATE',mag,'#d77b28',group='pitch',kind='payload',detail='Keep downward withdrawal corridor clear; no printed copy supplied')
add('Front cap envelope',sender_poly([(0,25),(12,21),(12,83),(0,78)],49),'orange',group='pitch',kind='payload')
# apparent muzzle hole and controls are visual only
muzzle=ring(10,7,4).rotate((0,0,0),(0,1,0),90).translate((154,0,342))
add('Stock muzzle location reference',muzzle,'orange',group='pitch',kind='payload')
add('Stock firing control location APPROXIMATE',box(12,16,18,(121,0,270)),'orange',group='pitch',kind='payload')
add('Stock rev control location APPROXIMATE',box(10,14,12,(111,0,250)),'orange',group='pitch',kind='payload')
# straps as non-load-certified reference rectangular loops
for xx in(30,90):
    st=box(20,80,248,(xx,0,257)).cut(box(24,74,242,(xx,0,257)))
    add('20mm retention strap',st,'#353c45',group='pitch',kind='hardware',detail='600mm or longer adjustable straps; avoid moving controls and access door')

# electronics deck on base outside primary yaw bearing; envelopes not exact connector CAD
add('Electronics deck',pose('P14_electronics_deck',(-150,85,12)),'print2',key='P14_electronics_deck')
# board reference, mount pattern comes from Pi drawing
pic=(-197,52.5,24.8)
add('Raspberry Pi 5 board reference',box(85,56,1.6,pic),'pcb',kind='reference',detail='85x56 board; 58x49 mounting grid verified. Components simplified, use actual cooler envelope.')
for y in(36,54,72):add('Pi port block',box(17,15,15,(-156,y,33)),'metal',kind='reference')
add('Pi active cooling keep-out',box(35,35,16,(-197,52.5,33.5)),'metal',kind='reference')
add('ESP32-S3-BOX-3 envelope NOT measured',rr(92,62,38,6).translate((-94,75,17)),'white',kind='reference',detail='Strap-mounted layout placeholder; native shell/dock dimensions not supplied')
add('ESP32 screen reference',box(63,39,1,(-94,75,55.5)),'#253b50',kind='reference')
add('Bus adapter envelope NOT measured',box(52,34,14,(-205,126,25)),'pcb',kind='reference')
# Standoffs are lab metal, not extra print files
for x in(-86,86):
    for y in(-60,60):add('Deck M4 6mm standoff',ring(4,2.25,6,(x-150,y+85,6)),'metal',kind='hardware')

# fixed sensor post and bridge positioned away from toy travel
add('Sensor post socket',pose('P13_sensor_post_socket',(180,95,6)),'print',key='P13_sensor_post_socket')
post=box(20,20,92,(180,95,60)).cut(box(12,12,96,(180,95,60)))
add('Sensor 2020 post 92mm',post,'metal',kind='hardware')
# bridge axes rotate so camera face is +X. Plate x-direction becomes global Y.
bridge=pose('P12_fixed_sensor_bridge',(180,95,106),[((0,0,1),90)])
add('Fixed webcam and depth bridge',bridge,'print',key='P12_fixed_sensor_bridge')
cam=rr(72.91,24,31.91,8).translate((-30,-13,38)).rotate((0,0,0),(0,0,1),90).translate((180,95,106))
add('Logitech C270 approximate housing',cam,'black',kind='reference',detail='Original clip mounting. SLDASM could not be translated; dimensions from official manual, not reconstructed native assembly.')
lens=cyl(7,4).rotate((0,0,0),(0,1,0),90).translate((209,65,159))
add('C270 lens reference',lens,'#18232f',kind='reference')
# clip simplified retained stock component
add('C270 original clip reference',box(54,38,6,(175,65,146)),'black',kind='reference')
add('SEN0581 official size envelope',box(10.5,23.25,40.7,(184,147,138)),'black',kind='reference',detail='23.25 x 40.70 x 10.50mm supplier dimensions; connector and edge retention fit checks still required')
add('SEN0581 optic reference',cyl(5,2).rotate((0,0,0),(0,1,0),90).translate((190,147,146)),'#1f3d5b',kind='reference')

# Optional two actuator modules shown exploded to side, not claimed fitted to controls.
for i,z in enumerate((270,235)):
    module=pose('P15_optional_control_carriage',(111,-79,z),[((1,0,0),90)])
    add('OPTIONAL stock-control carriage '+str(i+1),module,'#d59b49',group='pitch',kind='optional',key='P15_optional_control_carriage',detail='Not a validated control linkage. Two additional positional servos, return mechanism and measured geometry required.')
    add('Additional control servo NOT supplied',box(40,20,38,(111,-88,z+20)),'#7c6645',group='pitch',kind='optional')
    add('OPTIONAL padded finger',pose('P16_optional_padded_finger',(75,-61,z),[((1,0,0),90)]),'#d59b49',group='pitch',kind='optional',key='P16_optional_padded_finger')

# Logical 3D cable routes; not pinouts or bend-radius validation.
def wire(name,color,points,detail): WIRES.append({'name':name,'color':color,'points':[{'p':p,'group':g} for p,g in points],'detail':detail})
wire('C270 USB data','#4a8edb',[((180,65,151),'fixed'),((164,45,101),'fixed'),((155,40,16),'fixed'),((-130,40,16),'fixed'),((-156,38,33),'fixed')],'C270 captive USB-A cable to Pi; fixed sensor mount')
wire('SEN0581 USB data','#4a8edb',[((182,147,118),'fixed'),((150,145,15),'fixed'),((-130,145,15),'fixed'),((-156,54,33),'fixed')],'USB-A to USB-C data cable; no rotating USB required')
wire('Pi to BOX3 USB serial','#65adc0',[((-156,72,33),'fixed'),((-120,80,75),'fixed'),((-94,108,37),'fixed')],'Connect to BOX-3 MAIN-unit USB-C data port, not power-only dock connector')
wire('BOX3 to TTL bus adapter','#67ab77',[((-84,103,37),'fixed'),((-110,132,24),'fixed'),((-205,126,25),'fixed')],'Logical UART via compatible half-duplex TTL adapter; actual expansion pin mapping not chosen')
wire('Bus adapter to yaw servo','#d48c38',[((-198,124,25),'fixed'),((-70,50,17),'fixed'),((-33,0,27),'fixed')],'3-wire servo bus, correct polarity/voltage; do not infer pin order from colors')
wire('Yaw to pitch servo service loop','#d48c38',[((-31,0,27),'fixed'),((38,25,38),'fixed'),((50,-50,95),'yaw'),((28,-105,130),'yaw'),((28,-105,250),'yaw'),((-30,-136,330),'yaw')],'Bounded service loop; 360degree pose preview is NOT unlimited cable rotation approval')
wire('Pi independent power','#cc5550',[((-240,5,12),'fixed'),((-233,28,24),'fixed')],'Pi proper USB-C supply; not servo power')
wire('Servo power input','#cc5550',[((-240,155,12),'fixed'),((-229,126,25),'fixed')],'Regulated rail for exact STS variant. Current limiting/fusing to be reviewed. Stock blaster AA battery pack remains isolated.')

# Export parts, mesh metadata, and assembled STEP ---------------------------------------
manifest=[]
for key,d in PARTS.items():
    s=d['shape']; solid=s.val()
    if not solid.isValid(): raise RuntimeError('Invalid BREP '+key)
    if len(s.solids().vals())!=1: raise RuntimeError('Expected one solid '+key+' got '+str(len(s.solids().vals())))
    cq.exporters.export(s,str(ROOT/'step'/f'{key}.step'))
    printable=orient(s,d['print_rot'])
    bb=printable.val().BoundingBox(); printable=printable.translate((-bb.xmin,-bb.ymin,-bb.zmin))
    path=ROOT/'stl'/f'{key}.stl'
    cq.exporters.export(printable,str(path),tolerance=.12,angularTolerance=.16)
    mesh=trimesh.load(path,force='mesh'); mesh.merge_vertices()
    bb=printable.val().BoundingBox()
    entry={k:v for k,v in d.items() if k not in ('shape','print_rot')}
    entry.update({'id':key,'file':str(path.relative_to(ROOT)),'bounds_mm':[round(bb.xlen,2),round(bb.ylen,2),round(bb.zlen,2)],'volume_mm3':round(solid.Volume(),1),'brep_valid':True,'watertight':bool(mesh.is_watertight),'stl_components':len(mesh.split(only_watertight=False)), 'triangles':len(mesh.faces)})
    entry['fits_assumed_bed']=all(a<=b for a,b in zip(entry['bounds_mm'],P['printer_assumed_bed']))
    manifest.append(entry)
    if not mesh.is_watertight: WARN.append(key+' mesh not watertight')
    print('EXPORTED',key,entry['bounds_mm'],entry['watertight'],flush=True)

assembly=cq.Assembly(name='BalloonTrack_Sender_RevA_FIT_CHECK')
viewer=[]
for i,d in enumerate(INST):
    shape=d['shape'].val()
    color=d['color'];rgb=tuple(int(color[j:j+2],16)/255 for j in(1,3,5))
    assembly.add(shape,name=f'{i:03d}_{d["name"].replace(" ","_")}',color=cq.Color(*rgb))
    vs,fs=shape.tessellate(.35,.2)
    viewer.append({k:v for k,v in d.items() if k!='shape'}|{'vertices':[[round(v.x,3),round(v.y,3),round(v.z,3)]for v in vs],'triangles':fs})
assembly.save(str(ROOT/'step'/'BalloonTrack_Sender_Assembly_FIT_CHECK.step'))
(ROOT/'source'/'assembly.json').write_text(json.dumps({'parts':viewer,'wires':WIRES,'pivot':[0,0,P['pitch_axis_z']],'parameters':P},separators=(',',':')))
(ROOT/'docs'/'part_manifest.json').write_text(json.dumps(manifest,indent=2))
with open(ROOT/'docs'/'PRINT_AND_CUT_LIST.csv','w',newline='')as f:
    w=csv.writer(f);w.writerow(['ID','Quantity','Material','X mm','Y mm','Z mm','Watertight','Notes'])
    for m in manifest:w.writerow([m['id'],m['qty'],m['material'],*m['bounds_mm'],m['watertight'],m['notes']])
(ROOT/'docs'/'mesh_validation.json').write_text(json.dumps({'warnings':WARN,'part_count':len(manifest),'all_watertight':all(m['watertight']for m in manifest),'all_single_component':all(m['stl_components']==1 for m in manifest),'assembly_instances':len(INST),'physical_fit_validated':False,'load_validated':False,'wiring_pinout_validated':False},indent=2))
print('DONE',len(PARTS),'part designs',len(INST),'assembly instances')
