"""Import actual Rev C footprints/nets and explicit partial power routing.
Run with KiCad bundled Python. No fabrication outputs or stackup qualification.
"""
from pathlib import Path
import json,hashlib,math,re
import pcbnew as k
from sexp import loads,child,children
from pcb_stackup import apply_stackup,PROFILE
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/layout-study'
OUT.mkdir(parents=True,exist_ok=True)
NET=ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.net'
n=loads(NET.read_text());board=k.BOARD();board.SetCopperLayerCount(4)
board.GetDesignSettings().SetBoardThickness(k.FromMM(.8))
networks={};pins={}
for group in children(child(n,'nets'),'net'):
 name=child(group,'name')[1];code=int(child(group,'code')[1])
 item=k.NETINFO_ITEM(board,name,code);board.Add(item);networks[name]=item
 for node in children(group,'node'):
  pins[child(node,'ref')[1],child(node,'pin')[1]]=name
def xy(x,y):return k.VECTOR2I(k.FromMM(x),k.FromMM(y))
def bounds(fp):
 items=[g for g in fp.GraphicalItems() if g.GetLayer()==k.F_CrtYd]
 assert items,'No courtyard: '+fp.GetReference()
 boxes=[g.GetBoundingBox() for g in items]
 return [min(k.ToMM(b.GetLeft()) for b in boxes),min(k.ToMM(b.GetTop()) for b in boxes),
  max(k.ToMM(b.GetRight()) for b in boxes),max(k.ToMM(b.GetBottom()) for b in boxes)]
def rotated(b,angle):
 a=math.radians(angle);c,s=math.cos(a),math.sin(a)
 points=[(c*x-s*y,s*x+c*y) for x in [b[0],b[2]] for y in [b[1],b[3]]]
 return [min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points)]
def shifted(b,x,y):return [b[0]+x,b[1]+y,b[2]+x,b[3]+y]
def overlap(a,b,gap=0):
 return a[0]<b[2]+gap and a[2]>b[0]-gap and a[1]<b[3]+gap and a[3]>b[1]-gap
parts={};source_files=[Path(__file__),NET];omitted=[]
for c in children(child(n,'components'),'comp'):
 ref=child(c,'ref')[1];f=child(c,'footprint')
 if not f:omitted.append({'ref':ref,'reason':'No schematic footprint; battery connection unresolved'});continue
 lib,name=f[1].split(':',1)
 folder=(ROOT/'hardware/rev-c/libraries/Hyottoko.pretty' if lib=='Hyottoko' else
  Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')/(lib+'.pretty'))
 fp=k.FootprintLoad(str(folder),name);assert fp,(ref,f[1])
 fp.SetReference(ref);fp.SetValue(child(c,'value')[1]);fp.Reference().SetVisible(False);fp.Value().SetVisible(False)
 fp.SetFPID(k.LIB_ID(lib,name));board.Add(fp)
 for pad in fp.Pads():
  key=(ref,pad.GetNumber())
  if key in pins:pad.SetNet(networks[pins[key]])
 missing={pin for (r,pin) in pins if r==ref}-{p.GetNumber() for p in fp.Pads()}
 assert not missing,(ref,missing)
 pad_boxes=[p.GetBoundingBox() for p in fp.Pads() if p.IsOnLayer(k.F_Cu)]
 copper=[min(k.ToMM(b.GetLeft()) for b in pad_boxes),min(k.ToMM(b.GetTop()) for b in pad_boxes),max(k.ToMM(b.GetRight()) for b in pad_boxes),max(k.ToMM(b.GetBottom()) for b in pad_boxes)]
 parts[ref]={'fp':fp,'bounds':bounds(fp),'copper_bounds':copper,'library_id':f[1]}
 source_files.append(folder/(name+'.kicad_mod'))
assert omitted==[],omitted

# Coordinates from the full 86x54.7 card. These are a packing experiment,
# not connector datums or final positions of the Sony-inspired controls.
rf=[-9.4,-13.6,33.8,21.8]
battery=[48.,1.2,84.8,53.5]
# Card reference width11mm plus 0.2mm/side engineering reserve; actual maximum pending.
card_access=[-25.,29.275,4.725,40.675]
backside_testpads={'TP901','TP902','TP903'}
power_reserve=[18.,22.,34.,34.]
charger_reserve=[33.8,9.95,46.8,18.4]
charger_parts={'U2','C1','C2','C3','C20','J1','R3','R4','R31','R5','R1','R2'}
near_module={'C8','C9','R8','C10','R12','R13','C18','R29'}
analog_escape=[1.8,24.4,5.5,26.2]
sd_power_bridge=[18.2,34.2,20.2,35.6]
service_reserve=[6.25,24.25,17.75,26.65]
placed={};gap=.25
fixed={'U1':(12.2,13.6,0),'J1':(40.3,9.,180),'J5':(11.2,35.,90),'SW1':(41.7,22.,0),
 'J2':(43.9,41.,-90),
 'U2':(40.,15.,0),'C1':(41.7,11.5,0),
 'C2':(35.65,14.,180),'C20':(35.65,16.5,180),'C3':(44.2,15.,0),
 'R3':(35.9,11.,180),'R4':(45.75,11.75,90),'R31':(35.45,18.7,180),
 'R5':(45.46,18.2,0),'R6':(23.2,33.2,0),'R30':(35.4,22.6,90),
 'C8':(3.3,10.4,180),'C9':(3.3,12.45,180),
 'C10':(3.3,16.5,180),'R8':(3.3,19.,0),'R9':(13.4,22.6,0),'J3':(7.,25.,0),'R25':(21.,44.,0),
 'R12':(21.5,16.8,0),'R13':(21.5,14.4,0),
 'C12':(6.5,43.2,180),'C11':(10.8,43.2,0),
 'R14':(15.1,43.2,0),'R15':(15.1,45.4,0),'R16':(6.5,45.4,0),'R17':(10.8,45.4,0),'R18':(3.,43.1,0),
 'Q1':(25.75,36.,0),'C18':(3.3,14.25,180),'R28':(3.3,23.6,0),'R29':(3.3,21.4,180),
 'R26':(25.5,38.9,0),'R27':(21.,42.,0),'R1':(42.19,18.4,0),'R2':(38.72,18.515,0),'R10':(22.,35.,0),'R11':(3.,28.,0),
 'Q2':(21.5,39.,0),'R19':(3.,45.35,0),'R20':(42.,45.,0),'R21':(45.5,45.,0),'R22':(45.5,47.,0),'R23':(45.5,49.,0),
 'TP901':(34.5,30.7,0),'TP902':(34.,38.7,0),'TP903':(38.5,44.2,0),
 'C13':(24.5,41.5,90),'C14':(26.5,41.5,90),'C15':(18.,44.,90),'C17':(28.5,43.,90),'D1':(28.,45.5,0),'R24':(24.5,44.5,0),'C16':(45.5,51.,0),
 'U3':(26.,28.,90),'L1':(26.,23.95,0),
 'C4':(22.5,27.7,90),'C19':(20.,27.7,90),
 'C6':(29.5,27.7,90),'C7':(32.,27.7,90),
 'C5':(26.,31.8,90),'R7':(22.5,31.,0),
 'U901':(39.,28.5,0),'U902':(43.5,34.,90),'U903':(38.5,40.5,0),'U904':(33.95,41.,90),
 'D901':(34.2,35.75,0),'J902':(45.05,28.5,90),
 'C901':(30.1,35.,180),'C902':(42.5,28.5,90),'C903':(43.5,37.2,180),
 'C904':(38.5,37.4,180),'C905':(33.95,44.2,180),
 'R901':(35.05,28.5,0),'R902':(45.05,26.45,0),'R903':(35.8,31.9,90),
 'R904':(39.5,31.6,0),'R905':(38.,34.12,90),'R906':(40.,34.12,90),
 'R907':(35.05,25.5,0),'R908':(30.,40.,0),'R909':(38.5,45.,180)}
power_parts={'U3','L1','C4','C19','C6','C7','C5','R7','R6','C901','D901','R901','R907'}
fixed.update({f'SW{i}':(5.6+(i-3)*8.5,49.5,0) for i in range(3,8)})
def allowed(ref,b,angle=0):
 # Most antenna substrate overhangs the notch; a 0.3mm rear FR4 strip remains.
 # Carrier decouplers are explicit exceptions to the broad XY reservation.
 if ref!='U1' and (b[0]<1.2 or b[1]<1.2 or b[2]>47.3 or b[3]>53.5):return False
 # Check copper itself at the right edge; courtyard margin varies by part.
 cb=rotated(parts[ref]['copper_bounds'],angle);fb=rotated(parts[ref]['bounds'],angle)
 if b[0]-fb[0]+cb[2]>46.8+1e-6:return False
 if ref not in {'U1'}|near_module and overlap(b,rf):return False
 # Carrier decouplers may sit beside the module behind the antenna feed.
 # They still cannot intersect the actual all-layer antenna footprint area.
 if ref in near_module and overlap(b,[5.6,1.4,18.8,6.8]):return False
 # Bare B.Cu lands do not occupy the front component height reserves.
 # RF, battery, outline and native copper rules still apply.
 if ref in backside_testpads:
  if overlap(b,battery):return False
  return not any(overlap(b,q['bbox_mm'],gap) for other,q in placed.items() if other in backside_testpads)
 if ref not in power_parts and overlap(b,power_reserve):return False
 if ref not in charger_parts and overlap(b,charger_reserve):return False
 if overlap(b,battery):return False
 if overlap(b,sd_power_bridge):return False
 if overlap(b,analog_escape):return False
 if ref!='J3' and overlap(b,service_reserve):return False
 if ref!='J5' and ref not in backside_testpads and overlap(b,card_access):return False
 # Bare backside test lands have no fitted height. Courtyards on opposite
 # surfaces may overlap in XY; native copper/holes still require DRC.
 return not any(overlap(b,q['bbox_mm'],gap) for other,q in placed.items()
  if (ref in backside_testpads)==(other in backside_testpads))
def place(ref,x,y,angle):
 b=shifted(rotated(parts[ref]['bounds'],angle),x,y)
 assert allowed(ref,b,angle),(ref,b)
 fp=parts[ref]['fp'];fp.SetOrientationDegrees(-angle);fp.SetPosition(xy(x,y))
 # KiCad uses opposite positive angle to the math rotation used above.
 actual=bounds(fp);assert max(abs(a-v) for a,v in zip(actual,b))<1e-5,(ref,actual,b)
 placed[ref]={'origin_mm':[x,y],'angle_math_deg':angle,'bbox_mm':actual,'library_id':parts[ref]['library_id']}
for ref,pose in fixed.items():place(ref,*pose)
def target(ref):
 if int(re.search(r'\d+',ref).group())>=900:return (39,35)
 if ref in ['U2','C1','C2','C3','C20','R1','R2','R3','R4','R5','R31']:return (36,12)
 if ref in ['U3','L1','C4','C5','C6','C7','C19','R6','R7','R30']:return (28,26)
 if ref in ['C8','C9','C10','C18','R8','R9','R10','R11','Q1','Q2','J3']:return (17,25)
 return (21,38)
pending=sorted((r for r in parts if r not in placed),
 key=lambda r:-(parts[r]['bounds'][2]-parts[r]['bounds'][0])*(parts[r]['bounds'][3]-parts[r]['bounds'][1]))
for ref in pending:
 tx,ty=target(ref);candidates=[]
 # Use the coarse grid first; a finer grid may recover narrow free pockets.
 for step in [.5,.25]:
  for angle in [0,90]:
   b=rotated(parts[ref]['bounds'],angle)
   for ix in range(round(1.5/step),round(47/step)+1):
    x=ix*step
    for iy in range(round(1.5/step),round(53/step)+1):
     y=iy*step;box=shifted(b,x,y)
     if allowed(ref,box,angle):candidates.append((abs(x-tx)+abs(y-ty),y,x,angle))
  if candidates:break
 assert candidates,'No room for '+ref
 _,y,x,angle=min(candidates);place(ref,x,y,angle)

# Bare VBUS/GND/CE probe lands on B.Cu keep the insertion corridor free on top.
for ref in backside_testpads:
 fp=parts[ref]['fp'];fp.Flip(fp.GetPosition(),False)
 placed[ref]['side']='B.Cu'

# Keep accessible card contacts clear of exposed top copper during insertion.
# Ends 0.25mm before the nearest J5 terminal land; not an all-layer RF zone.
access_zone=k.ZONE(board);access_zone.SetLayer(k.F_Cu);access_zone.SetIsRuleArea(True)
access_zone.SetDoNotAllowPads(True);access_zone.SetDoNotAllowTracks(True)
access_zone.SetDoNotAllowVias(True);access_zone.SetDoNotAllowZoneFills(True)
access_zone.SetDoNotAllowFootprints(False)
access_outline=access_zone.Outline();access_outline.NewOutline()
for x,y in [(1.2,29.275),(4.725,29.275),(4.725,40.675),(1.2,40.675)]:
 access_outline.Append(k.FromMM(x),k.FromMM(y))
board.Add(access_zone)

def line(a,b,layer):
 obj=k.PCB_SHAPE();obj.SetShape(k.SHAPE_T_SEGMENT);obj.SetStart(xy(*a));obj.SetEnd(xy(*b));obj.SetLayer(layer);obj.SetWidth(k.FromMM(.05));board.Add(obj)
# Outline has an antenna notch. USB rear milling is deliberately NOT defined;
# no Gerber export is produced from this study.
outline=[(1.2,6.5),(19.4,6.5),(19.4,1.2),(47.3,1.2),(47.3,53.5),(1.2,53.5)]
for a,b in zip(outline,outline[1:]+outline[:1]):line(a,b,k.Edge_Cuts)
for box in [battery,[0,0,86,54.7],rf]:
 x,y,X,Y=box
 for a,b in [((x,y),(X,y)),((X,y),(X,Y)),((X,Y),(x,Y)),((x,Y),(x,y))]:line(a,b,k.Dwgs_User)
label=k.PCB_TEXT(board);label.SetText('PARTIAL BOARD / NOT FOR FAB / BATTERY & USB CUTOUT OPEN')
label.SetPosition(xy(43,58));label.SetLayer(k.Dwgs_User);label.SetTextSize(xy(1,1));board.Add(label)
from pcb_power_layout import add_power_routes
power_routing=add_power_routes(board,parts,networks)
source_files += [ROOT/'scripts/pcb_power_layout.py',ROOT/'scripts/pcb_power_control.py',ROOT/'scripts/pcb_temperature_guard.py',ROOT/'scripts/pcb_module_ground.py',ROOT/'scripts/pcb_esp_service.py',ROOT/'scripts/pcb_sd_routes.py',ROOT/'scripts/pcb_ui_routes.py',ROOT/'scripts/pcb_button_next.py',ROOT/'scripts/pcb_button_play.py',ROOT/'scripts/pcb_button_volume.py',ROOT/'scripts/pcb_battery_sense.py',ROOT/'scripts/pcb_usb_cc.py',ROOT/'scripts/pcb_remaining_signals.py']
output=OUT/'hyottoko-xy-study.kicad_pcb';k.SaveBoard(str(output),board)
stackup=apply_stackup(output,k)
source_files += [ROOT/'scripts/pcb_stackup.py',PROFILE,ROOT/stackup['source_snapshot']]
# Independent native reload checks assignment survival, not routing validity.
loaded=k.LoadBoard(str(output));actual={f.GetReference():f for f in loaded.GetFootprints()}
assert set(actual)==set(parts)
checked=0
for ref,fp in actual.items():
 for pad in fp.Pads():
  key=ref,pad.GetNumber()
  if key in pins:assert pad.GetNetname()==pins[key],key;checked+=1
assert loaded.GetCopperLayerCount()==4 and abs(k.ToMM(loaded.GetDesignSettings().GetBoardThickness())-stackup['cad_stack_sum_mm'])<1e-6
source_files=list(dict.fromkeys(source_files))
report={'status':'ROUTED_COPPER_STUDY','design_ready':False,'board_routed':True,
 'scope':'Imported footprints/nets and all named-net routing candidate; native connectivity and DRC are independently checked. Not full electrical placement approval, 3D fit, RF simulation, production board or printable case.',
 'footprints':len(parts),'pad_net_objects_checked_after_native_reload':checked,
 'omitted_components':omitted,'external_target_mm':[86,54.7,4.9],
 'pcb_factory_nominal_label_mm':stackup['factory_nominal_label_mm'],
 'pcb_explicit_cad_stack_thickness_mm':stackup['cad_stack_sum_mm'],
 'copper_layers':4,'stackup_qualified':False,'stackup_profile':stackup['source_profile'],
 'stackup_status':stackup['status'],
 'component_gap_mm':gap,'component_gap_scope':'Same-side courtyards; bare backside test lands may overlap front courtyards in XY. Native copper and hole checks remain required.','antenna_expanded_xy_reservation_mm':rf,
 'rf_reservation_exceptions':['U1 itself','C8/C9 decoupling, R8/C10 EN RC and R12/R13 source resistors and C18/R29 ADC parts beside module behind feed, outside actual antenna keepout'],
 'antenna_fr4_overlap_strip_mm':.3,
 'power_block_reservation_mm':power_reserve,'charger_block_reservation_mm':charger_reserve,
 'power_routing':power_routing,
 'service_jig_reservation_xy_mm':service_reserve,
 'card_access_reservation_xy_mm':card_access,'backside_unpopulated_testpads':sorted(backside_testpads),
 'battery_reservation_xy_mm':battery,'battery_selected':False,
 'layout':placed,'outline_mm':outline,
 'gates':['Battery maximum pack, fixing and NTC not selected',
 'J2 JST ACH fitted; protected battery BT1, harness wire path and off-board NTC not placed',
 'USB rear cutout, mouth/edge datum and milling not implemented',
 'SD insertion/ejection volume, controls and printed retainers not qualified',
 'All named copper routed; native complete connectivity/DRC required after regeneration; production stackup not qualified',
 'No full component height/STEP collision proof; RF reservation is XY only',
 'Electrical grouping is heuristic; decoupling/return paths need manual placement review'],
 'source_sha256':{str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files},
 'board_sha256':hashlib.sha256(output.read_bytes()).hexdigest()}
(OUT/'packing-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','footprints','pad_net_objects_checked_after_native_reload','design_ready']},indent=2))
