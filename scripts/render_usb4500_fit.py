"""Render measured longitudinal overlap and nominal height budget."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'mechanical/reports/usb4500-fit.json';r=json.loads(p.read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
ax=axes[0]
tail=r['contact_rows'][0]['contacts'][0]['tail_bbox_mm'];a,b=tail[1],tail[4]
for i,(label,c) in enumerate([('Current row',0),('Demo row',-.3)]):
 y=1-i
 ax.barh(y+.13,b-a,left=a,height=.2,color='#778899',label='Contact tail' if i==0 else None)
 ax.barh(y-.13,1.1,left=c-.55,height=.2,color='#2864b4',label='Copper land' if i==0 else None)
 lo,hi=max(a,c-.55),min(b,c+.55)
 ax.barh(y,hi-lo,left=lo,height=.09,color='#e6952d')
 ax.text(-.94,y,label,ha='right',va='center')
 ax.text(.83,y,f"{r['contact_rows'][i]['min_overlap_length_mm']:.3f} mm\noverlap",va='center')
ax.axvline(.55,ls='--',color='#bc4036',label='Flat cutout edge')
ax.set(xlim=(-1,1.55),ylim=(-.55,1.55),yticks=[],xlabel='Longitudinal Y (mm)',title='Land shift reduces contact overlap')
ax.legend(loc='lower left',fontsize=8);ax.grid(axis='x',alpha=.2)
ax=axes[1];h=r['height_budget'];envelope=h['connector_and_board_envelope_mm'];reserve=h['nominal_remaining_total_mm']
parts=[(.4,'Lower printed panel','#577482'),(reserve/2,'Clearance*','#dfe6eb'),
 (envelope,'Connector + PCB envelope','#2864b4'),(reserve/2,'Clearance*','#dfe6eb'),(.4,'Upper printed panel','#577482')]
base=0
for length,label,color in parts:
 ax.bar(0,length,bottom=base,width=.55,color=color,edgecolor='white')
 ax.text(.37,base+length/2,f'{label}: {length:.3f} mm',va='center',fontsize=9);base+=length
ax.set(xlim=(-.5,2.05),ylim=(0,5.25),xticks=[],ylabel='Case height (mm)',title='4.900 mm nominal height budget')
ax.text(-.45,5.04,'*Before tolerance, glue and mounting allowances',fontsize=8)
fig.suptitle('USB4500 diagnostic study — nominal geometry, not manufacturing approval',fontsize=13)
out=ROOT/'hardware/blocks/usb/fit-study'
for ext in ['png','svg']:fig.savefig(out/f'fit-comparison.{ext}',dpi=160)
