"""Run with KiCad's bundled Python: validate the native file boundary."""
from pathlib import Path
import pcbnew as k
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'hardware/stm32-jack25'
lib=BASE/'libraries/Hyottoko.pretty';name='Jack_2.5mm_SJ1-2533-SMT-TR_Current_DRAFT'
fp=lib/(name+'.kicad_mod');f=k.FootprintLoad(str(lib),name);assert f is not None
pads=[]
for p in f.Pads():
 pads.append(dict(pin=p.GetNumber(),xy_mm=[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],
                  size_mm=[k.ToMM(p.GetSize().x),k.ToMM(p.GetSize().y)],
                  drill_mm=[k.ToMM(p.GetDrillSize().x),k.ToMM(p.GetDrillSize().y)],type=p.GetAttribute()))
assert len(pads)==5 and {p['pin'] for p in pads if p['pin']}=={'1','2','3'}
assert len([p for p in pads if not p['pin']])==2
evidence=BASE/'sj12533-land-evidence.json';data=json.loads(evidence.read_text())
for r in data['contacts']:
 p=next(p for p in pads if p['pin']==r['pin'])
 assert all(abs(a-b)<1e-5 for a,b in zip(p['xy_mm'],[r['x_mm'],r['y_mm']]))
 assert p['size_mm']==[1.4,2.5]
model=BASE/'libraries/models/SJ1-2533-SMT-TR-oriented.step';assert model.is_file()
report=dict(status='NATIVE_KICAD_FOOTPRINT_READ_PASS',kicad_version=k.Version(),pads=pads,
 complete_board=False,design_ready=False,
 source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [fp,model,evidence,Path(__file__)]})
(BASE/'native-footprint-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(status=report['status'],pads=len(pads),design_ready=False)))
