"""Local FEM stress fields, convergence and stated fit-error scenarios."""
from pathlib import Path
import hashlib,json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/retention-analysis'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source=OUT/'fem-report.json';r=json.loads(source.read_text())
for name,h in r['source_sha256'].items():assert sha(ROOT/name)==h,name
models=['hook_transition_clamp','hook_roof_clamp','keeper_back_clamp']
paths=[OUT/(m+'-field.npz') for m in models]
fields=[np.load(p) for p in paths];vmax=max(float(f['vm'].max()) for f in fields)
fig,axes=plt.subplots(1,3,figsize=(13,6),layout='constrained')
for ax,name,f in zip(axes,models,fields):
 xy=f['xy'];tri=f['tri'];artist=ax.tripcolor(xy[:,0],xy[:,1],tri,facecolors=f['vm'],shading='flat',cmap='inferno',norm=Normalize(0,vmax),rasterized=True)
 fixed=xy[f['fixed_nodes']];ax.plot(fixed[:,0],fixed[:,1],color='#43adb7',lw=2.5)
 for edge in f['loaded_edges']:ax.plot(xy[edge,0],xy[edge,1],color='#469de4',lw=3)
 ax.set_aspect('equal');ax.set_xlabel('CAD X (mm)');ax.set_title(name.replace('_',' '),fontsize=11)
 ax.ticklabel_format(useOffset=False,style='plain');ax.grid(alpha=.12)
axes[0].set_ylabel('CAD Z (mm)')
fig.colorbar(artist,ax=axes,label='von Mises (MPa), 1 N per hook / keeper',shrink=.75)
fig.suptitle('Local 2D elastic submodels — sharp-corner peaks are mesh dependent',fontsize=14)
fig.supxlabel('Plane stress; E=1500 MPa, nu=0.35 assumed. Cyan: ideal clamp. Blue: loaded edge. NOT STRENGTH-QUALIFIED.',fontsize=10)
for ext in ['png','svg']:fig.savefig(OUT/('local-stress-fields.'+ext),dpi=160)
plt.close(fig)
fig,axes=plt.subplots(1,3,figsize=(14,4.8),layout='constrained')
for name in models:
 a=[x for x in r['results'] if x['model']==name and x['mode']=='plane_stress']
 for ax,key,label in zip(axes,['load_weighted_deflection_mm_per_N','peak_von_mises_MPa_per_N','area_mean_gauge_von_mises_MPa_per_N'],
                         ['Loaded-edge compliance (mm/N)','Raw peak stress (MPa/N)','Mean stress in fixed 0.1 mm gauge (MPa/N)']):
  ax.plot([x['h_mm'] for x in a],[x[key] for x in a],'o-',label=name.replace('_',' '));ax.set_xscale('log');ax.invert_xaxis();ax.set(xlabel='Mesh size (mm)',ylabel=label);ax.grid(alpha=.2)
  ax.set_xticks([.05,.025,.0125,.00625],labels=['0.050','0.025','0.0125','0.00625']);ax.minorticks_off()
axes[0].legend(fontsize=8)
fig.suptitle('Mesh refinement: displacement settles; the sharp-corner maximum keeps rising',fontsize=13)
fig.supxlabel('Gauge averaging is a convergence diagnostic, not a failure criterion or an allowable stress.',fontsize=10)
for ext in ['png','svg']:fig.savefig(OUT/('mesh-convergence.'+ext),dpi=160)
plt.close(fig)
fig,ax=plt.subplots(figsize=(9,4.8),layout='constrained')
rows=r['boundary_error_scenarios'];x=[1000*p['independent_boundary_position_scenario_mm'] for p in rows]
ax.plot(x,[p['root_keeper_min_gap_mm'] for p in rows],'o-',label='Minimum radial fit gap')
ax.plot(x,[p['minimum_capture_overlap_mm'] for p in rows],'s-',label='Minimum retaining overlap')
ax.axhline(0,color='#a44d42',ls='--');ax.set(xlabel='Assumed independent boundary error per part (micrometres)',ylabel='Remaining distance (mm)',title='Worst-direction fit scenarios — not printer capability data')
ax.grid(alpha=.18);ax.legend();fig.supxlabel('A 0.1 mm nominal gap reaches zero at ±0.05 mm on each opposing boundary.',fontsize=10)
for ext in ['png','svg']:fig.savefig(OUT/('fit-tolerance.'+ext),dpi=160)
report={'method':'Actual CST element stresses and mesh-refinement/fit scenario results; no deformed geometry exaggeration',
 'design_ready':False,'strength_qualified':False,
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),source,*paths]}}
(OUT/'preview-render.json').write_text(json.dumps(report,indent=2)+'\n')
