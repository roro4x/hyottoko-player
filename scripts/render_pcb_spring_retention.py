"""Saved CAD section, actual FEM field, convergence and rigid-board envelope."""
from pathlib import Path
import hashlib,json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.tri import Triangulation

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/pcb-spring-retention';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
s=json.loads((OUT/'saved-sections.json').read_text());r=json.loads((OUT/'contact-fem-report.json').read_text());lp=json.loads((OUT/'rigid-capture-check.json').read_text())
fields=np.load(OUT/'contact-fields.npz');fig,axes=plt.subplots(1,3,figsize=(13,4),layout='constrained')
colors={'LowerShell':'#6b7280','UpperShell':'#2563eb','NativeALPSRC_PCB':'#0f766e','UpperContactBareMaskPatch1':'#a16207'}
for row in s['sections'][0]['lines']:
 p=np.array(row['y_z_mm']);axes[0].plot(p[:,0]+53.7,p[:,1],color=colors[row['object']],lw=1.3)
axes[0].set(xlim=(-1,2.2),ylim=(0,3.5),xlabel='u, мм',ylabel='Z, мм',title='Настоящее сечение заднего прижима');axes[0].set_aspect('equal')
key='plane_stress_0.1';xy=fields[key+'_xy'];tri=fields[key+'_tri'];u=fields[key+'_u'];vm=fields[key+'_vm']
tc=axes[1].tripcolor(Triangulation(xy[:,0],xy[:,1],tri),facecolors=vm,cmap='magma',shading='flat',rasterized=True)
axes[1].set(xlim=(-.5,1.85),ylim=(1.4,3.2),xlabel='u, мм',ylabel='Z, мм',title='FEM: прогиб 0,10 мм; Мизес, МПа');axes[1].set_aspect('equal')
fig.colorbar(tc,ax=axes[1],shrink=.75)
for mode,color in [('plane_stress','#0f766e'),('plane_strain','#be185d')]:
 rows=[v for v in r['rows'] if v['mode']==mode and v['penetration_after_first_touch_mm']==.1]
 axes[2].plot([v['h_mm'] for v in rows],[v['force_per_retainer_N'] for v in rows],'-o',color=color,label=mode)
axes[2].invert_xaxis();axes[2].set(xlabel='h сетки, мм',ylabel='Сила на прижим, Н',title='Сходимость усилия; E=1500 МПа');axes[2].legend(fontsize=8)
for ax in axes:ax.grid(alpha=.12)
for ext in ['png','svg']:fig.savefig(OUT/('spring-analysis.'+ext),dpi=170)
fig,ax=plt.subplots(figsize=(7,3.5),layout='constrained')
rows=lp['rear_plus_front_cases'];dx=[v['uniform_upper_retainer_extra_deflection_mm'] for v in rows]
lift=[v['maximum_module_lift_mm'] for v in rows];gap=lift[0]+rows[0]['module_roof_residual_gap_mm']
ax.plot(dx,lift,'o-',color='#0f766e',label='Максимальный подъём ESP32 в LP-модели')
ax.axhline(gap,color='#b91c1c',ls='--',label='Номинальный зазор до крыши')
ax.set(xlabel='Добавочный прогиб всех прижимов, мм',ylabel='Подъём / зазор, мм',title='Запас до крыши при прогибе прижимов')
ax.legend(fontsize=8);ax.grid(alpha=.15)
for ext in ['png','svg']:fig.savefig(OUT/('rigid-capture-envelope.'+ext),dpi=170)
report={'design_ready':False,'scope':'Actual saved CAD sections, FEM elemental stresses and LP envelope; no failure criterion',
 'runtime':{'numpy':np.__version__,'matplotlib':matplotlib.__version__},
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'saved-sections.json',OUT/'contact-fem-report.json',OUT/'contact-fields.npz',OUT/'rigid-capture-check.json']}}
(OUT/'preview-render.json').write_text(json.dumps(report,indent=2)+'\n')
