"""Reopen saved native CAD; inspect contacts and generate native-section SVG."""
from pathlib import Path
import json, hashlib, html
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mechanical/jack25-fr4-retention'
doc=App.openDocument(str(OUT/'jack25-fr4-retention.FCStd'))
objects={o.Name:o.Shape for o in doc.Objects if hasattr(o,'Shape')}
assert len(objects)==20 and all(s.isValid() for s in objects.values())
contacts={}
for i in range(1,5):
    contacts[f'pcb_to_foot_{i}']=objects['UnroutedPCB'].distToShape(objects[f'PrintedFoot{i}'])[0]
    assert contacts[f'pcb_to_foot_{i}']<1e-7
for i in range(1,5):
    contacts[f'foot_to_FR4_{i}']=objects[f'PrintedFoot{i}'].distToShape(objects[f'FR4Retainer{i}'])[0]
    assert contacts[f'foot_to_FR4_{i}']<1e-7
    contacts[f'FR4_to_post_{i}']=objects[f'FR4Retainer{i}'].distToShape(objects['LowerTray'])[0]
    assert contacts[f'FR4_to_post_{i}']<1e-7
contacts['pcb_to_lower']=objects['UnroutedPCB'].distToShape(objects['LowerTray'])[0]
assert contacts['pcb_to_lower']<1e-7
gaps={f'jack_to_foot_{i}':objects['OfficialJack'].distToShape(objects[f'PrintedFoot{i}'])[0] for i in range(1,5)}
assert min(gaps.values())>.1
gaps['jack_to_lower']=objects['OfficialJack'].distToShape(objects['LowerTray'])[0]
gaps['jack_to_upper']=objects['OfficialJack'].distToShape(objects['UpperCover'])[0]
assert min(gaps.values())>.05
# Native maximal vertical envelopes against caps at the declared inward limit.
corner_report=[]
for mount in [1.005,1.205]:
    envelope=Part.makeBox(10.5,12.3,3.3,App.Vector(9.75,0,mount))
    maxroof=Part.makeBox(25,14,.30,App.Vector(2.5,0,4.6))
    assert envelope.common(maxroof).Volume<1e-7
    corner_report.append(dict(mount_mm=mount,roof_gap_mm=envelope.distToShape(maxroof)[0]))
colors={'LowerTray':'#98b7d2','UpperCover':'#98b7d2','UnroutedPCB':'#73af81','OfficialJack':'#626f7b'}
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="430" viewBox="0 0 1100 430">',
     '<rect width="1100" height="430" fill="#faf9f6"/>',
     '<text x="35" y="38" font-size="24" font-family="sans-serif">Jack 2.5 / PCB retention — native CAD section Y=4 mm</text>',
     '<text x="35" y="68" font-size="16" font-family="sans-serif">86 × 54.7 × 4.9 mm case; local study only; strength/process unqualified</text>',
     '<defs><clipPath id="crop"><rect x="35" y="100" width="1020" height="176"/></clipPath></defs>',
     '<g clip-path="url(#crop)">']
for name,shape in objects.items():
    color=colors.get(name,'#cc9864' if name.startswith('PrintedFoot') else '#b693c8' if name.startswith('FR4Retainer') else '#a2a2a2')
    for wire in shape.slice(App.Vector(0,1,0),4):
        points=wire.discretize(Deflection=.015)
        if not points:continue
        d='M '+' L '.join(f'{35+p.x*34:.3f},{100+(4.9-p.z)*34:.3f}' for p in points)
        if wire.isClosed():d+=' Z'
        svg.append(f'<path d="{d}" fill="{color}" fill-opacity=".7" stroke="#263747" stroke-width=".8"/>')
svg += ['</g>', '<g font-family="sans-serif" font-size="17" fill="#263747">',
        '<text x="35" y="310">Blue: printed tray/cover. Green: PCB. Grey: OEM jack / fastener envelopes.</text>',
        '<text x="35" y="340">Ochre: printed feet. Purple: 1mm FR4 retainers. Closed caps clear the jack.</text>',
        '<text x="35" y="370">Section is clipped to X=0…30 mm. Only the pair of clamps at Y=4 mm is cut.</text>',
        '<text x="35" y="400">Not a print drawing, tolerance qualification or structural proof.</text>', '</g></svg>']
(OUT/'native-section.svg').write_text('\n'.join(svg)+'\n')
report=dict(native_reopen='PASS',valid_shapes=len(objects),nominal_contacts_mm=contacts,
            nominal_gaps_mm=gaps,native_vertical_corner_checks=corner_report,
            scope='Local nominal geometry and two vertical endpoints; no full assembly tolerance or load proof',
            sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [Path(__file__),OUT/'jack25-fr4-retention.FCStd',OUT/'jack25-fr4-retention.step']})
(OUT/'native-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
