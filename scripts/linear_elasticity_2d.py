"""Reusable CST linear elasticity kernel, extracted without running prior studies.
Units N/mm/MPa. Constitutive and boundary assumptions belong to each caller.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from matplotlib.path import Path as PolygonPath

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
