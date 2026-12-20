"""ESP32 module ground copper, including every physical split EPAD land.

Nominal through vias outside declared paste; no RF/thermal/process approval.
"""
import pcbnew as k

def add_module_ground_routes(parts,pos,route,via):
 fp=parts['U1']['fp']
 grounds=[p for p in fp.Pads() if p.GetNetname()=='GND']
 assert len(grounds)==29
 assert {p.GetNumber() for p in grounds}=={'1','2','27','38','39','40','55'}|{str(n) for n in range(41,55)}
 # Rear ground row, behind the nominal all-layer antenna keepout.
 row=[pos('U1',n) for n in range(54,40,-1)]
 route('GND',row,.25)
 route('GND',[pos('U1',2),pos('U1',1),(6.3,8.25),pos('U1',54)],.25)
 route('GND',[pos('U1',38),pos('U1',39),pos('U1',40),(18.1,8.25),pos('U1',41)],.25)
 for x in [8.6,16.6]:
  route('GND',[(x,7.55),(x,8.6)],.3);via('GND',(x,8.6))
 # Nine separate physical lands share pin 55. Connect copper explicitly,
 # rather than treating the repeated logical pad number as proof of joining.
 ep=[p for p in grounds if p.GetNumber()=='55']
 points={(round(k.ToMM(p.GetPosition().x),4),round(k.ToMM(p.GetPosition().y),4)) for p in ep}
 assert points=={(x,y) for x in [10.7,12.2,13.7] for y in [12.1,13.6,15.1]}
 for y in [12.1,13.6,15.1]:route('GND',[(10.7,y),(12.2,y),(13.7,y)],.5)
 route('GND',[(12.2,12.1),(12.2,13.6),(12.2,15.1)],.5)
 for x,anchor in [(8.8,10.7),(15.6,13.7)]:
  route('GND',[(anchor,13.6),(x,13.6)],.5);via('GND',(x,13.6))
 # Isolated lower-edge ground contact gets its own plane access.
 route('GND',[pos('U1',27),(18.8,19.65)],.25);via('GND',(18.8,19.65))
