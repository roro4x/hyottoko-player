"""Check four USB mechanical coupons and retain all DRC findings."""
from pathlib import Path
import json,hashlib,collections
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/hirose-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def mm(v):return k.ToMM(v)
main=ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb';manifest=ROOT/'hardware/layout-study/artifact-manifest.json'
assert sha(main)==json.loads(manifest.read_text())['files'][str(main.relative_to(ROOT))]
rows=[];sources=[Path(__file__),ROOT/'scripts/build_cx90m_candidate.py',main,manifest,ROOT/'docs/research/sources/cx90m-usb/selection.json']
expected_errors={'edge-0.5':22,'edge-0.2':2,'edge-0.15':0,'edge-0.2-shell-1.0':0}
for name,nerr in expected_errors.items():
 folder=OUT/name;pcb=folder/'cx90m-coupon.kicad_pcb';pro=folder/'cx90m-coupon.kicad_pro';g=folder/'geometry.json';d=folder/'drc.json'
 meta=json.loads(g.read_text());project=json.loads(pro.read_text());drc=json.loads(d.read_text())
 assert sha(pcb)==meta['pcb_sha256'] and sha(pro)==meta['project_sha256']
 assert d.stat().st_mtime>=pcb.stat().st_mtime
 for p,h in meta['source_sha256'].items():assert sha(ROOT/p)==h,p
 assert not project['board']['design_settings']['drc_exclusions']
 edge=project['board']['design_settings']['rules']['min_copper_edge_clearance'];assert edge==meta['configured_copper_edge_clearance_mm']
 b=k.LoadBoard(str(pcb));f=next(iter(b.GetFootprints()));pads=list(f.Pads());assert len(pads)==22
 signal=[p for p in pads if p.GetNumber()!='SH'];shell=[p for p in pads if p.GetNumber()=='SH'];assert len(signal)==18 and len(shell)==4
 assert all(p.GetAttribute()==k.PAD_ATTRIB_SMD and abs(mm(p.GetSize().x)-.3)<1e-8 and abs(mm(p.GetSize().y)-.9)<1e-8 for p in signal)
 assert all(p.GetDrillShape()==k.PAD_DRILL_SHAPE_OBLONG and abs(mm(p.GetDrillSize().x)-.5)<1e-8 for p in shell)
 lower=[p for p in shell if abs(mm(p.GetPosition().y)-20)<1e-6];assert len(lower)==2
 p=max(lower,key=lambda p:p.GetPosition().x);bb=p.GetBoundingBox();gap=mm(bb.GetLeft())-24.675
 assert abs(gap-meta['nominal_lower_shell_land_to_side_cut_mm'])<1e-6
 errors=[v for v in drc['violations'] if v['severity']=='error'];assert len(errors)==nerr,(name,errors)
 assert all(v['type']=='copper_edge_clearance' for v in errors)
 assert not [v for v in drc['violations'] if v['severity']=='warning']
 assert len(drc['unconnected_items'])==3
 rows.append({'variant':name,'configured_edge_rule_mm':edge,'native_drc_errors':len(errors),'warnings':0,'unconnected_shell_items':3,'lower_shell_land_width_mm':mm(p.GetSize().x),'nominal_lower_shell_edge_gap_mm':gap,'nominal_minimum_lower_shell_annular_ring_mm':(mm(p.GetSize().x)-mm(p.GetDrillSize().x))/2,'catalog_land_width_preserved':meta['lower_shell_land_matches_catalog'],
 'lower_shell_positive_x_pad':{'center_mm':[mm(p.GetPosition().x),mm(p.GetPosition().y)],'size_mm':[mm(p.GetSize().x),mm(p.GetSize().y)],'drill_mm':[mm(p.GetDrillSize().x),mm(p.GetDrillSize().y)]}})
 sources.extend([pcb,pro,g,d,folder/'fp-lib-table']);sources.extend(ROOT/p for p in meta['source_sha256'])
r={'status':'COMPARATIVE_NOMINAL_GEOMETRY_SCREEN','design_ready':False,'main_pcb_modified':False,'main_pcb_sha256':sha(main),
 'scope':'Native catalog-derived pad/slot/edge geometry and DRC comparison. Not body STEP fit, manufacturer-approved custom lands, stencil, 4.9mm enclosure or process acceptance.',
 'variants':rows,'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(sources))}}
(OUT/'comparison.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'status':r['status'],'variants':[(x['variant'],x['native_drc_errors']) for x in rows],'main_pcb_modified':False},indent=2))
