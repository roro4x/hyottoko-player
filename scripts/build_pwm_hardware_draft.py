"""Apply the documented fixed-frequency candidate to the integrated native project."""
from pathlib import Path
import hashlib,json,shutil,csv
import pcbnew as k
from sexp import loads,dumps,children,child
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'hardware/integrated-draft';OUT=ROOT/'hardware/pwm-draft';NAME='hyottoko-player-draft'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for rel in ['hardware/integrated-draft/artifact-manifest.json','simulation/power-mode-diagnostic/artifact-manifest.json']:
 m=json.loads((ROOT/rel).read_text())
 for p,h in m['files'].items():assert sha(ROOT/p)==h,p
OUT.mkdir(exist_ok=True)
for p in SRC.iterdir():
 if p.is_file() and (p.suffix in ['.kicad_pro','.kicad_pcb','.kicad_sch','.kicad_dru'] or p.name in ['fp-lib-table','sym-lib-table','bom-draft.csv','connectivity.json']):shutil.copy2(p,OUT/p.name)
shutil.copytree(SRC/'libraries',OUT/'libraries',dirs_exist_ok=True)
qualification='PS/SYNC tied to VSYS (VIN), forced fixed frequency; isolated typical-model load-step verified; full supply, light-load and RF qualification open'
sp=OUT/'power.kicad_sch';s=loads(sp.read_text())
label=next(x for x in children(s,'global_label') if x[1]=='GND' and list(map(float,child(x,'at')[1:3]))==[143.51,160.02])
label[1]='VSYS'
sym=next(x for x in children(s,'symbol') if any(p[1:3]==['Reference','U3'] for p in children(x,'property')))
next(p for p in children(sym,'property') if p[1]=='Qualification')[2]=qualification
sp.write_text(dumps(s)+'\n')
parts=json.loads((OUT/'connectivity.json').read_text());u=next(x for x in parts if x['reference']=='U3');assert u['pins']['7']=='GND'
u['pins']['7']='VSYS';u['qualification']=qualification;(OUT/'connectivity.json').write_text(json.dumps(parts,indent=2)+'\n')
with (OUT/'bom-draft.csv').open(newline='') as f:reader=csv.DictReader(f);fields=reader.fieldnames;bom=list(reader)
next(x for x in bom if x['Reference']=='U3')['Qualification']=qualification
with (OUT/'bom-draft.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(bom)
bp=OUT/(NAME+'.kicad_pcb');tree=loads(bp.read_text())
fp=next(f for f in children(tree,'footprint') if any(p[1:3]==['Reference','U3'] for p in children(f,'property')))
pad=next(p for p in children(fp,'pad') if p[1]=='7');assert child(pad,'net')[1]=='GND'
child(pad,'net')[1]='VSYS';next(p for p in children(fp,'property') if p[1]=='Qualification')[2]=qualification
ground=next(t for t in children(tree,'segment') if child(t,'uuid')[1]=='7a2db5e3-c5d8-4ff2-bc2e-37cffd2a4f4b')
assert child(ground,'net')[1]=='GND' and child(ground,'layer')[1]=='F.Cu'
removed=[child(ground,'uuid')[1]];tree.remove(ground)
# Shift only the VINA bypass capacitor0.5mm right, keeping its ground via outside paste.
c5=next(f for f in children(tree,'footprint') if any(p[1:3]==['Reference','C5'] for p in children(f,'property')))
assert list(map(float,child(c5,'at')[1:3]))==[26.,31.8];child(c5,'at')[1]=26.5
remove_ids=['731f1a48-5bb8-420c-bbba-de54bcbefbda','832f6cd5-4f6d-4e3b-b954-fa04f50c2c24',
 '7ecbad78-c637-4fe7-a79f-864dbd2979c9','9492abee-72bc-40a1-b10c-cf7858d607cc']
for t in list(children(tree,'segment')):
 points=[list(map(float,child(t,k)[1:3])) for k in ['start','end']]
 if child(t,'uuid')[1] in remove_ids or ([26.,32.575] in points and [26.,33.5] in points):
  removed.append(child(t,'uuid')[1]);tree.remove(t)
assert len(removed)==6
orphan=next(v for v in children(tree,'via') if child(v,'uuid')[1]=='4d626056-3187-4a6b-a75c-7678e74183d1')
assert child(orphan,'net')[1]=='GND';removed_vias=[child(orphan,'uuid')[1]];tree.remove(orphan)
usb_via=next(v for v in children(tree,'via') if list(map(float,child(v,'at')[1:3]))==[40.75,10.4])
assert child(usb_via,'net')[1]=='VBUS';child(usb_via,'at')[2]=10.35
usb_endpoints=0
for t in children(tree,'segment'):
 for key in ['start','end']:
  at=child(t,key)
  if list(map(float,at[1:3]))==[40.75,10.4]:
   assert child(t,'net')[1]=='VBUS';at[2]=10.35;usb_endpoints+=1
assert usb_endpoints>=2
bp.write_text(dumps(tree)+'\n')
b=k.LoadBoard(str(bp));vsys=b.FindNet('VSYS')
def xy(x,y):return k.VECTOR2I(k.FromMM(x),k.FromMM(y))
new=[]
for net,layer,a,z in [('VSYS',k.F_Cu,(25.5,29.2125),(25.5,30.05)),('VSYS',k.In2_Cu,(25.5,30.05),(25.5,24.5)),
 ('REG_VINA',k.F_Cu,(26.,29.2125),(26.,29.65)),('REG_VINA',k.F_Cu,(26.,29.65),(26.2,29.85)),
 ('REG_VINA',k.F_Cu,(26.2,29.85),(26.2,31.025)),('REG_VINA',k.F_Cu,(24.6,31.025),(26.5,31.025)),
 ('GND',k.F_Cu,(26.5,32.575),(26.,33.5))]:
 t=k.PCB_TRACK(b);t.SetStart(xy(*a));t.SetEnd(xy(*z));t.SetWidth(k.FromMM(.2));t.SetLayer(layer);t.SetNet(b.FindNet(net));b.Add(t)
 new.append({'uuid':t.m_Uuid.AsString(),'net':net,'layer':b.GetLayerName(layer),'start_mm':a,'end_mm':z,'width_mm':.2})
v=k.PCB_VIA(b);v.SetViaType(k.VIATYPE_THROUGH);v.SetPosition(xy(25.5,30.05));v.SetWidth(k.FromMM(.6));v.SetDrill(k.FromMM(.3));v.SetLayerPair(k.F_Cu,k.B_Cu);v.SetNet(vsys);b.Add(v)
k.ZONE_FILLER(b).Fill(b.Zones());k.SaveBoard(str(bp),b)
report={'status':'FIXED_FREQUENCY_HARDWARE_CANDIDATE_CREATED','design_ready':False,'print_ready':False,
 'changed_pin':{'reference':'U3','number':'7','function':'PS/SYNC','old_net':'GND','new_net':'VSYS'},
 'removed_tracks':removed,'removed_orphan_ground_vias':removed_vias,'new_tracks':new,'new_via':{'uuid':v.m_Uuid.AsString(),'xy_mm':[25.5,30.05],'pad_mm':.6,'drill_mm':.3},
 'moved_VBUS_via':{'uuid':child(usb_via,'uuid')[1],'old_xy_mm':[40.75,10.4],'new_xy_mm':[40.75,10.35],'attached_track_endpoints_moved':usb_endpoints,'reason':'Restore0.1mm nominal engineering via-to-paste reserve at C1'},
 'moved_footprints':{'C5':{'old_xy_mm':[26.,31.8],'new_xy_mm':[26.5,31.8]}},
 'ground_return':'U3.9 retains original direct ground connection to EP; redundant south branch and its orphan plane via removed',
 'new_components':0,'qualification':qualification,
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC/'artifact-manifest.json',ROOT/'simulation/power-mode-diagnostic/artifact-manifest.json']},
 'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [bp,sp,OUT/'bom-draft.csv',OUT/'connectivity.json']}}
(OUT/'variant-input.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k] for k in ['status','changed_pin','new_tracks']},indent=2))
