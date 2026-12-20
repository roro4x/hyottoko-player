"""Engineering section outlines from reopened CAD, plus sampled pose data."""
from pathlib import Path
import json,hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/right-hook-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source=OUT/'saved-sections.json';check=OUT/'saved-export-check.json';path=OUT/'right-hook-check.json'
verified=json.loads(check.read_text())
for name,h in verified['source_sha256'].items():assert sha(ROOT/name)==h,name
sections=json.loads(source.read_text())['sections'];data=json.loads(path.read_text())
colors={'base':'#58656c','lid':'#bd792a','pack':'#4684ae'}
fig,axes=plt.subplots(1,3,figsize=(14,7))
fig.subplots_adjust(left=.06,right=.99,bottom=.22,top=.84,wspace=.10)
for ax,section in zip(axes,sections):
 for line in section['outlines']:
  x,z=zip(*line['x_z_mm']);ax.plot(x,z,color=colors[line['object']],lw=1.6)
 ax.axvline(86,color='#a9b0b4',ls='--',lw=.7)
 ax.set(xlim=(83.7,87.9),ylim=(0,7),xlabel='Case X (mm)',title=section['name']+f" — {section['angle_deg']:.0f}°")
 ax.set_aspect('equal');ax.grid(alpha=.15);ax.spines[['top','right']].set_visible(False)
axes[0].set_ylabel('Height from case bottom (mm)')
fig.suptitle('Rigid right-edge hooks — sections from saved CAD',fontsize=17)
fig.legend(handles=[Line2D([0],[0],color=colors[k],lw=2,label=t) for k,t in
 [('base','Lower shell / keeper'),('lid','Lid / rigid hook'),('pack','UNSELECTED battery volume')]],
 loc='lower center',bbox_to_anchor=(.5,.085),ncol=3,frameon=False,fontsize=10)
fig.supxlabel('NOT PRINT-READY. Nominal assembly geometry; strength, print tolerances and complete path certification remain open.',y=.025,fontsize=10)
for ext in ['png','svg']:fig.savefig(OUT/('right-hook-sections.'+ext),dpi=165,bbox_inches='tight')
plt.close(fig)
poses=data['sampled_assembly_path'];fig,axes=plt.subplots(3,1,figsize=(11,7),sharex=True,layout='constrained')
for ax,key,label in zip(axes,['angle_deg','shift_x_mm','lift_z_mm'],['Lid angle (deg)','X translation (mm)','Z translation (mm)']):
 ax.plot([p[key] for p in poses],color='#3a6c8d',lw=1.7);ax.set_ylabel(label);ax.grid(alpha=.18)
 for i,p in enumerate(poses):
  if i and p['phase']!=poses[i-1]['phase']:ax.axvline(i,color='#b0b4b7',ls=':',lw=.8)
axes[-1].set_xlabel('Sampled assembly pose (disassembly follows reverse order)')
axes[0].set_title('Slide / tilt path — '+str(len(poses))+' poses, no nominal intersections')
for ext in ['png','svg']:fig.savefig(OUT/('assembly-path.'+ext),dpi=160)
(OUT/'preview-render.json').write_text(json.dumps({'method':'Actual saved CAD section outlines and source pose parameters',
 'design_ready':False,'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),source,check,path]}},indent=2)+'\n')
