"""EN RC, BOOT strap and 3.3V UART service lands; no populated connector."""
import pcbnew as k

def add_esp_service_routes(pad,pos,route,via):
 for ref,no,net in [('U1',8,'ESP_EN'),('U1',21,'ESP_BOOT_N'),('U1',35,'UART_RX'),('U1',36,'UART_TX'),
  ('R8',1,'+3V3'),('R8',2,'ESP_EN'),('R9',1,'+3V3'),('R9',2,'ESP_BOOT_N'),
  ('C10',1,'ESP_EN'),('C10',2,'GND'),('J3',1,'GND'),('J3',2,'+3V3'),
  ('J3',3,'UART_RX'),('J3',4,'UART_TX'),('J3',5,'ESP_EN'),('J3',6,'ESP_BOOT_N')]:
  assert pad(ref,no).GetNetname()==net,(ref,no)
 # EN capacitor beside the module pin, below the existing supply capacitors.
 route('ESP_EN',[pos('U1',8),(5.4,14.4),(4.5,15.3),pos('C10',1)],.2)
 route('ESP_EN',[pos('R8',2),(4.125,17.5),pos('C10',1)],.2)
 route('GND',[pos('C10',2),(2.3,17.65)],.25);via('GND',(2.3,17.65))
 route('+3V3',[pos('R8',1),(2.475,20.1)],.2);via('+3V3',(2.475,20.1))
 route('+3V3',[(2.475,20.1),(3.8,20.1)],.2,k.B_Cu)
 # Native six-land service row: no USB5V/automatic reset adapter assumed.
 route('GND',[pos('J3',1),(7.,26.1)],.25);via('GND',(7.,26.1))
 route('+3V3',[pos('R9',1),(12.,22.025),(12.,21.6)],.2);via('+3V3',(12.,21.6))
 route('+3V3',[(12.,21.6),(12.,20.9)],.2,k.B_Cu)
 route('+3V3',[(12.,21.6),(9.,21.6),(9.,26.1)],.2,k.In2_Cu)
 via('+3V3',(9.,26.1));route('+3V3',[(9.,26.1),pos('J3',2)],.2)
 route('ESP_BOOT_N',[pos('U1',21),(12.6,20.3),(13.9,21.6),(14.225,21.925),pos('R9',2)],.2)
 route('ESP_BOOT_N',[pos('R9',2),(15.4,23.775),(17.,23.775),pos('J3',6)],.2)
 # EN traverses the underside of the service region on In2; UART routes are
 # above it; TX changes to B.Cu before the wide VSYS path, with the ground layer intact.
 route('ESP_EN',[pos('C10',1),(5.3,15.3)],.2);via('ESP_EN',(5.3,15.3))
 route('ESP_EN',[(5.3,15.3),(3.1,15.3),(3.1,27.4),(15.,27.4),(15.,26.1)],.2,k.In2_Cu)
 via('ESP_EN',(15.,26.1));route('ESP_EN',[(15.,26.1),pos('J3',5)],.2)
 route('UART_RX',[pos('U1',35),(19.4,12.8)],.2);via('UART_RX',(19.4,12.8))
 route('UART_RX',[(19.4,12.8),(18.6,12.8),(18.,13.4),(18.,24.),(11.,24.),(11.,26.1)],.2,k.In2_Cu)
 via('UART_RX',(11.,26.1));route('UART_RX',[(11.,26.1),pos('J3',3)],.2)
 route('UART_TX',[pos('U1',36),(20.4,12.)],.2);via('UART_TX',(20.4,12.))
 route('UART_TX',[(20.4,12.),(20.4,23.)],.2,k.In2_Cu)
 via('UART_TX',(20.4,23.))
 route('UART_TX',[(20.4,23.),(19.5,23.9),(13.,23.9),(13.,26.1)],.2,k.B_Cu)
 via('UART_TX',(13.,26.1));route('UART_TX',[(13.,26.1),pos('J3',4)],.2)
