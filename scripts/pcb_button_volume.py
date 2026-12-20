"""Volume input copper, completed channel recorded by the native checker."""
import pcbnew as k

def add_volume_button_routes(pad,pos,route,via):
 for ref,no,net in [('U1',11,'KEY_VOL_DOWN_N'),('SW6',1,'KEY_VOL_DOWN_N'),('SW6',2,'KEY_VOL_DOWN_N'),('R22',2,'KEY_VOL_DOWN_N'),('C16',1,'KEY_VOL_DOWN_N'),('R22',1,'+3V3'),('R23',1,'+3V3')]:
  assert pad(ref,no).GetNetname()==net,(ref,no)
 # Common pull-up supply for both volume inputs.
 route('+3V3',[pos('R21',1),pos('R22',1),pos('R23',1)],.2)
 route('KEY_VOL_DOWN_N',[pos('U1',11),(5.5,16.8)],.2);via('KEY_VOL_DOWN_N',(5.5,16.8))
 route('KEY_VOL_DOWN_N',[(5.5,16.8),(3.8,16.8),(3.8,22.5)],.2,k.In2_Cu);via('KEY_VOL_DOWN_N',(3.8,22.5))
 # B.Cu detour leaves the existing CE test land clear.
 route('KEY_VOL_DOWN_N',[(3.8,22.5),(3.,23.3),(3.,30.5),(2.,31.5),(2.,39.5),(3.,40.5),(3.,41.2)],.2,k.B_Cu)
 via('KEY_VOL_DOWN_N',(3.,41.2))
 # Bottom detours around existing switch vias and plastic-locator holes.
 route('KEY_VOL_DOWN_N',[(3.,41.2),(2.35,41.85),(2.35,48.2),(4.7,48.2),(4.7,47.4),(10.8,47.4),(10.8,48.2),(13.,48.2),(13.,47.4),(28.1,47.4),(28.1,48.75)],.2,k.In2_Cu)
 via('KEY_VOL_DOWN_N',(28.1,48.75));route('KEY_VOL_DOWN_N',[(28.1,48.75),pos('SW6',1)],.2)
 route('KEY_VOL_DOWN_N',[pos('SW6',1),(29.1,47.4),(33.1,47.4),pos('SW6',2)],.2)
 route('KEY_VOL_DOWN_N',[(28.1,48.75),(28.1,52.5),(43.6,52.5),(43.6,51.)],.2,k.In2_Cu)
 via('KEY_VOL_DOWN_N',(43.6,51.));route('KEY_VOL_DOWN_N',[(43.6,51.),pos('C16',1)],.2)
 route('KEY_VOL_DOWN_N',[(43.6,51.),(43.6,50.5),(45.7,50.5),(45.7,48.6),(46.325,48.)],.2,k.In2_Cu)
 via('KEY_VOL_DOWN_N',(46.325,48.));route('KEY_VOL_DOWN_N',[(46.325,48.),pos('R22',2)],.2)

 # VOL+ follows a separate B.Cu path below the switch returns.
 for ref,no in [('U1',12),('SW7',1),('SW7',2),('R23',2),('C17',1)]:
  assert pad(ref,no).GetNetname()=='KEY_VOL_UP_N',(ref,no)
 route('KEY_VOL_UP_N',[pos('U1',12),(5.5,17.6)],.2);via('KEY_VOL_UP_N',(5.5,17.6))
 route('KEY_VOL_UP_N',[(5.5,17.6),(4.6,17.6),(4.6,22.5)],.2,k.In2_Cu);via('KEY_VOL_UP_N',(4.6,22.5))
 route('KEY_VOL_UP_N',[(4.6,22.5),(4.6,23.3),(3.8,24.1),(3.8,30.5),(2.6,31.7),(2.6,39.),(3.8,40.2),(3.8,41.2)],.2,k.B_Cu)
 via('KEY_VOL_UP_N',(3.8,41.2))
 route('KEY_VOL_UP_N',[(3.8,41.2),(3.8,41.6),(3.2,42.2),(3.2,43.8),(3.,44.)],.2,k.In2_Cu);via('KEY_VOL_UP_N',(3.,44.))
 route('KEY_VOL_UP_N',[(3.,44.),(3.,52.7),(36.6,52.7),(36.6,48.75)],.2,k.B_Cu)
 via('KEY_VOL_UP_N',(36.6,48.75));route('KEY_VOL_UP_N',[(36.6,48.75),pos('SW7',1)],.2)
 route('KEY_VOL_UP_N',[pos('SW7',1),(37.6,47.4),(41.6,47.4),pos('SW7',2)],.2)
 route('KEY_VOL_UP_N',[(36.6,48.75),(36.6,47.8),(44.6,47.8),(45.3,48.5),(45.3,50.),(46.325,50.)],.2,k.B_Cu)
 via('KEY_VOL_UP_N',(46.325,50.));route('KEY_VOL_UP_N',[(46.325,50.),pos('R23',2)],.2)
 # A short F.Cu bridge crosses the lower signal/power buses to the filter.
 route('KEY_VOL_UP_N',[(36.6,48.75),(35.5,48.1)],.2,k.In2_Cu);via('KEY_VOL_UP_N',(35.5,48.1))
 route('KEY_VOL_UP_N',[(35.5,48.1),(35.8,47.8),(35.8,44.6)],.2);via('KEY_VOL_UP_N',(35.8,44.6))
 route('KEY_VOL_UP_N',[(35.8,44.6),(35.8,43.),(29.6,43.),(29.6,42.225)],.2,k.In2_Cu)
 via('KEY_VOL_UP_N',(29.6,42.225));route('KEY_VOL_UP_N',[(29.6,42.225),pos('C17',1)],.2)
