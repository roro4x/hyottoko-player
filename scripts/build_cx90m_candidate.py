"""Catalog-derived Hirose mechanical coupon, never a production footprint."""
from pathlib import Path
import json,hashlib,math,sys,subprocess
import pcbnew as k
from pcb_stackup import apply_stackup,PROFILE
from sexp import loads,dumps,child
from copy import deepcopy
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/hirose-study';OUT.mkdir(parents=True,exist_ok=True)
if len(sys.argv)==1:
 for args in [('0.5',),('0.2',),('0.15',),('0.2','1.0')]:
  subprocess.run([sys.executable,str(Path(__file__).resolve()),*args],cwd=str(ROOT),check=True)
 sys.exit(0)
edge=float(sys.argv[1]);assert edge in [.5,.2,.15]
shell_width=float(sys.argv[2]) if len(sys.argv)>2 else 1.1;assert shell_width in [1.,1.1]
variant='edge-'+sys.argv[1]+('-shell-1.0' if shell_width==1. else '')
folder=OUT/variant;folder.mkdir(exist_ok=True)
lib=OUT/'libraries/HyottokoUSB.pretty';lib.mkdir(parents=True,exist_ok=True)
def xy(x,y):return k.VECTOR2I(k.FromMM(x),k.FromMM(y))
def layer_set(*seq):
 s=k.LSET()
 for layer in seq:s.AddLayer(layer)
 return s
b=k.BOARD();b.SetCopperLayerCount(4);fp=k.FOOTPRINT(b);fp.SetReference('J1');fp.SetValue('CX90M-16P CATALOG COUPON');name='CX90M_16P_'+('CATALOG' if shell_width==1.1 else 'SHELL100')+'_DRAFT';fp.SetFPID(k.LIB_ID('HyottokoUSB',name));b.Add(fp)
fp.Reference().SetVisible(False);fp.Value().SetVisible(False)
nets={}
def net(name):
 if name not in nets:nets[name]=k.NETINFO_ITEM(b,name,len(nets)+1);b.Add(nets[name])
 return nets[name]
ids=['MID1','A1','B12','A4','B9','A5','B8','A6','B7','B6','A7','B5','A8','B4','A9','B1','A12','MID2']
for i,no in enumerate(ids):
 p=k.PAD(fp);p.SetNumber(no);p.SetAttribute(k.PAD_ATTRIB_SMD);p.SetShape(k.PAD_SHAPE_RECT);p.SetLayerSet(layer_set(k.F_Cu,k.F_Mask,k.F_Paste));p.SetSize(xy(.30,.90));p.SetPosition(xy(-4.25+.5*i,-3.85));p.SetNet(net('CONTACT_'+no));fp.Add(p)
for x in [-5.4,5.4]:
 for y,w,h,dh in [(-3.23,1.,2.55,2.05),(0.,shell_width,2.4,1.8)]:
  p=k.PAD(fp);p.SetNumber('SH');p.SetAttribute(k.PAD_ATTRIB_PTH);p.SetShape(k.PAD_SHAPE_OVAL);layers=k.LSET.AllCuMask();layers.AddLayer(k.F_Mask);layers.AddLayer(k.B_Mask);p.SetLayerSet(layers);p.SetSize(xy(w,h));p.SetDrillShape(k.PAD_DRILL_SHAPE_OBLONG);p.SetDrillSize(xy(.5,dh));p.SetPosition(xy(x,y));p.SetNet(net('GND'));fp.Add(p)
# Positions are the catalog's top-view X/Y datums. No pin-net design is implied.
(folder/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "HyottokoUSB")(type "KiCad")(uri "${KIPRJMOD}/../libraries/HyottokoUSB.pretty")(options "")(descr "Diagnostic candidates only")))\n')
fp.SetPosition(xy(20,20))
def seg(a,c):
 t=k.PCB_SHAPE(b);t.SetLayer(k.Edge_Cuts);t.SetShape(k.SHAPE_T_SEGMENT);t.SetWidth(k.FromMM(.05));t.SetStart(xy(*a));t.SetEnd(xy(*c));b.Add(t)
def arc(a,m,c):
 t=k.PCB_SHAPE(b);t.SetLayer(k.Edge_Cuts);t.SetShape(k.SHAPE_T_ARC);t.SetWidth(k.FromMM(.05));t.SetArcGeometry(xy(*a),xy(*m),xy(*c));b.Add(t)
# Own R0.5 router contour. Catalog's R0.25/R0.55 refer to slot/land ends,
# not a certified internal router radius; nominal body collision is unverified.
for a,c in [((12,14),(28,14)),((28,14),(28,23)),((28,23),(24.675,23)),((24.675,23),(24.675,17.4)),((24.175,16.9),(15.825,16.9)),((15.325,17.4),(15.325,23)),((15.325,23),(12,23)),((12,23),(12,14))]:seg(a,c)
g=.5/math.sqrt(2);arc((24.675,17.4),(24.175+g,17.4-g),(24.175,16.9));arc((15.825,16.9),(15.825-g,17.4-g),(15.325,17.4))
project=json.loads((ROOT/'hardware/stackup-study/stackup-coupon.kicad_pro').read_text())
project['board']['design_settings']['rules']['min_copper_edge_clearance']=edge
project['board']['design_settings']['drc_exclusions']=[]
pro=folder/'cx90m-coupon.kicad_pro';pro.write_text(json.dumps(project,indent=2)+'\n')
path=folder/'cx90m-coupon.kicad_pcb';k.SaveBoard(str(path),b)
raw=loads(path.read_text());library_fp=deepcopy(child(raw,'footprint'));library_fp[1]=name
library_fp.remove(child(library_fp,'at'));library_fp.insert(2,deepcopy(child(raw,'version')))
(lib/(name+'.kicad_mod')).write_text(dumps(library_fp)+'\n')
assert k.FootprintLoad(str(lib),name) is not None
apply_stackup(path,k)
# A single native reload verifies physical objects, not contact mapping or fit.
c=k.LoadBoard(str(path));f=next(iter(c.GetFootprints()));assert len(list(f.Pads()))==22
assert sum(p.GetAttribute()==k.PAD_ATTRIB_PTH for p in f.Pads())==4
sources=[Path(__file__),ROOT/'scripts/pcb_stackup.py',PROFILE,ROOT/'hardware/stackup-study/stackup-coupon.kicad_pro',ROOT/'docs/datasheets/hirose-cx-catalog-chipdip.pdf']
report={'status':'CATALOG_DERIVED_MECHANICAL_COUPON','design_ready':False,'main_pcb_modified':False,
 'catalog_page_1_based':21,'source_date':'2025-02 catalog','native_pads':22,'signal_and_midplate_lands':18,'plated_slots':4,
 'configured_copper_edge_clearance_mm':edge,'lower_shell_land_width_mm':shell_width,'lower_shell_land_matches_catalog':shell_width==1.1,'lower_shell_minimum_nominal_annular_ring_mm':(shell_width-.5)/2,'coupon_outline_internal_radius_mm':.5,'outline_radius_is_manufacturer_specification':False,
 'row_pad_size_mm':[.3,.9],'row_y_mm':-3.85,'notch_back_y_mm':-3.1,'notch_width_mm':9.35,
 'nominal_row_pad_to_flat_cut_mm':.3,'nominal_lower_shell_land_to_side_cut_mm':5.4-shell_width/2-9.35/2,
 'pin_electrical_mapping_qualified':False,'paste_stencil_qualified':False,'step_body_collision_verified':False,
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
 'pcb_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'project_sha256':hashlib.sha256(pro.read_bytes()).hexdigest()}
(folder/'geometry.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'edge_mm':edge,'pads':22,'profile':'diagnostic only'}))
