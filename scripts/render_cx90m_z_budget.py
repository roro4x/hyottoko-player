"""Plot measured reference envelopes with explicit scenario labels."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/reports/cx90m-reference'
d=json.loads((OUT/'z-budget.json').read_text())
fig,axs=plt.subplots(1,3,figsize=(12,5.7),layout='constrained',sharey=True)
rows=[('existing_plane',d['current_top_copper_plane_mm'],d['current_top_copper_plane_mm'],'Existing common plane'),
      ('balanced_single_plane',d['balanced_plane_mm'],d['balanced_plane_mm'],'Best nominal common plane'),
      ('separate_usb_plane_hypothesis',d['current_top_copper_plane_mm'],2.,'Separate USB plane hypothesis')]
for ax,(key,main_z,usb_z,title) in zip(axs,rows):
    p=d['panels_assumed_mm_each'];r=d['cases'][key];roof=d['case_height_mm']-p
    for z in [0,roof]:ax.axhspan(z,z+p,color='#576978',alpha=.55)
    for x,z,h,c in [(0,main_z,d['esp_max_plus_solder_scenario_mm'],'#3773a5'),
                    (1,r['usb_bottom_mm'],r['usb_top_mm']-r['usb_bottom_mm'],'#bd7a35')]:
        ax.add_patch(Rectangle((x-.27,z),.54,h,facecolor=c,alpha=.8))
    ax.plot([-.4,.4],[main_z,main_z],color='#175069',ls='--')
    ax.plot([.6,1.4],[usb_z,usb_z],color='#794c1a',ls='--')
    for x,z,label in [(0,r['esp_top_mm']+.10,f"Top gap {r['esp_top_gap_mm']:.3f} mm"),
                      (1,r['usb_top_mm']+.10,f"Top gap {r['usb_top_gap_mm']:.3f} mm"),
                      (1,r['usb_bottom_mm']-.10,f"Bottom gap {r['usb_bottom_gap_mm']:.3f} mm")]:
        ax.text(x,z,label,ha='center',va='bottom' if 'Top' in label else 'top',fontsize=8,
                color='#a52e31' if '-' in label else '#233741')
    ax.set(xlim=(-.65,1.65),ylim=(-.3,5.35),xticks=[0,1],xticklabels=['ESP32 max +\nsolder scenario','USB reference\n+ solder scenario'],title=title)
    ax.text(.5,5.08,f"Main Cu {main_z:.3f}; USB Cu {usb_z:.3f} mm",ha='center',fontsize=8)
    ax.grid(axis='y',alpha=.15)
axs[0].set_ylabel('Z above outer bottom (mm)')
fig.suptitle('4.9 mm closed-case Z screen — third-party surface model, not a fit certificate',fontsize=12)
fig.supxlabel('Panels 0.4 mm assumed. No part/print tolerances. Separate USB board is not designed or adopted.',fontsize=9)
for ext in ['png','svg']:fig.savefig(OUT/f'z-budget.{ext}',dpi=170)
