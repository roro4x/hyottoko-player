"""Explicit enable/switch and charger-programming copper for partial Rev C."""
import pcbnew as k

def add_power_control_routes(pad,pos,route,via):
 for ref,no,net in [('R6',1,'REG_EN'),('R6',2,'GND'),('R30',1,'VSYS'),('R30',2,'REG_EN_ON'),
  ('SW1',1,'REG_EN_ON'),('SW1',2,'REG_EN'),('SW1',3,'GND'),('U3',6,'REG_EN'),
  ('R4',1,'CHG_ILIM'),('R4',2,'GND'),('R5',1,'USB_ILIM_MODE'),('R5',2,'GND'),
  ('R31',1,'CHG_TS_BIAS'),('R31',2,'GND'),('U2',1,'CHG_TS_BIAS'),
  ('U2',6,'USB_ILIM_MODE'),('U2',12,'CHG_ILIM')]:assert pad(ref,no).GetNetname()==net,(ref,no)
 # EN pull-down local to TPS63031. Bare through vias are outside paste.
 route('REG_EN',[pos('U3',6),(24.5,29.2125),(24.,29.5)],.2);via('REG_EN',(24.,29.5))
 route('REG_EN',[(24.,29.5),(22.375,31.125),(22.375,32.15)],.2,k.In2_Cu)
 via('REG_EN',(22.375,32.15));route('REG_EN',[(22.375,32.15),pos('R6',1)],.2)
 via('GND',(24.025,32.15));route('GND',[(24.025,32.15),pos('R6',2)],.2)
 # Common contact is EN; OFF contact3 directly grounds it. ON uses R30.
 route('REG_EN',[pos('SW1',2),(42.45,19.9),(42.,19.45),(42.,19.3)],.2);via('REG_EN',(42.,19.3))
 route('REG_EN',[(42.,19.3),(35.85,19.3),(35.45,19.7)],.2,k.In2_Cu)
 via('REG_EN',(35.45,19.7))
 route('REG_EN',[(35.45,19.7),(34.6,20.55),(34.6,28.75),(31.85,31.5),(24.,31.5),(24.,29.5)],.2,k.B_Cu)
 via('GND',(45.2,19.3));route('GND',[(45.2,19.3),(43.95,19.9),pos('SW1',3)],.3)
 route('VSYS',[pos('R30',1),(35.4,20.8)],.2);via('VSYS',(35.4,20.8))
 route('REG_EN_ON',[pos('R30',2),(36.5,23.425)],.2);via('REG_EN_ON',(36.5,23.425))
 route('REG_EN_ON',[(36.5,23.425),(36.5,22.6),(39.,22.6),(39.,22.)],.2,k.In2_Cu)
 via('REG_EN_ON',(39.,22.));route('REG_EN_ON',[(39.,22.),(39.45,21.5),pos('SW1',1)],.2)
 # Fixed USB100 mode: EN1 pull-down; EN2 already GND. ILIM is populated
 # within the recommendation but is not the active limit in this mode.
 route('USB_ILIM_MODE',[pos('U2',6),(39.75,17.),(39.65,17.53)],.2)
 via('USB_ILIM_MODE',(39.65,17.53))
 route('USB_ILIM_MODE',[(39.65,17.53),(39.65,19.4),(40.25,20.),(43.3,20.),(43.6,19.7),(43.6,18.4),(44.5,17.5),(44.5,17.3)],.2,k.B_Cu)
 via('USB_ILIM_MODE',(44.5,17.3));route('USB_ILIM_MODE',[(44.5,17.3),(44.5,17.775),pos('R5',1)],.2)
 route('GND',[pos('R5',2),(45.725,17.2),(45.15,16.3)],.25)
 route('CHG_ILIM',[pos('U2',12),(42.,14.25),(42.25,14.),(42.25,13.5)],.2)
 via('CHG_ILIM',(42.25,13.5))
 route('CHG_ILIM',[(42.25,13.5),(41.75,13.),(41.75,11.),(45.75,11.),(45.75,9.9)],.2,k.B_Cu)
 via('CHG_ILIM',(45.75,9.9));route('CHG_ILIM',[(45.75,9.9),pos('R4',1)],.2)
 route('GND',[pos('R4',2),(46.15,12.975),(46.15,13.45)],.2);via('GND',(46.15,13.45))
 # Native TS bias resistor only; independent battery-temperature CE guard
 # and its remaining signal wiring must still be completed separately.
 route('CHG_TS_BIAS',[pos('U2',1),(37.9,14.25),(37.9,13.25)],.2);via('CHG_TS_BIAS',(37.9,13.25))
 route('CHG_TS_BIAS',[(37.9,13.25),(36.175,14.975),(36.175,17.8)],.2,k.B_Cu)
 via('CHG_TS_BIAS',(36.175,17.8));route('CHG_TS_BIAS',[(36.175,17.8),pos('R31',1)],.2)
 route('GND',[pos('R31',2),(34.525,19.7)],.2);via('GND',(34.525,19.7))
