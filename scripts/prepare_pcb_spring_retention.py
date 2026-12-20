"""Actual top copper clearance for contact shoes and current outline locator geometry."""
from pathlib import Path
import hashlib,json
import pcbnew as k

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/pcb-spring-retention';OUT.mkdir(exist_ok=True)
PCB=ROOT/'hardware/alps-rc-study/hyottoko-alps-rc.kicad_pcb';b=k.LoadBoard(str(PCB))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
top=[]
for f in b.GetFootprints():
 for p in f.Pads():
  if p.IsOnLayer(k.F_Cu):top.append((p.GetEffectiveShape(k.F_Cu),f.GetReference()+'/'+p.GetNumber()))
for t in b.GetTracks():
 if t.IsOnLayer(k.F_Cu):top.append((t.GetEffectiveShape(),t.GetNetname()))
assert not [z for z in b.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(k.F_Cu)]
shoes=[]
for x in [9.85,18.35,26.85,35.35]:
 p=k.SHAPE_POLY_SET();p.NewOutline()
 rect=[x-1,52.0,x+1,52.4]
 for X,Y in [(rect[0],rect[1]),(rect[2],rect[1]),(rect[2],rect[3]),(rect[0],rect[3])]:p.Append(k.FromMM(X),k.FromMM(Y))
 conflicts=[owner for s,owner in top if s.Collide(p,k.FromMM(.2))]
 assert not conflicts,(x,conflicts)
 shoes.append({'center_x_mm':x,'contact_region_kicad_xy_mm':rect,'top_copper_clearance_at_least_mm':.2})
front_rect=[28.,2.3,34.,2.7];p=k.SHAPE_POLY_SET();p.NewOutline()
for x,y in [(28,2.3),(34,2.3),(34,2.7),(28,2.7)]:p.Append(k.FromMM(x),k.FromMM(y))
assert not [owner for s,owner in top if s.Collide(p,k.FromMM(.2))]
geometry={'root_wall_u_mm':[-.4,0],'root_top_z_mm':3.1,'leaf_tip_u_mm':1.7,
          'leaf_bottom_z_mm':1.7,'leaf_top_z_mm':2.1,'root_fillet_radius_mm':.4,
          'shoe_center_u_z_mm':[1.5,1.7],'shoe_radius_mm':.2,'out_of_plane_width_mm':2.,
          'u_mapping':'CAD Y=-53.7+u; positive u points inward from rear wall',
          'root_clamp_reference':'z=3.1,u=-0.4..0; local rigid frame only'}
report={'design_ready':False,'shoes':shoes,'front_shoe':{'center_x_mm':31.,'width_mm':6.,'contact_region_kicad_xy_mm':front_rect,'top_copper_clearance_at_least_mm':.2},'spring_geometry':geometry,
        'side_locator_boxes_kicad_xyz_mm':[[47.5,25.5,.4,48.1,28.,1.6],[47.5,45.5,.4,48.1,48.,1.6]],
        'PCB_z_shift_from_alps_actuator_mm':-.1,'nominal_FCu_z_mm':1.39468,
        'nominal_bare_top_mask_z_mm':1.39016,'nominal_shoe_bottom_z_mm':1.5,
        'nominal_upward_free_gap_mm':1.5-1.39016,
        'PCB_bbox_kicad_xy_mm':[1.2,1.2,47.3,53.5],
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),PCB,ROOT/'mechanical/alps-actuator-study/assembly-check.json']}}
(OUT/'native-input.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'contact_shoes':len(shoes),'nominal_upward_free_gap_mm':report['nominal_upward_free_gap_mm']},indent=2))
