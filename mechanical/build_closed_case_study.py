"""Whole-card shell/PCB assembly study. Explicitly not a printable release."""
from pathlib import Path
import hashlib, json, math, sys
import FreeCAD as App
import Part
import Mesh

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/closed-case-study'
OUT.mkdir(exist_ok=True)
layout_path=ROOT/'hardware/layout-study/packing-report.json'
budget_path=ROOT/'hardware/reports/bluetooth-mechanical-budget.json'
stack_path=ROOT/'hardware/stackup-study/stackup.json'
layout=json.loads(layout_path.read_text());budget=json.loads(budget_path.read_text());stack=json.loads(stack_path.read_text())
assert hashlib.sha256((ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb').read_bytes()).hexdigest()==layout['board_sha256']
H=4.9;P=.4;W=1.;R=2.;Z=budget['pcb_top_copper_mm']
doc=App.newDocument('HyottokoClosedCaseStudy')
def vec(x,y,z=0):return App.Vector(x,y,z)
def bounds(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def box(x,y,z,l,w,h):return Part.makeBox(l,w,h,vec(x,y,z))
def feature(name,s,label):
 assert s.isValid(),name
 o=doc.addObject('PartDesign::Feature',name);o.Label=label;o.Shape=s
 o.addProperty('App::PropertyString','EvidenceScope').EvidenceScope='Conditional assembly study, not manufacturing-ready'
 return o
def rounded(inset,z,h):
 s=box(inset,-54.7+inset,z,86-2*inset,54.7-2*inset,h)
 edges=[e for e in s.Edges if len(e.Vertexes)==2 and abs(e.Vertexes[1].Point.z-e.Vertexes[0].Point.z)>.99*h]
 return s.makeFillet(R-inset,edges)
def ring(a,b,z,h):return rounded(a,z,h).cut(rounded(b,z-.1,h+.2))
def xybox(b,z,h):
 x,y,X,Y=b;return box(x,-Y,z,X-x,Y-y,h)

# A two-part overlapping labyrinth: 0.4mm lips, radial clearance0.2mm,
# axial clearance0.15mm. No snap/adhesive/fastener retention is implied.
baseline_radius2_lower=rounded(0,0,P).fuse(ring(0,W,P,1.6)).fuse(ring(0,.4,2.,.95))
# Existing PCB corners intersect the R2 inner cavity. Use R1.2 throughout
# the shell/lips, retaining the1.0mm wall rather than thinning a local corner.
R=1.2
base=rounded(0,0,P).fuse(ring(0,W,P,1.6)).fuse(ring(0,.4,2.,.95))
lid=rounded(0,H-P,P).fuse(ring(0,W,3.1,1.4)).fuse(ring(.6,W,2.15,.95))

# USB: source model uses raw Y as height; proper rotation, no mirroring.
usb_source=ROOT/'mechanical/components/usb4500-reference/USB4500-03-0-A_REVA.step'
usb=Part.read(str(usb_source));assert usb.isValid() and len(usb.Solids)==2
ox,oy=layout['layout']['J1']['origin_mm'];assert layout['layout']['J1']['angle_math_deg']==180
m=App.Matrix();m.A11=-1;m.A12=0;m.A13=0;m.A14=ox+.5
m.A21=0;m.A22=0;m.A23=1;m.A24=7.25-oy
m.A31=0;m.A32=1;m.A33=0;m.A34=Z
usb.transformShape(m)
# Draft port spans the inner cavity height, retaining both0.4mm skins.
# This avoids accidental0.07mm wall webs from a floating unqualified port
# allowance. Width and plug/overmould engagement are still unqualified.
usb_port=box(ox-4.9,-W-.2,P,9.8,W+.4,H-2*P)
card=json.loads((ROOT/'mechanical/sd-card-access-study/access-coupon-check.json').read_text())
sx,sy,sz,sX,sY,sZ=card['draft_port_cut_bbox_xyz_mm']
sd_port=box(-.2,-sY,sz,W+.4,sY-sy,sZ-sz)
for cut in [usb_port,sd_port]:base=base.cut(cut);lid=lid.cut(cut)

# Captive printed button placeholders, flush at the upper travel stop.
# Stems deliberately stop above maximum switch height: tolerance take-up,
# force, stroke and overtravel are pending, not represented as working UI.
buttons=[]
for ref in ['SW3','SW4','SW5','SW6','SW7']:
 x,y=layout['layout'][ref]['origin_mm'];y=-y
 hole=Part.makeCylinder(2.2,1.2,vec(x,y,4.0))
 lid=lid.cut(hole)
 cap=Part.makeCylinder(2.,1.63,vec(x,y,3.17)).fuse(Part.makeCylinder(2.6,.3,vec(x,y,4.1)))
 buttons.append(feature(ref+'PrintedPusher',cap,ref+' captive printed placeholder; force/stroke NOT qualified'))
base=base.removeSplitter();lid=lid.removeSplitter()
base_obj=feature('LowerShell',base,'Lower printed shell -0.4mm skin, draft lap joint')
lid_obj=feature('UpperShell',lid,'Upper printed shell -0.4mm skin, draft captive pushers')
assert len(base.Solids)==1 and len(lid.Solids)==1
assert base.common(lid).Volume<1e-8
assert all(lid.common(b.Shape).Volume<1e-8 for b in buttons)
shell=Part.makeCompound([base,lid]);sb=shell.BoundBox
assert max(abs(a-b) for a,b in zip([sb.XLength,sb.YLength,sb.ZLength],[86,54.7,H]))<1e-6

# Native export is read back; its dielectric body is not mislabelled0.8mm.
native=OUT/'main-board-native.step';pcb=Part.read(str(native))
assert pcb.isValid() and len(pcb.Solids)==1
expected=stack['copper_and_dielectric_sum_mm']-.07
assert abs(pcb.BoundBox.ZLength-expected)<1e-6
pcb.translate(vec(0,0,Z-(pcb.BoundBox.ZMax+.035)))
pcb_obj=feature('NativePCB_AsIs',pcb,'Authoritative routed PCB native body; USB notch absent')
usb_obj=feature('NominalUSB4500',usb,'Independent nominal USB4500 model; not tolerance-qualified')
usb_pcb_volume=usb.common(pcb).Volume
assert usb_pcb_volume>1e-4 # Expected unresolved board cutout, not hidden/suppressed.

# A removable diagnostic notch shows the geometric correction separately.
# Native PCB and all copper are untouched; copper-edge failures remain open.
def pt(x,y):return vec(x+ox,y-oy,Z-1.1)
e=[];g=.5/math.sqrt(2)
e.append(Part.makeLine(pt(-4.12,.55),pt(4.12,.55)))
e.append(Part.Arc(pt(4.12,.55),pt(4.12+g,1.05-g),pt(4.62,1.05)).toShape())
for a,b in [((4.62,1.05),(4.62,12)),((4.62,12),(-4.62,12)),((-4.62,12),(-4.62,1.05))]:e.append(Part.makeLine(pt(*a),pt(*b)))
e.append(Part.Arc(pt(-4.62,1.05),pt(-4.12-g,1.05-g),pt(-4.12,.55)).toShape())
notch=Part.Face(Part.Wire(e)).extrude(vec(0,0,2.))
diagnostic=pcb.cut(notch);assert diagnostic.isValid()
notch_hit=usb.common(diagnostic).Volume;assert notch_hit<1e-7
diagnostic_obj=feature('DiagnosticPCB_WithNotch',diagnostic,'DIAGNOSTIC ONLY; original copper/PCB file NOT modified')

height_by_ref={'U1':(0,2.65),'J5':(0,1.78),'SW1':(.8,1.8),'J2':(0,2.1),'D1':(0,1.2),'L1':(0,1.6)}
for ref in ['SW3','SW4','SW5','SW6','SW7']:height_by_ref[ref]=(.8,1.55)
envelopes=[];checks=[]
bare=set(layout['backside_unpopulated_testpads'])
# This source field is a list of references; the UART programming pads are
# unpopulated. All other unqualified component heights get a labelled reserve.
for ref,item in layout['layout'].items():
 if ref=='J1' or ref=='J3' or ref in bare:continue
 under,above=height_by_ref.get(ref,(0,1.5))
 obj=feature(ref+'Envelope',xybox(item['bbox_mm'],Z-under,under+above),
             ref+' courtyard Z envelope; '+('prior source scenario' if ref in height_by_ref else '1.5mm ENGINEERING HEIGHT RESERVE'))
 envelopes.append(obj)
 for shell_obj in [base_obj,lid_obj]:
  hit=obj.Shape.common(shell_obj.Shape).Volume
  checks.append({'a':obj.Name,'b':shell_obj.Name,'intersection_mm3':hit})

# Unselected candidate-sized pack volume: no wires/PCM/swelling/adhesive claim.
battery=feature('UnselectedBatteryVolume',box(49.2,-52.8,.65,34.5,51.,3.3),
                'UNSELECTED pack-sized envelope3.3x34.5x51; no assembly/PCM/wire claim')
envelopes.append(battery)
for obj in [pcb_obj,usb_obj,battery]:
 for sh in [base_obj,lid_obj]:checks.append({'a':obj.Name,'b':sh.Name,'intersection_mm3':obj.Shape.common(sh.Shape).Volume})
for b in buttons:
 for sh in [base_obj,lid_obj]:checks.append({'a':b.Name,'b':sh.Name,'intersection_mm3':b.Shape.common(sh.Shape).Volume})
card_checks=[]
for key in ['card_access_envelope_bbox_xyz_mm','withdrawal_sweep_bbox_xyz_mm']:
 x,y,z,X,Y,zmax=card[key]
 envelope=box(x,-Y,z,X-x,Y-y,zmax-z)
 for sh in [base_obj,lid_obj]:
  hit=envelope.common(sh.Shape).Volume
  assert hit<1e-7,(key,sh.Name,hit)
  card_checks.append({'envelope':key,'shell':sh.Name,'intersection_mm3':hit})
conflicts=[c for c in checks if c['intersection_mm3']>1e-7]
assert not conflicts,conflicts
baseline_corner_hit=pcb.common(baseline_radius2_lower).Volume
assert baseline_corner_hit>1e-4
# Save the diagnostic whole assembly without a second overlapping PCB body.
# The actual unchanged-board conflict is preserved in its own FCStd below.
doc.removeObject(pcb_obj.Name)
doc.recompute();doc.saveAs(str(OUT/'whole-card-case-study.FCStd'))
physical=[base_obj,lid_obj,*buttons,diagnostic_obj,usb_obj,*envelopes]
target=OUT/'whole-card-case-study.step';Part.makeCompound([o.Shape for o in physical]).exportStep(str(target))
reloaded=Part.read(str(target));assert reloaded.isValid()
assert len(reloaded.Solids)==sum(len(o.Shape.Solids) for o in physical)
for name,s in [('lower-shell-DRAFT',base),('upper-shell-DRAFT',lid)]:
 mesh=Mesh.Mesh(s.tessellate(.03));assert mesh.isSolid();mesh.write(str(OUT/(name+'.stl')))
doc=App.newDocument('NativeUSBConflict')
feature('NativePCB_AsIs',pcb,'UNCHANGED native PCB; USB notch missing')
feature('NominalUSB4500',usb,'Nominal USB: intersects unchanged PCB body')
doc.recompute();doc.saveAs(str(OUT/'unchanged-board-usb-conflict.FCStd'))
report={'status':'WHOLE_CARD_CONDITIONAL_SHELL_STUDY','design_ready':False,'print_ready':False,
 'main_pcb_modified':False,'full_functional_prototype':False,'case_outer_mm':[86,54.7,H],
 'panel_assumption_mm':P,'wall_assumption_mm':W,'corner_radius_assumption_mm':R,
 'draft_usb_port_bbox_mm':bounds(usb_port),'usb_port_preserves_both_full_panel_skins':True,
 'comparison_outer_radius2_board_to_lower_intersection_mm3':baseline_corner_hit,
 'joint':{'type':'draft overlapping labyrinth','radial_gap_mm':.2,'axial_gap_mm':.15,'retention_designed':False},
 'native_body_height_mm':expected,'native_full_copper_plane_mm':Z,'native_pcb_bbox_mm':bounds(pcb),
 'usb_bbox_mm':bounds(usb),'usb_raw_to_case_matrix':[[m.A11,m.A12,m.A13,m.A14],[m.A21,m.A22,m.A23,m.A24],[m.A31,m.A32,m.A33,m.A34]],
 'nominal_usb_front_recess_mm':-usb.BoundBox.YMax,'nominal_recess_is_plug_fit_certificate':False,
 'usb_intersection_native_as_is_mm3':usb_pcb_volume,'usb_intersection_diagnostic_notch_mm3':notch_hit,
 'diagnostic_notch_is_authoritative_pcb':False,
 'printed_pusher_count':len(buttons),'printed_pushers_are_functionally_qualified':False,
 'component_courtyard_height_envelopes':len(envelopes)-1,'other_height_engineering_reserve_mm':1.5,
 'case_intersection_checks':checks,'case_intersection_conflicts':conflicts,
 'conditional_card_access_checks':card_checks,'card_access_is_manufacturer_maximum_proof':False,
 'native_full_board_shape_checked':True,'step_roundtrip_solids':len(reloaded.Solids),
 'step_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
 'limits':['Draft geometry only: joint retention, support datum, panel strength and print tolerances unqualified',
           'USB notch exists only in diagnostic assembly; main copper-edge/tolerance conflicts remain',
           'Courtyards and assigned heights are conservative scenarios, not91 manufacturer maximum-body models',
           'Battery is unselected; no leads/protection/NTC/swelling/retention or thermal qualification',
           'Printed pushers are captive placeholders, no guaranteed actuation/overtravel; SW1 coupling and LED optics pending',
           'USB plug/overmould engagement and SD finger access remain unqualified',
           'STLs are draft review artifacts, not a manufacturing release'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                  [Path(__file__),layout_path,budget_path,stack_path,native,usb_source,
                   ROOT/'mechanical/sd-card-access-study/access-coupon-check.json']}}
(OUT/'assembly-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','usb_intersection_native_as_is_mm3','usb_intersection_diagnostic_notch_mm3',
                                      'component_courtyard_height_envelopes','case_intersection_conflicts','step_roundtrip_solids']}),flush=True)
