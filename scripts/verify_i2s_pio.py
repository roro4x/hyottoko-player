"""Execute assembled PIO opcodes in a small cycle model and decode as I2S.

Checks actual assembler output, channel ordering, one-bit WS delay, 16-bit
payload/64-bit slots and nominal divider error. Not electrical measurement.
"""
from pathlib import Path
from collections import deque
import hashlib,json,random,re,subprocess
ROOT=Path(__file__).resolve().parents[1]
build=ROOT/'firmware/bringup/build'
out=ROOT/'firmware/bringup/build-host';out.mkdir(exist_ok=True)
source=ROOT/'firmware/src/audio_i2s_64slot.pio'
header=out/'audio_i2s_64slot.pio.h'
subprocess.run([str(build/'pioasm-install/pioasm/pioasm'),'-o','c-sdk','-v','1',str(source),str(header)],check=True)
txt=header.read_text();array=txt.split('program_instructions[] = {',1)[1].split('};',1)[0]
code=[int(s,16) for s in re.findall(r'^\s*(0x[0-9a-f]+),',array,re.M)]
entry=int(re.search(r'offset_entry_point (\d+)u',txt)[1]);assert len(code)==8
rng=random.Random(0x3206)
pcm=[(-32768,32767),(0x1234,-0x2345),(0,-1),(1,0)]+[(rng.randrange(-32768,32768),rng.randrange(-32768,32768)) for _ in range(100)]
words=[]
for l,r in pcm:words.extend([(l&0xffff)<<16,0,(r&0xffff)<<16,0])
fifo=deque(words);osr=fifo.popleft();shifted=0
x=0;y=62;pc=entry;data=0;prev_bclk=0;prev_ws=0
sampled=[];regions=[];region=None
for cycle in range(len(pcm)*256-128):
    ins=code[pc];op=ins>>13;side=(ins>>11)&3;bclk=side&1;ws=(side>>1)&1
    if(ws!=prev_ws):
        if region is not None:regions.append(region)
        region={'ws':ws,'bits':[],'cycle':cycle}
    next_pc=(pc+1)%len(code)
    if op==3: # OUT pins, 1. Side-set BCLK low before DATA changes.
        assert (ins&0x7ff)==1 and bclk==0
        if shifted==32:osr=fifo.popleft();shifted=0
        data=(osr>>31)&1;osr=(osr<<1)&0xffffffff;shifted+=1
    elif op==0: # JMP X--, target; delay field absent
        assert ((ins>>5)&7)==2
        if x:next_pc=ins&31
        x=(x-1)&0xffffffff
    elif op==5: # MOV X,Y
        assert (ins&0x7ff)==0x22;x=y
    else:raise AssertionError(('Unexpected PIO instruction',ins))
    if not prev_bclk and bclk:
        sampled.append((ws,data))
        if region is not None:region['bits'].append(data)
    pc=next_pc;prev_ws=ws;prev_bclk=bclk
assert len(regions)>200
decoded=[]
for i,reg in enumerate(regions):
    assert len(reg['bits'])==64
    # First rising edge after WS transition belongs to previous channel's LSB.
    bits=reg['bits'][1:17]
    raw=int(''.join(map(str,bits)),2);sample=raw-65536 if raw&0x8000 else raw
    channel=1 if reg['ws'] else 0
    frame=i//2 if channel else (i+1)//2
    assert channel==(1 if i%2==0 else 0)
    assert sample==pcm[frame][channel],(i,channel,sample,pcm[frame])
    assert not any(reg['bits'][17:]),'Nonzero padding'
    decoded.append({'frame':frame,'channel':channel,'sample':sample})
clocks=[]
for fs in [8000,11025,12000,16000,22050,24000,32000,44100,48000]:
    sys=120000000;div=(sys+fs//2)//fs;actual=sys/div
    ppm=(actual/fs-1)*1e6
    assert abs(ppm)<=70
    clocks.append({'target_fs_hz':fs,'sys_hz':sys,'divider_256':div,'nominal_fs_hz':round(actual,6),'nominal_error_ppm':round(ppm,6)})
report={'status':'PASS','scope':'Assembled PIO cycle model; nominal clocks, NOT physical timing or PCM DMA queue',
 'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
 'instructions_hex':[f'{i:04x}' for i in code],'decoded_channels':len(decoded),
 'decoded_first_cases':decoded[:7],'bits_per_channel':64,'bits_per_frame':128,
 'data_bits':16,'i2s_delay_bits':1,'clocks':clocks,
 'limitations':['Model assumes FIFO has data and OSR starts at a channel boundary',
 'Only hardware zero transport exists; arbitrary PCM DMA queue not implemented',
 'No measured GPIO setup/hold, jitter, crystal tolerance or PLL acquisition']}
(ROOT/'firmware/reports/i2s-pio-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(f'PASS: {len(decoded)} channels decoded from assembled PIO; nine nominal clock rates checked.')
