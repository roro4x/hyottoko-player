"""Render sections extracted from the reopened candidate CAD."""
from pathlib import Path
import json,hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/robiton-hook-candidate'
source=OUT/'saved-sections.json';r=json.loads(source.read_text())
colors={'LowerShell':'#374151','UpperShell':'#2563eb','UnselectedBatteryVolume':'#ea580c'}
fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained',gridspec_kw={'width_ratios':[1.5,1]})
for ax,section in zip(axes,r['sections']):
    seen=set()
    for row in section['outlines']:
        name=row['object'];x,y=zip(*row['points_mm'])
        ax.plot(x,y,color=colors[name],lw=1.4,label=name if name not in seen else None);seen.add(name)
    ax.set_aspect('equal');ax.grid(alpha=.15);ax.set_title(section['name']);ax.set_xlabel('X, mm')
axes[0].set(xlim=(46,86.5),ylim=(-55.2,.5),ylabel='Y, mm')
axes[0].legend(loc='center left',fontsize=8)
axes[1].set(xlim=(80.5,86.5),ylim=(-.1,5.1),ylabel='Z, mm')
fig.suptitle('Conditional LP383450 body with right hooks — actual saved CAD sections\n86 x 54.7 x 4.9 mm; battery leads, expansion, FDM tolerance and strength unqualified',fontsize=11)
for ext in ['png','svg']:fig.savefig(OUT/('hook-sections.'+ext),dpi=160)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
(OUT/'render-check.json').write_text(json.dumps({'design_ready':False,'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),source]}},indent=2)+'\n')
