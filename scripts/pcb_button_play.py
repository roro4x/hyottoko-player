"""Explicit PLAY input to GPIO27; physical connectivity, not EMI acceptance."""
import pcbnew as k

def add_play_button_routes(pad,pos,route,via):
 for ref,no,net in [('U1',15,'KEY_PLAY_N'),('SW5',1,'KEY_PLAY_N'),('SW5',2,'KEY_PLAY_N'),('R21',2,'KEY_PLAY_N'),('C15',1,'KEY_PLAY_N'),('R21',1,'+3V3')]:
  assert pad(ref,no).GetNetname()==net,(ref,no)
 # Escape inward, without joining the adjacent module pads or EPAD.
 route('KEY_PLAY_N',[pos('U1',15),(7.8,18.9),(9.6,18.9),(9.6,17.4),(9.,17.4)],.2);via('KEY_PLAY_N',(9.,17.4))
 route('KEY_PLAY_N',[(9.,17.4),(10.2,18.6),(13.,18.6),(16.,21.6),(16.,21.8)],.2,k.In2_Cu)
 via('KEY_PLAY_N',(16.,21.8))
 route('KEY_PLAY_N',[(16.,21.8),(16.,22.4),(11.8,22.4),(11.8,26.7)],.2,k.B_Cu)
 via('KEY_PLAY_N',(11.8,26.7));route('KEY_PLAY_N',[(11.8,26.7),(11.8,29.2)],.2);via('KEY_PLAY_N',(11.8,29.2))
 route('KEY_PLAY_N',[(11.8,29.2),(13.2,30.6),(13.2,34.)],.2,k.In2_Cu)
 via('KEY_PLAY_N',(13.2,34.));route('KEY_PLAY_N',[(13.2,34.),(14.2,34.),(14.2,36.3)],.2);via('KEY_PLAY_N',(14.2,36.3))
 route('KEY_PLAY_N',[(14.2,36.3),(17.4,39.5),(17.4,43.225),(16.9,43.225)],.2,k.B_Cu)
 via('KEY_PLAY_N',(16.9,43.225));route('KEY_PLAY_N',[(16.9,43.225),pos('C15',1),(19.1,43.225),(19.1,44.9),(19.6,45.4),(19.6,46.1)],.2)
 via('KEY_PLAY_N',(19.6,46.1));route('KEY_PLAY_N',[(19.6,46.1),(20.6,46.1)],.2,k.B_Cu)
 via('KEY_PLAY_N',(20.6,46.1))
 route('KEY_PLAY_N',[pos('SW5',1),(20.6,47.4),(24.6,47.4),pos('SW5',2)],.2)
 route('KEY_PLAY_N',[(20.6,46.1),pos('SW5',1)],.2)
 # Pull-up signal branch uses the lower B.Cu channel above NEXT.
 route('KEY_PLAY_N',[(20.6,46.1),(36.5,46.1),(36.5,46.)],.2,k.In2_Cu)
 via('KEY_PLAY_N',(36.5,46.))
 route('KEY_PLAY_N',[(36.5,46.),(36.5,45.2),(45.8,45.2),(45.8,44.)],.2,k.B_Cu)
 via('KEY_PLAY_N',(45.8,44.))
 route('KEY_PLAY_N',[(45.8,44.),(45.8,45.5),(46.325,46.)],.2,k.In2_Cu)
 via('KEY_PLAY_N',(46.325,46.));route('KEY_PLAY_N',[(46.325,46.),pos('R21',2)],.2)
 # Shared 3V3 pull-up rail, separate from the signal on the adjacent layer.
 route('+3V3',[(41.175,46.8),(44.675,46.8),(44.675,43.8)],.2,k.In2_Cu)
 via('+3V3',(44.675,43.8));route('+3V3',[(44.675,43.8),pos('R21',1)],.2)
