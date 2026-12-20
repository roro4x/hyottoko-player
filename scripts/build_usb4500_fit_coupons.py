"""Compare original GCT land row with the independent KiCad demo cutout.

Two diagnostic boards only. Does not qualify contact overlap or tool radii.
"""
from pathlib import Path
import json,hashlib
import pcbnew as k
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/fit-study';OUT.mkdir(parents=True,exist_ok=True)
reference=ROOT/'mechanical/components/usb4500-reference/GCT_USB4500-03-0-A_REVA.kicad_mod'
original=ROOT/'hardware/rev-c/libraries/Hyottoko.pretty/USB_C_GCT_USB4500_16P_MidMount_DRAFT.kicad_mod'
source=loads(reference.read_text());results=[]
def xy(p):return k.VECTOR2I(k.FromMM(p[0]),k.FromMM(p[1]))
def shape(board,start,end,mid=None):
 g=k.PCB_SHAPE(board);g.SetLayer(k.Edge_Cuts);g.SetWidth(k.FromMM(.05))
 if mid is None:g.SetShape(k.SHAPE_T_SEGMENT);g.SetStart(xy(start));g.SetEnd(xy(end))
 else:g.SetShape(k.SHAPE_T_ARC);g.SetArcGeometry(xy(start),xy(mid),xy(end))
 board.Add(g)
for name,path,origin in [('current-row',original,(20.,14.85)),('demo-row',reference,(20.,20.))]:
 board=k.BOARD();board.GetDesignSettings().SetBoardThickness(k.FromMM(.8))
 fp=k.FootprintLoad(str(path.parent),path.stem);assert fp
 fp.SetReference('J1');fp.SetFPID(k.LIB_ID('Hyottoko' if name=='current-row' else 'USBReference',path.stem))
 fp.SetPosition(xy(origin));fp.Reference().SetVisible(False);fp.Value().SetVisible(False);board.Add(fp)
 nets={}
 for p in fp.Pads():
  number=p.GetNumber()
  if number.startswith('S') or number in ['A1','B12','A12','B1','A1_B12','B1_A12']:net='GND'
  elif number in ['A4','B9','A9','B4','A4_B9','B4_A9']:net='VBUS'
  else:net='CONTACT_'+number
  if net not in nets:nets[net]=k.NETINFO_ITEM(board,net,len(nets)+1);board.Add(nets[net])
  p.SetNet(nets[net])
 if name=='current-row':
  # Reference milling graphics use a mechanical origin at the front slot row.
  # Both fixtures align on the SAME four slot centres, not on SMD centres.
  for item in source[1:]:
   if item[0] not in ['fp_line','fp_arc'] or child(item,'layer')[1]!='Edge.Cuts':continue
   def point(key):
    p=child(item,key);return (float(p[1])+20.,float(p[2])+20.)
   shape(board,point('start'),point('end'),point('mid') if item[0]=='fp_arc' else None)
 for a,b in [((8,7),(32,7)),((32,7),(32,21.6)),((32,21.6),(24.62,21.6)),
  ((15.38,21.6),(8,21.6)),((8,21.6),(8,7))]:shape(board,a,b)
 target=OUT/f'usb4500-{name}.kicad_pcb';k.SaveBoard(str(target),board)
 lands=[p for p in fp.Pads() if p.GetAttribute()==k.PAD_ATTRIB_SMD]
 slots=[p for p in fp.Pads() if p.GetAttribute()==k.PAD_ATTRIB_PTH]
 row_y={round(k.ToMM(p.GetPosition().y),6) for p in lands};assert len(row_y)==1
 assert sorted((round(k.ToMM(p.GetPosition().x),6),round(k.ToMM(p.GetPosition().y),6)) for p in slots)==[(14.38,16.),(14.38,20.),(25.62,16.),(25.62,20.)]
 gap=15.4-(next(iter(row_y))+.55)
 results.append({'case':name,'board':str(target.relative_to(ROOT)),
  'land_row_y_mm':next(iter(row_y)),'flat_rear_cut_y_mm':15.4,
  'nominal_land_edge_to_flat_cut_mm':round(gap,6),
  'land_pad_objects':len(lands),'slot_objects':len(slots),
  'slot_centres_mm':[(k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)) for p in slots],
  'board_sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
report={'status':'REFERENCE_DIFFERENCE_REQUIRES_REVIEW','design_ready':False,
 'scope':'Native comparison with mechanically aligned mounting slots; no 3D/case/contact-overlap proof',
 'cases':results,'observed_smd_row_shift_mm':.3,
 'interpretation':'Demo shifts SMD row 0.3mm rearward relative to the mounting slots; it also changes shell copper sizes/mask. It is not an interchangeable manufacturer footprint.',
 'gates':['Qualify original contact-tail overlap for shifted lands using aligned STEP and tolerances',
 'Reference cutout uses small arcs; minimum routing tool and profile tolerance not selected',
 '0.3mm reference land/edge clearance differs from default 0.5mm study criterion',
 'PCB/enclosure Z stack, plug access and mating-load support not verified by these coupons'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
 [Path(__file__),reference,original,ROOT/'docs/datasheets/gct-usb4500-drawing.pdf']}}
(OUT/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'land_edge_gaps_mm':[c['nominal_land_edge_to_flat_cut_mm'] for c in results]},indent=2))
