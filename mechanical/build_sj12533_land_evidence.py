"""Derive contact-row centres from OEM STEP and verify nominal land coverage.

Uses the current drawing's land sizes and dimensioned longitudinal centres.
Rows are derived from terminal mounting faces; no scaling of a raster drawing.
"""
from pathlib import Path
import json,hashlib
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'docs/research/sources/jack25-screen-2026-10-22/sj1-2533.step'
OUT=ROOT/'hardware/stm32-jack25';MODELS=OUT/'libraries/models'
MODELS.mkdir(parents=True,exist_ok=True)
shape=Part.Shape();shape.read(str(SRC))
m=App.Matrix();m.A11=0;m.A12=0;m.A13=-1
m.A21=-1;m.A22=0;m.A23=0
m.A31=0;m.A32=1;m.A33=0;m.A34=1.35
oriented=shape.transformGeometry(m)
assert oriented.isValid() and oriented.Volume>0
oriented.exportStep(str(MODELS/'SJ1-2533-SMT-TR-oriented.step'))
rows=[]
for f in shape.Faces:
 b=f.BoundBox
 if b.YLength>1e-6 or abs(b.YMin+1.35)>1e-6 or f.Area>2 or f.Area<.8:continue
 x=-(b.ZMin+b.ZMax)/2;y=(b.XMin+b.XMax)/2
 if not 3.2<abs(y)<4.8:continue
 longitudinal={1.7:('1','sleeve / HP_GND'),4.7:('3','ring / HP_R'),10.0:('2','tip / HP_L')}
 matched=next(((nominal,pin,function) for nominal,(pin,function) in longitudinal.items() if abs(x-nominal)<1e-6),None)
 assert matched,(x,y)
 _,pin,function=matched
 rect=Part.makePlane(1.4,2.5,App.Vector(x-.7,-y-1.25,0))
 face=f.transformGeometry(m)
 coverage=face.common(rect).Area/face.Area
 assert coverage>.999999,(pin,coverage)
 rows.append(dict(pin=pin,function=function,x_mm=x,y_mm=y,size_mm=[1.4,2.5],
                  contact_base_area_mm2=face.Area,nominal_coverage_fraction=coverage,
                  row_source='OEM STEP terminal mounting-face centroid',x_source='OEM drawing page2 longitudinal centre'))
assert len(rows)==3 and {r['pin'] for r in rows}=={'1','2','3'}
report=dict(status='NOMINAL_LANDS_COVER_OEM_TERMINAL_BASES',design_ready=False,
 connector='SJ1-2533-SMT-TR',contacts=sorted(rows,key=lambda r:r['pin']),
 holes=[dict(x_mm=1.,y_mm=0.,diameter_mm=2.0),dict(x_mm=6.4,y_mm=0.,diameter_mm=1.5)],
 coordinate_system='Top view, plug faces -X; model3D Y=-footprintY, top copper Z=0',
 input_dimensions_source='Same Sky SJ1-253X-SMT 09/12/2024 page2; PCN0450886R and0456757R reviewed',
 limits=['Nominal pad coverage only; solder fillet, placement and full component tolerances remain unqualified',
         'Hole centres/sizes follow current OEM recommendation, not guaranteed worst-case pin clearance',
         'Terminal-row Y coordinates derived from official STEP because drawing does not explicitly dimension all pad centre offsets',
         'No fully routed board, case retention or manufacturing release'],
 source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [SRC,Path(__file__)]})
(OUT/'sj12533-land-evidence.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(status=report['status'],contacts=rows),indent=2))
