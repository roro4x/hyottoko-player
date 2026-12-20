"""Compile actual Bluetooth PCM ring under ASan/UBSan and run host stress checks."""
from pathlib import Path
import subprocess,tempfile,hashlib,json
r=Path(__file__).resolve().parents[1]
paths=['firmware/bluetooth/main/bt_pcm.c','firmware/bluetooth/main/bt_pcm.h','firmware/tests/bt_pcm_test.c']
with tempfile.TemporaryDirectory(prefix='hyottoko-bt-pcm-') as d:
 exe=Path(d)/'check'
 subprocess.run(['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
 '-fsanitize=address,undefined','-fno-omit-frame-pointer','-pthread',
 '-I'+str(r/'firmware/bluetooth/main'),str(r/paths[0]),str(r/paths[2]),'-o',str(exe)],check=True)
 result=subprocess.run([str(exe)],check=True,capture_output=True,text=True,timeout=60)
print(result.stdout.strip())
report={'status':'PASS','scope':'Actual C ring on host, no ESP32 radio/SD/timing proof',
 'checks':['signed little-endian stereo','mono duplication','empty/full/partial','silence tail','consumer flush','uint32 counter wrap','300001 concurrent frames','2000 concurrent acknowledged track discards and request counter wrap'],
 'sanitizers':['address','undefined'],'source_sha256':{p:hashlib.sha256((r/p).read_bytes()).hexdigest() for p in paths}}
(r/'firmware/reports/bt-pcm-check.json').write_text(json.dumps(report,indent=2)+'\n')
