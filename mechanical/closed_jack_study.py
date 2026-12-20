"""Closed printed coupon; bounding-envelope study, NOT a released enclosure."""
import FreeCAD as App, Part, MeshPart, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mechanical/closed-jack-study';OUT.mkdir(exist_ok=True)
name='ClosedJackStudy'
if name in App.listDocuments(): App.closeDocument(name)
doc=App.newDocument(name); V=App.Vector
box=lambda x,y,z,l,w,h:Part.makeBox(l,w,h,V(x,y,z))
def add(name,shape,color):
 o=doc.addObject('PartDesign::Feature',name);o.Shape=shape;o.ViewObject.ShapeColor=color
 o.addProperty('App::PropertyString','Qualification').Qualification='ENVELOPE STUDY ONLY; no physical validation'
 return o
# Two printed parts, both broad faces continuous, except functional side port.
tray=box(0,0,0,26,18,4.6).cut(box(1,1,.3,24,16,4.4))
port=Part.makeCylinder(1.95,1.2,V(-.1,9,2.3),V(1,0,0))
tray=tray.cut(port)
lid=box(0,0,4.6,26,18,.3)
a=add('Printed_Tray_0p30_Floor',tray,(.5,.52,.55));b=add('Printed_Lid_0p30',lid,(.65,.67,.7))
b.ViewObject.Transparency=65
# Conservative rectangular maximum body/terminal envelope; not supplier CAD.
# Dimensions <=5 +/-0.2; 5..15 +/-0.3 per drawing general tolerances.
envelope=box(1.2,9-8.5/2,.4,12.3,8.5,4.1)
j=add('PJ_S3246_MAX_ENVELOPE_NOT_CAD',envelope,(.8,.55,.2));j.ViewObject.Transparency=65
report={'status':'research_only','design_ready':False,'source':'Contact PJ-S3246-S124 R1 2011-03-23',
 'coupon_mm':[26,18,4.9],'printed_panels_mm':.3,'jack_nominal_height_mm':3.9,
 'jack_max_height_mm':4.1,'nominal_vertical_gap_each_mm':.2,
 'max_envelope_vertical_gap_each_mm':.1,'jack_max_width_including_terminals_mm':8.5,
 'jack_max_length_mm':12.3,'nominal_axis_z_mm':2.3,'nominal_terminal_bottom_z_mm':1.8,
 'nominal_0p8_pcb_bottom_z_mm':1.0,
 'envelope_tray_intersection_mm3':round(envelope.common(tray).Volume,8),
 'envelope_lid_intersection_mm3':round(envelope.common(lid).Volume,8),
 'tray_valid':tray.isValid(),'lid_valid':lid.isValid(),
 'gates':['No confirmed retail/RF delivery source or MOQ',
 'General tolerances do not establish all correlated datum positions',
 'No supplier STEP; rectangular envelope omits detailed contacts and front geometry',
 '0.3 mm PETG panels require slicer and physical strength/warp/fit validation',
 'Print and assembly tolerances not qualified; panel joint and retention not designed',
 'TRS compatibility and contact mapping need physical confirmation',
 'This coupon does not validate the complete 86 x 54.7 mm unsupported panel span']}
assert report['tray_valid'] and report['lid_valid']
assert report['envelope_tray_intersection_mm3']<1e-6 and report['envelope_lid_intersection_mm3']<1e-6
for o,filename in [(a,'tray'),(b,'lid')]:
 MeshPart.meshFromShape(Shape=o.Shape,LinearDeflection=.025,AngularDeflection=.1,Relative=False).write(str(OUT/(filename+'.stl')))
doc.recompute();doc.saveAs(str(OUT/'closed-jack-study.FCStd'))
Part.export([a,b,j],str(OUT/'closed-jack-study.step'))
(OUT/'fit-report.json').write_text(json.dumps(report,indent=2)+'\n')
if App.GuiUp:
 import FreeCADGui as Gui
 view=Gui.activeDocument().activeView();view.viewAxonometric();view.fitAll();view.saveImage(str(OUT/'preview.png'),1200,900,'White')
print(json.dumps(report))
