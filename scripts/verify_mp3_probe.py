"""Exercise real MP3 decode with ASan/UBSan and check decoded signal identity.
Host timings are explicitly not MCU performance measurements.
"""
from pathlib import Path
import subprocess, json, array, math, tempfile
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'firmware/reports';OUT.mkdir(exist_ok=True)
binary=OUT/'host-decoder'
subprocess.run(['clang','-O1','-g','-std=c11','-Wall','-Wextra',
                '-fsanitize=address,undefined','-fno-sanitize-recover=all',
                '-I'+str(ROOT/'firmware/third_party/minimp3'),
                str(ROOT/'firmware/bringup/decoder_probe.c'),'-o',str(binary)],check=True)
fixtures=json.loads((ROOT/'firmware/fixtures/manifest.json').read_text())
rows=[]
with tempfile.TemporaryDirectory(prefix='hyottoko-decode-') as temp:
    temp=Path(temp)
    for f in fixtures:
        out=temp/(f['name']+'.pcm')
        p=subprocess.run([str(binary),str(ROOT/'firmware/fixtures'/(f['name']+'.mp3')),str(out)],
                         text=True,capture_output=True,check=True)
        assert not p.stderr,p.stderr
        r=json.loads(p.stdout)
        assert r['hz']==f['rate'] and r['channels']==f['channels'],r
        assert r['consumed']==f['bytes'],r
        # LAME encoder delay/padding is expected, not silently trimmed here.
        assert f['input_frames']<=r['pcm_frames']<=f['input_frames']+3456,r
        x=array.array('h');x.frombytes(out.read_bytes())
        assert len(x)==r['pcm_frames']*f['channels']
        start=2304;count=min(len(x)//f['channels']-start,8000)
        assert count>2000
        amplitudes=[]
        for ch in range(f['channels']):
            v=x[ch::f['channels']][start:start+count]
            a=[]
            for hz in [997,1511]:
                real=sum(s*math.cos(2*math.pi*hz*i/f['rate']) for i,s in enumerate(v))
                imag=sum(s*math.sin(2*math.pi*hz*i/f['rate']) for i,s in enumerate(v))
                a.append(2*math.hypot(real,imag)/(count*32767))
            assert .7*f['peak_amplitude'][ch]<a[ch]<1.1*f['peak_amplitude'][ch],a
            assert a[ch]>10*a[1-ch],a
            amplitudes.append(a)
        rows.append(dict(fixture=f['name'],decoded=r,tone_amplitudes=amplitudes))
    negative=[]
    for name,data,code in [('empty',b'',67),('zeroes',bytes(4096),5),
                           ('incomplete_header',(ROOT/'firmware/fixtures/stereo44100_128.mp3').read_bytes()[:16],5)]:
        src=temp/(name+'.mp3');src.write_bytes(data)
        result=subprocess.run([str(binary),str(src),str(temp/(name+'.pcm'))],capture_output=True)
        assert result.returncode==code,(name,result.returncode,result.stderr)
        assert not result.stderr,result.stderr
        negative.append(dict(case=name,return_code=result.returncode))
report=dict(status='pass',target='host macOS, not MCU timing',sanitizers=['address','undefined'],
            cases=rows,invalid_inputs=negative,
            scope='Four synthetic fixed-bitrate MP3 fixtures; not exhaustive MP3 compatibility, streaming, SD, DAC or real-time proof.')
(OUT/'host-decoder-check.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS:',len(rows),'MP3 fixtures with channel signal checks;',len(negative),'invalid inputs; ASan/UBSan clean')
