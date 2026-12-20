"""Explicit 10MHz SPI-card copper; geometry only, not SI/transient approval."""
import pcbnew as k

def add_sd_routes(parts,pad,pos,route,via):
 for ref,no,net in [('U1',30,'SD_SCK_MCU'),('U1',31,'SD_MOSI_MCU'),('U1',32,'SD_MISO'),('U1',34,'SD_CS'),('U1',9,'SD_DETECT_N'),
  ('J5',1,'SD_DAT2'),('J5',2,'SD_CS'),('J5',3,'SD_MOSI'),('J5',4,'+3V3'),('J5',5,'SD_SCK'),('J5',6,'GND'),('J5',7,'SD_MISO'),('J5',8,'SD_DAT1'),('J5',9,'SD_DETECT_N'),('J5',10,'GND')]:
  assert pad(ref,no).GetNetname()==net,(ref,no)
 # Source resistors immediately outside the module's right courtyard.
 route('SD_SCK_MCU',[pos('U1',30),pos('R12',1)],.2)
 route('SD_MOSI_MCU',[pos('U1',31),(19.6,16.),(20.675,14.925),pos('R13',1)],.2)
 route('SD_SCK',[pos('R12',2),(22.5,16.975),(22.5,23.4)],.2);via('SD_SCK',(22.5,23.4))
 route('SD_MOSI',[pos('R13',2),(23.5,15.575),(23.5,23.4)],.2);via('SD_MOSI',(23.5,23.4))
 route('SD_SCK',[(22.5,23.4),(22.5,30.),(20.3,32.2),(8.4,32.2),(8.4,33.775)],.2,k.B_Cu)
 route('SD_MOSI',[(23.5,23.4),(23.2,23.7),(23.2,27.9),(22.95,28.15),(22.95,30.6),(20.45,33.1),(9.6,33.1),(9.6,35.975),(7.2,35.975)],.2,k.B_Cu)
 for net,no,x,y in [('SD_SCK',5,8.4,33.775),('SD_MOSI',3,7.2,35.975)]:
  via(net,(x,y));route(net,[(x,y),pos('J5',no)],.2)
 # MISO bridges the main B.Cu feed and UART on F.Cu, then reaches the card.
 route('SD_MISO',[pos('U1',32),(19.4,15.2)],.2);via('SD_MISO',(19.4,15.2))
 route('SD_MISO',[(19.4,15.2),(19.4,18.),(19.1,18.3)],.2,k.B_Cu);via('SD_MISO',(19.1,18.3))
 route('SD_MISO',[(19.1,18.3),(19.8,19.),(19.8,20.5),(17.9,22.4),(17.9,25.3),(17.4,25.8),(17.2,26.),(17.2,27.)],.2);via('SD_MISO',(17.2,27.))
 route('SD_MISO',[(17.2,27.),(17.2,28.6),(16.,30.),(7.2,30.),(7.2,31.575)],.2,k.B_Cu)
 via('SD_MISO',(7.2,31.575));route('SD_MISO',[(7.2,31.575),pos('J5',7)],.2)
 route('SD_MISO',[(17.2,27.),(18.,27.6),(18.,44.3),(16.,44.3)],.2,k.In2_Cu)
 via('SD_MISO',(16.,44.3));route('SD_MISO',[(16.,44.3),pos('R15',2)],.2)
 # CS stays on the top layer below its bridge; this avoids the SPI fanout.
 route('SD_CS',[pos('U1',34),(19.4,13.6)],.2);via('SD_CS',(19.4,13.6))
 route('SD_CS',[(19.4,13.6),(21.3,15.5),(21.3,19.6)],.2,k.B_Cu);via('SD_CS',(21.3,19.6))
 route('SD_CS',[(21.3,19.6),(21.3,21.5),(21.3,23.6),(19.3,25.6),(18.4,25.6),(17.9,26.1),(17.9,39.2),(10.,39.2)],.2)
 via('SD_CS',(10.,39.2))
 route('SD_CS',[(10.,39.2),(10.,36.9),(7.2,36.9),(7.2,37.075)],.2,k.B_Cu)
 via('SD_CS',(7.2,37.075));route('SD_CS',[(7.2,37.075),pos('J5',2)],.2)
 route('SD_CS',[(10.,39.2),(12.9,42.1),(13.3,42.5),(15.925,42.5),(15.925,42.1)],.2,k.B_Cu)
 via('SD_CS',(15.925,42.1));route('SD_CS',[(15.925,42.1),pos('R14',2)],.2)
 # Card detect: inward escape avoids EN capacitor and the adjacent GPIOs.
 route('SD_DETECT_N',[pos('U1',9),(7.5,15.2)],.2);via('SD_DETECT_N',(7.5,15.2))
 route('SD_DETECT_N',[(7.5,15.2),(7.5,17.2),(8.6,18.3)],.2,k.B_Cu);via('SD_DETECT_N',(8.6,18.3))
 route('SD_DETECT_N',[(8.6,18.3),(8.6,20.),(6.2,22.4)],.2,k.In2_Cu)
 via('SD_DETECT_N',(6.2,22.4))
 route('SD_DETECT_N',[(6.2,22.4),(6.2,27.5),(14.6,27.5),(15.075,27.975),(15.075,28.15)],.2,k.B_Cu)
 via('SD_DETECT_N',(15.075,28.15));route('SD_DETECT_N',[(15.075,28.15),pos('J5',9)],.2)
 route('SD_DETECT_N',[(15.075,28.15),(15.075,46.5),(3.825,46.5),(3.825,44.2)],.2,k.In2_Cu)
 via('SD_DETECT_N',(3.825,44.2));route('SD_DETECT_N',[(3.825,44.2),pos('R18',2)],.2)
 # Unused DAT1/DAT2 remain pulled up, independent from the MCU SPI nets.
 route('SD_DAT1',[pos('J5',8),(7.4,30.475),(7.4,29.3)],.2);via('SD_DAT1',(7.4,29.3))
 route('SD_DAT1',[(7.4,29.3),(7.8,29.7),(7.8,41.5),(7.325,41.975),(7.325,44.3)],.2,k.In2_Cu)
 via('SD_DAT1',(7.325,44.3));route('SD_DAT1',[(7.325,44.3),pos('R16',2)],.2)
 route('SD_DAT2',[pos('J5',1),(8.4,38.175)],.2);via('SD_DAT2',(8.4,38.175))
 route('SD_DAT2',[(8.4,38.175),(9.,38.775),(9.,42.5),(10.8,44.45),(11.625,44.45)],.2,k.B_Cu)
 via('SD_DAT2',(11.625,44.45));route('SD_DAT2',[(11.625,44.45),pos('R17',2)],.2)
 # Dedicated supply branch, with a B.Cu bridge across detect and MISO.
 route('+3V3',[(33.6,26.75),(33.6,32.9),(27.8,32.9),(27.,33.7),(27.,34.4),(19.5,34.4),(19.5,34.875)],.5,k.In2_Cu)
 via('+3V3',(19.5,34.875));route('+3V3',[(19.5,34.875),(13.5,34.875)],.5,k.B_Cu)
 via('+3V3',(13.5,34.875));route('+3V3',[(13.5,34.875),(9.,34.875)],.5,k.In2_Cu)
 route('+3V3',[(10.8,34.875),(10.8,40.),(8.7,42.1),(8.1,42.1)],.5,k.In2_Cu)
 via('+3V3',(9.,34.875));route('+3V3',[(9.,34.875),pos('J5',4)],.3)
 via('+3V3',(8.1,42.1))
 route('+3V3',[(8.1,42.1),(7.275,42.925),pos('C12',1)],.3)
 route('+3V3',[(8.1,42.1),(9.2,43.2),pos('C11',1)],.3)
 route('+3V3',[(8.1,42.1),(9.2,43.2),(13.2,43.2)],.2,k.In2_Cu)
 via('+3V3',(13.2,43.2));route('+3V3',[(13.2,43.2),pos('R14',1),pos('R15',1),(14.275,46.5),(2.175,46.5)],.2)
 for ref in ['R16','R17','R18']:
  x=k.ToMM(pad(ref,1).GetPosition().x);route('+3V3',[pos(ref,1),(x,46.5)],.2)
 # Direct plane returns for supply caps and every physical shield land.
 route('GND',[pos('C12',2),(5.725,44.3)],.25);via('GND',(5.725,44.3))
 route('GND',[pos('C11',2),(11.75,42.)],.3);via('GND',(11.75,42.))
 route('GND',[pos('J5',6),(7.2,32.675)],.25);via('GND',(7.2,32.675))
 for a,z in [((5.975,29.275),(5.7,28.1)),((13.575,29.025),(12.4,28.3)),((5.975,40.625),(5.7,41.8)),((14.225,40.975),(14.225,41.9))]:
  route('GND',[a,z],.3);via('GND',z)
 route('GND',[pos('J5',10),(16.65,41.7)],.3);via('GND',(16.65,41.7))
