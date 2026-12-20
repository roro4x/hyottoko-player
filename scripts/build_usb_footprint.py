"""GCT USB4500 land-pattern candidate from local drawing A1 (2023-05-31).
No Edge.Cuts: rear cutout contour/radii need mechanical qualification.
"""
from pathlib import Path
from sexp import Atom as A,loads,dumps
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/libraries/Hyottoko.pretty';OUT.mkdir(parents=True,exist_ok=True)
f=loads('(footprint "USB_C_GCT_USB4500_16P_MidMount_DRAFT" (version 20260206) (generator "hyottoko-usb-landpattern") (layer "F.Cu") (descr "GCT USB4500 A1 2023-05-31. PCB0.8. Contact lands and plated slots only; cutout not qualified. NOT FOR FABRICATION") (tags "USB-C midmount USB4500 draft") (attr smd))')
for key,val,y,layer in [('Reference','REF**',-1.5,'F.SilkS'),('Value','USB4500 / CUTOUT OPEN',8.3,'F.Fab')]:
 f.append(loads(f'(property "{key}" "{val}" (at 0 {y}) (layer "{layer}") (effects (font (size .8 .8) (thickness .12))))'))
# Origin is contact-land row center, y increases toward mating face.
# A1/B12, A4/B9, B4/A9, B1/A12 are SAME-NET common physical lands.
# Coincident numbered pads preserve the 16-pin schematic. Only the first has
# F.Paste, so each physical common land has exactly one aperture.
for x,names,width in [(-3.2,['A1','B12'],.6),(-2.4,['A4','B9'],.6),
 (-1.75,['B8'],.3),(-1.25,['A5'],.3),(-.75,['B7'],.3),(-.25,['A6'],.3),
 (.25,['A7'],.3),(.75,['B6'],.3),(1.25,['A8'],.3),(1.75,['B5'],.3),
 (2.4,['B4','A9'],.6),(3.2,['B1','A12'],.6)]:
 for i,n in enumerate(names):
  layers='"F.Cu" "F.Mask"'+(' "F.Paste"' if i==0 else '')
  f.append(loads(f'(pad "{n}" smd rect (at {x} 0) (size {width} 1.1) (layers {layers}))'))
# Four plated shell retention slots, center pitch11.24 horizontal and4 vertical.
for x in [-5.62,5.62]:
 for y,copper,drill in [(1.15,1.8,1.4),(5.15,2.2,1.8)]:
  f.append(loads(f'(pad "SH" thru_hole oval (at {x} {y}) (size 1.0 {copper}) (drill oval .6 {drill}) (layers "*.Cu" "*.Mask"))'))
for start,end,layer in [((-4.47,.75),(4.47,7.25),'F.Fab'),((-6.4,-.8),(6.4,7.55),'F.CrtYd')]:
 f.append(loads(f'(fp_rect (start {start[0]} {start[1]}) (end {end[0]} {end[1]}) (stroke (width .05) (type default)) (fill none) (layer "{layer}"))'))
# These are dimensioned reference datums, deliberately not a guessed milling path.
for a,b in [((-7,6.75),(7,6.75)),((-4.62,1),(-4.62,6.75)),((4.62,1),(4.62,6.75))]:
 f.append(loads(f'(fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width .1) (type default)) (layer "Dwgs.User"))'))
f.append(loads('(fp_text user "PCB EDGE DATUM / CUTOUT NOT DEFINED" (at 0 9.5) (layer "Dwgs.User") (effects (font (size .6 .6) (thickness .1))))'))
(OUT/'USB_C_GCT_USB4500_16P_MidMount_DRAFT.kicad_mod').write_text(dumps(f)+'\n')
print('Generated USB4500 candidate: 16 logical contact pads, 12 paste apertures, 4 plated slots; no milling contour.')
