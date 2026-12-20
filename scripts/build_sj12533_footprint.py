"""Create local KiCad land candidate from dimensioned/OEM STEP evidence."""
from pathlib import Path
import json,hashlib
from sexp import loads,dumps
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'hardware/stm32-jack25'
evidence=BASE/'sj12533-land-evidence.json';data=json.loads(evidence.read_text())
OUT=BASE/'libraries/Hyottoko.pretty';OUT.mkdir(parents=True,exist_ok=True)
name='Jack_2.5mm_SJ1-2533-SMT-TR_Current_DRAFT'
f=loads(f'(footprint "{name}" (version 20260206) (generator "hyottoko-jack25") (layer "F.Cu") (descr "SJ1-2533-SMT-TR; 2024 OEM drawing land sizes; row centres from OEM STEP. Nominal coverage checked. NOT FOR FABRICATION") (tags "TRS 2.5mm current PCN") (attr smd))')
for key,value,y,layer in [('Reference','REF**',-6.5,'F.SilkS'),('Value','SJ1-2533-SMT-TR',6.5,'F.Fab')]:
 f.append(loads(f'(property "{key}" "{value}" (at 4 {y}) (layer "{layer}") (effects (font (size .8 .8) (thickness .12))))'))
for row in data['contacts']:
 x,y=row['x_mm'],row['y_mm'];pin=row['pin']
 f.append(loads(f'(pad "{pin}" smd rect (at {x} {y}) (size 1.4 2.5) (layers "F.Cu" "F.Paste" "F.Mask"))'))
for row in data['holes']:
 x,y,d=row['x_mm'],row['y_mm'],row['diameter_mm']
 f.append(loads(f'(pad "" np_thru_hole circle (at {x} {y}) (size {d} {d}) (drill {d}) (layers "*.Cu" "*.Mask"))'))
f.append(loads('(fp_rect (start -1.45 -5.55) (end 11.0 5.8) (stroke (width .05) (type default)) (fill none) (layer "F.CrtYd"))'))
f.append(loads('(fp_rect (start 0 -3.65) (end 10.4 4.10) (stroke (width .1) (type default)) (fill none) (layer "F.Fab"))'))
f.append(loads('(fp_line (start -1.2 -1.3) (end -1.2 1.3) (stroke (width .15) (type default)) (layer "Dwgs.User"))'))
f.append(loads('(fp_text user "PLUG <- / CASE DATUM PENDING" (at 4 7.7) (layer "Dwgs.User") (effects (font (size .7 .7) (thickness .1))))'))
f.append(loads('(model "${KIPRJMOD}/libraries/models/SJ1-2533-SMT-TR-oriented.step" (offset (xyz 0 0 .05)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))'))
target=OUT/(name+'.kicad_mod');target.write_text(dumps(f)+'\n')
(BASE/'fp-lib-table').write_text('(fp_lib_table (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/libraries/Hyottoko.pretty") (options "") (descr "Local wired2.5 candidate")))\n')
(BASE/'footprint-generation.json').write_text(json.dumps(dict(status='LOCAL_FOOTPRINT_GENERATED',design_ready=False,
 source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [evidence,Path(__file__)]},
 footprint_sha256=hashlib.sha256(target.read_bytes()).hexdigest()),indent=2)+'\n')
print(target)
