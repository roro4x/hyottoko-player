"""Run actual portable link-control and button code under ASan/UBSan."""
from pathlib import Path
import subprocess,tempfile,json,hashlib
r=Path(__file__).resolve().parents[1]
paths=['firmware/bluetooth/main/bt_control.c','firmware/bluetooth/main/bt_control.h',
 'firmware/bluetooth/main/button.c','firmware/bluetooth/main/button.h','firmware/tests/bt_control_test.c',
 'firmware/bluetooth/main/pairing_tone.c','firmware/bluetooth/main/pairing_tone.h']
with tempfile.TemporaryDirectory(prefix='hyottoko-bt-control-') as d:
 exe=Path(d)/'control'
 subprocess.run(['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
 '-fno-omit-frame-pointer','-I'+str(r/'firmware/bluetooth/main'),str(r/paths[0]),str(r/paths[2]),str(r/paths[4]),str(r/paths[5]),'-o',str(exe)],check=True)
 res=subprocess.run([str(exe)],check=True,capture_output=True,text=True,timeout=30)
print(res.stdout.strip())
report={'status':'PASS','scope':'Actual C link controller and button filter; no radio/GAP adapter/NVS hardware execution',
 'source_sha256':{p:hashlib.sha256((r/p).read_bytes()).hexdigest() for p in paths},
 'checks':['No automatic candidate connection','SDP-required unique sink + explicit confirm',
 'Up to eight qualified sinks with PREV/NEXT wrap; incomplete/overflow refusal',
 'Multiple-sink trial emits tone action only; second PLAY required before STORE/music',
 'PLAY before probe completion and wrong-peer probe-ready event cannot accept trial',
 'Tone completion epochs reject stale callback results across a fresh activation',
 'Trial cancel/timeout/lost link/failed SDK calls preserve previous peer; disconnect terminal fence',
 'Three failed trial attempts return to explicit choice',
 'Bounded stereo tone waveform, fades, silence, period and callback chunk independence',
 'Store after successful selected connection (and multi-sink trial acceptance) only',
 'Three bounded attempts and timeout cancellation','Late terminal events and outstanding-operation fences',
 'Unrelated peers rejected','Cancellation and failed SDK calls','Button debounce/long/short/uint32 wrap']}
(r/'firmware/reports/bt-control-check.json').write_text(json.dumps(report,indent=2)+'\n')
