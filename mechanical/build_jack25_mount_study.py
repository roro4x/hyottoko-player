"""Native STEP mounting test in closed 4.9mm shells; diagnostic, not production.

The jack's nominal mounting face is recovered from planar terminal bottoms
and the housing base at vendor Y=-1.35. Pegs enter PCB holes, not the floor.
"""
from pathlib import Path
import json,hashlib
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mechanical/jack25-mount-study';OUT.mkdir(exist_ok=True)
SRC=ROOT/'docs/research/sources/jack25-screen-2026-10-22/sj1-2533.step'
raw=Part.Shape();raw.read(str(SRC));assert raw.isValid()
V=App.Vector
rows=[]
for thickness in [.8,.6]:
 doc=App.newDocument('Jack25_'+str(int(thickness*10)))
 # A diagnostic rectangular enclosure has full broad panels and 1mm sidewalls.
 # Side-only port is bounded by the panel inner faces: neither skin is cut.
 floor=Part.makeBox(86,54.7,.4)
 roof=Part.makeBox(86,54.7,.4,V(0,0,4.5))
 walls=Part.makeBox(86,54.7,4.1,V(0,0,.4)).cut(Part.makeBox(84,52.7,4.1,V(1,1,.4)))
 port=Part.makeBox(10.4,1.2,4.1,V(9.8,-.1,.4));walls=walls.cut(port)
 # Both holes are from the OEM recommended layout: 2.00 and 1.50mm.
 # Their centres match the nominal STEP pegs (diameters 1.4 and 1.0mm).
 pcb=Part.makeBox(84,52.5,thickness,V(1,1.2,.5))
 for y,diam in [(2.2,2.0),(7.6,1.5)]:
  pcb=pcb.cut(Part.makeCylinder(diam/2,thickness+1,V(15,y,0)))
 pcb_top=.5+thickness;mount_z=pcb_top+.05
 jack=raw.copy()
 jack.Placement=App.Placement(V(15,1.2,mount_z+1.35),App.Rotation(V(1,0,0),90))
 assert jack.isValid() and pcb.isValid()
 b=jack.optimalBoundingBox()
 conflicts={name:jack.common(s).Volume for name,s in [('floor',floor),('roof',roof),('walls',walls),('pcb',pcb)]}
 diagnostic=dict(jack_volume=jack.Volume,raw_volume=raw.Volume,closed=jack.isClosed(),orientation=jack.Orientation,
                 distance_to_roof=jack.distToShape(roof)[0],roof_common_shape=jack.common(roof).ShapeType,
                 roof_common_faces=len(jack.common(roof).Faces),world_xyz_min=[b.XMin,b.YMin,b.ZMin],
                 world_xyz_max=[b.XMax,b.YMax,b.ZMax])
 assert abs((4.5-b.ZMax)-diagnostic['distance_to_roof'])<1e-6
 assert all(v<1e-7 for v in conflicts.values())
 objects=[]
 for name,s in [('LowerPanel',floor),('UpperPanel',roof),('SideWalls',walls),('PCB',pcb),('OfficialJack',jack)]:
  obj=doc.addObject('PartDesign::Feature',name);obj.Shape=s;objects.append(obj)
 for name,s in [('RoofCollision',jack.common(roof)),('PCBCollision',jack.common(pcb))]:
  if s.Volume>1e-7:
   obj=doc.addObject('PartDesign::Feature',name);obj.Shape=s
 doc.recompute();stem='pcb-'+str(int(thickness*10))+'-tenths'
 doc.saveAs(str(OUT/(stem+'.FCStd')));Part.export(objects,str(OUT/(stem+'.step')))
 rows.append(dict(pcb_nominal_mm=thickness,pcb_bottom_z=.5,pcb_top_z=pcb_top,
                  mounting_z=mount_z,assumed_solder_standoff_mm=.05,
                  jack_world_z_min=b.ZMin,jack_world_z_max=b.ZMax,
                  roof_clearance_mm=4.5-b.ZMax,
                  conflicts_mm3=conflicts,diagnostic=diagnostic,
                  no_nominal_intersections=all(v<1e-7 for v in conflicts.values()),
                  reaches_0p1mm_roof_gap=4.5-b.ZMax>=.1))
(OUT/'nominal-geometry-diagnostic.json').write_text(json.dumps(rows,indent=2)+'\n')
# The circular profile is clipped by the housing's flat mounting/top faces.
# Use explicitly dimensioned 3.0mm height (+0.30), not an unclipped circle.
above_plane_max=3.0+.30
corners=[]
for thickness in [.8,.6]:
 corners.append(dict(pcb_nominal_mm=thickness,
  nominal_drawing_required_height_mm=.4+.1+thickness+.05+3.0+.1+.4,
  scenario_required_height_mm=.45+.1+thickness*1.1+.1+above_plane_max+.1+.45,
  scenario_limits='10% PCB, +0.05mm skins,0.10mm standoff are assumptions; jack dimensions use OEM general tolerances'))
# Conditional local printed pockets, still closed: 0.25mm nominal caps at
# the jack only, 0.4mm elsewhere. This is a geometric target, not a qualified
# FDM process, clamp design or complete PCB. No film or broad-panel opening.
doc=App.newDocument('Jack25ConditionalPocket')
floor=Part.makeBox(86,54.7,.4).cut(Part.makeBox(13,14,.15,V(8.5,0,.25)))
roof=Part.makeBox(86,54.7,.4,V(0,0,4.5)).cut(Part.makeBox(13,14,.15,V(8.5,0,4.5)))
walls=Part.makeBox(86,54.7,4.4,V(0,0,.25)).cut(Part.makeBox(84,52.7,4.4,V(1,1,.25)))
walls=walls.cut(Part.makeBox(11,1.2,4.4,V(9.5,-.1,.25)))
objects=[]
for name,shape in [('ClosedLowerPanel',floor),('ClosedUpperPanel',roof),('SideWallsWithJackPort',walls)]:
 obj=doc.addObject('PartDesign::Feature',name);obj.Shape=shape;objects.append(obj)
jack=raw.copy();jack.Placement=App.Placement(V(15,1.2,1.2+1.35),App.Rotation(V(1,0,0),90))
obj=doc.addObject('PartDesign::Feature','OfficialJackAtTargetDatum');obj.Shape=jack;objects.append(obj)
assert all(jack.common(s).Volume<1e-7 for s in [floor,roof,walls])
# Evaluate maximal vertical extents and maximal inward caps in separate
# native solids. Width/length overbound is for panel checks, not a footprint.
checks=[]
for datum in [1.15,1.25]:
 envelope=Part.makeBox(10.5,12.3,4.1,V(9.75,0,datum-.8))
 max_floor=Part.makeBox(13,14,.30,V(8.5,0,0))
 max_roof=Part.makeBox(13,14,.30,V(8.5,0,4.6))
 hits=[envelope.common(s).Volume for s in [max_floor,max_roof]]
 assert all(h<1e-7 for h in hits)
 checks.append(dict(mount_datum_mm=datum,lower_clearance_mm=datum-.8-.3,
                    upper_clearance_mm=4.6-datum-3.3,intersection_mm3=hits))
doc.recompute();doc.saveAs(str(OUT/'conditional-printed-pocket.FCStd'))
Part.export(objects,str(OUT/'conditional-printed-pocket.step'))
report=dict(status='MOUNTING_STUDY_DONE_NOT_QUALIFIED',connector_selected=False,design_ready=False,
 case_xyz_mm=[86,54.7,4.9],broad_panel_nominal_mm=.4,mounting_face_vendor_y_mm=-1.35,
 vendor_height_above_mount_mm=raw.optimalBoundingBox().YMax+1.35,
 vendor_peg_depth_below_mount_mm=-1.35-raw.BoundBox.YMin,
 nominal_models=rows,scalar_drawing_scenarios=corners,
 drawing_upper_extent_above_mount_mm=above_plane_max,
 conditional_local_pocket=dict(selected=False,local_caps_nominal_mm=.25,max_inward_caps_mm=.30,
  rest_panels_mm=.4,patch_xy_mm=[13,14],mount_datum_target_mm=1.2,mount_datum_tolerance_mm=.05,
  peg_depth_scenario_max_mm=.8,pcb_requirement_mm=[.55,.65],solder_standoff_requirement_mm=[0,.05],
  native_panel_checks=checks,minimum_pcb_bottom_at_corners_mm=1.15-.65-.05,
  limits=['A physical datum/clamp and retention system is not yet designed',
          '0.25mm caps and +/-0.05mm mounting datum require print/strength/process assessment',
          'This is a feasible vertical interval under specified assumptions, not full tolerance or assembly proof']),
 limits=['Local port is a side-only rectangular diagnostic clearance, not final plug guidance or retention',
 'PCB is an unpopulated envelope, not routed copper or complete prototype',
 'Nominal STEP contains old peg diameters; current drawing dominates footprint/tolerance qualification',
 'Nominal PCB clearance is not adequate manufacturing or print tolerance proof',
 'No claim that all 2.5mm jacks or other closed printed panel thicknesses are impossible'],
 source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [SRC,Path(__file__)]})
(OUT/'mount-study.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(models=rows,drawing_upper_extent_above_mount_mm=above_plane_max,design_ready=False),indent=2))
