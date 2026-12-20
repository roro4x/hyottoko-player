"""Conservative component body envelope, not the manufacturer's exact shape."""
import FreeCAD as App,Part,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mechanical/components/status-led';OUT.mkdir(parents=True,exist_ok=True)
source=ROOT/'docs/research/sources/status-led.json';data=json.loads(source.read_text())
length,width,height=data['geometry']['maximum_L_W_H_mm']
doc=App.newDocument('KP1608SURCMaxBodyEnvelope')
body=doc.addObject('Part::Feature','D1MaximumBodyEnvelope')
body.Label='KP-1608SURC — MAX BODY ENVELOPE, not exact vendor CAD'
body.addProperty('App::PropertyLength','MaximumLength','Source dimensions');body.MaximumLength=length
body.addProperty('App::PropertyLength','MaximumWidth','Source dimensions');body.MaximumWidth=width
body.addProperty('App::PropertyLength','MaximumHeight','Source dimensions');body.MaximumHeight=height
body.addProperty('App::PropertyString','Scope','Evidence');body.Scope='Kingbright V19A p1 maximum body only; excludes solder, land pattern and optical path'
body.Shape=Part.makeBox(length,width,height,App.Vector(-length/2,-width/2,0))
assert body.Shape.isValid() and len(body.Shape.Solids)==1
doc.recompute();doc.saveAs(str(OUT/'KP1608SURC-max-body.FCStd'))
path=OUT/'KP1608SURC-max-body.step';body.Shape.exportStep(str(path));again=Part.read(str(path))
b=again.BoundBox;dims=[b.XLength,b.YLength,b.ZLength]
assert again.isValid() and max(abs(a-v) for a,v in zip(dims,[length,width,height]))<1e-7
report={'status':'MAXIMUM_BODY_ENVELOPE_RELOAD_PASS','exact_manufacturer_shape':False,'design_ready':False,
 'dimensions_mm_L_W_H':dims,'bbox_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax],
 'volume_mm3':again.Volume,'solids':len(again.Solids),'solder_standoff_included':False,'attached_to_pcb':False,
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),source,ROOT/'docs/datasheets/kingbright-kp-1608surc-v19a.pdf']},
 'step_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
(OUT/'envelope-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'dimensions_mm':dims,'exact_manufacturer_shape':False}),flush=True)
