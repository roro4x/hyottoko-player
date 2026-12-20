"""Plot actual saved CAD section outlines, without reconstructed solids."""
from pathlib import Path
import json,hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/five-screw-case-study'
source=OUT/'saved-sections.json';sections=json.loads(source.read_text())['sections']
check=OUT/'saved-export-check.json';meta=json.loads(check.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name,h in meta['source_sha256'].items():assert sha(ROOT/name)==h,name
colors={'LowerShell':'#58656c','UpperShell':'#3678a4','DiagnosticPCB_WithNotch':'#43855e','screw':'#c77b20','UnselectedBatteryVolume':'#568bad'}
fig,axes=plt.subplots(1,3,figsize=(15,6),sharey=True)
fig.subplots_adjust(left=.055,right=.99,top=.84,bottom=.26,wspace=.06)
for ax,section in zip(axes,sections):
 for line in section['outlines']:
  name=line['object'];key='screw' if name.endswith('HorizontalScrew') else name
  u,z=zip(*line['u_z_mm'])
  ax.plot(u,z,color=colors[key],linewidth=1.8 if key=='screw' else 1.25)
 ax.axvline(0,color='#aab1b5',linestyle='--',linewidth=.8)
 ax.set(xlim=(-.5,6),ylim=(-.1,5.15),xlabel='Depth from side face (mm)',title=section['name']+' screw axis section')
 ax.set_aspect('equal');ax.grid(alpha=.16)
 ax.spines[['top','right']].set_visible(False)
axes[0].set_ylabel('Height from case bottom (mm)')
fig.suptitle('Five-screw study — actual saved CAD sections',fontsize=17)
fig.legend(handles=[Line2D([0],[0],color=colors[k],lw=2,label=label) for k,label in
 [('LowerShell','Lower shell / side ear'),('UpperShell','Lid / screw boss'),
  ('screw','Simplified screw / major thread'),('DiagnosticPCB_WithNotch','Diagnostic PCB body'),('UnselectedBatteryVolume','Candidate pack body under300gf')]],
 loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,.065),fontsize=10)
fig.supxlabel('NOT PRINT-READY. Thread strength, pack free-state clearance and FDM tolerances remain open.',fontsize=10,y=.015)
for ext in ['png','svg']:fig.savefig(OUT/('five-screw-sections.'+ext),dpi=170,bbox_inches='tight')
(OUT/'section-render.json').write_text(json.dumps({'method':'Saved FreeCAD section edges; actual outlines, not an exact screw model',
 'design_ready':False,'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),source,check]}},indent=2)+'\n')
