from pathlib import Path
from sexp import loads,children,child
K=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols')
R=Path(__file__).resolve().parents[1]
for f,n in [(R/'tools/espressif-kicad/symbols/Espressif.kicad_sym','ESP32-MINI-1'),(K/'Regulator_Switching.kicad_sym','TPS63031DSK'),(K/'Battery_Management.kicad_sym','BQ24074RGT'),(K/'Connector.kicad_sym','Micro_SD_Card'),(K/'Connector.kicad_sym','USB_C_Receptacle_USB2.0_16P')]:
 root=loads(f.read_text()); s=next(x for x in children(root,'symbol') if x[1]==n)
 print(n)
 for sub in children(s,'symbol'):
  for pin in children(sub,'pin'):
   print(child(pin,'number')[1],child(pin,'name')[1],child(pin,'at')[1:],pin[1:3])
