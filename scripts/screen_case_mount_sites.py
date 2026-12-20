"""Read-only native KiCad screen for proposed through-board mount sites.

Distances include all pad copper and routed tracks/vias on all four layers.
Filled zones are reported separately: they need hole clearances and refilling.
No hole, keepout or mount is added to the authoritative PCB by this script.
"""
from pathlib import Path
import hashlib, json, math
import pcbnew as k

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'mechanical/mount-site-study'
OUT.mkdir(exist_ok=True)
BOARD = ROOT / 'hardware/layout-study/hyottoko-xy-study.kicad_pcb'
LAYOUT = ROOT / 'hardware/layout-study/packing-report.json'
CARD = ROOT / 'mechanical/sd-card-access-study/access-coupon-check.json'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
before = sha(BOARD)
layout = json.loads(LAYOUT.read_text())
assert before == layout['board_sha256']
b = k.LoadBoard(str(BOARD))
layers = [k.F_Cu, k.In1_Cu, k.In2_Cu, k.B_Cu]
shapes = []
owners = []  # Keep native owners alive for shape proxies.
for fp in b.GetFootprints():
    for pad in fp.Pads():
        owners.append(pad)
        for layer in layers:
            if pad.IsOnLayer(layer):
                shapes.append((pad.GetEffectiveShape(layer),
                               {'kind':'pad', 'ref':fp.GetReference(), 'pad':pad.GetNumber(),
                                'net':pad.GetNetname(), 'layer':b.GetLayerName(layer),
                                'uuid':pad.m_Uuid.AsString()}))
for track in b.GetTracks():
    owners.append(track)
    shapes.append((track.GetEffectiveShape(),
                   {'kind':'via' if isinstance(track, k.PCB_VIA) else 'track',
                    'net':track.GetNetname(), 'layer':b.GetLayerName(track.GetLayer()),
                    'uuid':track.m_Uuid.AsString()}))
zones = []
for z in b.Zones():
    for layer in layers:
        if z.IsOnLayer(layer):
            zones.append((z.GetFilledPolysList(layer), z.GetNetname(), b.GetLayerName(layer)))

# Engineering screening dimensions, not a selected screw or proven PETG boss.
HOLE_RADIUS = .75
COPPER_GAP = .25
BOSS_RADIUS = 1.5
BODY_GAP = .2
RF = [-9.4, -13.6, 33.8, 21.8]
card = json.loads(CARD.read_text())['withdrawal_sweep_bbox_xyz_mm']
CARD_XY = [card[0], card[1], card[3], card[4]]
rectangles = [(ref, item['bbox_mm']) for ref, item in layout['layout'].items()]
rectangles += [('expanded_RF_reserve', RF), ('card_withdrawal_envelope', CARD_XY)]
def rectangle_gap(x, y, r):
    return math.hypot(max(r[0]-x, 0., x-r[2]), max(r[1]-y, 0., y-r[3]))
def body_free(x, y):
    return all(rectangle_gap(x,y,r) >= BOSS_RADIUS+BODY_GAP for _,r in rectangles)
def copper_distances(x,y):
    point = k.VECTOR2I(k.FromMM(x), k.FromMM(y))
    distances = sorted([(k.ToMM(s.Distance(point)), item) for s,item in shapes], key=lambda a:a[0])
    return distances
def row(x,y):
    distances = copper_distances(x,y)
    circle = k.SHAPE_CIRCLE(k.VECTOR2I(k.FromMM(x),k.FromMM(y)), k.FromMM(HOLE_RADIUS+COPPER_GAP))
    hits = [{'net':net,'layer':layer} for poly,net,layer in zones if poly.Collide(circle,0)]
    body = sorted([(rectangle_gap(x,y,r)-BOSS_RADIUS, ref) for ref,r in rectangles])
    return {'center_kicad_xy_mm':[x,y], 'nearest_copper_edge_distance_mm':distances[0][0],
            'remaining_hole_edge_copper_gap_mm':distances[0][0]-HOLE_RADIUS,
            'copper_gap_screen_pass':distances[0][0] >= HOLE_RADIUS+COPPER_GAP,
            'body_gap_screen_pass':body[0][0] >= BODY_GAP,
            'nearest_body_or_reserved_region':{'name':body[0][1],'boss_edge_gap_mm':body[0][0]},
            'nearest_copper':[{**item,'center_to_edge_mm':d} for d,item in distances[:6]],
            'copper_items_in_proposed_drill_and_clearance':sum(d < HOLE_RADIUS+COPPER_GAP for d,_ in distances),
            'filled_zones_in_proposed_drill_and_clearance':hits}

# Stay wholly inside the rectangular lower part of the PCB. All objects,
# including bare pads and card withdrawal space, remain in the body screen.
grid = []
for ix in range(6,92):
    x=ix*.5
    for iy in range(47,104):
        y=iy*.5
        if body_free(x,y):
            distances=copper_distances(x,y)
            grid.append((distances[0][0],x,y))
ranked=sorted(grid,reverse=True)
assert ranked
# Spatially distinct sites, rather than twenty neighbouring grid cells.
distinct=[]
for gap,x,y in ranked:
    if all(math.hypot(x-a,y-c)>=4 for _,a,c in distinct):
        distinct.append((gap,x,y))
    if len(distinct)==12:break
named = [(20.5,23.5),(31.,23.5),(30.,32.),(2.8,25.8)]
# A separate plastic support needs no drilled hole. Conservatively avoid all
# backside routed copper, vias, pads and the existing under-board peg reserves.
# Bounding boxes only accelerate rejection; final proximity uses native shapes.
bottom = [(s,item) for s,item in shapes if item['layer']=='B.Cu' or item['kind']=='via']
cached=[]
for s,item in bottom:
    bb=s.BBox()
    cached.append((s,[k.ToMM(bb.GetLeft()),k.ToMM(bb.GetTop()),k.ToMM(bb.GetRight()),k.ToMM(bb.GetBottom())]))
peg_rects=[layout['layout'][ref]['bbox_mm'] for ref in ['SW1','SW3','SW4','SW5','SW6','SW7']]
support_free=[]
support_distance=BOSS_RADIUS+BODY_GAP
for ix in range(6,91):
    x=ix*.5
    for iy in range(17,104):
        y=iy*.5
        if any(rectangle_gap(x,y,r)<support_distance for r in peg_rects):continue
        point=k.VECTOR2I(k.FromMM(x),k.FromMM(y))
        if all(rectangle_gap(x,y,r)>=support_distance or
               s.Distance(point)>=k.FromMM(support_distance) for s,r in cached):
            support_free.append((x,y))
support_targets=[(4.,12.),(44.,28.),(4.,43.),(44.,44.)]
support_sites=[]
for tx,ty in support_targets:
    x,y=min(support_free,key=lambda v:math.hypot(v[0]-tx,v[1]-ty))
    d,item=min([(k.ToMM(s.Distance(k.VECTOR2I(k.FromMM(x),k.FromMM(y)))),i) for s,i in bottom],key=lambda v:v[0])
    support_sites.append({'target_mm':[tx,ty],'center_kicad_xy_mm':[x,y],
                          'nearest_bottom_copper_distance_mm':d,'nearest_bottom_copper':item,
                          'post_edge_to_bottom_copper_mm':d-BOSS_RADIUS,
                          'peg_reserve_gap_mm':min(rectangle_gap(x,y,r)-BOSS_RADIUS for r in peg_rects)})
report={'status':'NATIVE_READ_ONLY_MOUNT_SITE_SCREEN','design_ready':False,'main_pcb_modified':False,
        'selected_mounting_solution':None,
        'assumptions':{'hole_diameter_mm':2*HOLE_RADIUS,'hole_edge_copper_gap_mm':COPPER_GAP,
                       'post_diameter_mm':2*BOSS_RADIUS,'post_to_body_gap_mm':BODY_GAP,
                       'grid_pitch_mm':.5,'all_pad_copper_layers_included':True,
                       'all_tracks_and_vias_included':True,'zones_separately_reported':True},
        'native_counts':{'footprints':len(list(b.GetFootprints())), 'tracks_and_vias':len(list(b.GetTracks())),
                         'pad_layer_and_route_shapes':len(shapes),'filled_zone_layers':len(zones)},
        'body_and_reserve_free_grid_sites':len(grid),
        'sites_passing_routed_copper_screen':sum(d>=HOLE_RADIUS+COPPER_GAP for d,_,_ in grid),
        'body_free_grid_sites':[{'xy_mm':[x,y],'nearest_copper_distance_mm':d} for d,x,y in ranked],
        'distinct_best_sites':[row(x,y) for _,x,y in distinct],
        'previously_considered_sites':[row(x,y) for x,y in named],
        'holeless_bottom_support_screen':{'body_free_grid_sites':len(support_free),'sites':support_sites,
            'plastic_supports_are_not_retention':True,'rf_performance_qualified':False,
            'criteria':'Avoid all backside routed copper, pads, through vias and under-board component courtyard reserves by 0.2mm; filled internal zones may lie above the support'},
        'limits':['XY screen only; no fastener dimensions, head recess, thread strength or FDM tolerances qualified',
                  'Filled copper zones are not silently ignored: every proposed hole requires zone refilling and native DRC',
                  'No holes or keepouts added; trace reroutes, return paths and full electrical DRC not performed',
                  'Courtyards and conservative RF/card reserves are scenarios, not complete manufacturer body models',
                  'Metal must remain outside expanded RF reserve; RF performance is not established by this screen'],
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),BOARD,LAYOUT,CARD]}}
assert sha(BOARD)==before
(OUT/'mount-sites.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({key:report[key] for key in ['status','native_counts','body_and_reserve_free_grid_sites','sites_passing_routed_copper_screen','holeless_bottom_support_screen']},indent=2))
