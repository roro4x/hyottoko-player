"""Three holeless bottom supports; nominal masked-substrate datum only."""
from pathlib import Path
import hashlib,json,math
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'mechanical/mount-site-study'
SITES=OUT/'mount-sites.json'
SOURCE=ROOT/'mechanical/closed-case-study/whole-card-case-study.FCStd'
STACK=ROOT/'hardware/stackup-study/stackup.json'
ASSEMBLY=ROOT/'mechanical/closed-case-study/assembly-check.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bb(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
sites=json.loads(SITES.read_text());stack=json.loads(STACK.read_text());assembly=json.loads(ASSEMBLY.read_text())
for name,h in sites['source_sha256'].items():assert sha(ROOT/name)==h,name
assert not sites['main_pcb_modified']
source_hash=sha(SOURCE)
doc=App.openDocument(str(SOURCE))
base=doc.getObject('LowerShell'); lid=doc.getObject('UpperShell')
pcb=doc.getObject('DiagnosticPCB_WithNotch')
native_bottom=pcb.Shape.BoundBox.ZMin
# Supports intentionally lie under bare FR4, with no B.Cu under the footprint.
# Consequently use mask-above-SUBSTRATE, not the uniform mask-above-copper
# proxy. This remains CAD topology, not an accepted fab coating tolerance.
contact_z=native_bottom-stack['mask_above_substrate_mm']
uniform_proxy_z=assembly['native_full_copper_plane_mm']-stack['copper_and_dielectric_sum_mm']-stack['cad_uniform_mask_proxy_mm']
selected=sites['holeless_bottom_support_screen']['sites'][:3]
assert len({tuple(s['center_kicad_xy_mm']) for s in selected})==3
original_base=base.Shape.copy();posts=[];patches=[];checks=[]
for index,site in enumerate(selected,1):
 x,y=site['center_kicad_xy_mm']; y=-y
 assert site['post_edge_to_bottom_copper_mm']>=.2-1e-8
 assert site['peg_reserve_gap_mm']>=.2
 post=Part.makeCylinder(1.5,contact_z-.39,App.Vector(x,y,.39))
 patch=Part.makeCylinder(1.5,stack['mask_above_substrate_mm'],App.Vector(x,y,contact_z))
 # A 1um witness enters the true native PCB at the support location. This
 # rejects a support placed in a PCB hole or outside its actual outline.
 witness=Part.makeCylinder(1.5,.001,App.Vector(x,y,native_bottom))
 coverage=witness.common(pcb.Shape).Volume/witness.Volume
 assert coverage>.999999,(index,coverage)
 posts.append(post);patches.append(patch)
 obj=doc.addObject('PartDesign::Feature','LocalBareMaskPatch'+str(index));obj.Shape=patch
 obj.Label='ASSUMED local underside mask; nominal substrate datum only'
 for other in list(doc.Objects):
  if other.Name in ['LowerShell',obj.Name] or not hasattr(other,'Shape'):continue
  hit=post.common(other.Shape).Volume
  assert hit<1e-7,(index,other.Name,hit)
  checks.append({'support':index,'object':other.Name,'intersection_mm3':hit})
 assert post.common(patch).Volume<1e-8
base.Shape=original_base.multiFuse(posts).removeSplitter()
base.Label='Lower shell + three nominal bare-substrate supports; NOT qualified retention'
assert base.Shape.isValid() and len(base.Shape.Solids)==1
assert base.Shape.common(lid.Shape).Volume<1e-8
assert bb(base.Shape)==bb(original_base)
doc.recompute()
target=OUT/'bottom-support-study.FCStd';doc.saveAs(str(target))
step=OUT/'supported-lower-shell.step';base.Shape.exportStep(str(step))
mesh=Mesh.Mesh(base.Shape.tessellate(.03));assert mesh.isSolid()
mesh.write(str(OUT/'supported-lower-shell-DRAFT.stl'))
reloaded=Part.read(str(step));assert reloaded.isValid() and len(reloaded.Solids)==1
assert abs(reloaded.Volume-base.Shape.Volume)<1e-5
App.closeDocument(doc.Name)
saved=App.openDocument(str(target));saved_base=saved.getObject('LowerShell').Shape
assert saved_base.isValid() and abs(saved_base.Volume-reloaded.Volume)<1e-5
saved_mesh=Mesh.Mesh(str(OUT/'supported-lower-shell-DRAFT.stl'));assert saved_mesh.isSolid()
assert sha(SOURCE)==source_hash
# Bottom-datum tolerance envelope. These print errors are explicit stress
# scenarios, not claimed capability of an unspecified printer or material.
top_cu=assembly['native_full_copper_plane_mm']; roof=4.5;module_max=2.65
scenarios=[]
for support_error,roof_error in [(0,0),(.025,.025),(.05,.05),(.1,.1)]:
 board_error=stack['factory_thickness_tolerance_mm']
 gap=roof-roof_error-(top_cu+support_error+board_error+module_max)
 scenarios.append({'support_positive_height_error_mm':support_error,'roof_inward_error_mm':roof_error,
                   'board_positive_thickness_scenario_mm':board_error,'module_to_roof_min_gap_mm':gap,
                   'passes_assumed_0p2_gap':gap>=.2-1e-9})
report={'status':'NOMINAL_HOLELESS_BOTTOM_SUPPORT_STUDY','design_ready':False,'print_ready':False,
 'main_pcb_modified':False,'retention_designed':False,'mask_topology_factory_qualified':False,
 'support_count':3,'support_diameter_mm':3.,'support_centers_kicad_xy_mm':[s['center_kicad_xy_mm'] for s in selected],
 'native_pcb_dielectric_bottom_z_mm':native_bottom,'nominal_bare_mask_contact_z_mm':contact_z,
 'support_above_floor_mm':contact_z-.4,'incorrect_uniform_proxy_contact_z_mm':uniform_proxy_z,
 'uniform_proxy_would_leave_gap_mm':contact_z-uniform_proxy_z,
 'pcb_top_copper_z_mm':top_cu,'nominal_esp_module_to_roof_gap_mm':roof-top_cu-module_max,
 'bottom_datum_tolerance_scenarios':scenarios,
 'combined_positive_support_and_inward_roof_error_budget_for_0p2_gap_mm':roof-top_cu-module_max-.2-stack['factory_thickness_tolerance_mm'],
 'post_vs_other_object_checks':checks,'post_conflicts':[],
 'case_outer_bbox_unchanged':True,'lower_shell_roundtrip_valid':True,'stl_roundtrip_closed':True,
 'limits':['Three supports demonstrate a nominal bottom datum only; they do not hold the PCB or close the lid',
           'Nominal mask-above-bare-substrate thickness is not a guaranteed fabrication datum or tolerance',
           'Supports are not layer-height quantized; FDM support height/flatness and panel warpage remain unqualified',
           'Support triangle does not prove PCB deflection, button/USB load capacity or absence of rocking',
           'PCB USB notch is still diagnostic only; all prior USB and battery limitations remain',
           'The 0.2mm roof clearance is an engineering criterion, not a component or printing guarantee'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SITES,SOURCE,STACK,ASSEMBLY]},
 'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [target,step,OUT/'supported-lower-shell-DRAFT.stl']}}
(OUT/'bottom-support-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({key:report[key] for key in ['status','support_centers_kicad_xy_mm','support_above_floor_mm','uniform_proxy_would_leave_gap_mm','combined_positive_support_and_inward_roof_error_budget_for_0p2_gap_mm']},indent=2),flush=True)
