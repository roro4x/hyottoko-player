"""Measure real native layer export and attach connector to top copper datum."""
import FreeCAD as App,Part,json,hashlib
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/stackup-study'
profile_path=OUT/'stackup.json';profile=json.loads(profile_path.read_text())
native_path=OUT/'native-layered.step';s=Part.read(str(native_path))
assert s.isValid()
def bbox(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
core=max(s.Solids,key=lambda x:x.Volume)
cu=.035;mask=profile['cad_uniform_mask_proxy_mm'];expected_body=profile['copper_and_dielectric_sum_mm']-2*cu
top_copper=expected_body+cu
groups=Counter((round(x.BoundBox.ZMin,6),round(x.BoundBox.ZMax,6)) for x in s.Solids)
print('NATIVE_LAYER_STACK',json.dumps({'bbox':bbox(s),'core_bbox':bbox(core),'expected_core_mm':expected_body,'expected_top_copper_z_mm':top_copper,'z_groups':str(groups)}),flush=True)
assert abs(core.BoundBox.ZLength-expected_body)<1e-6
# KiCad 10.0.7 getLayerZPlacement() uses a fixed 0.015mm offset for mask
# surfaces; it does not use the declared mask thickness. Keep this limitation
# visible and use the source proxy separately for the envelope budget.
engine_mask=.015
assert abs(s.BoundBox.ZMin-(-cu-engine_mask))<1e-6
assert abs(s.BoundBox.ZMax-(top_copper+engine_mask))<1e-6
assert abs(s.BoundBox.ZLength-(profile['copper_and_dielectric_sum_mm']+2*engine_mask))<1e-6
assert groups[(round(expected_body,6),round(top_copper,6))]>=12
step=ROOT/'mechanical/components/usb4500-reference/USB4500-03-0-A_REVA.step'
connector=Part.read(str(step))
# Actual KiCad STEP coordinates: y toward mating face is negative. Rotation
# Rx(+90deg) maps raw Y to Z, raw Z to -Y without reflection or scaling.
m=App.Matrix();m.A11=1;m.A12=0;m.A13=0;m.A14=-.5
m.A21=0;m.A22=0;m.A23=-1;m.A24=-7.25
m.A31=0;m.A32=1;m.A33=0;m.A34=top_copper
connector.transformShape(m)
hit=connector.common(core)
assert hit.Volume<1e-7
assembly=Part.makeCompound([s,connector]);bounds=bbox(assembly)
export=OUT/'connector-layered-assembly.step';assembly.exportStep(str(export))
reloaded=Part.read(str(export));assert reloaded.isValid()
assert abs(reloaded.BoundBox.ZLength-assembly.BoundBox.ZLength)<1e-6
proxy_envelope=max(connector.BoundBox.ZMax,top_copper+mask)-min(connector.BoundBox.ZMin,-cu-mask)
report={'status':'NOMINAL_COPPER_DATUM_PASS_MASK_EXPORT_LIMIT','design_ready':False,'source_profile':profile['source_profile'],
 'core_bbox_native_mm':bbox(core),'board_full_bbox_native_mm':bbox(s),
 'top_copper_z_native_mm':top_copper,'uniform_mask_proxy_mm':mask,
 'export_mask_offset_mm':engine_mask,'declared_mask_parity_proven':False,
 'export_mask_behavior_source':'https://gitlab.com/kicad/code/kicad/-/blob/10.0.7/pcbnew/exporters/step/step_pcb_model.cpp#L1472',
 'native_z_groups':[{'z_min_mm':a,'z_max_mm':b,'solids':n} for (a,b),n in sorted(groups.items())],
 'connector_core_intersection_mm3':hit.Volume,'connector_to_top_copper_solder_allowance_mm':0,
 'connector_rotation':[[1,0,0],[0,0,-1],[0,1,0]],'connector_translation_mm':[-.5,-7.25,top_copper],
 'assembly_bbox_native_mm':bounds,'assembly_vertical_envelope_mm':assembly.BoundBox.ZLength,
 'assembly_envelope_with_source_mask_proxy_mm':proxy_envelope,
 'case_height_mm':4.9,'assumed_printed_panels_mm_each':.4,
 'nominal_total_gap_before_mounting_and_tolerances_mm':4.9-.8-proxy_envelope,
 'limits':['Nominal coupon stackup and nominal connector only, not complete player PCB',
 'Mask is uniform proxy and source gives typical values, no maximum qualified; native mask export is fixed 0.015mm surface offset',
 'No solder stand-off or board/component/enclosure placement tolerances in this assembly',
 'Native coordinates retained; original previous diagnostic used another local coordinate system',
 'Mechanical attachment only, no STEP pin identity mapping or PCB electrical completion'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),profile_path,native_path,step]},
 'assembly_step_sha256':hashlib.sha256(export.read_bytes()).hexdigest()}
(OUT/'native-datum-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','top_copper_z_native_mm','assembly_vertical_envelope_mm','nominal_total_gap_before_mounting_and_tolerances_mm']}),flush=True)
