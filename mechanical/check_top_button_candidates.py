"""Measure installed nominal library models; no component or actuator adoption."""
from pathlib import Path
import hashlib, json
import Part

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/research/sources/top-button-study-2026-10-22'
LIB = Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels/Button_Switch_SMD.3dshapes')
rows = []
for name in ['SW_Push_1P1T-SH_NO_CK_KMR2xxG.step', 'SW_SPDT_PCM12.step']:
    path = LIB / name
    shape = Part.read(str(path))
    b = shape.BoundBox
    assert shape.isValid() and len(shape.Solids) > 0
    rows.append({'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                 'valid': shape.isValid(), 'solids': len(shape.Solids),
                 'bbox_xyz_mm': [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax],
                 'provenance': 'Installed KiCad nominal library model, not manufacturer-certified maximum geometry'})
report = {'design_ready': False, 'replacement_adopted': False, 'models': rows,
          'scope': 'Read-only STEP validation and nominal bounding boxes; no case, PCB or footprint changes'}
(OUT / 'native-model-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
