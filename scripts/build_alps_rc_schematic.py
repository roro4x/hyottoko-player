"""Copy current full schematic, update five switches and insert resistor channels."""
from pathlib import Path
import copy,csv,hashlib,json,shutil,uuid
from sexp import loads,dumps,child,children,Atom as A

ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'hardware/rev-c'
OUT=ROOT/'hardware/alps-rc-study/schematic';OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
inputs=list(SRC.glob('*.kicad_sch'))+[SRC/'connectivity.json',SRC/'libraries/Hyottoko.kicad_sym']
hashes={str(p.relative_to(ROOT)):sha(p) for p in inputs}
for p in SRC.glob('*.kicad_sch'):shutil.copyfile(p,OUT/p.name)
for name in ['hyottoko-bt-rev-c.kicad_pro','fp-lib-table','sym-lib-table']:shutil.copyfile(SRC/name,OUT/name)
shutil.copytree(SRC/'libraries',OUT/'libraries',dirs_exist_ok=True)
shutil.copytree(ROOT/'hardware/alps-button-study/HyottokoAlps.pretty',OUT/'libraries/HyottokoAlps.pretty',dirs_exist_ok=True)
(OUT/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/libraries/Hyottoko.pretty") (options "") (descr "Source")) (lib (name "HyottokoAlps") (type "KiCad") (uri "${KIPRJMOD}/libraries/HyottokoAlps.pretty") (options "") (descr "ALPS candidate")))\n')
parts=json.loads((SRC/'connectivity.json').read_text())
channel=json.loads((ROOT/'hardware/alps-rc-study/variant-input.json').read_text())['channels']
tree=loads((OUT/'storage_controls.kicad_sch').read_text());libs=child(tree,'lib_symbols')
original=next(s for s in children(libs,'symbol') if s[1]=='Hyottoko:PTS841_GKP')
button=copy.deepcopy(original);button[1]='Hyottoko:ALPS_SKRPACE010_4P'
for s in children(button,'symbol'):s[1]=s[1].replace('PTS841_GKP','ALPS_SKRPACE010_4P')
for p in children(button,'property'):
 if p[1]=='Footprint':p[2]='HyottokoAlps:SW_ALPS_SKRPACE010_CANDIDATE'
 if p[1]=='Datasheet':p[2]='https://tech.alpsalpine.com/e/products/detail/SKRPACE010/'
 if p[1]=='Description':p[2]='ALPS top actuation, pairs1-2 and3-4; no locator holes; candidate'
 if p[1]=='ki_fp_filters':p[2]='SW_ALPS_SKRPACE010_CANDIDATE'
libs.remove(original);libs.append(button)
library=loads((OUT/'libraries/Hyottoko.kicad_sym').read_text())
local=copy.deepcopy(button);local[1]='ALPS_SKRPACE010_4P';library.append(local)
(OUT/'libraries/Hyottoko.kicad_sym').write_text(dumps(library)+'\n')
def identify(s):return {p[1]:p for p in children(s,'property')}
def transform(node,dx,dy,ref):
 if not isinstance(node,list) or not node:return
 if node[0]=='uuid':node[1]=str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/alps-rc/'+ref+'/'+node[1]));return
 if node[0] in ['at','xy']:
  node[1]=round(float(node[1])+dx,4);node[2]=round(float(node[2])+dy,4)
 for x in node:transform(x,dx,dy,ref)
for rec in channel:
 sw,ref,net,sw_net=rec['switch'],rec['resistor'],rec['gpio_net'],rec['switch_net']
 sym=next(s for s in children(tree,'symbol') if identify(s)['Reference'][2]==sw);props=identify(sym)
 x,y=map(float,child(sym,'at')[1:3]);child(sym,'lib_id')[1]=button[1]
 props['Value'][2]='SKRPACE010';props['MPN'][2]='SKRPACE010'
 child(props['Reference'],'at')[1:3]=[round(x-3.81,4),round(y-5.08,4)]
 child(props['Value'],'at')[1:3]=[round(x-5.08,4),round(y+5.08,4)]
 props['Footprint'][2]='HyottokoAlps:SW_ALPS_SKRPACE010_CANDIDATE'
 props['Datasheet'][2]='https://tech.alpsalpine.com/e/products/detail/SKRPACE010/'
 props['Qualification'][2]='Eicom pack10 retail offer; actuator/maximum dimensional tolerance open'
 labels=[l for l in children(tree,'global_label') if l[1]==net and abs(float(child(l,'at')[2])-y)<1e-8]
 assert len(labels)==1;labels[0][1]=sw_net
 part=next(p for p in parts if p['reference']==sw)
 part.update(value=props['Value'][2],mpn='SKRPACE010',library_id=button[1],footprint=props['Footprint'][2],qualification=props['Qualification'][2])
 part['pins'].update({'1':sw_net,'2':sw_net})
 # Clone proven resistor symbol/wire/label geometry from the same column.
 pull_ref='R'+str(19+int(sw[2:])-3)
 pull=next(s for s in children(tree,'symbol') if identify(s)['Reference'][2]==pull_ref)
 px,py=map(float,child(pull,'at')[1:3]);dx,dy=25.4,30.48
 new=copy.deepcopy(pull);transform(new,dx,dy,ref);pr=identify(new)
 for key,value in [('Reference',ref),('Value','330 1%'),('MPN','RC0402FR-07330RL'),
                   ('Footprint','Resistor_SMD:R_0402_1005Metric'),
                   ('Qualification','Series RC discharge limiter; Eicom retail; passive model only')]:pr[key][2]=value
 pr['Datasheet'][2]='https://www.yageogroup.com/component-documentation/download/specsheet/RC0402FR-07330RL'
 for inst in children(child(new,'instances'),'project'):
  for path in children(inst,'path'):child(path,'reference')[1]=ref
 tree.append(new)
 wires=[]
 for w in children(tree,'wire'):
  pts=children(child(w,'pts'),'xy')
  if any(abs(float(p[1])-px)<1e-8 and min(abs(float(p[2])-(py-3.81)),abs(float(p[2])-(py+3.81)))<1e-8 for p in pts):wires.append(w)
 assert len(wires)==2,(ref,len(wires))
 for w in wires:
  nw=copy.deepcopy(w);transform(nw,dx,dy,ref);tree.append(nw)
  points={tuple(map(float,p[1:3])) for p in children(child(w,'pts'),'xy')}
  labels=[l for l in children(tree,'global_label') if tuple(map(float,child(l,'at')[1:3])) in points]
  assert len(labels)==1
  nl=copy.deepcopy(labels[0]);transform(nl,dx,dy,ref)
  nl[1]=net if labels[0][1]=='+3V3' else sw_net;tree.append(nl)
 item=copy.deepcopy(next(p for p in parts if p['reference']==pull_ref))
 item.update(reference=ref,value='330 1%',mpn='RC0402FR-07330RL',footprint='Resistor_SMD:R_0402_1005Metric',
             qualification=pr['Qualification'][2],pins={'1':net,'2':sw_net})
 parts.append(item)
child(child(tree,'title_block'),'rev')[1]='ALPS-RC-CANDIDATE'
(OUT/'storage_controls.kicad_sch').write_text(dumps(tree)+'\n')
(OUT/'connectivity.json').write_text(json.dumps(parts,indent=2)+'\n')
with (OUT/'bom-draft.csv').open('w') as f:
 writer=csv.writer(f);writer.writerow(['Reference','Value','MPN','Footprint','Sheet','Qualification'])
 for p in parts:writer.writerow([p.get(k,'') for k in ['reference','value','mpn','footprint','sheet','qualification']])
for name,digest in hashes.items():assert sha(ROOT/name)==digest,name
(OUT/'source-input.json').write_text(json.dumps({'design_ready':False,'source_sha256':hashes,'new_resistors':5,'changed_switches':5},indent=2)+'\n')
print(json.dumps({'parts':len(parts),'new_resistors':5,'changed_switches':5}))
