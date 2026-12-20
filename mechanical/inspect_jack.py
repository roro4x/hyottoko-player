import FreeCAD as App, Part, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'mechanical/components/SJ-3502-SMT-TR.step'
shape=Part.Shape();shape.read(str(source))
b=shape.BoundBox
report={'source':str(source),'manufacturer':'Same Sky',
        'bounding_box':dict(xmin=b.XMin,xmax=b.XMax,ymin=b.YMin,ymax=b.YMax,zmin=b.ZMin,zmax=b.ZMax),
        'solids':len(shape.Solids),'valid':shape.isValid(),
        'scope':'Nominal supplier CAD only. Drawing tolerances are not included.'}
out=ROOT/'mechanical/reports';out.mkdir(exist_ok=True)
(out/'jack-step-inspection.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
