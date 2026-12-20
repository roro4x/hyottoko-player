"""Local PCB restraint study. Native geometry, not a complete enclosure release."""
from pathlib import Path
import json, math, hashlib, itertools
import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'mechanical/jack25-pcb-retention'
OUT.mkdir(exist_ok=True)
SRC = ROOT / 'docs/research/sources/jack25-screen-2026-10-22/sj1-2533.step'
V = App.Vector
raw = Part.Shape(); raw.read(str(SRC))
assert raw.isValid()

def box(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x, y, z))

def hexagon(x, y, z, af, height):
    r = af / math.sqrt(3)
    p = [V(x+r*math.cos(i*math.pi/3), y+r*math.sin(i*math.pi/3), z) for i in range(6)]
    return Part.Face(Part.makePolygon(p+[p[0]])).extrude(V(0, 0, height))

# Local caps are continuous printed material, not holes or film.
floor = box(0,0,0,86,54.7,.4).cut(box(2.5,0,.25,25,14,.15))
roof = box(0,0,4.5,86,54.7,.4).cut(box(2.5,0,4.5,25,14,.15))
walls = box(0,0,.25,86,54.7,4.4).cut(box(1,1,.25,84,52.7,4.4))
# Locally shorten the front wall to 0.5 mm; the port is on the edge only.
walls = walls.cut(box(10,.5,.25,10,.5,4.4))
walls = walls.cut(box(12.6,-.1,.25,4.8,.7,4.4))
lower = floor.fuse(walls.common(box(-1,-1,0,88,57,2.45)))
upper = roof.fuse(walls.common(box(-1,-1,2.45,88,57,2.45)))

pcb = box(1,1.2,.5,84,52.5,.6)
for y, d in [(2.2,2.0),(7.6,1.5)]:
    pcb = pcb.cut(Part.makeCylinder(d/2,1,V(15,y,.3)))
centres = [(6,4),(6,10),(24,4),(24,10)]
clamps, nuts, screws = [], [], []
support_solids = []
for i, (x,y) in enumerate(centres):
    pcb = pcb.cut(box(x-2.5,y-2.5,.4,5,5,1))
    # Nut AF=3.0, height=1.0 per seller's M1.2 DIN934 dimensional table.
    # Pocket AF=3.2 and height=1.1 are provisional process targets.
    post = box(x-2.4,y-2.4,.25,4.8,4.8,1.45)
    pocket = hexagon(x,y,.30,3.2,1.10)
    if x < 15:
        pocket = pocket.fuse(box(x-2.5,y-1.6,.30,2.5,3.2,1.10))
        foot_x = 9.1
        bridge_x, bridge_w = x-2.2, 9.9-(x-2.2)
    else:
        pocket = pocket.fuse(box(x,y-1.6,.30,2.5,3.2,1.10))
        foot_x = 20.3
        bridge_x, bridge_w = foot_x, x+2.2-foot_x
    post = post.cut(pocket).cut(Part.makeCylinder(.7,2,V(x,y,.2)))
    lower = lower.fuse(post)
    pad = box(foot_x-.2,y-2,.25,1.2,4,.25)
    support_solids.append(pad)
    lower = lower.fuse(pad)
    # Foot underside touches the PCB; bridge clears the post by 0.2 mm.
    clamp = box(bridge_x,y-2,1.9,bridge_w,4,1.7).fuse(box(foot_x,y-2,1.1,.8,4,.8))
    clamp = clamp.cut(Part.makeCylinder(.7,3,V(x,y,1)))
    # 90-degree countersink plus 0.17mm rim recess, D2.5. k=.72 envelope.
    clamp = clamp.cut(Part.makeCone(.7,1.25,.55,V(x,y,2.88)))
    clamp = clamp.cut(Part.makeCylinder(1.25,.17,V(x,y,3.43)))
    clamps.append(clamp)
    nuts.append(hexagon(x,y,.35,3.0,1.0).cut(Part.makeCylinder(.5,1.2,V(x,y,.3))))
    screw = Part.makeCylinder(.6,2.28,V(x,y,.6)).fuse(Part.makeCone(.6,1.15,.55,V(x,y,2.88)))
    screw = screw.fuse(Part.makeCylinder(1.15,.17,V(x,y,3.43)))
    screws.append(screw)

jack = raw.copy()
jack.Placement = App.Placement(V(15,1.2,1.125+1.35), App.Rotation(V(1,0,0),90))
parts = [('LowerTray',lower),('UpperCover',upper),('UnroutedPCB',pcb),('OfficialJack',jack)]
parts += [(f'Clamp{i+1}',s) for i,s in enumerate(clamps)]
parts += [(f'NutEnvelope{i+1}',s) for i,s in enumerate(nuts)]
parts += [(f'ScrewEnvelope{i+1}',s) for i,s in enumerate(screws)]

# Thread engagement is intentional. All other positive-volume overlaps fail.
collisions = []
for (na,a),(nb,b) in itertools.combinations(parts,2):
    if {na[:-1],nb[:-1]} == {'NutEnvelope','ScrewEnvelope'} and na[-1] == nb[-1]:
        continue
    vol = a.common(b).Volume
    if vol > 1e-6:
        collisions.append(dict(a=na,b=nb,volume_mm3=vol))
(OUT/'collision-diagnostic.json').write_text(json.dumps(collisions,indent=2)+'\n')
assert not collisions, collisions
assert all(s.isValid() for _,s in parts)
assert len(lower.Solids)==1 and len(upper.Solids)==1

doc = App.newDocument('Jack25PCBRetentionStudy')
objects = []
for name, shape in parts:
    obj = doc.addObject('PartDesign::Feature',name); obj.Shape = shape; objects.append(obj)
doc.recompute()
doc.saveAs(str(OUT/'jack25-pcb-retention.FCStd'))
Part.export(objects,str(OUT/'jack25-pcb-retention.step'))

# Vertical interval with explicit assumptions. Full lateral/assembly tolerances
# and the strength of the nut ceilings/caps are deliberately not claimed.
corners=[]
for bottom,t,solder in itertools.product([.45,.55],[.55,.65],[0,.05]):
    mount=bottom+t+solder
    corners.append(dict(pcb_bottom_mm=bottom,pcb_thickness_mm=t,solder_mm=solder,
                        mounting_plane_mm=mount,roof_gap_mm=4.6-mount-3.3,
                        floor_gap_after_peg_trim_mm=bottom-.05-.30))
assert min(r['roof_gap_mm'] for r in corners) >= .05-1e-9
assert min(r['floor_gap_after_peg_trim_mm'] for r in corners) >= .10-1e-9

report=dict(status='LOCAL_RETENTION_GEOMETRY_PASS_NOT_QUALIFIED',design_ready=False,
    case_xyz_mm=[86,54.7,4.9],native_positive_volume_collisions=collisions,
    native_valid_shapes=len(parts),lower_solid_count=len(lower.Solids),upper_solid_count=len(upper.Solids),
    nominal_jack_mount_mm=1.125,nominal_jack_to_cover_mm=jack.distToShape(upper)[0],
    geometry=dict(pcb_bottom_mm=.5,pcb_mm=.6,local_caps_mm=.25,ordinary_caps_mm=.4,
                  local_patch_xy_mm=[25,14],clamp_bridge_thickness_mm=1.7,
                  post_xy_mm=4.8,pcb_cutout_xy_mm=5.0,post_top_mm=1.7,
                  screw_centres_xy_mm=centres,screw='DIN963 M1.2x3',nut='DIN934 M1.2 AF3 h1',
                  screw_head_envelope_mm=[2.3,.72],nut_pocket_af_mm=3.2),
    vertical_corner_scenarios=corners,
    required_operation='Trim plastic locating pegs only if they project >0.05mm below PCB; never trim terminals',
    load_path='Jack solder joints -> PCB -> positive post cutout bearing; clamps prevent board lift; no jack contact on thin skins',
    limits=['PCB is an unpopulated envelope; cutouts/keepouts are not yet transferred to a full STM32 board',
            'Local 0.25mm caps and +/-0.05mm printed support datum are not a qualified PETG/FDM process',
            'Nut insertion, tool access and full tolerance assembly sweep are not yet qualified',
            'Fasteners are simplified dimensional envelopes, not OEM STEP or thread strength models',
            'No preload, solder joint, laminate, nut-ceiling, impact or jack load strength proof',
            'Case halves have a diagnostic split; complete case fastening and seals remain open',
            'Plastic peg trim is an unqualified future assembly operation; source jack geometry is preserved',
            'Vertical worst-case interval assumes postprocessing achieves stated support/cap tolerances'],
    source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [SRC,Path(__file__)]})
(OUT/'retention-study.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(status=report['status'],valid_shapes=len(parts),min_vertical_roof_gap_mm=min(r['roof_gap_mm'] for r in corners)),indent=2))
