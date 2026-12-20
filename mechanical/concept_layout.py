"""FreeCAD concept volumes; dimensions are hypotheses, not component models."""
import FreeCAD as App
import Part
from pathlib import Path
ROOT=Path('/Users/aldnsnk/Documents/dev/hyottoko-player')
doc=App.newDocument('HyottokoConcept')
def shape(name,solid,color):
 obj=doc.addObject('PartDesign::Feature',name); obj.Shape=solid
 obj.addProperty('App::PropertyString','Status').Status='Concept envelope only; not manufacturing geometry'
 if App.GuiUp: obj.ViewObject.ShapeColor=color
 return obj
def box(name,x,y,z,l,w,h,color):
 return shape(name,Part.makeBox(l,w,h,App.Vector(x,y,z)),color)
def rounded(l,w,h,r,z=0):
 b=Part.makeBox(l,w,h,App.Vector(0,0,z))
 edges=[e for e in b.Edges if abs(e.Vertexes[-1].Point.z-e.Vertexes[0].Point.z)>h-.001]
 return b.makeFillet(r,edges)
# Axes: X=86 mm, Y=54.7 mm, Z=4.9 mm. Radius is assumed.
outer=rounded(86,54.7,4.9,2)
inside=Part.makeBox(84.4,53.1,3.7,App.Vector(.8,.8,.6))
shell=shape('ShellEnvelope',outer.cut(inside),(0.72,.72,.69))
if App.GuiUp: shell.ViewObject.Transparency=85
battery=box('BatterySpace_UNSELECTED',3,3,.8,48,43,2.2,(.20,.53,.78))
pcb=box('PCBZone',53,3,.8,30,43,.6,(.15,.5,.30))
parts=box('ElectronicHeightBudget',53,3,1.4,30,43,1.8,(.25,.64,.40))
rf=box('RFReserve_NOT_ANTENNA_DESIGN',53,47,.8,30,5,3,(.91,.62,.20))
# USB is only an allocated volume; no final connector selected.
usb=box('USBReserve_UNSELECTED',67,0,.8,10,8,3.2,(.65,.65,.70))
# Reserve replaces electronics in its region: subtract from PCB & component envelope.
pcb.Shape=pcb.Shape.cut(usb.Shape); parts.Shape=parts.Shape.cut(usb.Shape)
# Report unintended intersections between physical reserved zones, excluding outer shell.
objs=[battery,pcb,parts,rf,usb]
checks=[]
for i,a in enumerate(objs):
 assert a.Shape.isValid(),a.Name
 assert outer.common(a.Shape).Volume >= a.Shape.Volume-1e-5,a.Name
 for b in objs[i+1:]:
  v=a.Shape.common(b.Shape).Volume
  checks.append((a.Name,b.Name,round(v,6)))
  assert v<1e-5,(a.Name,b.Name,v)
assert shell.Shape.isValid()
doc.recompute()
if App.GuiUp:
 import FreeCADGui as Gui
 Gui.activeDocument().activeView().viewAxonometric(); Gui.activeDocument().activeView().fitAll()
doc.saveAs(str(ROOT/'mechanical/hyottoko-concept.FCStd'))
Part.export([shell,battery,pcb,parts,rf,usb],str(ROOT/'mechanical/hyottoko-concept.step'))
import json
(ROOT/'mechanical/geometry-check.json').write_text(json.dumps({'envelope_mm':[86,54.7,4.9],'corner_radius_assumed_mm':2,'intersection_volumes_mm3':checks,'note':'Volumes only; mechanical feasibility and battery swelling are not validated'},indent=2))
print('CONCEPT_SAVED',doc.Name)
