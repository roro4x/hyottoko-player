"""Explicit temperature-guard copper. No thermal/RF/dynamic acceptance implied."""
import pcbnew as k

def add_temperature_guard_routes(pad,pos,route,via):
 # Only actual Rev C pin mapping; off-board TH901 is reached through J902.
 expected={('U901',5):'VBUS',('U902',6):'VBUS',('U903',4):'CHG_DISABLE',
  ('U903',5):'TEMP_REF',('U904',5):'TEMP_REF',('D901',1):'TEMP_REF',
  ('D901',2):'GND',('R901',1):'VBUS',('R901',2):'TEMP_REF',
  ('R902',1):'TEMP_REF',('R902',2):'GUARD_NTC',('J902',1):'GUARD_NTC',
  ('R903',1):'GUARD_NTC',('R903',2):'TEMP_HOT',('R904',1):'TEMP_HOT',
  ('R905',1):'GUARD_NTC',('R905',2):'TEMP_COLD',('R906',1):'TEMP_COLD',
  ('U901',1):'TEMP_WINDOW_OK',('U901',6):'TEMP_WINDOW_OK',('U902',3):'TEMP_WINDOW_OK',
  ('U902',1):'TEMP_READY',('U904',2):'TEMP_READY',('U904',4):'TEMP_READY_FAST',
  ('U903',2):'TEMP_READY_FAST',('U2',4):'CHG_DISABLE'}
 for (ref,no),net in expected.items():assert pad(ref,no).GetNetname()==net,(ref,no)
 # VBUS enters on B.Cu, then follows the outside of the broad antenna XY
 # reserve on F.Cu. It does not interrupt the In1 reference plane.
 route('VBUS',[(37.9,10.2),(37.1,11.),(34.1,11.)],.2,k.B_Cu);via('VBUS',(34.1,11.))
 route('VBUS',[(34.1,11.),(33.9,11.2),(33.9,24.8),(34.225,25.125),pos('R907',1)],.2)
 route('VBUS',[pos('R907',1),(34.225,26.),(34.625,26.4),(34.625,28.5),pos('R901',1)],.2)
 route('VBUS',[pos('R901',1),(34.225,29.825),(34.4,30.)],.2);via('VBUS',(34.4,30.))
 route('VBUS',[(34.4,30.),(34.4,29.5),(37.5,26.4),(42.5,26.4)],.2,k.In2_Cu)
 via('VBUS',(42.5,26.4));route('VBUS',[(42.5,26.4),pos('C902',1)],.2)
 route('VBUS',[pos('C902',1),(41.7,28.5),pos('U901',5)],.25)
 route('VBUS',[(34.4,30.),(34.225,30.175),(34.225,39.5),(39.8,39.5),(39.8,46.),(39.325,46.)],.2,k.In2_Cu)
 via('VBUS',(39.325,46.));route('VBUS',[(39.325,46.),pos('R909',1)],.2)
 route('VBUS',[(39.8,39.5),(43.075,39.5),(44.275,38.3)],.2,k.In2_Cu)
 via('VBUS',(44.275,38.3));route('VBUS',[(44.275,38.3),pos('C903',1),pos('U902',6)],.2)
 # Ground returns use separate plane access instead of long daisy chains.
 route('GND',[pos('C902',2),(43.6,29.275)],.2);via('GND',(43.6,29.275))
 route('GND',[pos('U901',2),(36.7,28.5),(36.7,29.1),(36.35,29.45),(36.35,29.9)],.2);via('GND',(36.35,29.9))
 route('GND',[pos('U902',2),(43.5,31.5)],.2);via('GND',(43.5,31.5))
 route('GND',[pos('J902',2),(44.9,30.5),(43.9,31.5),(43.5,31.5)],.25)
 route('GND',[pos('C903',2),(42.725,38.3)],.2);via('GND',(42.725,38.3))
 route('GND',[pos('D901',2),(32.,36.7)],.2);via('GND',(32.,36.7))
 route('GND',[pos('C901',2),(29.325,35.95)],.2);via('GND',(29.325,35.95))
 route('GND',[pos('C904',2),(37.725,38.5)],.2);via('GND',(37.725,38.5))
 route('GND',[pos('C905',2),(32.075,44.2)],.2);via('GND',(32.075,44.2))
 route('GND',[pos('U903',3),(36.1,41.45)],.2);via('GND',(36.1,41.45))
 route('GND',[pos('U904',3),(33.,38.7)],.2);via('GND',(33.,38.7))
 route('GND',[pos('R904',2),(40.325,31.075),(40.9,30.5)],.2);via('GND',(40.9,30.5))
 route('GND',[pos('R906',2),(41.1,34.945)],.2);via('GND',(41.1,34.945))
 # LM4040 shunt and its local capacitor; logic/SENSE get the same reference.
 route('TEMP_REF',[pos('R901',2),(35.875,29.05),(35.325,29.6)],.2);via('TEMP_REF',(35.325,29.6))
 route('TEMP_REF',[(35.325,29.6),(35.325,32.),(33.15,33.7)],.2,k.B_Cu)
 via('TEMP_REF',(33.15,33.7));route('TEMP_REF',[(33.15,33.7),pos('D901',1)],.2)
 route('TEMP_REF',[pos('C901',1),(31.5,35.),pos('D901',1)],.25)
 route('TEMP_REF',[(33.15,33.7),(35.75,36.3),(39.1,36.3)],.2,k.B_Cu)
 via('TEMP_REF',(39.1,36.3));route('TEMP_REF',[(39.1,36.3),pos('C904',1)],.2)
 route('TEMP_REF',[pos('C904',1),(39.275,39.025),pos('U903',5)],.2)
 route('TEMP_REF',[(39.1,36.3),(43.5,36.3)],.2,k.In2_Cu)
 via('TEMP_REF',(43.5,36.3));route('TEMP_REF',[(43.5,36.3),pos('U902',5)],.2)
 route('TEMP_REF',[(43.5,36.3),(41.6,34.4),(41.6,29.),(43.4,27.2),(43.4,26.45)],.2,k.In2_Cu)
 via('TEMP_REF',(43.4,26.45));route('TEMP_REF',[(43.4,26.45),pos('R902',1)],.2)
 route('TEMP_REF',[(33.15,33.7),(28.5,33.7),(28.5,44.4),(29.4,45.3),(34.725,45.3)],.2,k.In2_Cu)
 via('TEMP_REF',(34.725,45.3));route('TEMP_REF',[(34.725,45.3),pos('C905',1),pos('U904',5)],.2)
 route('TEMP_REF',[(28.5,38.9),(29.175,38.9)],.2,k.In2_Cu)
 via('TEMP_REF',(29.175,38.9));route('TEMP_REF',[(29.175,38.9),pos('R908',1)],.2)
 # Thermistor node and the two comparator divider branches.
 route('GUARD_NTC',[pos('R902',2),(46.5,26.45),(46.5,27.8),(45.8,28.5),pos('J902',1)],.2)
 route('GUARD_NTC',[pos('J902',1),(45.05,27.25)],.2);via('GUARD_NTC',(45.05,27.25))
 route('GUARD_NTC',[(45.05,27.25),(45.05,25.3),(39.,25.3)],.2,k.In2_Cu)
 via('GUARD_NTC',(39.,25.3))
 route('GUARD_NTC',[(39.,25.3),(39.,30.5),(36.9,31.075),pos('R903',1)],.2)
 route('GUARD_NTC',[(36.9,31.075),(37.9,32.075),(37.9,32.7),(38.,32.8),pos('R905',1)],.2)
 route('TEMP_HOT',[pos('U901',3),(37.65,29.75),(37.2,30.2)],.2);via('TEMP_HOT',(37.2,30.2))
 route('TEMP_HOT',[(37.2,30.2),(36.9,30.5),(36.9,32.725)],.2,k.B_Cu)
 via('TEMP_HOT',(36.9,32.725));route('TEMP_HOT',[(36.9,32.725),pos('R903',2)],.2)
 route('TEMP_HOT',[(36.9,32.725),(37.125,32.5),(39.15,32.5)],.2,k.B_Cu)
 via('TEMP_HOT',(39.15,32.5));route('TEMP_HOT',[(39.15,32.5),(38.675,32.025),pos('R904',1)],.2)
 route('TEMP_COLD',[pos('U901',4),(41.2,29.45),(41.7,29.95),(41.7,32.5),(41.,33.2),pos('R906',1)],.2)
 route('TEMP_COLD',[pos('R906',1),(38.8,33.295),(38.8,34.945),pos('R905',2)],.2)
 # Window outputs are wired-OR open drain, then supervisor and Schmitt buffer.
 route('TEMP_WINDOW_OK',[pos('R907',2),(36.55,26.175),(36.55,26.3)],.2)
 route('TEMP_WINDOW_OK',[pos('U901',1),(36.55,27.55),(36.55,26.3)],.2);via('TEMP_WINDOW_OK',(36.55,26.3))
 route('TEMP_WINDOW_OK',[(36.55,26.3),(36.55,24.4),(38.8,24.4)],.2,k.In2_Cu)
 via('TEMP_WINDOW_OK',(38.8,24.4))
 route('TEMP_WINDOW_OK',[(38.8,24.4),(40.5,24.4),(41.45,25.35),(41.45,27.55)],.2,k.B_Cu)
 via('TEMP_WINDOW_OK',(41.45,27.55));route('TEMP_WINDOW_OK',[(41.45,27.55),pos('U901',6)],.2)
 route('TEMP_WINDOW_OK',[(41.45,27.55),(42.55,28.65),(42.55,31.5)],.2,k.B_Cu)
 via('TEMP_WINDOW_OK',(42.55,31.5));route('TEMP_WINDOW_OK',[(42.55,31.5),pos('U902',3)],.2)
 route('TEMP_READY',[pos('U902',1),(45.3,32.7)],.2);via('TEMP_READY',(45.3,32.7))
 route('TEMP_READY',[(45.3,32.7),(45.3,42.25),(33.,42.25),(31.825,41.075),(30.825,41.075),(30.825,41.1)],.2,k.B_Cu)
 via('TEMP_READY',(30.825,41.1));route('TEMP_READY',[(30.825,41.1),pos('R908',2)],.2)
 route('TEMP_READY',[(31.825,41.075),(31.825,38.475),(32.3,38.)],.2,k.B_Cu)
 via('TEMP_READY',(32.3,38.));route('TEMP_READY',[(32.3,38.),(33.95,38.),pos('U904',2)],.2)
 route('TEMP_READY_FAST',[pos('U904',4),(31.8,42.3)],.2);via('TEMP_READY_FAST',(31.8,42.3))
 route('TEMP_READY_FAST',[(31.8,42.3),(33.6,40.5),(36.1,40.5)],.2,k.In2_Cu)
 via('TEMP_READY_FAST',(36.1,40.5));route('TEMP_READY_FAST',[(36.1,40.5),pos('U903',2)],.2)
 # Active-high disable pull-up and open-drain inverter to BQ24074 CE.
 route('CHG_DISABLE',[pos('U903',4),(40.3,41.95),(40.3,42.7),(40.6,43.)],.2);via('CHG_DISABLE',(40.6,43.))
 route('CHG_DISABLE',[(40.6,43.),(39.6,44.),(37.675,44.)],.2,k.B_Cu)
 via('CHG_DISABLE',(37.675,44.));route('CHG_DISABLE',[(37.675,44.),pos('R909',2)],.2)
 route('CHG_DISABLE',[pos('U2',4),(37.9,15.75),(37.7,15.95),(37.7,16.2)],.2);via('CHG_DISABLE',(37.7,16.2))
 route('CHG_DISABLE',[(37.7,16.2),(38.5,15.4),(46.,15.4),(46.,43.),(40.6,43.)],.2,k.B_Cu)
