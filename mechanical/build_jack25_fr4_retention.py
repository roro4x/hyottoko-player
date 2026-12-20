"""FR4 flat retainers and printed compression feet. Local variant, not a release."""
from pathlib import Path
import json, math, hashlib, itertools
import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'mechanical/jack25-fr4-retention'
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

pcb = box(1,1.2,.48,84,52.5,.6)
for y, d in [(2.2,2.0),(7.6,1.5)]:
    pcb = pcb.cut(Part.makeCylinder(d/2,1,V(15,y,.3)))
centres = [(6,4),(6,10),(24,4),(24,10)]
clamps, nuts, screws, feet = [], [], [], []
support_solids = []
for i, (x,y) in enumerate(centres):
    pcb = pcb.cut(box(x-2.5,y-2.5,.4,5,5,1))
    # Nut AF=3.0, height=1.0 per seller's M1.2 DIN934 dimensional table.
    # Pocket AF=3.2 and height=1.1 are provisional process targets.
    # The FR4 retainer bears directly on the post shoulder. This provides
    # a short compression path for screw preload instead of bending a bridge
    # down across a deliberate 0.2mm gap.
    post = box(x-2.4,y-2.4,.25,4.8,4.8,2.35)
    pocket = hexagon(x,y,.55,3.2,1.10)
    if x < 15:
        pocket = pocket.fuse(box(x-2.5,y-1.6,.55,2.5,3.2,1.10))
        foot_x = 9.1
        bridge_x, bridge_w = x-2.2, 10.5-(x-2.2)
    else:
        pocket = pocket.fuse(box(x,y-1.6,.55,2.5,3.2,1.10))
        foot_x = 20.3
        bridge_x, bridge_w = 19.7, x+2.2-19.7
    post = post.cut(pocket).cut(Part.makeCylinder(.7,3,V(x,y,.2)))
    lower = lower.fuse(post)
    pad = box(foot_x-.2,y-2.5,.25,1.2,5,.23)
    support_solids.append(pad)
    lower = lower.fuse(pad)
    # Unplated FR4 strip: two plain drills, no countersinking operation.
    clamp = box(bridge_x,y-2.5,2.6,bridge_w,5,1.0)
    clamp = clamp.cut(Part.makeCylinder(.7,1.2,V(x,y,2.5)))
    clamp = clamp.cut(Part.makeCylinder(.5,1.2,V(foot_x+.4,y,2.5)))
    clamps.append(clamp)
    foot = box(foot_x,y-2.5,1.08,.8,5,1.52)
    foot = foot.fuse(Part.makeCylinder(.4,.5,V(foot_x+.4,y,2.6)))
    feet.append(foot)
    nuts.append(hexagon(x,y,.6,3.0,1.0).cut(Part.makeCylinder(.5,1.2,V(x,y,.5))))
    # DIN84 M1.2x3: 3mm under head, dK2.3/k0.8 dimensional envelopes.
    screw = Part.makeCylinder(.6,3,V(x,y,.6)).fuse(Part.makeCylinder(1.15,.8,V(x,y,3.6)))
    screws.append(screw)

jack = raw.copy()
jack.Placement = App.Placement(V(15,1.2,1.105+1.35), App.Rotation(V(1,0,0),90))
parts = [('LowerTray',lower),('UpperCover',upper),('UnroutedPCB',pcb),('OfficialJack',jack)]
parts += [(f'FR4Retainer{i+1}',s) for i,s in enumerate(clamps)]
parts += [(f'PrintedFoot{i+1}',s) for i,s in enumerate(feet)]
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

doc = App.newDocument('Jack25FR4RetentionStudy')
objects = []
for name, shape in parts:
    obj = doc.addObject('PartDesign::Feature',name); obj.Shape = shape; objects.append(obj)
doc.recompute()
doc.saveAs(str(OUT/'jack25-fr4-retention.FCStd'))
Part.export(objects,str(OUT/'jack25-fr4-retention.step'))

# Vertical interval with explicit assumptions. Full lateral/assembly tolerances
# and the strength of the nut ceilings/caps are deliberately not claimed.
corners=[]
for bottom,t,solder in itertools.product([.455,.505],[.55,.65],[0,.05]):
    mount=bottom+t+solder
    corners.append(dict(pcb_bottom_mm=bottom,pcb_thickness_mm=t,solder_mm=solder,
                        mounting_plane_mm=mount,roof_gap_mm=4.6-mount-3.3,
                        floor_gap_after_peg_trim_mm=bottom-.05-.30))
assert min(r['roof_gap_mm'] for r in corners) >= .05-1e-9
assert min(r['floor_gap_after_peg_trim_mm'] for r in corners) >= .10-1e-9

report=dict(status='LOCAL_RETENTION_GEOMETRY_PASS_NOT_QUALIFIED',design_ready=False,
    case_xyz_mm=[86,54.7,4.9],native_positive_volume_collisions=collisions,
    native_valid_shapes=len(parts),lower_solid_count=len(lower.Solids),upper_solid_count=len(upper.Solids),
    nominal_jack_mount_mm=1.105,nominal_jack_to_cover_mm=jack.distToShape(upper)[0],
    geometry=dict(pcb_bottom_mm=.48,pcb_mm=.6,local_caps_mm=.25,ordinary_caps_mm=.4,
                  local_patch_xy_mm=[25,14],retainer_thickness_mm=1.0,
                  post_xy_mm=4.8,pcb_cutout_xy_mm=5.0,post_top_mm=2.6,
                  screw_centres_xy_mm=centres,screw='DIN84 M1.2x3',nut='DIN934 M1.2 AF3 h1',
                  screw_head_envelope_mm=[2.3,.8],nut_pocket_af_mm=3.2,
                  nut_pocket_z_mm=[.55,1.65],nut_ceiling_mm=.95,
                  retainer_z_mm=[2.6,3.6],retainer_width_y_mm=5.,
                  pcb_support_tolerance_mm=.025,foot_final_clearance_requirement_mm=[0,.025],
                  retainers=[dict(name='Left',x_start_mm=3.8,x_length_mm=6.7,
                                  screw_x_local_mm=2.2,foot_x_local_mm=5.7),
                             dict(name='Right',x_start_mm=19.7,x_length_mm=6.5,
                                  screw_x_local_mm=4.3,foot_x_local_mm=1.0)]),
    vertical_corner_scenarios=corners,
    required_operation='Trim plastic locating pegs only if they project >0.05mm below PCB; never trim terminals',
    load_path='Jack solder joints -> PCB -> positive post cutout bearing; FR4 strips and printed feet prevent board lift; no jack contact on thin skins',
    limits=['PCB is an unpopulated envelope; cutouts/keepouts are not yet transferred to a full STM32 board',
            'Local 0.25mm caps and +/-0.025mm finished support datum are not a qualified PETG/FDM process',
            'Nut insertion, tool access and full tolerance assembly sweep are not yet qualified',
            'Fasteners are simplified dimensional envelopes, not OEM STEP or thread strength models',
            'No full-assembly structural, solder, impact or jack-load proof; see separate local load study',
            'Case halves have a diagnostic split; complete case fastening and seals remain open',
            'Plastic peg trim is an unqualified future assembly operation; source jack geometry is preserved',
            'Vertical worst-case interval assumes postprocessing achieves stated support/cap tolerances'],
    source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [SRC,Path(__file__)]})
(OUT/'retention-study.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(status=report['status'],valid_shapes=len(parts),min_vertical_roof_gap_mm=min(r['roof_gap_mm'] for r in corners)),indent=2))
