"""Decode the disabled SAI register contract into an independent I2S receiver.
This is a behavioral serial model, not execution of STM32 peripheral silicon.
"""
from pathlib import Path
import json,random,hashlib
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'hardware/stm32-jack25/interface-contract/pin-clock-contract.json'
data=json.loads(SRC.read_text());clock=data['clock'];reg=clock['registers']
OUT=ROOT/'firmware/artifacts/stm32-wired-clock';OUT.mkdir(exist_ok=True)

def transmit(pairs,registers):
    cr1,fr,slot=registers['SAI_CR1_DISABLED'],registers['SAI_FRCR'],registers['SAI_SLOTR']
    assert (cr1>>5)&7==4 and not cr1&(1<<8) # 16-bit, MSB first
    bits=(fr&255)+1;active=((fr>>8)&127)+1
    assert bits==128 and active==64 and fr&(1<<16)
    slots=((slot>>8)&15)+1;slot_bits={1:16,2:32}[(slot>>6)&3]
    assert bits==slots*slot_bits
    offset=(fr>>18)&1;polarity=(fr>>17)&1
    mask=(slot>>16)&65535;sd=[];ws=[]
    for pair in pairs:
        words=iter(pair)
        for number in range(slots):
            word=next(words)&65535 if mask&(1<<number) else 0
            sd.extend([(word>>(15-i))&1 if i<16 else 0 for i in range(slot_bits)])
        try:next(words);raise AssertionError('Enabled slots did not consume stereo pair')
        except StopIteration:pass
    for i in range(len(sd)):ws.append(((i+offset)//active%2)^polarity)
    return sd,ws

def receive(sd,ws):
    # Conventional I2S listener: WCLK low=L, high=R. One full bit delay
    # follows the transition; then read sixteen MSB-first bits.
    result={}
    for edge in range(1,len(ws)-17):
        if ws[edge]==ws[edge-1]:continue
        start=edge+1
        value=0
        for bit in sd[start:start+16]:value=(value<<1)|bit
        if value&0x8000:value-=65536
        result[(start//128,'R' if ws[edge] else 'L')]=value
    return result

randomizer=random.Random(0x4963206)
samples=[(0,0),(32767,-32768),(-1,1),(0x1234,-0x2345)]
samples += [(1<<b,0) if b<15 else (-32768,0) for b in range(16)]
samples += [(0,1<<b) if b<15 else (0,-32768) for b in range(16)]
samples += [(randomizer.randrange(-32768,32768),randomizer.randrange(-32768,32768)) for _ in range(256)]
pairs=[(0,0)]+samples+[(0,0)]
sd,ws=transmit(pairs,reg);decoded=receive(sd,ws)
for i,(left,right) in enumerate(samples,1):
    assert decoded[(i,'L')]==left and decoded[(i,'R')]==right,(i,left,right)
negative_controls=[]
for name,key,value in [('wrong_adjacent_active_slots','SAI_SLOTR',(reg['SAI_SLOTR']&0xffff)|3<<16),
                       ('missing_I2S_one_bit_delay','SAI_FRCR',reg['SAI_FRCR']&~(1<<18)),
                       ('swapped_frame_polarity','SAI_FRCR',reg['SAI_FRCR']^(1<<17))]:
    broken=dict(reg);broken[key]=value
    s,w=transmit(pairs,broken);rx=receive(s,w)
    mismatch=sum(rx.get((i,ch))!=value for i,pair in enumerate(samples,1) for ch,value in zip(['L','R'],pair))
    assert mismatch>0
    negative_controls.append(dict(fault=name,mismatched_channel_words=mismatch))
# A short trace for waveform inspection. Data/WS change with falling BCLK;
# the receiver samples at the rising edge. Integer ps timestamps are rounded.
s,w=transmit([(0,0),(0x1234,-0x2345),(32767,-32768)],reg)
vcd=['$timescale 1ps $end','$scope module stm32_wired_model $end',
     '$var wire 1 ! BCLK $end','$var wire 1 " WCLK $end','$var wire 1 # SD $end',
     '$upscope $end','$enddefinitions $end']
for bit,(d,f) in enumerate(zip(s,w)):
    for phase in [0,1]:
        tick=round((2*bit+phase)*1e12/(2*clock['bclk_nominal_hz']))
        vcd += ['#'+str(tick),str(phase)+'!']
        if phase==0:vcd += [str(f)+'"',str(d)+'#']
(OUT/'i2s-behavioral.vcd').write_text('\n'.join(vcd)+'\n')
report=dict(status='SAI_REGISTER_TO_I2S_BEHAVIORAL_MODEL_PASS',stereo_frames_checked=len(samples),
    negative_controls=negative_controls,active_slots=[0,2],DMA_halfwords_per_frame=2,
    scope='Digital format and configuration only; not silicon, DMA scheduling, signal integrity or acoustic output',
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),SRC]})
(OUT/'serial-model-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
