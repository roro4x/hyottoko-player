"""Explicit short regulator loops and carrier decoupling; partial board routing.

Nominal four-layer study, 0.6/0.3mm through vias. Not a fabrication stackup.
"""
import math
import pcbnew as k

def add_power_routes(board,parts,networks):
 tracks=[];vias=[]
 def xy(p):return k.VECTOR2I(k.FromMM(p[0]),k.FromMM(p[1]))
 def pad(ref,num):
  items=[p for p in parts[ref]['fp'].Pads() if p.GetNumber()==str(num)]
  assert len(items)==1,(ref,num)
  return items[0]
 def pos(ref,num):
  p=pad(ref,num).GetPosition();return (k.ToMM(p.x),k.ToMM(p.y))
 def route(net,points,width=.2,layer=k.F_Cu):
  for a,b in zip(points,points[1:]):
   if math.dist(a,b)<1e-7:continue
   t=k.PCB_TRACK(board);t.SetStart(xy(a));t.SetEnd(xy(b));t.SetWidth(k.FromMM(width))
   t.SetLayer(layer);t.SetNet(networks[net]);board.Add(t)
   tracks.append({'net':net,'layer':board.GetLayerName(layer),'start_mm':a,'end_mm':b,'width_mm':width})
 def via(net,point):
  v=k.PCB_VIA(board);v.SetViaType(k.VIATYPE_THROUGH);v.SetPosition(xy(point))
  v.SetWidth(k.FromMM(.6));v.SetDrill(k.FromMM(.3));v.SetLayerPair(k.F_Cu,k.B_Cu)
  v.SetNet(networks[net]);board.Add(v);vias.append({'net':net,'position_mm':point,'pad_mm':.6,'drill_mm':.3})
 for ref,num,net in [('U3',1,'+3V3'),('U3',2,'SW_L2'),('U3',3,'GND'),
  ('U3',4,'SW_L1'),('U3',5,'VSYS'),('U3',7,'GND'),('U3',8,'REG_VINA'),
  ('U3',9,'GND'),('U3',10,'+3V3'),('U3',11,'GND'),('L1',1,'SW_L1'),('L1',2,'SW_L2'),
  ('C4',1,'VSYS'),('C19',1,'VSYS'),('C6',1,'+3V3'),('C7',1,'+3V3'),
  ('R7',1,'VSYS'),('R7',2,'REG_VINA'),('C5',1,'REG_VINA'),('C8',1,'+3V3'),('C9',1,'+3V3'),('U1',3,'+3V3')]:
  assert pad(ref,num).GetNetname()==net,(ref,num)
 # Wide switch paths after short 0.2mm escapes at the 0.5mm-pitch IC.
 route('SW_L1',[pos('U3',4),(25.5,25.9)],.2)
 route('SW_L1',[(25.5,25.9),(24.73,25.13),pos('L1',1)],.5)
 route('SW_L2',[pos('U3',2),(26.5,25.9)],.2)
 route('SW_L2',[(26.5,25.9),(27.27,25.13),pos('L1',2)],.5)
 route('VSYS',[pos('U3',5),(24.5,26.7875)],.2)
 route('VSYS',[(24.5,26.7875),pos('C4',1),pos('C19',1)],.65)
 route('+3V3',[pos('U3',1),(27.5,26.7875)],.2)
 route('+3V3',[(27.5,26.7875),pos('C6',1),pos('C7',1)],.65)
 # Input/output power returns meet at the exposed pad/PGND, not through C5.
 route('GND',[pos('C19',2),pos('C4',2),(24.,28.),pos('U3',11)],.65)
 route('GND',[pos('C7',2),pos('C6',2),(28.,28.),pos('U3',11)],.65)
 route('GND',[pos('U3',3),pos('U3',11)],.2)
 route('GND',[pos('U3',7),(25.5,28.)],.2)
 route('GND',[pos('U3',9),(26.5,28.)],.2)
 for point in [(24.,28.),(28.,28.)]:via('GND',point)
 # Separate quiet supply and control-ground branches, with plane return.
 route('VSYS',[pos('C19',1),(18.6,26.75),(18.6,31.),pos('R7',1)],.2)
 route('REG_VINA',[pos('R7',2),(24.6,31.),(24.6,31.025),pos('C5',1),pos('U3',8)],.2)
 route('GND',[pos('C5',2),(26.,33.5)],.2);via('GND',(26.,33.5))
 route('GND',[pos('U3',9),(26.5,29.9),(27.4,30.3)],.2);via('GND',(27.4,30.3))
 # FB is sensed from the output-capacitor node on In2, away from L1/L2.
 route('+3V3',[pos('C6',1),(30.5,25.8)],.2);via('+3V3',(30.5,25.8))
 route('+3V3',[(30.5,25.8),(30.5,30.3),(28.5,30.3)],.2,k.In2_Cu)
 via('+3V3',(28.5,30.3))
 route('+3V3',[(28.5,30.3),(28.5,29.5),(27.,29.5),pos('U3',10)],.2)
 # Decouplers sit to the left of the module, behind the antenna feed.
 route('+3V3',[pos('C8',1),pos('U1',3)],.65)
 route('+3V3',[pos('C9',1),(5.15,12.45),(5.15,10.4),pos('U1',3)],.5)
 route('GND',[pos('C8',2),(2.35,8.8)],.3);via('GND',(2.35,8.8))
 route('GND',[pos('C9',2),pos('C8',2)],.3)
 # BQ24074 power-path block: bypasses at IN/BAT/OUT, with signal ground
 # separate from top-layer power returns. EP vias sit outside paste apertures.
 for ref,num,net in [('U2',2,'VBAT_PROTECTED'),('U2',3,'VBAT_PROTECTED'),
  ('U2',10,'VSYS'),('U2',11,'VSYS'),('U2',13,'VBUS'),('U2',16,'CHG_ISET'),
  ('U2',5,'GND'),('U2',8,'GND'),('U2',17,'GND'),
  ('C1',1,'VBUS'),('C2',1,'VBAT_PROTECTED'),('C20',1,'VBAT_PROTECTED'),('C3',1,'VSYS'),
  ('R3',1,'CHG_ISET')]:assert pad(ref,num).GetNetname()==net,(ref,num)
 # Shared USB lands carry both logical contacts; pad helper selects A side.
 for number in ['A4','A9']:
  x,y=pos('J1',number);route('VBUS',[(x,y),(x,10.2)],.35);via('VBUS',(x,10.2))
 for number in ['A1','A12']:
  x,y=pos('J1',number);edge_x=x+(-.05 if x<40 else .05)
  route('GND',[(x,y),(x,9.65),(edge_x,9.7),(edge_x,10.0)],.35);via('GND',(edge_x,10.0))
 route('VBUS',[(37.9,10.2),(37.9,11.4),(42.7,11.4),(42.7,10.2)],.65,k.In2_Cu)
 route('VBUS',[(40.75,10.2),(40.75,11.4)],.65,k.In2_Cu)
 via('VBUS',(40.75,10.2));route('VBUS',[(40.75,10.2),pos('C1',1)],.65)
 route('VBUS',[pos('C1',1),(40.75,12.7)],.65)
 route('VBUS',[(40.75,12.7),pos('U2',13)],.2)
 route('GND',[pos('C1',2),(42.65,12.5),(42.5,12.65)],.5);via('GND',(42.5,12.65))
 for no in [2,3]:
  p=pos('U2',no);route('VBAT_PROTECTED',[p,(37.6,p[1])],.2)
  route('VBAT_PROTECTED',[(37.6,p[1]),(36.9,15.)],.5)
 route('VBAT_PROTECTED',[pos('C2',1),(36.9,15.),pos('C20',1)],.65)
 route('GND',[pos('C2',2),(34.7,15.25),pos('C20',2)],.5);via('GND',(34.7,15.25))
 for no in [10,11]:
  p=pos('U2',no);route('VSYS',[p,(42.4,p[1])],.2)
  route('VSYS',[(42.4,p[1]),(42.7,15.),pos('C3',1)],.65)
 route('GND',[pos('C3',2),(45.15,16.3)],.5);via('GND',(45.15,16.3))
 for no,x,bend in [(5,39.25,39.3125),(8,40.75,40.6875)]:
  point=(38.8,17.4) if no==5 else (40.9,17.28)
  route('GND',[pos('U2',17),(bend,15.65),(bend,16.2),pos('U2',no),(x,17.),point],.2)
  via('GND',point)
 route('CHG_ISET',[pos('R3',1),(37.5,11.),(39.25,12.25),pos('U2',16)],.2)
 route('GND',[pos('R3',2),(35.075,12.)],.25);via('GND',(35.075,12.))
 # Main system path on In2, outside the broad antenna XY reservation.
 # It shares neither a narrow signal return nor the quiet VINA branch.
 route('VSYS',[pos('C3',1),(43.25,13.5)],.65);via('VSYS',(43.25,13.5))
 route('VSYS',[(43.25,13.5),(43.25,20.8),(34.8,20.8),(34.8,23.4),
  (33.7,24.5),(20.85,24.5),(18.6,26.75)],1.,k.In2_Cu)
 via('VSYS',(18.6,26.75))
 route('VSYS',[(18.6,26.75),pos('C19',1)],.65)
 # Protected battery connector: top escapes to B.Cu, no via-in-pad.
 route('VBAT_PROTECTED',[pos('C20',1),(37.5,17.1),(37.5,17.3)],.65);via('VBAT_PROTECTED',(37.5,17.3))
 route('VBAT_PROTECTED',[(37.5,17.3),(37.5,27.5),(40.,30.),(40.,40.3),(41.1,41.4)],.65,k.B_Cu)
 via('VBAT_PROTECTED',(41.1,41.4));route('VBAT_PROTECTED',[(41.1,41.4),pos('J2',1)],.3)
 via('GND',(41.1,40.2));route('GND',[(41.1,40.2),pos('J2',2)],.3)
 # Main 3V3 feed starts at C7; C6-to-FB remains a separate sense branch.
 # B.Cu approaches the module decouplers behind the antenna feed, outside
 # the actual all-layer antenna rectangle (broad 15mm reserve unqualified).
 route('+3V3',[pos('C7',1),(33.6,26.75)],.65);via('+3V3',(33.6,26.75))
 route('+3V3',[(33.6,26.75),(33.6,22.4),(21.2,22.4),(20.5,21.7),
  (20.5,20.9),(3.8,20.9),(3.8,9.)],.65,k.B_Cu)
 via('+3V3',(3.8,9.));route('+3V3',[(3.8,9.),(4.25,9.45),pos('C8',1)],.5)
 from pcb_power_control import add_power_control_routes
 add_power_control_routes(pad,pos,route,via)
 from pcb_temperature_guard import add_temperature_guard_routes
 add_temperature_guard_routes(pad,pos,route,via)
 from pcb_module_ground import add_module_ground_routes
 add_module_ground_routes(parts,pos,route,via)
 from pcb_esp_service import add_esp_service_routes
 add_esp_service_routes(pad,pos,route,via)
 from pcb_sd_routes import add_sd_routes
 add_sd_routes(parts,pad,pos,route,via)
 from pcb_ui_routes import add_ui_routes
 add_ui_routes(pad,pos,route,via)
 from pcb_button_next import add_next_button_routes
 add_next_button_routes(pad,pos,route,via)
 from pcb_button_play import add_play_button_routes
 add_play_button_routes(pad,pos,route,via)
 from pcb_button_volume import add_volume_button_routes
 add_volume_button_routes(pad,pos,route,via)
 from pcb_battery_sense import add_battery_sense_routes
 add_battery_sense_routes(pad,pos,route,via)
 from pcb_usb_cc import add_usb_cc_routes
 add_usb_cc_routes(pad,pos,route,via)
 from pcb_remaining_signals import add_remaining_signal_routes
 add_remaining_signal_routes(pad,pos,route,via)
 # One uninterrupted reference layer outside board/footprint keepouts.
 zone=k.ZONE(board);zone.SetLayer(k.In1_Cu);zone.SetNet(networks['GND'])
 zone.SetLocalClearance(k.FromMM(.2));zone.SetMinThickness(k.FromMM(.15));zone.SetPadConnection(k.ZONE_CONNECTION_FULL)
 poly=zone.Outline();poly.NewOutline()
 for point in [(1.2,6.5),(19.4,6.5),(19.4,1.2),(47.3,1.2),(47.3,53.5),(1.2,53.5)]:poly.Append(*[k.FromMM(v) for v in point])
 board.Add(zone);k.ZONE_FILLER(board).Fill(board.Zones())
 pairs=[('SW_L1','U3',4,'L1',1),('SW_L2','U3',2,'L1',2),
  ('VIN','U3',5,'C4',1),('VOUT','U3',1,'C6',1),('VINA','U3',8,'C5',1),('ESP_VDD','U1',3,'C8',1),
  ('CHARGER_IN','U2',13,'C1',1),('CHARGER_BAT','U2',2,'C2',1),('CHARGER_OUT','U2',11,'C3',1)]
 return {'status':'ALL_NAMED_NETS_ROUTING_CANDIDATE','fully_routed':True,
  'track_segments':tracks,'vias':vias,'reference_plane':'In1.Cu GND, footprint antenna keepout retained',
  'pad_center_distances_mm':{name:math.dist(pos(a,i),pos(b,j)) for name,a,i,b,j in pairs},
  'limits':['All named signal/supply nets and bare test lands routed; native complete connectivity and DRC required after generation',
  'No parasitic/EM/thermal extraction, current-density or full return-path proof',
  '0.6/0.3mm through vias and the explicit four-layer stackup candidate still need fabrication/assembly qualification',
  'No via-in-pad added in U3 exposed paste area; thermal qualification remains open']}
