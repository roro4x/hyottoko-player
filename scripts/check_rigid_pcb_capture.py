"""Small-angle rigid PCB vertical envelope via actual support/retainer contact points.

No structural rigidity or dynamic acceleration proof follows from this LP.
"""
from pathlib import Path
import hashlib,json
import numpy as np
from scipy.optimize import linprog

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/pcb-spring-retention';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
n=json.loads((OUT/'native-input.json').read_text());module=json.loads((OUT/'module-bounds.json').read_text())
bottom_report=json.loads((ROOT/'mechanical/alps-actuator-study/native-input.json').read_text())
lower=np.asarray([s['xy_mm'] for s in bottom_report['bottom_supports']])
rear=np.asarray([(row['center_x_mm']+dx,52.2) for row in n['shoes'] for dx in [-1,1]])
front=np.array([[28,2.5],[34,2.5]]);upper=np.vstack([rear,front])
x,y,X,Y=module['bbox_kicad_xy_mm'];corners=[(x,y),(x,Y),(X,y),(X,Y)]
def solve(points,gap):
 A=np.vstack([-np.c_[np.ones(len(lower)),lower],np.c_[np.ones(len(points)),points]])
 rhs=np.r_[np.zeros(len(lower)),np.full(len(points),gap)]
 rows=[]
 for u,v in corners:
  objective=np.array([1.,u,v]);result=linprog(-objective,A_ub=A,b_ub=rhs,bounds=[(None,None)]*3,method='highs')
  if result.success:
   assert np.max(A@result.x-rhs)<1e-8
   rows.append({'module_xy_mm':[u,v],'LP_status':0,'maximum_lift_mm':float(-result.fun),'height_plane_coefficients':result.x.tolist()})
  else:
   assert result.status==3,result.message
   rows.append({'module_xy_mm':[u,v],'LP_status':3,'maximum_lift_mm':None})
 return rows
old=solve(rear,n['nominal_upward_free_gap_mm']);assert all(r['LP_status']==3 for r in old)
cases=[]
for allowance in [0,.05,.10,.15]:
 rows=solve(upper,n['nominal_upward_free_gap_mm']+allowance);assert all(r['LP_status']==0 for r in rows)
 lift=max(r['maximum_lift_mm'] for r in rows);residual=module['nominal_module_roof_gap_mm']-lift
 cases.append({'uniform_upper_retainer_extra_deflection_mm':allowance,'maximum_module_lift_mm':lift,
               'module_roof_residual_gap_mm':residual,'roof_contact_risk':residual<0,'corners':rows})
assert cases[0]['module_roof_residual_gap_mm']>0
report={'status':'NOMINAL_RIGID_CAPTURE_BOUNDED_COMPLIANCE_LIMIT_REVIEW_REQUIRED','design_ready':False,
        'rear_only_unbounded':True,'rear_plus_front_cases':cases,
        'scope':'Small-angle vertical rigid-body plane z=a+b*x+c*y with eight lower point supports and ten upper line-end points',
        'limits':['PCB bending, finite rotation XY shift, forces/dynamics and full case contact not modeled',
                  'Uniform retainer deflection allowance is a displacement scenario, not inferred from a particular applied force',
                  'Only module-to-flat-roof clearance checked; other bodies and button preload remain separate gates'],
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'native-input.json',OUT/'module-bounds.json',
           ROOT/'mechanical/alps-actuator-study/native-input.json']}}
(OUT/'rigid-capture-check.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'rear_only_unbounded':True,'cases':[{k:r[k] for k in ['uniform_upper_retainer_extra_deflection_mm','maximum_module_lift_mm','module_roof_residual_gap_mm','roof_contact_risk']} for r in cases]},indent=2))
