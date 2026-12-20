"""Coilcraft LPS3015 land pattern, document 436-1 p2, mm dimensions.
Project-owned transcription, not an upstream Coilcraft CAD model.
No solder-paste aperture tuning or assembly qualification is implied.
"""
from pathlib import Path
from sexp import loads, children

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'hardware/rev-a/libraries/Hyottoko.pretty'
OUT.mkdir(parents=True, exist_ok=True)
# Overall 3.30 x 3.05, inner gaps 1.02 at ends and 1.78 at waist.
# Outer corner straight section height 2.54; top flat overall width 2.79.
left = [(-1.65,-1.27),(-1.395,-1.525),(-.51,-1.525),
        (-.51,-.825),(-.89,-.51),(-.89,.51),(-.51,.825),
        (-.51,1.525),(-1.395,1.525),(-1.65,1.27)]
lines = ['(footprint "L_Coilcraft_LPS3015" (version 20241229) (generator "hyottoko")',
         '(layer "F.Cu")',
         '(descr "Coilcraft LPS3015 recommended land pattern; 436-1 p2; overall height max 1.63 mm incl terminations; review before fabrication")',
         '(tags "inductor Coilcraft LPS3015") (attr smd)',
         '(property "Reference" "L?" (at 0 -2.35 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness .15))))',
         '(property "Value" "L_Coilcraft_LPS3015" (at 0 2.35 0) (layer "F.Fab") (effects (font (size 1 1) (thickness .15))))']
for layer, halfx, halfy, width in [('F.Fab',1.475,1.475,.1), ('F.CrtYd',1.9,1.8,.05)]:
    lines.append(f'(fp_rect (start {-halfx} {-halfy}) (end {halfx} {halfy}) (stroke (width {width}) (type default)) (fill none) (layer "{layer}"))')
for number, sign in [('1',1),('2',-1)]:
    anchor = -1.27 * sign
    pts = ' '.join(f'(xy {round(x*sign-anchor,5)} {y})' for x,y in left)
    lines.append(f'''(pad "{number}" smd custom (at {anchor} 0) (size .65 .65)
      (layers "F.Cu" "F.Paste" "F.Mask")
      (options (clearance outline) (anchor circle))
      (primitives (gr_poly (pts {pts}) (width 0) (fill yes))))''')
lines.append(')')
target = OUT / 'L_Coilcraft_LPS3015.kicad_mod'
target.write_text('\n'.join(lines) + '\n')
assert {p[1] for p in children(loads(target.read_text()),'pad')} == {'1','2'}
print(target)
