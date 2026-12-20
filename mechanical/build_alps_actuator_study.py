"""Whole assembly with layer-quantized lower datum, direct ALPS pushers and long guides."""
from pathlib import Path
import hashlib,json,math
import FreeCAD as App
import Part,Mesh

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/alps-actuator-study'
SRC=ROOT/'hardware/oem-edge-usb-study/oem-edge/native-pcb-case.FCStd'
NATIVE=OUT/'native-input.json';STEP=OUT/'board-native.step'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
n=json.loads(NATIVE.read_text());zcu=n['nominal_FCu_z_mm'];dz=zcu-1.52
for rel,h in n['source_sha256'].items():assert sha(ROOT/rel)==h,rel
doc=App.openDocument(str(SRC))
V=lambda x,y,z=0:App.Vector(x,y,z)
def box(x,y,z,a,b,c):return Part.makeBox(a,b,c,V(x,y,z))
def cyl(r,z,h,x=0,y=0):return Part.makeCylinder(r,h,V(x,y,z))
def stem_shape(x,y,z,h):
 # Conservative nominal3.0x2.2 capsule from the public top drawing, not exact OEM surfaces.
 return box(x-.4,y-1.1,z,.8,2.2,h).fuse(cyl(1.1,z,h,x-.4,y)).fuse(cyl(1.1,z,h,x+.4,y)).removeSplitter()
def feature(name,s,label):
 assert s.isValid() and len(s.Solids)>0,name
 o=doc.addObject('PartDesign::Feature',name);o.Shape=s;o.Label=label;return o
def bounds(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
old_board=doc.getObject('NativePCB_WithUSBCut');doc.removeObject(old_board.Name)
for i in range(3,8):
 for suffix in ['Envelope','PrintedPusher']:
  o=doc.getObject('SW'+str(i)+suffix);assert o is not None;doc.removeObject(o.Name)
fixed_names={'LowerShell','UpperShell','UnselectedBatteryVolume','LeadRoutingReserve1','LeadRoutingReserve2'}
for o in doc.Objects:
 if not hasattr(o,'Shape') or o.Shape.isNull() or o.Name in fixed_names or o.Name.endswith('HorizontalScrew'):continue
 s=o.Shape.copy();s.translate(V(0,0,dz));o.Shape=s
 # Exact selected Yageo heights replace generic1.5mm envelopes near the guides.
 if o.Name.endswith('Envelope') and o.Name[:-8] in n['layout'] and o.Name.startswith('R'):
  ref=o.Name[:-8];kind=n['layout'][ref]['footprint'];assert kind in ['R_0603_1608Metric','R_0402_1005Metric'],(ref,kind)
  b=s.BoundBox;h=.55 if '0603' in kind else .4
  o.Shape=box(b.XMin,b.YMin,zcu+.1,b.XLength,b.YLength,h)
  o.Label=ref+' selected Yageo maximum body height +0.10mm solder scenario'
board=Part.read(str(STEP));assert board.isValid() and len(board.Solids)==1
board.translate(V(0,0,zcu-(board.BoundBox.ZMax+.035)))
pcb=feature('NativeALPSRC_PCB',board,'Current ALPS RC native PCB body; nominal stack only')
assert abs(board.BoundBox.ZMin-.73048)<1e-8
base=doc.getObject('LowerShell');lid=doc.getObject('UpperShell');base_s=base.Shape.copy();lid_s=lid.Shape.copy()
for site in n['bottom_supports'][:3]:
 x,y=site['xy_mm'];base_s=base_s.cut(cyl(1.501,.7,.3,x,-y))
support_patches=[];support_witness=[]
for i,site in enumerate(n['bottom_supports']):
 x,y=site['xy_mm'];y=-y;r=site['radius_mm']
 if i>=3:
  base_s=base_s.fuse(cyl(r,.39,.31,x,y))
  patch=cyl(r,.7,.03048,x,y);support_patches.append(feature('ButtonBareMaskPatch'+str(i-2),patch,'Assumed local underside soldermask; NOT factory-qualified'))
 w=cyl(r,board.BoundBox.ZMin,.001,x,y)
 coverage=w.common(board).Volume/w.Volume;assert coverage>.999999,(i,coverage)
 support_witness.append({'site':site,'native_body_coverage_fraction':coverage})
base_s=base_s.removeSplitter();assert base_s.isValid() and len(base_s.Solids)==1
base.Shape=base_s;base.Label='Eight lower supports at Z0.70; bare-mask datum scenario; upper retention OPEN'
# New resistors are low enough for the guide sleeves, using the exact Yageo max height.
for i in range(32,37):
 ref='R'+str(i);x,y,X,Y=n['layout'][ref]['bbox_mm']
 feature(ref+'Envelope',box(x,-Y,zcu+.1,X-x,Y-y,.4),ref+' 0402 maximum0.40mm + solder0.10mm; actual PCB XY')
new_bodies=[];guides=[];pushers=[];actuators=[];positions=[]
for i in range(3,8):
 ref='SW'+str(i);x,y=n['layout'][ref]['origin_mm'];y=-y;positions.append((x,y))
 lid_s=lid_s.cut(cyl(3.0,4.,1.1,x,y))
 sleeve=cyl(4.3,2.8,1.7,x,y).cut(cyl(3.9,2.79,1.72,x,y))
 # Enlarged outer sleeves overlap adjacent sleeves and the rear inner lip naturally.
 sleeve=sleeve.removeSplitter()
 guides.append(sleeve);lid_s=lid_s.fuse(sleeve)
 body=feature(ref+'ALPSBodyEnvelope',box(x-2.3,y-1.6,zcu+.1,4.6,3.2,1.8),ref+' conservative nominal body/lead envelope; NOT OEM max')
 actuator=feature(ref+'NominalActuator',stem_shape(x,y,zcu+.1+1.8,.7),ref+' nominal3.0x2.2 capsule stem; travel0.1..0.4 at5.1N')
 skirt=cyl(3.6,3.6,.9,x,y).cut(cyl(3.2,3.59,.92,x,y))
 flange=cyl(3.6,4.3,.2,x,y);head=cyl(2.7,4.3,.6,x,y)
 pusher=feature(ref+'PrintedPusher',skirt.fuse(flange).fuse(head).removeSplitter(),ref+' guided PETG pusher; OEM internal stop used, overload not qualified')
 assert len(pusher.Shape.Solids)==1
 new_bodies.append(body);actuators.append(actuator);pushers.append(pusher)
lid_s=lid_s.removeSplitter();assert lid_s.isValid() and len(lid_s.Solids)==1
lid.Shape=lid_s;lid.Label='Five long guide sleeves and 6.0mm functional button holes; print qualification OPEN'
all_shapes=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
checks=[]
for obj in [pcb,*new_bodies,*actuators,*pushers,*support_patches]:
 for other in all_shapes:
  if obj==other:continue
  if obj.Name.startswith('ButtonBareMaskPatch') and other.Name.startswith('LocalBareMaskPatch'):continue
  v=obj.Shape.common(other.Shape).Volume
  inherited=(obj==pcb and other.Name=='SW1Envelope')
  assert v<1e-7 or inherited,(obj.Name,other.Name,v)
  checks.append({'a':obj.Name,'b':other.Name,'intersection_mm3':v,'inherited_PCM12_full_courtyard_peg_proxy':inherited})
assert max(abs(a-b) for a,b in zip(bounds(base_s.fuse(lid_s)),[0,-54.7,0,86,0,4.9]))<1e-6
motion=[]
gap=4.3-(zcu+.1+2.5);assert gap>0
for body,act,cap,(x,y) in zip(new_bodies,actuators,pushers,positions):
 rows=[]
 # Gap is lost motion: component spring returns cap to stem, below its upper stop.
 for travel in [0,.05,.1,.15,.2,.25,.3,.35,.4]:
  delta=gap+travel;moving=cap.Shape.copy();moving.translate(V(0,0,-delta))
  stem=stem_shape(x,y,zcu+.1+1.8,.7-travel)
  assert abs(moving.BoundBox.ZMax-(4.9-delta))<1e-8
  assert abs((4.3-delta)-stem.BoundBox.ZMax)<1e-8
  other_checks=[]
  for other in all_shapes:
   if other in [cap,act]:continue
   v=moving.common(other.Shape).Volume;assert v<1e-7,(cap.Name,travel,other.Name,v)
   other_checks.append(v)
  assert moving.common(stem).Volume<1e-7
  # Continuous coaxial guide overlap and diametral clearance, not a friction/tilt proof.
  overlap=max(0,min(4.5-delta,4.5)-max(3.6-delta,2.8));assert overlap>.69
  rows.append({'OEM_stem_travel_mm':travel,'pusher_down_from_upper_stop_mm':delta,
               'guide_axial_overlap_mm':overlap,'intersection_checks':len(other_checks)+1})
 motion.append({'pusher':cap.Name,'states':rows})
continuous_press=[]
# Exact vertical swept cylinders/annuli enlarged by a0.30mm lateral disk.
# This covers every coaxial downward state, including all lost motion,
# and every permitted lateral translation, without sampling angle or stroke.
for cap,act,(x,y) in zip(pushers,actuators,positions):
 down=gap+.4
 skirt=cyl(3.9,3.6-down,.9+down,x,y).cut(cyl(2.9,3.59-down,.92+down,x,y))
 flange=cyl(3.9,4.3-down,.2+down,x,y)
 head=cyl(3.0,4.3-down,.6+down,x,y)
 sweep=skirt.fuse(flange).fuse(head)
 for other in all_shapes:
  if other in [cap,act]:continue
  v=sweep.common(other.Shape).Volume;assert v<1e-7,('continuous press',cap.Name,other.Name,v)
  continuous_press.append({'pusher':cap.Name,'fixed':other.Name,'intersection_mm3':v})
# Exact +Z swept new guide bodies are prisms; verifies the entire new feature path.
continuous=[]
for j,((x,y),guide) in enumerate(zip(positions,guides)):
 sweep=cyl(4.3,2.8,6.7,x,y).cut(cyl(3.9,2.79,6.72,x,y))
 for other in all_shapes:
  if other.Name=='UpperShell' or other in pushers or other.Name.endswith('HorizontalScrew'):continue
  v=sweep.common(other.Shape).Volume;assert v<1e-7,('guide removal',j,other.Name,v)
  continuous.append({'guide':j+1,'fixed':other.Name,'intersection_mm3':v})
lid_removal=[]
for rise in [i*.1 for i in range(11)]+[1.5,2.,3.,4.,5.]:
 moving=lid.Shape.copy();moving.translate(V(0,0,rise))
 for other in all_shapes:
  if other.Name=='UpperShell' or other in pushers or other.Name.endswith('HorizontalScrew'):continue
  v=moving.common(other.Shape).Volume;assert v<1e-7,('lid removal sampled',rise,other.Name,v)
  lid_removal.append({'rise_mm':rise,'fixed':other.Name,'intersection_mm3':v})
doc.recompute();target=OUT/'alps-actuator-study.FCStd';doc.saveAs(str(target))
for stem,obj in [('lower-eight-supports-DRAFT',base),('upper-guides-DRAFT',lid),('button-guided-DRAFT',pushers[0])]:
 obj.Shape.exportStep(str(OUT/(stem+'.step')))
 mesh=Mesh.Mesh(obj.Shape.tessellate(.03));assert mesh.isSolid();mesh.write(str(OUT/(stem+'.stl')))
scene=[]
names={'LowerShell','UpperShell','NativeALPSRC_PCB','NominalUSB4500','UnselectedBatteryVolume',
       *[o.Name for o in new_bodies],*[o.Name for o in actuators],*[o.Name for o in pushers]}
for o in all_shapes:
 if o.Name not in names:continue
 vs,fs=o.Shape.tessellate(.06);scene.append({'name':o.Name,'vertices':[[v.x,v.y,v.z] for v in vs],'faces':fs})
(OUT/'scene-mesh.json').write_text(json.dumps(scene,separators=(',',':')))
report={'status':'NOMINAL_GUIDED_DIRECT_ACTUATION_AND_EIGHT_SUPPORTS_PASS','design_ready':False,'print_ready':False,
 'object_count':len(all_shapes),'FCu_z_mm':zcu,'PCB_z_shift_from_previous_mm':dz,
 'support_top_z_mm':.7,'support_above_floor_mm':.3,'support_witnesses':support_witness,
 'nominal_pusher_lost_motion_mm':gap,'pusher_maximum_size_xyz_mm':[7.2,7.2,1.3],
 'head_to_hole_radial_gap_mm':.3,'skirt_to_sleeve_radial_gap_mm':.3,
 'actuation_force_reference_N':5.1,'motion':motion,'nominal_intersection_checks':checks,
 'continuous_press_plus_lateral_disk_checks':continuous_press,
 'continuous_new_guide_removal_checks':continuous,'sampled_whole_lid_removal_checks':lid_removal,
 'limits':['Nominal ALPS geometry, no certified maximum height/body tolerance',
           'Button internal stop at OEM test force5.1N; no external overload stop or repeated force qualification',
           'Guide motion coaxial only: no friction, roughness, tilt or return-force proof',
           'FDM and support datum tolerance, mask topology, PCB upward retention and load capacity remain open',
           'Continuous +Z proof covers added guides only, not complete lid screw/tool access',
           'Battery and other inherited component envelopes still conditional'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC,NATIVE,STEP,
   ROOT/'docs/datasheets/yageo-rc-series.pdf',ROOT/'docs/datasheets/alps-skrpace010-spec.pdf']}}
(OUT/'assembly-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'objects':len(all_shapes),'nominal_checks':len(checks),
 'motion_states':sum(len(r['states']) for r in motion),'new_guide_swept_checks':len(continuous),'gap_mm':gap},indent=2))
