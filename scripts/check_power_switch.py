"""Native PCM12 copper/hole/pin review against C&K PC mounting, page 2.
Run with KiCad's bundled Python. Not an actuator/enclosure qualification.
"""
from pathlib import Path
import json,hashlib
import pcbnew as k
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'hardware/rev-c/libraries/Hyottoko.pretty'
name='SW_CK_PCM12SMTR_DRAFT';fp=k.FootprintLoad(str(folder),name);assert fp
def mm(x):return round(k.ToMM(x),6)
def xy(p):return mm(p.x),mm(p.y)
pads=list(fp.Pads());assert len(pads)==9
signals={p.GetNumber():p for p in pads if p.GetNumber()}
for number,x in [('1',-2.25),('2',.75),('3',2.25)]:
 p=signals[number]
 assert xy(p.GetPosition())==(x,-1.43)
 assert xy(p.GetSize())==(.7,1.5) and p.GetAttribute()==k.PAD_ATTRIB_SMD
 assert all(p.IsOnLayer(layer) for layer in [k.F_Cu,k.F_Mask,k.F_Paste])
holes=[p for p in pads if p.GetAttribute()==k.PAD_ATTRIB_NPTH]
assert sorted(xy(p.GetPosition()) for p in holes)==[(-1.5,.33),(1.5,.33)]
assert all(xy(p.GetDrillSize())==(.9,.9) for p in holes)
mounts=[p for p in pads if not p.GetNumber() and p.GetAttribute()==k.PAD_ATTRIB_SMD]
assert sorted(xy(p.GetPosition()) for p in mounts)==[(-3.65,-.78),(-3.65,1.43),(3.65,-.78),(3.65,1.43)]
assert all(xy(p.GetSize())==(1,.8) for p in mounts)
netpath=ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.net';n=loads(netpath.read_text());nets={}
for net in children(child(n,'nets'),'net'):
 for node in children(net,'node'):
  if child(node,'ref')[1]=='SW1':nets[child(node,'pin')[1]]=child(net,'name')[1]
assert nets=={'1':'REG_EN_ON','2':'REG_EN','3':'GND'},nets
comp=next(c for c in children(child(n,'components'),'comp') if child(c,'ref')[1]=='SW1')
fields={child(f,'name')[1]:f[-1] for f in children(child(comp,'fields'),'field')}
assert fields['MPN']=='PCM12SMTR'
assert child(comp,'footprint')[1]=='Hyottoko:'+name
tol=1.01*1.01-1
report={'status':'PASS','design_ready':False,'hardware_tested':False,
 'mpn':'PCM12SMTR','native_reader':k.GetBuildVersion(),
 'signal_pads':3,'unnumbered_mechanical_lands':4,'npth_holes':2,
 'common_contact':'2','position1_connected':['1','2'],'position2_connected':['2','3'],
 'drawing':'docs/datasheets/ck-pcm12smtr.pdf, 2022-03-16, page 2',
 'nominal_height_mm':1.4,'guaranteed_max_height_mm':None,
 'nominal_pin_protrusion_mm':.5,'nominal_actuator_travel_mm':1.5,
 'ideal_contact_current_at_vsys_4p5_a':4.5/110000,
 'overlap_current_limit_a_with_resistor_tolerance':4.5/(10000*(1-tol)),
 'ideal_en_high_at_vsys_1p8_v':1.8*(100000*(1-tol))/(100000*(1-tol)+10000*(1+tol)),
 'limits':['Ideal resistor-divider calculation excludes unspecified intermediate-voltage EN leakage',
           'Silver contacts: maximum 0.3A rating does not prove switching reliability at about 41uA',
           '1.4mm is a nominal drawing dimension, not a guaranteed maximum',
           'Actuator, travel stops, support, mounting tolerances and full printed case not designed/qualified',
           'Four unnumbered lands are mechanical solder pads, no electrical shell net inferred'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                  [Path(__file__),netpath,folder/(name+'.kicad_mod'),ROOT/'docs/datasheets/ck-pcm12smtr.pdf']}}
(ROOT/'hardware/rev-c/reports/power-switch-check.json').write_text(json.dumps(report,indent=2)+'\n')
print('PCM12SMTR: native pads/holes and three functional pins PASS; low-current/actuator tests pending')
