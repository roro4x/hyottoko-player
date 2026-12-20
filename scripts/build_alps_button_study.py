"""PCB candidate with OEM SKRPACE010 lands; no change to frozen source boards."""
from pathlib import Path
import copy, hashlib, json, shutil, uuid
import pcbnew as k
from sexp import loads, dumps, child, children, Atom

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'hardware/alps-button-study';OUT.mkdir(exist_ok=True)
LIB=OUT/'HyottokoAlps.pretty';LIB.mkdir(exist_ok=True)
SRC=ROOT/'hardware/oem-edge-usb-study/oem-edge/hyottoko-usb-cut.kicad_pcb'
DEST=OUT/'hyottoko-alps.kicad_pcb'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def A(x):return Atom(str(x))
positions={'1':(-2.075,-1.075),'2':(2.075,-1.075),'3':(-2.075,1.075),'4':(2.075,1.075)}
fp=loads('''(footprint "SW_ALPS_SKRPACE010_CANDIDATE" (version 20260306) (generator "hyottoko")
 (layer "F.Cu") (attr smd)
 (descr "SKRPACE010 OEM web drawing; top-view pin numbers; current maximum dimensions not qualified")
 (fp_rect (start -3 -2.1) (end 3 2.1) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
 (fp_rect (start -2.1 -1.6) (end 2.1 1.6) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
 (fp_circle (center 0 0) (end 1.1 0) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab")))''')
for no,(x,y) in positions.items():
 fp.append(loads(f'(pad "{no}" smd rect (at {x} {y}) (size 1.05 0.65) (layers "F.Cu" "F.Paste" "F.Mask"))'))
(LIB/'SW_ALPS_SKRPACE010_CANDIDATE.kicad_mod').write_text(dumps(fp)+'\n')
tree=loads(SRC.read_text());tails=[];records=[]
for index,old in enumerate(tree):
 if not isinstance(old,list) or not old or old[0]!='footprint':continue
 props={x[1]:x for x in children(old,'property')};ref=props['Reference'][2]
 if ref not in ['SW3','SW4','SW5','SW6','SW7']:continue
 origin=child(old,'at');ox,oy=map(float,origin[1:3]);assert len(origin)==3 or float(origin[3])==0
 oldpads={p[1]:p for p in children(old,'pad') if p[1]}
 new=copy.deepcopy(fp);new[1]='HyottokoAlps:SW_ALPS_SKRPACE010_CANDIDATE'
 for name in ['at','uuid','path','sheetname','sheetfile']:
  node=child(old,name)
  if node:new.append(copy.deepcopy(node))
 for prop in props.values():new.append(copy.deepcopy(prop))
 for p in children(new,'property'):
  if p[1]=='Value':p[2]='SKRPACE010'
  if p[1]=='Datasheet':p[2]='https://tech.alpsalpine.com/e/products/detail/SKRPACE010/'
 # Number3 is lower-left on ALPS top drawing, versus lower-right in old custom FP.
 # Both lower contacts are GND; retain physical corner identity and route there.
 mapping={'1':'1','2':'2','3':'4','4':'3'}
 for p in children(new,'pad'):
  prior=oldpads[mapping[p[1]]]
  p.append(copy.deepcopy(child(prior,'net')))
  uid=child(prior,'uuid')
  if uid:p.append(copy.deepcopy(uid))
  x,y=map(float,child(prior,'at')[1:3]);nx,ny=positions[p[1]]
  net=copy.deepcopy(child(prior,'net'))
  tail=[A('segment'),[A('start'),A(ox+x),A(oy+y)],[A('end'),A(ox+nx),A(oy+ny)],
        [A('width'),A(.2)],[A('layer'),'F.Cu'],net[:2],
        [A('uuid'),str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/alps/'+ref+'/'+p[1]))]]
  tails.append(tail)
 records.append({'ref':ref,'origin_mm':[ox,oy],'pad_numbers_to_old_physical_corner':mapping,
                 'old_NPTH_holes_removed':2,'nominal_height_mm':2.5})
 tree[index]=new
assert len(records)==5 and len(tails)==20
tree.extend(tails);DEST.write_text(dumps(tree)+'\n')
for suffix in ['.kicad_pro','.kicad_dru']:shutil.copyfile(SRC.with_suffix(suffix),DEST.with_suffix(suffix))
(OUT/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "HyottokoAlps") (type "KiCad") (uri "${KIPRJMOD}/HyottokoAlps.pretty") (options "") (descr "ALPS candidate OEM lands")) (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/../rev-c/libraries/Hyottoko.pretty") (options "") (descr "Existing source footprints")))\n')
b=k.LoadBoard(str(DEST));k.ZONE_FILLER(b).Fill(b.Zones());k.SaveBoard(str(DEST),b)
report={'design_ready':False,'replacement_adopted_in_main':False,'board':str(DEST.relative_to(ROOT)),
        'board_sha256':sha(DEST),'buttons':records,'added_tail_segments':20,
        'contact_pairs':[['1','2'],['3','4']],
        'land_derivation_mm':{'x_centres':(5.2+3.1)/4,'y_centres':(2.8+1.5)/4,
                              'pad_width':(5.2-3.1)/2,'pad_height':(2.8-1.5)/2},
        'limits':['USB edge process exception inherited, still unapproved',
                  'No schematic regeneration or actuator qualification',
                  '10nF directly across switch requires capacitive discharge/current assessment; RC not redesigned'],
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [SRC,Path(__file__),
           ROOT/'docs/research/sources/alps-button-study-2026-10-22/land.gif',
           ROOT/'docs/research/sources/alps-button-study-2026-10-22/circuit.gif']}}
(OUT/'variant-input.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'buttons':len(records),'added_tail_segments':len(tails),'board':report['board']},indent=2))
