"""Local linear isotropic CST FEM, numerical checks and tolerance scenarios.

Units N/mm/MPa. These local idealizations DO NOT qualify FDM strength.
"""
from pathlib import Path
import hashlib,json,math
from collections import Counter
import numpy as np
import scipy
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from matplotlib.path import Path as PolygonPath

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/retention-analysis'
SOURCE=OUT/'model-input.json';data=json.loads(SOURCE.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name,h in data['source_sha256'].items():assert sha(ROOT/name)==h,name

def mesh_polygon(polygon,h):
    poly=np.asarray(polygon,float);lo=poly.min(axis=0);hi=poly.max(axis=0)
    nx,nz=np.rint((hi-lo)/h).astype(int)
    assert np.max(abs(lo+[nx*h,nz*h]-hi))<1e-8
    points=np.array([[lo[0]+i*h,lo[1]+j*h] for j in range(nz+1) for i in range(nx+1)])
    tris=[]
    for j in range(nz):
        for i in range(nx):
            a=j*(nx+1)+i;b=a+1;c=a+nx+1;d=c+1
            tris.extend([[a,b,c],[d,c,b]]) # Negative-slope diagonal matches bevel.
    tris=np.array(tris,int);path=PolygonPath(poly)
    inside=lambda p:path.contains_points(p,radius=1e-8)
    tris=tris[inside(points[tris].mean(axis=1))]
    assert inside(points[tris].reshape(-1,2)).all()
    for a,b in [(0,1),(1,2),(2,0)]:assert inside((points[tris[:,a]]+points[tris[:,b]])/2).all()
    used=np.unique(tris);remap=np.full(len(points),-1,int);remap[used]=np.arange(len(used))
    points=points[used];tris=remap[tris]
    p=points[tris];a=p[:,1]-p[:,0];b=p[:,2]-p[:,0]
    area=(a[:,0]*b[:,1]-a[:,1]*b[:,0])/2
    exact=abs(np.dot(poly[:,0],np.roll(poly[:,1],-1))-np.dot(poly[:,1],np.roll(poly[:,0],-1)))/2
    assert np.min(area)>0 and abs(area.sum()-exact)<1e-8,(area.sum(),exact)
    edges=np.sort(np.vstack([tris[:,[0,1]],tris[:,[1,2]],tris[:,[2,0]]]),axis=1)
    unique,count=np.unique(edges,axis=0,return_counts=True);boundary=unique[count==1]
    assert np.max(count)==2
    return {'xy':points,'tri':tris,'area':area,'boundary':boundary,'h':h,'area_exact':exact}

def stiffness(mesh,E,nu,mode,width):
    xy=mesh['xy'];tri=mesh['tri'];p=xy[tri];twice=2*mesh['area']
    gx=np.stack([p[:,1,1]-p[:,2,1],p[:,2,1]-p[:,0,1],p[:,0,1]-p[:,1,1]],axis=1)/twice[:,None]
    gz=np.stack([p[:,2,0]-p[:,1,0],p[:,0,0]-p[:,2,0],p[:,1,0]-p[:,0,0]],axis=1)/twice[:,None]
    B=np.zeros((len(tri),3,6));B[:,0,0::2]=gx;B[:,1,1::2]=gz;B[:,2,0::2]=gz;B[:,2,1::2]=gx
    if mode=='plane_stress':D=E/(1-nu*nu)*np.array([[1,nu,0],[nu,1,0],[0,0,(1-nu)/2]])
    else:D=E/((1+nu)*(1-2*nu))*np.array([[1-nu,nu,0],[nu,1-nu,0],[0,0,(1-2*nu)/2]])
    ke=np.einsum('tki,kl,tlj->tij',B,D,B)*(width*mesh['area'])[:,None,None]
    dofs=np.stack([2*tri,2*tri+1],axis=-1).reshape(-1,6)
    K=coo_matrix((ke.ravel(),(np.repeat(dofs,6,axis=1).ravel(),np.tile(dofs,(1,6)).ravel())),shape=(2*len(xy),2*len(xy))).tocsr()
    return K,B,D,dofs

def load_boundary(mesh,coordinate,value,span,total):
    xy=mesh['xy'];edges=mesh['boundary'];axis=0 if coordinate=='x' else 1;other=1-axis
    p=xy[edges];selected=(abs(p[:,:,axis]-value)<1e-8).all(axis=1)&(p[:,:,other].min(axis=1)>=span[0]-1e-8)&(p[:,:,other].max(axis=1)<=span[1]+1e-8)
    edges=edges[selected];lengths=np.linalg.norm(xy[edges[:,1]]-xy[edges[:,0]],axis=1)
    length=lengths.sum();assert abs(length-(span[1]-span[0]))<1e-8
    f=np.zeros(2*len(xy))
    for edge,l in zip(edges,lengths):f[2*edge+1]+=total*l/(2*length)
    assert abs(f.sum()-total)<1e-10
    return f,edges,float(length)

def solve(mesh,E,nu,mode,width,f,fixed,values=None):
    K,B,D,dofs=stiffness(mesh,E,nu,mode,width)
    fixed=np.asarray(fixed,int);free=np.setdiff1d(np.arange(K.shape[0]),fixed)
    u=np.zeros(K.shape[0]);u[fixed]=0 if values is None else values
    u[free]=spsolve(K[free][:,free],f[free]-K[free][:,fixed]@u[fixed])
    residual=K@u-f
    assert np.isfinite(u).all()
    assert np.linalg.norm(residual[free])<1e-7*max(1,np.linalg.norm(f))
    strain=np.einsum('tij,tj->ti',B,u[dofs]);stress=strain@D.T
    sx,sz,tau=stress.T;sy=np.zeros_like(sx) if mode=='plane_stress' else nu*(sx+sz)
    vm=np.sqrt(.5*((sx-sz)**2+(sz-sy)**2+(sy-sx)**2)+3*tau*tau)
    reaction=np.zeros_like(f);reaction[fixed]=residual[fixed]
    total=(f+reaction).reshape(-1,2);balance=np.linalg.norm(total.sum(axis=0))
    center=mesh['xy']-mesh['xy'].mean(axis=0)
    moment=abs(np.sum(center[:,0]*total[:,1]-center[:,1]*total[:,0]))
    assert balance<1e-7 and moment<1e-7,(balance,moment)
    energy=.5*u@(K@u);work=u@f
    if values is None:assert abs(2*energy-work)<1e-8*max(1,abs(work))
    return {'u':u.reshape(-1,2),'stress':stress,'vm':vm,'residual_free':float(np.linalg.norm(residual[free])),
            'force_balance_N':float(balance),'moment_balance_Nmm':float(moment),'energy_Nmm':float(energy),
            'compliance_work_Nmm':float(work),'K':K,'B':B,'dofs':dofs}

def patch_test():
    m=mesh_polygon([[0,0],[1,0],[1,1],[0,1]],.125);xy=m['xy'];nu=.35;E=1500.
    exact=np.column_stack([.001*xy[:,0],-nu*.001*xy[:,1]]).ravel()
    boundary=np.unique(m['boundary']);fixed=np.sort(np.concatenate([2*boundary,2*boundary+1]))
    result=solve(m,E,nu,'plane_stress',1.,np.zeros(2*len(xy)),fixed,exact[fixed])
    error=np.max(abs(result['u'].ravel()-exact));assert error<1e-12,error
    expected=np.array([1.5,0.,0.]);stress_error=np.max(abs(result['stress']-expected))
    assert stress_error<1e-8
    rigid=np.column_stack([-xy[:,1],xy[:,0]]).ravel()
    rigid_error=np.max(abs(np.einsum('tij,tj->ti',result['B'],rigid[result['dofs']])))
    assert rigid_error<1e-12
    return {'affine_displacement_max_error_mm':float(error),'uniform_stress_max_error_MPa':float(stress_error),'rigid_rotation_strain_error':float(rigid_error)}

def beam_test():
    rows=[];E=1500.;nu=.35;width=5.2;L=10.;height=1.
    expected=L**3/(3*E*(width*height**3/12))+L/((5/6)*(E/(2*(1+nu)))*width*height)
    for h in [.1,.05,.025]:
        m=mesh_polygon([[0,0],[L,0],[L,height],[0,height]],h)
        f,_,_=load_boundary(m,'x',L,[0,height],-1.)
        fixed_nodes=np.where(abs(m['xy'][:,0])<1e-8)[0];fixed=np.sort(np.concatenate([2*fixed_nodes,2*fixed_nodes+1]))
        result=solve(m,E,nu,'plane_stress',width,f,fixed)
        displacement=result['compliance_work_Nmm'];rows.append({'h_mm':h,'load_weighted_deflection_mm':displacement})
    error=abs(rows[-1]['load_weighted_deflection_mm']/expected-1)
    assert error<.03,(rows,expected)
    return {'timoshenko_reference_mm':expected,'mesh_results':rows,'finest_relative_error':error,
            'reference_scope':'Slender beam check only; hook stub is solved with continuum elements, not this beam formula'}

validation_patch=patch_test();validation_beam=beam_test()
rows=[];fields={}
for model in data['models']:
    for h in data['mesh_sizes_mm']:
        mesh=mesh_polygon(model['polygon_x_z_mm'],h)
        assert abs(mesh['area'].sum()-model['area_mm2'])<1e-8
        axis=0 if model['fixed_coordinate']=='x' else 1
        fixed_nodes=np.where(abs(mesh['xy'][:,axis]-model['fixed_value_mm'])<1e-8)[0]
        fixed=np.sort(np.concatenate([2*fixed_nodes,2*fixed_nodes+1]))
        f,loaded,length=load_boundary(mesh,'z',model['load_z_mm'],model['load_x_interval_mm'],model['load_z_force_n'])
        for mode in data['material_scenarios']['constitutive_modes']:
            result=solve(mesh,1500.,.35,mode,model['out_of_plane_width_mm'],f,fixed)
            centroid=mesh['xy'][mesh['tri']].mean(axis=1)
            gauge=np.linalg.norm(centroid-np.array(model['stress_gauge_center_mm']),axis=1)<=model['stress_gauge_radius_mm']
            weights=mesh['area'][gauge];assert weights.sum()>0
            peak=int(result['vm'].argmax())
            rows.append({'model':model['name'],'mode':mode,'h_mm':h,'nodes':len(mesh['xy']),'elements':len(mesh['tri']),
                'area_mm2':float(mesh['area'].sum()),'out_of_plane_width_mm':model['out_of_plane_width_mm'],
                'applied_force_N':model['load_z_force_n'],'contact_pressure_magnitude_MPa':1/(length*model['out_of_plane_width_mm']),
                'load_weighted_deflection_mm_per_N':result['compliance_work_Nmm'],
                'max_displacement_mm_per_N':float(np.linalg.norm(result['u'],axis=1).max()),
                'peak_von_mises_MPa_per_N':float(result['vm'][peak]),'peak_centroid_x_z_mm':centroid[peak].tolist(),
                'peak_layer_normal_tension_MPa_per_N':float(max(0,result['stress'][:,1].max())),
                'gauge_radius_mm':model['stress_gauge_radius_mm'],
                'area_mean_gauge_von_mises_MPa_per_N':float(np.average(result['vm'][gauge],weights=weights)),
                'force_balance_N':result['force_balance_N'],'moment_balance_Nmm':result['moment_balance_Nmm'],
                'free_residual_N':result['residual_free'],'strain_energy_Nmm':result['energy_Nmm']})
            if h==data['mesh_sizes_mm'][-1] and mode=='plane_stress':
                fields[model['name']]={'xy':mesh['xy'],'tri':mesh['tri'],'u':result['u'],'vm':result['vm'],'stress':result['stress'],'fixed_nodes':fixed_nodes,'loaded_edges':loaded}
    print('Solved '+model['name'],flush=True)

convergence=[]
for model in data['models']:
    for mode in data['material_scenarios']['constitutive_modes']:
        subset=[x for x in rows if x['model']==model['name'] and x['mode']==mode]
        a,b=subset[-2:]
        convergence.append({'model':model['name'],'mode':mode,
            'last_compliance_relative_change':abs(b['load_weighted_deflection_mm_per_N']/a['load_weighted_deflection_mm_per_N']-1),
            'last_peak_stress_relative_change':abs(b['peak_von_mises_MPa_per_N']/a['peak_von_mises_MPa_per_N']-1),
            'last_gauge_stress_relative_change':abs(b['area_mean_gauge_von_mises_MPa_per_N']/a['area_mean_gauge_von_mises_MPa_per_N']-1)})

geometry=json.loads((ROOT/'mechanical/right-hook-study/right-hook-check.json').read_text())
tolerances=[]
for e in [0.,.025,.05,.1,.2]:
    gap=geometry['nominal_root_keeper_radial_gap_mm']-2*e
    capture=geometry['nominal_horizontal_capture_overlap_mm']-2*e
    tolerances.append({'independent_boundary_position_scenario_mm':e,'root_keeper_min_gap_mm':gap,
        'toe_wall_min_gap_mm':geometry['nominal_toe_to_original_base_wall_gap_mm']-2*e,
        'minimum_capture_overlap_mm':capture,'minimum_toe_vertical_thickness_mm':.3-2*e,
        'minimum_keeper_vertical_thickness_mm':.35-2*e,'strict_positive_fit_and_capture':gap>1e-9 and capture>1e-9})

for name,field in fields.items():np.savez_compressed(OUT/(name+'-field.npz'),**field)
report={'status':'LOCAL_CST_LINEAR_ELASTIC_ANALYSIS','design_ready':False,'strength_qualified':False,
    'solver':'SciPy sparse direct solve; constant-strain triangles','scipy_version':scipy.__version__,'numpy_version':np.__version__,
    'reference_E_MPa':1500.,'nu_assumption':.35,'patch_test':validation_patch,'slender_beam_benchmark':validation_beam,
    'results':rows,'mesh_refinement':convergence,'boundary_error_scenarios':tolerances,
    'load_sweep_N_per_hook':data['load_sweep_N_per_hook'],'E_sweep_MPa':data['material_scenarios']['E_sweep_MPa'],
    'linear_scaling':'Stress scales with force; displacement scales with force/E for each fixed nu and constitutive mode. No nonlinear validity implied.',
    'limits':data['limits']+['No design allowable or acceptance load established; raw mesh peak or gauge stress cannot qualify the printed part',
                            'Boundary-error scenarios are assumptions, not capability or probability of any printer'],
    'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SOURCE,ROOT/'simulation/requirements-mechanics.txt',ROOT/'mechanical/right-hook-study/right-hook-check.json']}}
(OUT/'fem-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'cases':len(rows),'mesh_refinement':convergence,'patch_test':report['patch_test'],'beam_error':report['slender_beam_benchmark']['finest_relative_error']},indent=2),flush=True)
