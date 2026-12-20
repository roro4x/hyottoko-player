"""Read candidate USB4500 footprint with native pcbnew, compare drawing A1.
Run with KiCad bundled Python. Does not qualify PCB milling or assembly.
"""
from pathlib import Path
import hashlib,json,math,argparse
import pcbnew as k
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--revision',choices=['rev-b','rev-c'],default='rev-b')
revision=parser.parse_args().revision
folder=ROOT/f'hardware/{revision}/libraries/Hyottoko.pretty';name='USB_C_GCT_USB4500_16P_MidMount_DRAFT'
f=k.FootprintLoad(str(folder),name);assert f
pads=list(f.Pads());assert len(pads)==20
by={}
for p in pads:by.setdefault(p.GetNumber(),[]).append(p)
expected={'A1':(-3.2,.6),'B12':(-3.2,.6),'A4':(-2.4,.6),'B9':(-2.4,.6),
 'B8':(-1.75,.3),'A5':(-1.25,.3),'B7':(-.75,.3),'A6':(-.25,.3),
 'A7':(.25,.3),'B6':(.75,.3),'A8':(1.25,.3),'B5':(1.75,.3),
 'B4':(2.4,.6),'A9':(2.4,.6),'B1':(3.2,.6),'A12':(3.2,.6)}
def mm(x):return round(k.ToMM(x),6)
for n,(x,w) in expected.items():
 assert len(by[n])==1
 p=by[n][0];assert (mm(p.GetPosition().x),mm(p.GetPosition().y))==(x,0)
 assert (mm(p.GetSize().x),mm(p.GetSize().y))==(w,1.1)
 assert p.GetAttribute()==k.PAD_ATTRIB_SMD
 assert p.IsOnLayer(k.F_Cu) and p.IsOnLayer(k.F_Mask)
assert set(by)==set(expected)|{'SH'}
assert sum(p.IsOnLayer(k.F_Paste) for p in pads)==12
assert len(by['SH'])==4
for p in by['SH']:
 x,y=mm(p.GetPosition().x),mm(p.GetPosition().y)
 assert abs(x)==5.62 and y in [1.15,5.15]
 assert (mm(p.GetSize().x),mm(p.GetSize().y))==(1.0,1.8 if y==1.15 else 2.2)
 assert (mm(p.GetDrillSize().x),mm(p.GetDrillSize().y))==(.6,1.4 if y==1.15 else 1.8)
 assert p.GetAttribute()==k.PAD_ATTRIB_PTH and p.GetDrillShape()==k.PAD_DRILL_SHAPE_OBLONG
# Shared copper must NEVER join different nets after schematic integration.
netfile=ROOT/('hardware/rev-b/wired.net' if revision=='rev-b' else 'hardware/rev-c/reports/hyottoko-bt-rev-c.net')
netlist=loads(netfile.read_text());nets={}
if revision=='rev-c':
 connector=next(c for c in children(child(netlist,'components'),'comp') if child(c,'ref')[1]=='J1')
 fields={child(p,'name')[1]:p[-1] for p in children(child(connector,'fields'),'field')}
 assert fields['MPN']=='USB4500-03-0-A'
 assert child(connector,'footprint')[1]=='Hyottoko:'+name
for net in children(child(netlist,'nets'),'net'):
 for nd in children(net,'node'):
  if child(nd,'ref')[1]=='J1':nets[str(child(nd,'pin')[1])]=str(child(net,'name')[1])
for pair,want in [(('A1','B12'),'GND'),(('A4','B9'),'VBUS'),(('B4','A9'),'VBUS'),(('B1','A12'),'GND')]:
 assert all(nets[n]==want for n in pair),(pair,nets)
 for n in pair:assert by[n][0].GetPosition()==by[pair[0]][0].GetPosition()
 assert sum(by[n][0].IsOnLayer(k.F_Paste) for n in pair)==1
assert nets['A5']=='CC1' and nets['B5']=='CC2' and nets['SH']=='GND'
for n in ['A6','A7','B6','B7','A8','B8']:assert nets.get(n,'unconnected-').startswith('unconnected-')
for item in f.GraphicalItems():assert item.GetLayer()!=k.Edge_Cuts
file=folder/(name+'.kicad_mod')
report={'status':'PASS','scope':'Native pcbnew pad geometry and charge-only J1 net mapping versus GCT A1 drawing; NOT production approval',
 'native_pad_objects':len(pads),'logical_contact_numbers':16,'physical_contact_lands':12,'paste_apertures':12,'plated_shell_slots':4,
 'all_shared_lands_same_net':True,'pcb_thickness_mm':.8,'cutout_defined':False,'design_ready':False,
 'source_drawing':'docs/datasheets/gct-usb4500-drawing.pdf A1 2023-05-31',
 'footprint_sha256':hashlib.sha256(file.read_bytes()).hexdigest(),
 'gates':['Exact rear cutout contour and radii','PCB fabricator slot and copper-to-edge rules','Stencil/assembly and 3D fit','Current drawing update and supplier revision correlation']}
report['revision']=revision
report['source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
 [Path(__file__),netfile,file,ROOT/'docs/datasheets/gct-usb4500-drawing.pdf']}
output=ROOT/('hardware/blocks/usb/landpattern-check.json' if revision=='rev-b' else 'hardware/rev-c/reports/usb-landpattern-check.json')
output.write_text(json.dumps(report,indent=2)+'\n')
print('PASS: native USB4500 pads/slots, 12 paste apertures; shared lands match charge-only nets; cutout remains OPEN.')
