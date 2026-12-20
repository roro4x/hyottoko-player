"""Run actual battery C against SDK failure shims, with host ASan/UBSan."""
from pathlib import Path
import subprocess,tempfile,json,hashlib
r=Path(__file__).resolve().parents[1]
names=[r/'firmware/bluetooth/main'/n for n in ['battery_monitor.c','battery_monitor.h','board_pins.h']]
names += [r/'firmware/tests/battery_monitor_test.c',Path(__file__)]
names += sorted((r/'firmware/tests/battery_host_stubs').rglob('*.h'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
before={str(p.relative_to(r)):digest(p) for p in names}
cases=[['normal'],['wrap'],['missing'],['mapping'],['on'],['off'],['average']]
cases += [['init',str(i)] for i in range(1,8)]
cases += [['read',str(i)] for i in range(1,34)]
cases += [['cal',str(i)] for i in range(1,33)]
cases += [['rail',str(i)] for i in [0,4095]]
cases += [['range',str(i)] for i in [149,2451]]
with tempfile.TemporaryDirectory(prefix='hyottoko-battery-') as directory:
 exe=Path(directory)/'check'
 subprocess.run(['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
  '-fsanitize=address,undefined','-fno-omit-frame-pointer',
  '-I'+str(r/'firmware/tests/battery_host_stubs'),'-I'+str(r/'firmware/bluetooth/main'),
  str(r/'firmware/bluetooth/main/battery_monitor.c'),str(r/'firmware/tests/battery_monitor_test.c'),
  '-o',str(exe)],check=True)
 for case in cases:
  result=subprocess.run([str(exe),*case],capture_output=True,text=True,timeout=10)
  if result.returncode:raise RuntimeError(str(case)+'\n'+result.stdout+result.stderr)
assert before=={str(p.relative_to(r)):digest(p) for p in names},'Source changed during checks'
report={'status':'PASS','cases':cases,'case_count':len(cases),'hardware_tested':False,
 'scope':'Actual C with SDK-boundary shims and host ASan/UBSan. Checks settling schedule, averaging, hysteresis, wrap, calibration refusal, init cleanup, every read/conversion failure and gate faults; no ADC accuracy/analog transient/silicon/real-time proof.',
 'source_sha256':before}
(r/'firmware/reports/battery-monitor-check.json').write_text(json.dumps(report,indent=2)+'\n')
print('Actual battery monitor C:',len(cases),'SDK-boundary cases PASS; no analog/hardware proof')
