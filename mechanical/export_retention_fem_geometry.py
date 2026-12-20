"""Validate isolated local FEM domains against the saved assembly solids."""
from pathlib import Path
import hashlib,json
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/retention-analysis';OUT.mkdir(exist_ok=True)
REPORT=ROOT/'mechanical/right-hook-study/right-hook-check.json'
CAD=ROOT/'mechanical/right-hook-study/right-hook-study.FCStd'
PDF=ROOT/'docs/datasheets/prusament-petg-v1p1.pdf'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
r=json.loads(REPORT.read_text());assert r['status']=='RIGID_HOOK_PATH_SCREEN_PASS'
for rel,h in r['source_sha256'].items():assert sha(ROOT/rel)==h,rel
doc=App.openDocument(str(CAD));lid=doc.getObject('UpperShell').Shape;base=doc.getObject('LowerShell').Shape
models=[];checks=[]
for top,name in [(3.45,'hook_transition_clamp'),(4.5,'hook_roof_clamp')]:
 poly=[[84.8,2.55],[85.,2.55],[85.,2.45],[85.2,2.25],[85.5,2.25],[85.5,2.55],[85.2,2.55],[85.2,top],[84.8,top]]
 models.append({'name':name,'kind':'hook','polygon_x_z_mm':poly,'out_of_plane_width_mm':5.2,
  'fixed_coordinate':'z','fixed_value_mm':top,'load_z_mm':2.55,'load_x_interval_mm':[85.3,85.5],
  'load_z_force_n':-1.,'stress_gauge_center_mm':[85.2,2.55],'stress_gauge_radius_mm':.1,
  'boundary_assumption':'Rigid full clamp at the named root height; surrounding roof/wall compliance omitted'})
models.append({'name':'keeper_back_clamp','kind':'keeper','polygon_x_z_mm':[[85.3,2.75],[85.6,2.75],[85.6,3.1],[85.3,3.1]],
 'out_of_plane_width_mm':5.2,'fixed_coordinate':'x','fixed_value_mm':85.6,
 'load_z_mm':2.75,'load_x_interval_mm':[85.3,85.5],'load_z_force_n':1.,
 'stress_gauge_center_mm':[85.6,2.75],'stress_gauge_radius_mm':.1,
 'boundary_assumption':'Rigid whole back edge at outer base lip; actual base-wall compliance omitted'})
for model in models:
 for row in r['hooks']:
  y=row['center_case_y_mm']-2.6
  points=[App.Vector(x,y,z) for x,z in model['polygon_x_z_mm']];points.append(points[0])
  face=Part.Face(Part.makePolygon(points));shape=face.extrude(App.Vector(0,5.2,0))
  parent=lid if model['kind']=='hook' else base
  outside=shape.cut(parent).Volume;assert outside<1e-7,(model['name'],outside)
  checks.append({'model':model['name'],'center_y_mm':row['center_case_y_mm'],'volume_outside_actual_parent_mm3':outside})
  model['area_mm2']=face.Area
data={'status':'LOCAL_DOMAINS_VERIFIED_AS_SUBSETS_OF_SAVED_CAD','design_ready':False,'strength_qualified':False,
 'units':['N','mm','MPa'],'models':models,'subset_checks':checks,'mesh_sizes_mm':[.05,.025,.0125,.00625],
 'material_scenarios':{'reference_E_MPa':1500.,'E_sweep_MPa':[500.,1000.,1500.],
 'reference_nu':.35,'nu_is_engineering_assumption':True,'constitutive_modes':['plane_stress','plane_strain'],
 'source_material':'Ordinary Prusament PETG, TDS1.1 16-02-2022; not PETG V0',
 'typical_interlayer_adhesion_MPa':18.,'typical_interlayer_spread_MPa':4.,
 'typical_is_design_allowable':False,'material_or_print_process_selected_for_bom':False},
 'load_sweep_N_per_hook':[.5,1.,2.,5.],
 'limits':['Isotropic linear local submodels; no filament roads, voids, orthotropy, creep, fatigue or contact redistribution',
           '5.2mm uniform out-of-plane strip, not3D sharing over8.8mm root or complete panel',
           'Clamp conditions are idealizations; two root heights assess sensitivity, not rigorous bounds on all stresses',
           'Load sweep is an engineering scenario, not a user-specified acceptance load',
           'Sharp corners can have mesh-dependent peak stress; no strength approval from a singular maximum'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),REPORT,CAD,PDF]},
 'material_source_url':'https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2023/10/9f8d2165-tds_prusament-petg_n_en.pdf'}
(OUT/'model-input.json').write_text(json.dumps(data,indent=2)+'\n')
print(json.dumps({'status':data['status'],'subset_checks':checks},indent=2))
