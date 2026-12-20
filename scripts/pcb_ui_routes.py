"""LED path and button ground returns; button input signals remain pending."""
import pcbnew as k

def add_ui_routes(pad,pos,route,via):
 for ref,no,net in [('U1',33,'LED_STATUS'),('R24',1,'LED_STATUS'),('R24',2,'LED_ANODE'),('D1',2,'LED_ANODE'),('D1',1,'GND')]:
  assert pad(ref,no).GetNetname()==net,(ref,no)
 route('LED_ANODE',[pos('R24',2),(25.425,44.6),(28.825,44.6),pos('D1',2)],.2)
 route('GND',[pos('D1',1),(26.,45.5)],.25);via('GND',(26.,45.5))
 route('LED_STATUS',[pos('R24',1),(22.5,45.3)],.2);via('LED_STATUS',(22.5,45.3))
 route('LED_STATUS',[pos('U1',33),(19.,14.4)],.2);via('LED_STATUS',(19.,14.4))
 route('LED_STATUS',[(19.,14.4),(18.7,14.7),(18.7,16.9),(19.8,18.),(19.8,23.4),(19.4,23.8),(19.4,24.5)],.2,k.In2_Cu)
 via('LED_STATUS',(19.4,24.5))
 route('LED_STATUS',[(19.4,24.5),(19.4,31.6)],.2,k.B_Cu);via('LED_STATUS',(19.4,31.6))
 route('LED_STATUS',[(19.4,31.6),(18.8,32.2),(18.8,36.8)],.2);via('LED_STATUS',(18.8,36.8))
 route('LED_STATUS',[(18.8,36.8),(18.8,45.3),(22.5,45.3)],.2,k.B_Cu)
 # Bottom detours go around the actual plastic-locator NPTH holes. Each
 # switch has two separately numbered ground lands; connect both physically.
 for i in range(3,8):
  ref=f'SW{i}'
  assert pad(ref,3).GetNetname()==pad(ref,4).GetNetname()=='GND'
  a=pos(ref,3);b=pos(ref,4);x=(a[0]+b[0])/2
  route('GND',[a,(a[0],51.6),(b[0],51.6),b],.25)
  via('GND',(x,51.6))

 # PREV: both switch contacts, external pull-up and filter to GPIO25.
 assert pad('U1',13).GetNetname()==pad('R19',2).GetNetname()==pad('C13',1).GetNetname()==pad('SW3',1).GetNetname()==pad('SW3',2).GetNetname()=='KEY_PREV_N'
 assert pad('R19',1).GetNetname()=='+3V3'
 # R19.1 already touches the routed 3V3 branch made for the SD pull-ups.
 route('KEY_PREV_N',[pos('U1',13),(5.5,18.4)],.2);via('KEY_PREV_N',(5.5,18.4))
 route('KEY_PREV_N',[(5.5,18.4),(5.4,18.4),(5.4,22.5)],.2,k.In2_Cu);via('KEY_PREV_N',(5.4,22.5))
 route('KEY_PREV_N',[(5.4,22.5),(5.4,26.8),(4.6,27.6),(4.6,45.15),(4.75,45.35)],.2,k.B_Cu)
 via('KEY_PREV_N',(4.75,45.35));route('KEY_PREV_N',[(4.75,45.35),pos('R19',2)],.2)
 route('KEY_PREV_N',[pos('SW3',1),(3.6,47.4),(7.6,47.4),pos('SW3',2)],.2)
 via('KEY_PREV_N',(3.6,47.4));route('KEY_PREV_N',[(4.75,45.35),(4.75,47.4),(3.6,47.4)],.2,k.B_Cu)
 # In2 uses a short B.Cu bridge across the existing card-detect trace.
 route('KEY_PREV_N',[(4.75,45.35),(13.,45.35),(13.,45.4)],.2,k.In2_Cu);via('KEY_PREV_N',(13.,45.4))
 route('KEY_PREV_N',[(13.,45.4),(17.,45.4)],.2,k.B_Cu);via('KEY_PREV_N',(17.,45.4))
 route('KEY_PREV_N',[(17.,45.4),(17.,44.9),(20.5,44.9),(21.3,44.1),(23.4,44.1),(23.4,40.725)],.2,k.In2_Cu)
 via('KEY_PREV_N',(23.4,40.725));route('KEY_PREV_N',[(23.4,40.725),pos('C13',1)],.2)
 route('GND',[pos('C13',2),(25.6,42.275)],.25);via('GND',(25.6,42.275))

 # Plane returns for all remaining input-filter capacitors; their signal
 # sides will be connected channel by channel, without claiming full inputs.
 route('GND',[pos('C14',2),(25.6,42.275)],.25)
 route('GND',[pos('C15',2),(18.,46.)],.25);via('GND',(18.,46.))
 route('GND',[pos('C16',2),(46.275,52.1)],.25);via('GND',(46.275,52.1))
 route('GND',[pos('C17',2),(29.6,43.775)],.25);via('GND',(29.6,43.775))
