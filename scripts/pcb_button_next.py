"""Explicit NEXT input and lower pull-up supply branch; not EMI qualification."""
import pcbnew as k

def add_next_button_routes(pad,pos,route,via):
 for ref,no,net in [('U1',14,'KEY_NEXT_N'),('SW4',1,'KEY_NEXT_N'),('SW4',2,'KEY_NEXT_N'),('R20',2,'KEY_NEXT_N'),('C14',1,'KEY_NEXT_N'),('R20',1,'+3V3')]:
  assert pad(ref,no).GetNetname()==net,(ref,no)
 route('KEY_NEXT_N',[pos('U1',14),(7.,23.)],.2);via('KEY_NEXT_N',(7.,23.))
 route('KEY_NEXT_N',[(7.,23.),(8.4,24.4),(8.4,26.7)],.2,k.B_Cu);via('KEY_NEXT_N',(8.4,26.7))
 route('KEY_NEXT_N',[(8.4,26.7),(8.4,29.)],.2);via('KEY_NEXT_N',(8.4,29.))
 route('KEY_NEXT_N',[(8.4,29.),(8.4,32.5),(9.3,33.4),(9.3,33.775),(8.7,34.325),(8.4,34.5),(8.4,35.8),(9.1,36.5),(9.1,39.9),(8.4,40.6),(8.4,40.8)],.2,k.In2_Cu)
 via('KEY_NEXT_N',(8.4,40.8));route('KEY_NEXT_N',[(8.4,40.8),(7.6,41.),(6.7,41.9),(6.5,41.9)],.2)
 via('KEY_NEXT_N',(6.5,41.9))
 route('KEY_NEXT_N',[(6.5,41.9),(6.5,46.2),(12.1,46.2),(12.1,47.4)],.2,k.B_Cu)
 via('KEY_NEXT_N',(12.1,47.4))
 route('KEY_NEXT_N',[pos('SW4',1),(12.1,47.4),(16.1,47.4),pos('SW4',2)],.2)
 # A B.Cu branch reaches both the filter and the remote pull-up without
 # crossing the existing lower In2 supply and detect lines electrically.
 route('KEY_NEXT_N',[(12.1,47.4),(27.6,47.4),(27.6,40.725)],.2,k.B_Cu)
 via('KEY_NEXT_N',(27.6,40.725));route('KEY_NEXT_N',[(27.6,40.725),pos('C14',1)],.2)
 route('KEY_NEXT_N',[(27.6,47.4),(42.825,47.4),(42.825,46.)],.2,k.B_Cu)
 via('KEY_NEXT_N',(42.825,46.));route('KEY_NEXT_N',[(42.825,46.),pos('R20',2)],.2)
 # Extend the existing 3V3 lower top-layer rail, then use In2 to R20.
 route('+3V3',[(14.275,46.5),(17.,46.5)],.2);via('+3V3',(17.,46.5))
 route('+3V3',[(17.,46.5),(17.3,46.8),(41.175,46.8),(41.175,43.8)],.2,k.In2_Cu)
 via('+3V3',(41.175,43.8));route('+3V3',[(41.175,43.8),pos('R20',1)],.2)
