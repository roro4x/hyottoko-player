"""Plot explicit nominal layers and the conditional common-plane budget."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/stackup-study'
stack=json.loads((OUT/'stackup.json').read_text());budget=json.loads((ROOT/'hardware/reports/bluetooth-mechanical-budget.json').read_text())
fig,axes=plt.subplots(1,2,figsize=(12,6),layout='constrained')
ax=axes[0];z=0
for i,a in enumerate(reversed(stack['layers'])):
 h=a['thickness_mm'];color='#c18735' if a['type']=='copper' else '#43866c' if 'Mask' in a['name'] else '#d0d9df'
 ax.add_patch(Rectangle((0,z),.4,h,facecolor=color,edgecolor='white',lw=.5))
 label_y=.04+i*.095
 ax.plot([.4,.6],[z+h/2,label_y],color='#788692',lw=.6)
 ax.text(.63,label_y,f"{a['name']}: {h:.5f} mm",va='center',fontsize=9)
 z+=h
ax.set(xlim=(-.1,2.8),ylim=(-.03,.92),xticks=[],ylabel='Nominal CAD Z (mm)',title='JLC04081H-3313 layer candidate')
ax.text(.05,.88,'Cu + dielectric: 0.7992 mm; with mask proxy: 0.82968 mm',fontsize=8)
ax=axes[1]
for y in [0,4.5]:ax.axhspan(y,y+.4,color='#526b79',alpha=.7)
for i,o in enumerate(budget['objects']):
 ax.add_patch(Rectangle((i-.22,o['bottom']),.44,o['top']-o['bottom'],color=['#3d6eaf','#ce8b35','#8b959b'][i]))
 ax.text(i,o['top']+.08,f"{o['top_gap_mm']:.3f}",ha='center',fontsize=9)
 ax.text(i,o['bottom']-.08,f"{o['bottom_gap_mm']:.3f}",ha='center',va='top',fontsize=9)
ax.axhline(budget['pcb_top_copper_mm'],ls='--',color='#9c4436',lw=1)
ax.text(-.45,1.62,'Top copper: 1.520 mm',fontsize=8,color='#9c4436')
ax.set(xlim=(-.6,2.7),ylim=(-.05,5.3),xticks=[0,1,2],xticklabels=['ESP32 max*','USB bounds*','PCB + mask*'],ylabel='Case Z (mm)',title='4.9 mm case: conditional vertical budget')
ax.text(-.5,5.08,'*Includes stated assumptions; all clearances in mm',fontsize=8)
fig.suptitle('Explicit nominal PCB stack — factory, print and assembly tolerances remain unqualified',fontsize=12)
for ext in ['png','svg']:fig.savefig(OUT/f'stackup-and-budget.{ext}',dpi=160)
