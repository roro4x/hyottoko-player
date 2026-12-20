"""Cache exactly the old FIR interpolation phases reachable by supported rates.
No filter redesign: coefficients are float32 evaluations of the old tables.
"""
from pathlib import Path
import re,json,hashlib
import numpy as np
R=Path(__file__).resolve().parents[1];SRC=R/'firmware/bluetooth/main/sample_rate_coeffs.h'
OUT=R/'firmware/stm32-wired/playback/fir_cache.h'
values=[float(s[:-1]) for s in re.findall(r'[-+]?\d+\.\d+e[-+]\d+f',SRC.read_text())]
assert len(values)==2*65*96
table=np.array(values,dtype=np.float32).reshape(2,65,96)
common=list(range(0,44100,100))+[11025,22050,33075];down=list(range(0,44100,300))
def row(family,phase):
    index=(phase*64)//44100;blend=np.float32(np.float32((phase*64)%44100)*np.float32(1/44100))
    return np.float32(table[family,index]+np.float32(blend*np.float32(table[family,index+1]-table[family,index])))
lines=['/* SPDX-License-Identifier: BSD-3-Clause; generated Q30 phase cache. */']
maximum_bound=0
for name,family,phases in [('fir_common',0,common),('fir_down',1,down)]:
    lines.append(f'static const int32_t {name}[{len(phases)}][96]={{')
    for phase in phases:
        quantized=np.rint(row(family,phase).astype(np.float64)*2**30).astype(np.int64)
        bound=(int(np.abs(quantized).sum())*32768+65535)//65536+96
        maximum_bound=max(maximum_bound,bound);assert bound<2**31
        lines.append('{'+','.join(str(int(x)) for x in quantized)+'},')
    lines.append('};')
OUT.write_text('\n'.join(lines)+'\n')
for rate in [8000,11025,12000,16000,22050,24000,32000,48000]:
    seen=set();phase=0
    while phase not in seen:seen.add(phase);phase=(phase+rate)%44100
    assert seen.issubset(set(down if rate==48000 else common))
report=dict(status='REACHABLE_PHASE_CACHE_GENERATED',format='Q30 coefficients, Q14 accumulator after SMLAW',max_absolute_accumulator_bound=maximum_bound,common_phases=len(common),down_phases=len(down),coefficient_bytes=(len(common)+len(down))*96*4,source_sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(),cache_sha256=hashlib.sha256(OUT.read_bytes()).hexdigest())
(R/'firmware/artifacts/stm32-wired-playback/fir-cache.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
