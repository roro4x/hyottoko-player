"""Scoped local linear elastic comparisons, NOT complete joint qualification.

Reuses only audited function definitions from the previous CST solver. Its
module-level code is never imported or run, preserving historical artifacts.
"""
from pathlib import Path
import ast, json, hashlib, math
import numpy as np
import scipy

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mechanical/jack25-retention-loads';OUT.mkdir(exist_ok=True)
kernel=ROOT/'scripts/analyze_retention_fem.py'
tree=ast.parse(kernel.read_text())
names={'mesh_polygon','stiffness','load_boundary','solve','patch_test','beam_test'}
nodes=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom)) or isinstance(n,ast.FunctionDef) and n.name in names]
namespace={};exec(compile(ast.Module(body=nodes,type_ignores=[]),str(kernel),'exec'),namespace)
mesh_polygon,load_boundary,solve=[namespace[n] for n in ['mesh_polygon','load_boundary','solve']]
validation=dict(affine_patch=namespace['patch_test'](),slender_beam=namespace['beam_test']())

# OEM specification says 0.3..3 kg. Treat this as kgf and round the upper
# 29.41995 N to a 30 N axial plug load. Cable-side loads are not included.
axial=30.
axis_above_pcb=1.35+.025
moment=axial*axis_above_pcb
support_spacing=6.
uplift_pair=moment/support_spacing
loadcases=[]
for share in [.5,1.]:
    for preload in [0.,2.,5.,10.]:
        loadcases.append(dict(pair_load_share=share,preload_assumption_N=preload,
            external_uplift_per_clamp_N=uplift_pair*share,
            force_per_clamp_upper_scenario_N=preload+uplift_pair*share))

# The nut lip is deliberately a one-mm-wide ideal strip, not the entire
# 3D nut pocket. Half of screw tension is assigned to it as a sensitivity
# scenario, not a proven contact distribution or rigorous lower/upper bound.
models=[
 dict(name='old_printed_nut_lip',length=1.2,height=.30,width=1.,E=1500.,nu=.35,
      mesh=[.05,.025,.0125],load_span=[0,1.2],load_scale=.5),
 dict(name='new_printed_nut_lip',length=1.2,height=.95,width=1.,E=1500.,nu=.35,
      mesh=[.05,.025,.0125],load_span=[0,1.2],load_scale=.5),
 dict(name='old_printed_bridge_net_strip',length=3.5,height=1.7,width=1.5,E=1500.,nu=.35,
      mesh=[.1,.05,.025],load_span=[3.,3.5],load_scale=1.),
 dict(name='new_fr4_bridge_net_strip',length=3.5,height=1.,width=3.6,E=18000.,nu=.17,
      mesh=[.1,.05,.025],load_span=[3.,3.5],load_scale=1.)]
rows=[]; fields={}
for model in models:
    L,H=model['length'],model['height']
    for h in model['mesh']:
        mesh=mesh_polygon([[0,0],[L,0],[L,H],[0,H]],h)
        fixed_nodes=np.where(abs(mesh['xy'][:,0])<1e-8)[0]
        fixed=np.sort(np.r_[2*fixed_nodes,2*fixed_nodes+1])
        force,_,_=load_boundary(mesh,'z',0,model['load_span'],1.)
        result=solve(mesh,model['E'],model['nu'],'plane_stress',model['width'],force,fixed)
        # Boundary-layer peaks at a perfectly fixed corner are mesh-sensitive.
        # Report both raw peaks and an area average in a fixed root region.
        centroid=mesh['xy'][mesh['tri']].mean(axis=1)
        gauge=(centroid[:,0]<=.2)&(centroid[:,1]>=H*.75)
        weights=mesh['area'][gauge]
        row=dict(name=model['name'],h_mm=h,nodes=len(mesh['xy']),elements=len(mesh['tri']),
                 load_weighted_deflection_mm_per_N=result['compliance_work_Nmm'],
                 peak_von_mises_MPa_per_N=float(result['vm'].max()),
                 root_region_mean_von_mises_MPa_per_N=float(np.average(result['vm'][gauge],weights=weights)),
                 force_balance_N=result['force_balance_N'],moment_balance_Nmm=result['moment_balance_Nmm'])
        rows.append(row)
        if h==model['mesh'][-1]:
            fields[model['name']]={k:mesh[k] for k in ['xy','tri']}
            fields[model['name']].update(u=result['u'],vm=result['vm'])
    print('Solved '+model['name'],flush=True)

convergence=[]
for m in models:
    a,b=[r for r in rows if r['name']==m['name']][-2:]
    convergence.append(dict(name=m['name'],compliance_last_relative_change=abs(b['load_weighted_deflection_mm_per_N']/a['load_weighted_deflection_mm_per_N']-1),
                            root_region_stress_last_relative_change=abs(b['root_region_mean_von_mises_MPa_per_N']/a['root_region_mean_von_mises_MPa_per_N']-1)))
    assert convergence[-1]['compliance_last_relative_change']<.04

scenarios=[]
for m in models:
    r=[r for r in rows if r['name']==m['name']][-1]
    for case in loadcases:
        load=case['force_per_clamp_upper_scenario_N']*m['load_scale']
        scenarios.append(dict(model=m['name'],**case,local_model_load_N=load,
            load_weighted_deflection_mm=r['load_weighted_deflection_mm_per_N']*load,
            root_region_mean_von_mises_MPa=r['root_region_mean_von_mises_MPa_per_N']*load,
            raw_peak_von_mises_MPa=r['peak_von_mises_MPa_per_N']*load))

source_paths=[Path(__file__),kernel,ROOT/'mechanical/build_jack25_fr4_retention.py',
              ROOT/'mechanical/jack25-fr4-retention/retention-study.json',
              ROOT/'docs/research/sources/jack25-screen-2026-10-22/sj1-253x-smt.pdf',
              ROOT/'docs/research/sources/jack25-fr4-retention-2026-10-22/isola-370hr.pdf',
              ROOT/'docs/datasheets/prusament-petg-v1p1.pdf']
report=dict(status='LOCAL_ELASTIC_COMPARISON_COMPLETE_NOT_FULL_STRENGTH_PROOF',design_ready=False,
    axial_force_basis=dict(oem_max_kgf=3.,newton_conversion=3*9.80665,rounded_scenario_N=axial,
                          axis_above_pcb_mm=axis_above_pcb,moment_Nmm=moment,
                          support_spacing_mm=support_spacing,uplift_pair_N=uplift_pair),
    models=models,validation=validation,mesh_results=rows,convergence=convergence,scaled_scenarios=scenarios,
    printed_foot_compression=dict(area_mm2=4.,height_mm=1.52,E_assumption_MPa=1500.,
        max_scenario_force_N=max(r['force_per_clamp_upper_scenario_N'] for r in loadcases),
        max_scenario_stress_MPa=max(r['force_per_clamp_upper_scenario_N'] for r in loadcases)/4.),
    material_reference=dict(PETG_E_MPa=1500.,PETG_nu_assumption=.35,FR4_E_assumption_MPa=18000.,
                           FR4_nu_assumption=.17,Isola_370HR_weak_direction_E_MPa=3178*6.894757293,
                           laminate_selected=False,allowable_stress_established=False),
    limits=['2D homogeneous strips are not a 3D nut pocket or complete bolted joint',
            'Net strip widths suppress hole geometry; notch, bearing and contact stresses are not qualified',
            'Nut lip load sharing and beam fixed roots are sensitivity assumptions, not measured or solved contacts',
            'Preload+external is a conservative additive scenario; actual load partition and torque are unknown',
            'New retainer rests on a printed shoulder; its compression preload path is not resolved in these strip models',
            'Isola properties are reference values; neither its use by a PCB factory nor incoming laminate is established',
            'No allowable PETG stress, safety factor, creep or interlayer failure model is established',
            'Deflections/stresses are linear scalings and do not prove survival when nonlinear or failure regimes are reached',
            'PCB/solder, post-to-floor joint, thin panel impact, whole case, cable bending and assembly tolerances remain open'],
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths})
(OUT/'load-report.json').write_text(json.dumps(report,indent=2)+'\n')
np.savez_compressed(OUT/'fields.npz',**{name+'__'+key:value for name,d in fields.items() for key,value in d.items()})
print(json.dumps(dict(validation='PASS',convergence=convergence),indent=2))
