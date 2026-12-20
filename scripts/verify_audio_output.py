"""Exercise actual PCM callback renderer under ASan/UBSan with signed references."""
from pathlib import Path
import subprocess,tempfile,json,hashlib
r=Path(__file__).resolve().parents[1]
paths=['firmware/bluetooth/main/audio_output.c','firmware/bluetooth/main/audio_output.h',
 'firmware/bluetooth/main/bt_pcm.c','firmware/bluetooth/main/bt_pcm.h','firmware/tests/audio_output_test.c',
 'firmware/bluetooth/main/pairing_tone.c','firmware/bluetooth/main/pairing_tone.h']
with tempfile.TemporaryDirectory(prefix='hyottoko-output-') as d:
 exe=Path(d)/'output'
 subprocess.run(['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
 '-fno-omit-frame-pointer','-I'+str(r/'firmware/bluetooth/main'),str(r/paths[0]),str(r/paths[2]),str(r/paths[4]),str(r/paths[5]),'-o',str(exe)],check=True)
 res=subprocess.run([str(exe)],check=True,capture_output=True,text=True,timeout=30)
print(res.stdout.strip())
report={'status':'PASS','scope':'Actual C PCM renderer and ring on host; no hardware sound/timing proof',
 'source_sha256':{p:hashlib.sha256((r/p).read_bytes()).hexdigest() for p in paths},
 'checks':['Signed little-endian min/max samples','Gain range and saturating ramp',
 'Pause fade and exact read cursor freeze','Resume from remaining PCM','Mute keeps playback time',
 'Offline gate consumes no PCM','Flush resets gain and discards queued PCM','Underrun zeros',
 'Track discard is acknowledged while offline or paused; gain restarts from zero',
 'Audition replaces music PCM; no track consumption while probe is active, even during pause/offline',
 'Probe completion requires both rendered pulses; discard acknowledgement remains live',
 'Reject/accept probe restores normal offline/pause/music routing with gain restart']}
(r/'firmware/reports/audio-output-check.json').write_text(json.dumps(report,indent=2)+'\n')
