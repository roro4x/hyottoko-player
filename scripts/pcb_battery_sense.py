"""Switched battery-divider copper; no ADC accuracy/leakage acceptance."""
import pcbnew as k

def add_battery_sense_routes(pad,pos,route,via):
 expected={('U1',7):'BAT_ADC',('U1',22):'BAT_SENSE_EN',('Q1',1):'SENSE_GATE',('Q1',2):'VBAT_PROTECTED',('Q1',3):'VBAT_SENSE_SW',('Q2',1):'BAT_SENSE_EN',('Q2',2):'GND',('Q2',3):'SENSE_GATE',('R26',1):'VBAT_PROTECTED',('R26',2):'SENSE_GATE',('R27',1):'BAT_SENSE_EN',('R27',2):'GND',('R28',1):'VBAT_SENSE_SW',('R28',2):'BAT_ADC',('R29',1):'BAT_ADC',('R29',2):'GND',('C18',1):'BAT_ADC',('C18',2):'GND'}
 for (ref,no),net in expected.items():assert pad(ref,no).GetNetname()==net,(ref,no)
 # Filter at the ADC pin; resistor-divider return gets its own plane access.
 route('BAT_ADC',[pos('U1',7),(5.4,13.6),(4.475,14.),pos('C18',1)],.2)
 route('GND',[pos('C18',2),(2.2,15.15)],.25);via('GND',(2.2,15.15))
 route('BAT_ADC',[pos('U1',7),(7.5,13.6)],.2);via('BAT_ADC',(7.5,13.6))
 route('BAT_ADC',[(7.5,13.6),(6.2,14.9),(6.2,19.9)],.2,k.In2_Cu);via('BAT_ADC',(6.2,19.9))
 route('BAT_ADC',[(6.2,19.9),(4.7,21.4),pos('R29',1)],.2)
 route('BAT_ADC',[pos('R29',1),(3.1875,21.4),(3.1875,23.6),pos('R28',2)],.2)
 route('GND',[pos('R29',2),(2.475,22.5)],.25);via('GND',(2.475,22.5))
 # The long switched supply is BEFORE R28; no switching node is used as a
 # substitute for the protected battery. B/F bridges preserve existing nets.
 route('VBAT_SENSE_SW',[pos('R28',1),(2.475,24.7),(4.8,24.7)],.2);via('VBAT_SENSE_SW',(4.8,24.7))
 route('VBAT_SENSE_SW',[(4.8,24.7),(4.8,23.8),(7.9,23.8),(7.9,21.9)],.2,k.In2_Cu)
 via('VBAT_SENSE_SW',(7.9,21.9))
 route('VBAT_SENSE_SW',[(7.9,21.9),(7.9,22.4),(10.7,22.4)],.2,k.B_Cu);via('VBAT_SENSE_SW',(10.7,22.4))
 route('VBAT_SENSE_SW',[(10.7,22.4),(10.7,23.),(17.4,23.),(17.4,11.),(29.7,11.),(29.7,23.4)],.2,k.In2_Cu)
 via('VBAT_SENSE_SW',(29.7,23.4));route('VBAT_SENSE_SW',[(29.7,23.4),(29.7,29.3),(31.3,30.8)],.2,k.B_Cu)
 via('VBAT_SENSE_SW',(31.3,30.8))
 route('VBAT_SENSE_SW',[(31.3,30.8),(31.3,33.8),(27.8,33.8),(27.8,36.),pos('Q1',3)],.2)
 # Protected input to Q1 and its source-to-gate pull-up.
 route('VBAT_PROTECTED',[(40.,38.5),(40.7,38.5)],.2,k.B_Cu);via('VBAT_PROTECTED',(40.7,38.5))
 route('VBAT_PROTECTED',[(40.7,38.5),(40.7,37.7),(35.,37.4)],.2,k.In2_Cu)
 via('VBAT_PROTECTED',(35.,37.4));route('VBAT_PROTECTED',[(35.,37.4),(31.8,37.4),(31.4,37.8),(31.4,38.)],.2);via('VBAT_PROTECTED',(31.4,38.))
 route('VBAT_PROTECTED',[(31.4,38.),(30.,38.5)],.2,k.In2_Cu);via('VBAT_PROTECTED',(30.,38.5))
 route('VBAT_PROTECTED',[(30.,38.5),(30.,37.8),(25.5,37.8),(25.5,38.)],.2,k.B_Cu);via('VBAT_PROTECTED',(25.5,38.))
 route('VBAT_PROTECTED',[(25.5,38.),pos('Q1',2),pos('R26',1)],.2)
 # Q2 opens Q1; R26 restores its gate to the protected source when disabled.
 route('SENSE_GATE',[pos('Q1',1),(23.6,35.9)],.2);via('SENSE_GATE',(23.6,35.9))
 route('SENSE_GATE',[(23.6,35.9),(23.6,38.2),(23.4,38.4),(23.4,39.9),(27.4,39.9),(27.4,38.9)],.2,k.B_Cu)
 via('SENSE_GATE',(27.4,38.9));route('SENSE_GATE',[(27.4,38.9),pos('R26',2)],.2)
 route('SENSE_GATE',[(23.4,39.),(23.65,39.)],.2,k.B_Cu)
 via('SENSE_GATE',(23.65,39.));route('SENSE_GATE',[(23.65,39.),pos('Q2',3)],.2)
 route('GND',[pos('Q2',2),(19.4,39.95)],.25);via('GND',(19.4,39.95))
 route('GND',[pos('R27',2),(21.825,43.)],.25);via('GND',(21.825,43.))
 route('BAT_SENSE_EN',[pos('R27',1),(20.175,40.9)],.2);via('BAT_SENSE_EN',(20.175,40.9))
 route('BAT_SENSE_EN',[(20.175,40.9),(20.175,38.725),(19.4,38.05)],.2,k.In2_Cu)
 via('BAT_SENSE_EN',(19.4,38.05));route('BAT_SENSE_EN',[(19.4,38.05),pos('Q2',1)],.2)
 # GPIO4 escape inside the module's rear area, then above the existing
 # digital signal vias. All of this remains behind the actual antenna area.
 route('BAT_SENSE_EN',[pos('U1',22),(13.4,18.5),(13.8,18.1)],.2);via('BAT_SENSE_EN',(13.8,18.1))
 route('BAT_SENSE_EN',[(13.8,18.1),(13.8,10.6),(30.7,10.6),(30.7,23.4)],.2,k.In2_Cu)
 via('BAT_SENSE_EN',(30.7,23.4))
 route('BAT_SENSE_EN',[(30.7,23.4),(31.2,23.9),(31.2,28.6),(32.3,30.2)],.2,k.B_Cu);via('BAT_SENSE_EN',(32.3,30.2))
 route('BAT_SENSE_EN',[(32.3,30.2),(32.3,31.9)],.2);via('BAT_SENSE_EN',(32.3,31.9))
 route('BAT_SENSE_EN',[(32.3,31.9),(32.3,33.),(27.,33.),(27.,37.)],.2,k.B_Cu);via('BAT_SENSE_EN',(27.,37.))
 route('BAT_SENSE_EN',[(27.,37.),(28.,38.),(28.,39.9),(22.8,39.9),(22.8,40.6),(18.7,40.6),(18.7,38.05),(19.4,38.05)],.2)
