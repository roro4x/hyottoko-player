"""Project land patterns from visually reviewed TI package examples, mm.
No fabricated mechanical accuracy: F.Fab is nominal, courtyard conservative,
and manufacturer maximum height is recorded separately. No 3D model implied.
"""
from pathlib import Path
import json,hashlib
from sexp import loads,dumps

def build(destination):
 r=Path(__file__).resolve().parents[1]
 definitions=[
  ('TI_DDC0006A',6,2.7,1.1,1.1,'tlv6710.pdf',26,'4214841/E 08/2024'),
  ('TI_DBV0006A',6,2.6,1.1,1.45,'tps3808.pdf',37,'4214840/G 08/2024'),
  ('TI_DBV0005A',5,2.6,1.1,1.45,'sn74lvc1g06.pdf',25,'4214839/K 08/2024'),
  ('TI_DBZ0003A',3,2.1,1.3,1.12,'lm4040-n.pdf',78,'4214838/F 08/2024')]
 destination.mkdir(parents=True,exist_ok=True);records=[]
 for name,pins,row,px,height,doc,page,drawing in definitions:
  half=row/2
  positions={1:(-half,-.95),2:(-half,0),3:(-half,.95),4:(half,.95),5:(half,-.95)}
  if pins==6:positions[5]=(half,0);positions[6]=(half,-.95)
  if pins==3:positions={1:(-half,-.95),2:(-half,.95),3:(half,0)}
  bodyx=.65 if pins==3 else .8
  fp=loads(f'''(footprint "{name}" (version 20260306) (generator "hyottoko-native-generator") (layer "F.Cu") (attr smd)
   (descr "TI {drawing}; land example. Maximum package height {height}mm; assembly and 3D qualification pending")
   (solder_mask_margin 0.05)
   (fp_rect (start {-bodyx} -1.45) (end {bodyx} 1.45) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
   (fp_rect (start -2.15 -2.05) (end 2.15 2.05) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
   (fp_circle (center -1.7 -1.6) (end -1.6 -1.6) (stroke (width 0.1) (type default)) (fill none) (layer "F.SilkS"))
   (fp_text user "{name}" (at 0 2.6) (layer "F.Fab") (effects (font (size 0.45 0.45) (thickness 0.07)))))''')
  for no,(x,y) in positions.items():
   fp.append(loads(f'(pad "{no}" smd roundrect (at {x} {y}) (size {px} 0.6) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.0833333333))'))
  path=destination/(name+'.kicad_mod');path.write_text(dumps(fp)+'\n')
  records.append(dict(footprint='Hyottoko:'+name,pins=pins,row_spacing_mm=row,pad_size_mm=[px,.6],pitch_mm=.95,
   max_package_height_mm=height,source='docs/datasheets/'+doc,source_page=page,drawing=drawing,
   source_sha256=hashlib.sha256((r/'docs/datasheets'/doc).read_bytes()).hexdigest(),
   footprint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
   local_top_z_mm=round(1.53+.1+height,3),local_roof_gap_mm=round(4.5-1.53-.1-height,3)))
 return records
if __name__=='__main__':
 r=Path(__file__).resolve().parents[1];h=r/'hardware/blocks/temperature_guard'
 records=build(h/'libraries/Hyottoko.pretty')
 print(json.dumps(records,indent=2))
