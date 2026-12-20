"""Build and execute the actual portable C driver under ASan/UBSan on host."""
from pathlib import Path
import json, subprocess, hashlib
ROOT=Path(__file__).resolve().parents[1]
build=ROOT/'firmware/bringup/build-host';build.mkdir(exist_ok=True)
binary=build/'aic3206_model'
sources=[ROOT/'firmware/src/aic3206.c',ROOT/'firmware/tests/aic3206_model.c']
cmd=['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
 '-fsanitize=address,undefined','-fno-omit-frame-pointer',
 '-I'+str(ROOT/'firmware/src'),*[str(p) for p in sources],'-o',str(binary)]
subprocess.run(cmd,check=True)
run=subprocess.run([str(binary)],check=True,text=True,capture_output=True)
rows=[json.loads(s) for s in run.stdout.splitlines()]
report={'status':'PASS','scope':'C register sequence model and nominal clock equations; NOT analog/hardware verification',
 'sanitizers':['AddressSanitizer','UndefinedBehaviorSanitizer'],
 'cases':rows,'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
 'limitations':['No real codec or GPIO/I2C/PIO/DMA execution','No PLL lock, jitter, REF settling or audio measurements',
 'I2S source must match the 128fs/64-bit-slot transport contract','Exact board pin map and full player still pending']}
(ROOT/'firmware/reports/codec-driver-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(rows[-1]))
