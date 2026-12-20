"""Render saved native section curves and record explicit tolerance sensitivity."""
from pathlib import Path
import hashlib,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/alps-actuator-study'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
s=json.loads((OUT/'saved-sections.json').read_text());r=json.loads((OUT/'assembly-check.json').read_text())
fig,axes=plt.subplots(1,3,figsize=(13,4.3),layout='constrained',sharey=True)
titles=['Верхний упор: свободный зазор','Без нажатия: на штоке ALPS','Нажатие: шток прошёл 0,40 мм']
colors={'LowerShell':'#6b7280','UpperShell':'#2563eb','NativeALPSRC_PCB':'#0f766e',
        'SW5ALPSBodyEnvelope':'#111827','SW5NominalActuator':'#b45309',
        'SW5PrintedPusher':'#be185d','ButtonBareMaskPatch3':'#a16207'}
for ax,section,title in zip(axes,s['sections'],titles):
 for row in section['lines']:
  yz=row['y_z_mm'];ax.plot([-p[0]-49.5 for p in yz],[p[1] for p in yz],color=colors[row['object']],lw=1.35)
 ax.set(xlim=(-5.5,5.2),ylim=(-.05,5.1),xlabel='От оси кнопки, мм',title=title)
 ax.set_aspect('equal');ax.grid(alpha=.12)
axes[0].set_ylabel('Z, мм')
fig.suptitle('Настоящие сечения сохранённой CAD: розовый — толкатель, синий — крышка и направляющие',fontsize=11)
for ext in ['png','svg']:fig.savefig(OUT/('actuation-sections.'+ext),dpi=180)
gap=r['nominal_pusher_lost_motion_mm']
cases=[]
for label,pcb,support,button,solder,contact in [
 ('Nominal',0,0,0,0,0),('PCB+0.10',.1,0,0,0,0),
 ('PCB+0.10, support+0.05, contact plane-0.05',.1,.05,0,0,-.05),
 ('Same plus switch height+0.10',.1,.05,.1,0,-.05),
 ('Same plus switch height+0.20',.1,.05,.2,0,-.05)]:
 signed=gap-pcb-support-button-solder+contact
 cases.append({'label':label,'signed_free_gap_mm':signed,'preload_risk':signed<0,
               'assumed_errors_mm':{'PCB_positive_thickness':pcb,'support':support,'button_height':button,'solder':solder,'contact_plane':contact}})
report={'design_ready':False,'status':'NOMINAL_FIT_ONLY_TOLERANCE_NOT_QUALIFIED',
 'nominal_free_gap_mm':gap,'sum_of_adverse_Z_errors_budget_for_positive_free_gap_mm':gap,
 'sum_of_adverse_Z_errors_budget_for_0p05_free_gap_mm':gap-.05,
 'Z_scenarios':cases,
 'radial_fit_scenarios':[{'guide_bore_radius_error_mm':0,'pusher_outer_radius_error_mm':0,'radial_gap_mm':.3},
                        {'guide_bore_radius_error_mm':-.1,'pusher_outer_radius_error_mm':.1,'radial_gap_mm':.1}],
 'limits':['Error values are sensitivity assumptions, not specified printer or OEM tolerances',
           'Actual FDM calibration, switch maximum dimensions, solder height and soldermask stack not qualified',
           'Zero clearance is not a validated sliding fit; return force, friction and tilt unresolved'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'assembly-check.json',OUT/'saved-sections.json']}}
(OUT/'tolerance-sensitivity.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'nominal_free_gap_mm':gap,'Z_scenarios':cases},indent=2))
