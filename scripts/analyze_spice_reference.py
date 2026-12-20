"""Check expected TLV6710 switching after modeled delay, not merely solver exit."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'simulation/reports/tlv6710-vendor-reference.dat'
rows=[list(map(float,s.split())) for s in path.read_text().splitlines()[1:] if s.strip()]
assert len(rows)>1000 and abs(rows[-1][0]-300e-6)<1e-10
windows=[]
for cycle in range(3):
 for start,stop,a_high in [(35e-6,45e-6,True),(80e-6,95e-6,False)]:
  a=cycle*100e-6+start;b=cycle*100e-6+stop
  samples=[r for r in rows if a<=r[0]<=b]
  assert samples
  assert all((r[3]>3.0 and r[4]<.1) if a_high else (r[3]<.1 and r[4]>3.0) for r in samples)
  windows.append({'start_s':a,'stop_s':b,'expected_outa_high':a_high,'samples':len(samples),'status':'PASS'})
edges={}
for col,name in [(3,'OUTA'),(4,'OUTB')]:
 state=rows[0][col]>1.65;found=[]
 for row in rows[1:]:
  new=row[col]>1.65
  if new!=state:found.append({'time_s':row[0],'high':new});state=new
 assert len(found)==6
 edges[name]=found
report={'status':'PASS','scope':'TI TLV6710 reference-input pulse test, 12V supply and 3.3V pullups; not the integrated 5V temperature-guard circuit',
 'data_points':len(rows),'last_time_s':rows[-1][0],'settled_windows':windows,'output_edges':edges,
 'model_limits':'TI typical-only model. Measured model timing is not a guaranteed device delay or complete startup/temperature bound.',
 'hardware_tested':False,'design_ready':False,
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                  [Path(__file__),path,ROOT/'simulation/decks/tlv6710-vendor-reference.cir',ROOT/'simulation/vendor/tlv6710/original/tlv6710.lib']}}
(ROOT/'simulation/reports/tlv6710-reference-check.json').write_text(json.dumps(report,indent=2)+'\n')
print('TLV6710 reference switching: six settled windows and twelve output edges PASS')
