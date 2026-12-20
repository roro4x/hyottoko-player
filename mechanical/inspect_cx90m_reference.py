"""Inspect a public, third-party STEP copy. Does not certify a Hirose model."""
from pathlib import Path
import json, hashlib
import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'mechanical/components/cx90m-vst-reference'
OUT = ROOT / 'mechanical/reports/cx90m-reference'
OUT.mkdir(exist_ok=True)
path = BASE / 'CX90M-16P.step'
blob = path.read_bytes()
assert hashlib.sha1(b'blob ' + str(len(blob)).encode() + b'\0' + blob).hexdigest() == 'a41965121bea347bf574c725de8c2267b5f9fda0'
shape = Part.read(str(path))
assert shape.isValid()
def bbox(s):
    b = s.BoundBox
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]
planes = []
for i, f in enumerate(shape.Faces):
    if not isinstance(f.Surface, Part.Plane):
        continue
    n = f.normalAt(0, 0)
    b = f.BoundBox
    if abs(n.z) > .999999 and b.XLength < .5 and b.YLength < 1.5:
        planes.append({'index': i, 'normal_z': n.z, 'area_mm2': f.Area, 'bbox_mm': bbox(f)})
tails = sorted([f for f in planes if f['normal_z'] < 0 and f['bbox_mm'][1] > 1.4
                and 1.1 < f['bbox_mm'][2] < 1.25], key=lambda f: f['bbox_mm'][0])
assert len(tails) == 18
centres = [(f['bbox_mm'][0]+f['bbox_mm'][3])/2 for f in tails]
assert max(abs(x-(-4.25+i*.5)) for i,x in enumerate(centres)) < .00001
datum = sum(f['bbox_mm'][2] for f in tails)/len(tails)
spread = max(f['bbox_mm'][2] for f in tails)-min(f['bbox_mm'][2] for f in tails)
assert spread < .00001
aligned = shape.copy()
# Proper translation only; x and y retain the source STEP orientation.
# Source raw Y becomes mechanical +Y; KiCad board Y is reversed in STEP.
# The VST footprint's -1.2 Z offset places these tail planes 0.020mm below Cu.
# Use the measured 18 undersides instead, and expose the disagreement.
aligned.translate(App.Vector(0, 2.2, -datum))
projections = []
for f in tails:
    b=f['bbox_mm'];lo=b[1]+2.2;hi=b[4]+2.2
    overlap=max(0,min(hi,4.30)-max(lo,3.40))
    assert overlap>.40
    projections.append({'source_face':f['index'],'x_centre_mm':(b[0]+b[3])/2,
                        'tail_y_interval_mm':[lo,hi], 'pad_y_interval_mm':[3.40,4.30],
                        'longitudinal_overlap_mm':overlap})
doc=App.newDocument('CX90MReferenceSurface')
obj=doc.addObject('PartDesign::Feature','ReferenceSurface')
obj.Label='Third-party surface model - measured tail datum - no fit certificate'
obj.Shape=aligned
doc.recompute();doc.saveAs(str(OUT/'tail-datum-surface.FCStd'))
App.closeDocument(doc.Name)
report = {'status': 'THIRD_PARTY_STEP_INSPECTION_ONLY', 'design_ready': False,
          'valid': shape.isValid(), 'solids': len(shape.Solids),
          'shells':len(shape.Shells),'closed_shells':sum(s.isClosed() for s in shape.Shells),
          'bbox_mm': bbox(shape), 'volume_mm3': shape.Volume,
          'volume_is_solid_material_measure':False,
          'small_horizontal_faces': planes,
          'alignment':{'translation_mm':[0,2.2,-datum], 'rotation':'identity',
                       'underside_planes':len(tails), 'raw_tail_datum_z_mm':datum,
                       'tail_plane_spread_mm':spread,
                       'vst_footprint_tail_z_relative_to_copper_mm':datum-1.2,
                       'pin_identity_verified':False},
          'aligned_bbox_mm':bbox(aligned),'tail_pad_projection':projections,
          'minimum_tail_longitudinal_overlap_mm':min(p['longitudinal_overlap_mm'] for p in projections),
          'catalog_comparison':{'nominal_width_mm':11,'nominal_depth_mm':6.55,'nominal_height_mm':2.96,
                                'model_height_difference_mm':shape.BoundBox.ZLength-2.96,
                                'same_as_official_current_step_proven':False},
          'limitations':['Source is a 2020 FreeCAD model from VST104, not a verified manufacturer download',
                         'Zero solids: do not use Boolean common Volume as a collision certificate',
                         '18 geometric tail planes do not establish electrical pin identity',
                         'Nominal drawing/model agreement does not establish component tolerances or seating correlation'],
          'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in [Path(__file__), path, BASE/'CX90M-16P.kicad_mod', BASE/'LICENSE']}}
(OUT/'inspection.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','valid','solids','bbox_mm']}), flush=True)
print('SMALL_HORIZONTAL_FACES', json.dumps(planes), flush=True)
