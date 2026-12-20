"""Test actual checkpoint and persistence policy with sanitizers on host."""
from pathlib import Path
import subprocess,tempfile,json,hashlib
r=Path(__file__).resolve().parents[1]
names=['firmware/bluetooth/main/'+n for n in ['playback_resume.c','playback_resume.h','bt_pcm.c','bt_pcm.h','audio_output.c','audio_output.h','playlist.h','pairing_tone.c','pairing_tone.h']]
names+=['firmware/tests/playback_resume_test.c',str(Path(__file__).relative_to(r))]
with tempfile.TemporaryDirectory(prefix='hyottoko-resume-') as directory:
    exe=Path(directory)/'check'
    subprocess.run(['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I'+str(r/'firmware/bluetooth/main')]+[str(r/n) for n in names if n.endswith('.c')]+['-o',str(exe)],check=True)
    result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=30)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
print(result.stdout.strip())
report={'status':'PASS','hardware_tested':False,'scope':'Actual C record/tracker/store policy and real ring/renderer under host ASan/UBSan; no ESP32 NVS power-cut, SD, radio or heard-position proof',
'checks':['All 280 single-byte blob corruptions rejected; CRC known vector and invalid fields including resealed invalid blobs','Exact path, length and sampled head/tail identity matching','Predecoded PCM does not advance checkpoint; two seconds of consumed PCM required for anchor maturity','32-bit cursor wrap','Flush jump and odd flush phase cannot mature old anchors','Paused and offline renderer calls cannot advance checkpoint','Ten position writes over five minutes including millisecond wrap','New-file, same-file rewind and user-pause debounce; delayed same-file restart after an earlier hint still gets its own deadline','Failed commit preserves dirty/error and retries latest point after 30s without pause shortening the retry'],
'source_sha256':{n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in names}}
(r/'firmware/reports/playback-resume-check.json').write_text(json.dumps(report,indent=2)+'\n')
