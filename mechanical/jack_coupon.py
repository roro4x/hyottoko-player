"""Fit-study coupon, not the finished enclosure. Run in FreeCAD GUI via MCP.
Uses official nominal Same Sky STEP. This construction was rejected by the user (closed FDM case required).
"""
import FreeCAD as App, Part, MeshPart, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mechanical/jack-fit-study';OUT.mkdir(exist_ok=True)
name='HyottokoJackFit'
if name in App.listDocuments(): App.closeDocument(name)
doc=App.newDocument(name)
V=App.Vector
def box(x,y,z,l,w,h):return Part.makeBox(l,w,h,V(x,y,z))
def obj(name,shape,color):
    o=doc.addObject('PartDesign::Feature',name);o.Shape=shape
    o.addProperty('App::PropertyString','Status').Status='FIT STUDY ONLY; not released for manufacture'
    o.ViewObject.ShapeColor=color
    return o

# Nominal 26 x 22 x 4.9 total. Printed frame is z=.1..4.8.
frame=box(0,0,.1,26,22,4.7).cut(box(.9,.9,.7,24.2,20.2,3.5))
# Local windows at both faces; do not silently model 0.1 mm FDM walls.
window=box(-.1,5,-.1,16.7,12,5.2)
frame=frame.cut(window)
# PCB support rail nominal plane z=.95, plus room for measured shims.
for y in [.85,18.9]:
    frame=frame.fuse(box(3,y,.7,21,2.25,.25))
frame=frame.removeSplitter()
assert frame.isValid() and len(frame.Solids)==1
f=obj('FDM_Frame_With_Local_Windows',frame,(.65,.66,.68))

supplier=Part.Shape();supplier.read(str(ROOT/'mechanical/components/SJ-3502-SMT-TR.step'))
# Supplier x=width, y=vertical, z=longitudinal; rotate to front on coupon x=0.
m=App.Matrix();m.A11=0;m.A12=0;m.A13=-1
m.A21=-1;m.A22=0;m.A23=0;m.A31=0;m.A32=1;m.A33=0
jack=supplier.transformGeometry(m)
jack.translate(V(2,11,2.35))
j=obj('SameSky_SJ3502_Nominal_STEP',jack,(.27,.29,.31))
j.addProperty('App::PropertyString','Manufacturer').Manufacturer='Same Sky SJ-3502-SMT-TR'

# Candidate finish: two die-cut 0.10 mm TOTAL film/adhesive laminates.
# These are sheet parts, not FDM/STL parts; material and permission are open.
films=[]
for z,label in [(0,'Bottom_Film_OPTION'),(4.8,'Top_Film_OPTION')]:
    skin=box(0,0,z,26,22,.1).cut(box(-.1,5,-.1,2.3,12,5.2))
    o=obj(label,skin,(.25,.52,.65));o.ViewObject.Transparency=65
    films.append(o)

# PCB plane is a visual datum only, deliberately not a fake manufactured PCB.
plane=obj('PCB_TOP_DATUM_NOT_A_BOARD',Part.makePlane(20,18.4,V(3,1.8,1.75)),(.2,.6,.3))
plane.ViewObject.Transparency=70
report={'status':'rejected_by_user','scope':'Nominal STEP coupon and conditional tolerance budget; not final enclosure',
 'total_target_mm':[26,22,4.9], 'frame_z_mm':[.1,4.8],
 'jack_axis_z_nominal_mm':2.35, 'pcb_top_datum_mm':1.75,
 'jack_frame_intersection_mm3':round(jack.common(frame).Volume,9),
 'jack_film_intersection_mm3':[round(jack.common(o.Shape).Volume,9) for o in films],
 'nominal_jack_z_mm':[round(jack.BoundBox.ZMin,4),round(jack.BoundBox.ZMax,4)],
 'conditional_limits':{
   'requires_axis_z_mm':[2.30,2.40],
   'front_diameter_max_mm':4.60,
   'body_above_axis_max_mm':2.35,
   'body_below_axis_max_mm':2.10,
   'worst_front_z_mm':[0.0,4.7],
   'worst_body_z_mm':[.2,4.75],
   'top_film_inner_z_mm':4.8,'bottom_film_inner_z_mm':.1,
   'minimum_body_to_films_mm':[.1,.05]},
 'gates':['User rejected this construction; closed FDM panels required',
          'Select actual film/adhesive MPN and total thickness tolerance',
          'Confirm axial location against physical jack and soldered 0.8 mm PCB',
          'Measure/calibrate coupon; use measured shims if required',
          'Check exact PCB cutout, plated slots and contact tails separately',
          'Verify stiffness, connector pull loads and assembled 4.9 mm gauge'],
 'design_ready':False}
assert report['jack_frame_intersection_mm3']<1e-6
assert all(v<1e-6 for v in report['jack_film_intersection_mm3'])
mesh=MeshPart.meshFromShape(Shape=frame,LinearDeflection=.04,AngularDeflection=.15,Relative=False)
mesh.write(str(OUT/'fdm-frame-coupon.stl'))
doc.recompute();doc.saveAs(str(OUT/'jack-fit-study.FCStd'))
Part.export([f,j]+films,str(OUT/'jack-fit-study.step'))
(OUT/'fit-report.json').write_text(json.dumps(report,indent=2)+'\n')
if App.GuiUp:
    import FreeCADGui as Gui
    view=Gui.activeDocument().activeView();view.viewAxonometric();view.fitAll()
    view.saveImage(str(OUT/'preview.png'),1200,900,'White')
print(json.dumps(report))
