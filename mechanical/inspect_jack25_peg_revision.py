"""Measure entire locating pegs, not just their smaller flat end faces."""
from pathlib import Path
import json,hashlib
import Part
import FreeCAD as App
ROOT=Path(__file__).resolve().parents[1]
src=ROOT/'docs/research/sources/jack25-screen-2026-10-22/sj1-2533.step'
shape=Part.Shape();shape.read(str(src))
below=shape.common(Part.makeBox(30,.6,30,App.Vector(-15,-1.95001,-15)))
pegs=[]
for s in below.Solids:
 b=s.optimalBoundingBox()
 pegs.append(dict(x=[b.XMin,b.XMax],z=[b.ZMin,b.ZMax],diameter_x=b.XLength,diameter_z=b.ZLength))
assert len(pegs)==2
assert all(abs(a-b)<1e-6 for a,b in zip(sorted(p['diameter_x'] for p in pegs),[1.3,1.7]))
report=dict(status='STEP_PEGS_MATCH_CURRENT_DRAWING_NOMINAL',pegs=pegs,
 flat_end_diameters_mm=[1.0,1.4],full_diameters_mm=[1.3,1.7],
 previous_old_peg_inference_corrected=True,
 limit='Nominal correspondence only, not proof of every dimension or supplied lot revision',
 source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [src,Path(__file__)]})
(ROOT/'docs/research/sources/jxtconn-followup-2026-10-22/step-peg-crosscheck.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
