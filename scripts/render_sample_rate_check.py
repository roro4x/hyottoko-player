"""Plot measured signal checks from the real C module; no DSP reimplementation."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
r=json.loads((ROOT/'firmware/reports/sample-rate-check.json').read_text())
rates=sorted(set(a['source_hz'] for a in r['measurements']))
snr=[min(a['snr_vs_ideal_db'] for a in r['measurements'] if a['source_hz']==sr) for sr in rates]
fig,axes=plt.subplots(1,2,figsize=(12,4.5),layout='constrained')
axes[0].bar(range(len(rates)),snr,color='#326da8')
axes[0].axhline(60,color='#b94f36',ls='--',label='Test criterion: 60 dB')
axes[0].set(xticks=range(len(rates)),xticklabels=[str(sr/1000) for sr in rates],ylim=(0,105),xlabel='Input sample rate (kHz)',ylabel='SNR vs ideal tone (dB)',title='Worst of two tested passband tones')
axes[0].legend(fontsize=8)
values=[r['48k_23khz_alias_rejection_db'],r['8k_7khz_image_rejection_db']]
axes[1].bar([0,1],values,color=['#bd8536','#48866b'])
axes[1].axhline(60,color='#b94f36',ls='--')
for i,a in enumerate(values):axes[1].text(i,a+2,f'{a:.1f} dB',ha='center')
axes[1].set(xticks=[0,1],xticklabels=['48k input: 23k tone\n21.1k alias','8k input: 1k tone\n7k image'],ylim=(0,130),ylabel='Specific tone-bin rejection (dB)',title='Selected alias and image checks')
fig.suptitle('Host measurements of actual C resampler — no ESP32 realtime or radio execution',fontsize=12)
for ext in ['png','svg']:fig.savefig(ROOT/f'firmware/reports/sample-rate-check.{ext}',dpi=160)
