"""Local 2D CST elasticity with unilateral, frictionless rigid PCB contact.

Numerical model validation is distinct from printed-part qualification.
"""
from pathlib import Path
import hashlib,json,math
import numpy as np
from scipy.spatial import Delaunay,cKDTree
from scipy.sparse.linalg import spsolve
from matplotlib.path import Path as PolygonPath
from linear_elasticity_2d import stiffness,patch_test,beam_test

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/pcb-spring-retention'
SOURCE=OUT/'spring-local-model.json';model=json.loads(SOURCE.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
shoe_center=model['shoe_center_u_z_mm'];plane_z=model['shoe_contact_plane_reference_z_mm'];beam_bottom=shoe_center[1];beam_top=beam_bottom+.4;root_arc_z=beam_top+.4
def boundary(h):
 points=[]
 def line(a,b):
  steps=max(1,math.ceil(math.dist(a,b)/(h/2)))
  points.extend(np.linspace(a,b,steps+1)[:-1].tolist())
 def arc(center,r,start,end):
  steps=max(2,math.ceil(abs(end-start)*r/(h/2)))
  theta=np.linspace(start,end,steps+1)[:-1]
  points.extend(np.column_stack([center[0]+r*np.cos(theta),center[1]+r*np.sin(theta)]).tolist())
 line([-.4,beam_bottom],[1.3,beam_bottom]);arc(shoe_center,.2,math.pi,2*math.pi)
 line([1.7,beam_bottom],[1.7,beam_top]);line([1.7,beam_top],[.4,beam_top])
 arc([.4,root_arc_z],.4,-math.pi/2,-math.pi)
 line([0,root_arc_z],[0,3.1]);line([0,3.1],[-.4,3.1]);line([-.4,3.1],[-.4,beam_bottom])
 return np.asarray(points)
def mesh(h):
 poly=boundary(h);path=PolygonPath(poly)
 lo=poly.min(axis=0);hi=poly.max(axis=0)
 grid=np.array([[x,z] for x in np.arange(lo[0]+h,hi[0],h) for z in np.arange(lo[1]+h,hi[1],h)])
 grid=grid[path.contains_points(grid,radius=-1e-9)]
 grid=grid[cKDTree(poly).query(grid)[0]>.30*h]
 xy=np.vstack([poly,grid]);tri=Delaunay(xy).simplices
 pts=xy[tri];keep=path.contains_points(pts.mean(axis=1),radius=1e-9)
 for a,b in [(0,1),(1,2),(2,0)]:keep&=path.contains_points((pts[:,a]+pts[:,b])/2,radius=1e-9)
 tri=tri[keep];used=np.unique(tri);mapping=np.full(len(xy),-1,int);mapping[used]=np.arange(len(used));xy=xy[used];tri=mapping[tri]
 pts=xy[tri];a=pts[:,1]-pts[:,0];b=pts[:,2]-pts[:,0];area=(a[:,0]*b[:,1]-a[:,1]*b[:,0])/2
 assert area.min()>1e-12
 exact=abs(np.dot(poly[:,0],np.roll(poly[:,1],-1))-np.dot(poly[:,1],np.roll(poly[:,0],-1)))/2
 assert abs(area.sum()-exact)<1e-8,(h,area.sum(),exact)
 assert abs(exact-model['CAD_face_area_mm2'])/model['CAD_face_area_mm2']<.002
 edges=np.sort(np.vstack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]),axis=1)
 edges,count=np.unique(edges,axis=0,return_counts=True);assert count.max()==2
 return {'xy':xy,'tri':tri,'area':area,'boundary':edges[count==1],'h':h,'polygon_area':exact}
def contact_solve(m,delta,mode):
 K,B,D,dofs=stiffness(m,1500.,.35,mode,2.)
 xy=m['xy'];boundary_nodes=np.unique(m['boundary'])
 root=boundary_nodes[np.abs(xy[boundary_nodes,1]-3.1)<1e-8]
 root_dofs=np.sort(np.r_[2*root,2*root+1]);assert len(root)>2
 distance=np.linalg.norm(xy[boundary_nodes]-shoe_center,axis=1)
 candidates=boundary_nodes[(np.abs(distance-.2)<1e-7)&(xy[boundary_nodes,1]<=beam_bottom+1e-8)]
 assert len(candidates)>4
 c_dofs=2*candidates+1;bound=plane_z+delta-xy[candidates,1]
 active=set(np.flatnonzero(bound>0).tolist());u=np.zeros(K.shape[0]);seen=set()
 for iteration in range(100):
  state=tuple(sorted(active));assert state not in seen,('contact active-set cycle',m['h'],delta,mode)
  seen.add(state);a=np.array(sorted(active),int)
  fixed=np.r_[root_dofs,c_dofs[a]];values=np.r_[np.zeros(len(root_dofs)),bound[a]]
  free=np.setdiff1d(np.arange(len(u)),fixed);u[:]=0;u[fixed]=values
  u[free]=spsolve(K[free][:,free],-K[free][:,fixed]@u[fixed])
  reaction=K@u;gap=u[c_dofs]-bound
  # PDAS criterion: compressive multiplier positive, gap nonnegative.
  scale=K.diagonal()[c_dofs]
  next_active=set(np.flatnonzero(reaction[c_dofs]-scale*gap>1e-9).tolist())
  if next_active==active:break
  active=next_active
 else:raise AssertionError('Contact did not converge')
 a=np.array(sorted(active),int);lam=reaction[c_dofs]
 assert gap.min()>-1e-8 and lam.min()>-1e-7,(gap.min(),lam.min())
 assert abs(lam@gap)<1e-8
 assert np.linalg.norm(reaction[free])<1e-7
 assert np.linalg.norm(reaction.reshape(-1,2).sum(axis=0))<1e-7
 moment=np.sum(xy[:,0]*reaction[1::2]-xy[:,1]*reaction[0::2]);assert abs(moment)<1e-7
 energy=.5*u@(K@u);boundary_work=u[fixed]@reaction[fixed]
 assert abs(2*energy-boundary_work)<1e-8
 all_bottom=boundary_nodes[(xy[boundary_nodes,0]>=.2-1e-8)&(xy[boundary_nodes,1]<=beam_bottom+1e-8)]
 whole_gap=xy[all_bottom,1]+u[2*all_bottom+1]-(plane_z+delta)
 assert whole_gap.min()>-1e-8 # No omitted penetration at the relieved underside near the root.
 strain=np.einsum('tij,tj->ti',B,u[dofs]);stress=strain@D.T
 sx,sz,tau=stress.T;sy=0*sx if mode=='plane_stress' else .35*(sx+sz)
 vm=np.sqrt(.5*((sx-sz)**2+(sz-sy)**2+(sy-sx)**2)+3*tau*tau)
 eig1=.5*(strain[:,0]+strain[:,1])+np.sqrt((.5*(strain[:,0]-strain[:,1]))**2+(.5*strain[:,2])**2)
 eig2=.5*(strain[:,0]+strain[:,1])-np.sqrt((.5*(strain[:,0]-strain[:,1]))**2+(.5*strain[:,2])**2)
 contact_u=xy[candidates[a],0]
 centroid=xy[m['tri']].mean(axis=1)
 away=(centroid[:,1]<3.0)&(np.linalg.norm(centroid-shoe_center,axis=1)>.25)
 peak_point=centroid[np.argmax(vm)]
 return {'h_mm':m['h'],'mode':mode,'penetration_after_first_touch_mm':delta,
         'force_per_retainer_N':float(lam.sum()),'active_contact_nodes':len(a),
         'active_contact_u_interval_mm':[float(contact_u.min()),float(contact_u.max())],
         'maximum_vm_MPa':float(vm.max()),'maximum_abs_principal_strain':float(max(abs(eig1).max(),abs(eig2).max())),
         'peak_vm_centroid_u_z_mm':peak_point.tolist(),'maximum_vm_away_clamp_and_contact_MPa':float(vm[away].max()),
         'minimum_gap_entire_lower_boundary_mm':float(whole_gap.min()),
         'minimum_gap_mm':float(gap.min()),'minimum_contact_multiplier_N':float(lam.min()),
         'free_residual_N':float(np.linalg.norm(reaction[free])),'force_balance_N':float(np.linalg.norm(reaction.reshape(-1,2).sum(axis=0))),
         'moment_balance_Nmm':float(abs(moment)),'complementarity_Nmm':float(abs(lam@gap)),
         'active_set_iterations':iteration+1,'nodes':len(xy),'triangles':len(m['tri']),
         'polygon_area_error_from_CAD_mm2':float(m['polygon_area']-model['CAD_face_area_mm2'])},u.reshape(-1,2),vm
validation={'affine_patch':patch_test(),'slender_beam_reference':beam_test()}
rows=[];fields={}
for h in [.08,.04,.02,.01]:
 m=mesh(h)
 for mode in ['plane_stress','plane_strain']:
  for delta in [.05,.10,.15]:
   row,u,vm=contact_solve(m,delta,mode);rows.append(row)
   if h==.01:
    key=mode+'_'+str(delta);fields[key+'_xy']=m['xy'];fields[key+'_tri']=m['tri'];fields[key+'_u']=u;fields[key+'_vm']=vm
 print(json.dumps({'mesh_h_mm':h,'completed_cases':len(rows)}),flush=True)
convergence=[]
for mode in ['plane_stress','plane_strain']:
 for delta in [.05,.10,.15]:
  matching=[r for r in rows if r['mode']==mode and r['penetration_after_first_touch_mm']==delta]
  a,b=matching[-2:];convergence.append({'mode':mode,'delta_mm':delta,
    'last_force_relative_change':abs(b['force_per_retainer_N']/a['force_per_retainer_N']-1),
    'last_peak_stress_relative_change':abs(b['maximum_vm_MPa']/a['maximum_vm_MPa']-1)})
  convergence[-1]['last_away_clamp_stress_relative_change']=abs(b['maximum_vm_away_clamp_and_contact_MPa']/a['maximum_vm_away_clamp_and_contact_MPa']-1)
report={'status':'LOCAL_CONTACT_MODEL_SOLVED_NOT_PRINTED_STRENGTH_QUALIFICATION','design_ready':False,
        'validation':validation,'reference_E_MPa':1500.,'poisson_ratio_assumed':.35,
        'rows':rows,'convergence':convergence,'linear_E_scaling_scenarios_MPa':[500,1000,1500],
        'limits':['2D local isotropic small-strain elasticity with rigid clamp at root z3.1',
                  'Rigid PCB horizontal plane; unilateral frictionless nodal contact, no PCB flexure',
                  'No FDM anisotropy, thermal relaxation, creep, fatigue or whole lid compliance',
                  'Stress and force not compared to an approved design allowable; no failure load claimed',
                  'Force/stress scale linearly with E at prescribed displacement; E scenarios are not new solves'],
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),ROOT/'scripts/linear_elasticity_2d.py',SOURCE,
             ROOT/'docs/datasheets/prusament-petg-v1p1.pdf']}}
np.savez_compressed(OUT/'contact-fields.npz',**fields)
(OUT/'contact-fem-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'finest_rows':[r for r in rows if r['h_mm']==.01],'convergence':convergence},indent=2))
