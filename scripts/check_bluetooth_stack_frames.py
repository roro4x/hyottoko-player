"""Collect real Xtensa compiler stack frames; not a whole-call-chain bound."""
from pathlib import Path
import json,shlex,subprocess,tempfile,hashlib
r=Path(__file__).resolve().parents[1];out=r/'firmware/reports/stack-usage';out.mkdir(exist_ok=True)
commands=json.loads((r/'firmware/bluetooth/build/compile_commands.json').read_text())
rows=[];sources={}
with tempfile.TemporaryDirectory(prefix='hyottoko-stack-') as directory:
    for filename in ['main.c','audio_source.c','playback_resume.c','battery_monitor.c','bt_control.c','audio_output.c','pairing_tone.c']:
        entry=next(e for e in commands if Path(e['file']).name==filename)
        args=entry.get('arguments') or shlex.split(entry['command'])
        args[args.index('-o')+1]=str(Path(directory)/(filename+'.o'));args.insert(1,'-fstack-usage')
        subprocess.run(args,cwd=entry['directory'],check=True)
        p=Path(entry['file']);sources[str(p.relative_to(r))]=hashlib.sha256(p.read_bytes()).hexdigest()
    for p in sorted(Path(directory).glob('*.su')):
        text=p.read_text().replace(str(r)+'/', '')
        (out/p.name).write_text(text)
        for line in text.splitlines():
            location,size,kind=line.rsplit('\t',2)
            rows.append({'function_location':location,'frame_bytes':int(size),'kind':kind})
report={'status':'XTENSA_STATIC_FRAMES_COLLECTED','stack_sufficiency_proven':False,'hardware_tested':False,
'scope':'Actual project compilation flags plus -fstack-usage; per-function frames only. Does not add caller/callee/SDK/interrupt stacks or measure high-water marks.',
'source_sha256':sources,'frames':sorted(rows,key=lambda row:row['frame_bytes'],reverse=True)}
sources['scripts/check_bluetooth_stack_frames.py']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
sources['firmware/bluetooth/sdkconfig']=hashlib.sha256((r/'firmware/bluetooth/sdkconfig').read_bytes()).hexdigest()
for p in list((r/'firmware/bluetooth/main').glob('*.h'))+[r/'firmware/third_party/minimp3/minimp3.h',r/'firmware/bluetooth/build/config/sdkconfig.h',r/'firmware/bluetooth/build/compile_commands.json']:
    sources[str(p.relative_to(r))]=hashlib.sha256(p.read_bytes()).hexdigest()
(r/'firmware/reports/bluetooth-stack-frames.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'largest_frames':report['frames'][:5],'stack_sufficiency_proven':False},indent=2))
