"""Plot native KiCad STEP profile and unchanged contact lands."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from sexp import loads,children,child
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/milling-study'
r=json.loads((ROOT/'mechanical/reports/usb4500-milling/native-parity.json').read_text())
f=loads(next((OUT/'libraries/HyottokoUSB.pretty').glob('*.kicad_mod')).read_text())
fig,axes=plt.subplots(1,2,figsize=(12,5.2),layout='constrained')
for ax in axes:
 for points in r['native_xy_wires_mm']:
  x,y=zip(*points);ax.plot(x,y,color='#303d4b',lw=1.5)
 for pad in children(f,'pad'):
  if pad[2]!='smd':continue
  x,y=map(float,child(pad,'at')[1:3]);w,h=map(float,child(pad,'size')[1:3])
  ax.add_patch(Rectangle((x-w/2,y-h/2),w,h,facecolor='#c17e28',edgecolor='#724619',lw=.7))
 ax.set_aspect('equal');ax.invert_yaxis();ax.grid(alpha=.15);ax.set_xlabel('X (mm)');ax.set_ylabel('Y (mm)')
axes[0].set(xlim=(-7,7),ylim=(7.5,-1.5),title='Original lands + R0.5 U-slot')
axes[0].text(0,4,'Opening in PCB',ha='center',color='#465b6c')
axes[0].annotate('R = 0.5 mm',xy=(4.47,.70),xytext=(.3,2.5),arrowprops={'arrowstyle':'->'})
axes[1].set(xlim=(-.8,2.1),ylim=(1.4,-.9),title='Contact lands still meet cut edge')
axes[1].annotate('0.00 mm gap',xy=(.75,.55),xytext=(.05,1.05),arrowprops={'arrowstyle':'->'},ha='left')
fig.suptitle('USB4500 milling candidate — no nominal collision; edge-copper process required',fontsize=12)
for ext in ['png','svg']:fig.savefig(OUT/f'milling-preview.{ext}',dpi=160)
