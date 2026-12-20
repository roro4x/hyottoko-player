"""Consolidate current schematic/PCB and link footprint instances without copper changes."""
from pathlib import Path
import hashlib,json,shutil,copy,uuid
from sexp import loads,dumps,child,children,Atom
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'hardware/alps-rc-study';OUT=ROOT/'hardware/integrated-draft'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest=json.loads((SRC/'artifact-manifest.json').read_text())
for rel,h in manifest['files'].items():assert sha(ROOT/rel)==h,rel
OUT.mkdir(exist_ok=True);sch=SRC/'schematic';name='hyottoko-player-draft'
for p in sch.glob('*.kicad_sch'):
 text=p.read_text();text=text.replace('(project "hyottoko-bt-rev-c"','(project "'+name+'"')
 target=OUT/(name+'.kicad_sch') if p.name=='hyottoko-bt-rev-c.kicad_sch' else OUT/p.name
 target.write_text(text)
for filename in ['fp-lib-table','sym-lib-table','bom-draft.csv','connectivity.json']:
 shutil.copy2(sch/filename,OUT/filename)
shutil.copytree(sch/'libraries',OUT/'libraries',dirs_exist_ok=True)
for suffix in ['.kicad_pro','.kicad_dru']:
 shutil.copy2(SRC/('hyottoko-alps-rc'+suffix),OUT/(name+suffix))
board=loads((SRC/'hyottoko-alps-rc.kicad_pcb').read_text());old_board=dumps(board)
rootuuid=child(loads((OUT/(name+'.kicad_sch')).read_text()),'uuid')[1]
nt=loads((sch/'hyottoko-alps-rc.net').read_text());components={child(c,'ref')[1]:c for c in children(child(nt,'components'),'comp')}
rows=[]
for fp in children(board,'footprint'):
 ref=next(p[2] for p in children(fp,'property') if p[1]=='Reference');comp=components[ref]
 assert child(fp,'path') is None
 sheet=child(child(comp,'sheetpath'),'tstamps')[1];symbol=child(comp,'tstamps')[1]
 # PCB links use the native exported sheet path plus symbol UUID, without the root document UUID.
 path=sheet+symbol
 fp.append([Atom('path'),path]);rows.append({'reference':ref,'instance_path':path})
 values={'Value':child(comp,'value')[1]}
 for field in children(child(comp,'fields'),'field'):
  key=child(field,'name')[1]
  if key not in ['Reference','Value','Footprint']:values[key]=str(field[-1]) if len(field)>2 else ''
 for key,value in values.items():
  prop=next((p for p in children(fp,'property') if p[1]==key),None)
  if prop is None:
   prop=copy.deepcopy(next(p for p in children(fp,'property') if p[1]=='Value'));prop[1]=key
   if child(prop,'uuid') is not None:child(prop,'uuid')[1]=str(uuid.uuid5(uuid.NAMESPACE_URL,ref+'/'+key))
   fp.append(prop)
  prop[2]=value
assert len(rows)==96 and len({r['instance_path'] for r in rows})==96
target=OUT/(name+'.kicad_pcb');target.write_text(dumps(board)+'\n')
# Exact S-expression identity after removing the new footprint paths.
check=loads(target.read_text())
def copper_identity(tree):
 tree=copy.deepcopy(tree)
 for fp in children(tree,'footprint'):
  fp[:]=[v for v in fp if not isinstance(v,list) or not v or v[0] not in ['path','property']]
 return dumps(tree)
assert copper_identity(check)==copper_identity(loads(old_board))
report={'status':'CONSOLIDATED_NATIVE_DRAFT_UUID_LINKS_ADDED','design_ready':False,'print_ready':False,
 'project_basename':name,'linked_footprints':96,'board_identical_except_instance_paths_and_text_fields':True,
 'schematic_symbol_UUIDs_preserved':True,'native_update_roundtrip_tested':False,'links':rows,
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC/'artifact-manifest.json',SRC/'hyottoko-alps-rc.kicad_pcb',sch/'hyottoko-alps-rc.net']},
 'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and 'roundtrip-check' not in p.parts and p.suffix not in ['.json']}}
(OUT/'consolidation-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','linked_footprints','board_identical_except_instance_paths_and_text_fields']},indent=2))
