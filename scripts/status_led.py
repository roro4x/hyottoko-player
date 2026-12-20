"""Exact prototype LED and original land pattern transcribed from Kingbright.
KiCad functional numbering: 1 cathode, 2 anode. See revision polarity note.
No generic 0603 3D model is attached as an exact component model.
"""
from pathlib import Path

NAME='LED_Kingbright_KP1608SURC'
DATASHEET='https://static.chipdip.ru/lib/617/DOC047617511.pdf'
def build_footprint(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    text=f'''(footprint "{NAME}" (version 20260306) (generator "hyottoko-native-generator")
 (layer "F.Cu")
 (descr "Kingbright KP-1608SURC; DSAA4838 V19A p1: 0.8 square lands / 0.85 gap. Functional pad1=K, pad2=A; old KDA0019 endpoint numbers differ. Max body 1.7x0.9x1.1mm. No exact 3D model.")
 (attr smd)
 (property "Reference" "REF**" (at 0 -1.4 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
 (property "Value" "KP-1608SURC" (at 0 1.4 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
 (fp_rect (start -0.8 -0.4) (end 0.8 0.4) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
 (fp_line (start -0.8 -0.2) (end -0.6 -0.4) (stroke (width 0.1) (type default)) (layer "F.Fab"))
 (fp_text user "K" (at -0.5 0 0) (layer "F.Fab") (effects (font (size 0.3 0.3) (thickness 0.05))))
 (fp_line (start -1.5 -0.65) (end -1.5 0.65) (stroke (width 0.12) (type default)) (layer "F.SilkS"))
 (fp_rect (start -1.5 -0.7) (end 1.5 0.7) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
 (pad "1" smd rect (at -0.825 0) (size 0.8 0.8) (layers "F.Cu" "F.Paste" "F.Mask"))
 (pad "2" smd rect (at 0.825 0) (size 0.8 0.8) (layers "F.Cu" "F.Paste" "F.Mask"))
)'''
    (folder/(NAME+'.kicad_mod')).write_text(text+'\n')
