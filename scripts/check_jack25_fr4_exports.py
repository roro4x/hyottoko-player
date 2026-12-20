"""Check exported mechanical profile/drills against native source dimensions."""
from pathlib import Path
import json,re,hashlib
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/stm32-jack25/mechanical-retainers'
source=BASE/'native-check.json';native=json.loads(source.read_text());results=[]
for plate in native['plates']:
    name=plate['variant'];stem='Retainer-'+name;folder=BASE/'fabrication'/name
    gerber=(folder/(stem+'-Edge_Cuts.gm1')).read_text()
    assert '%FSLAX46Y46*%' in gerber and '%MOMM*%' in gerber
    points=re.findall(r'X(-?\d+)Y(-?\d+)D0([12])\*',gerber)
    segments=[];start=None
    for x,y,d in points:
        p=(int(x)/1e6,int(y)/1e6)
        if d=='1':segments.append((start,p))
        start=p
    assert len(segments)==4
    degree=Counter(p for s in segments for p in s);assert set(degree.values())=={2}
    xs=[p[0] for p in degree];ys=[p[1] for p in degree]
    assert abs(max(xs)-min(xs)-plate['outline_xy_mm'][0])<1e-7
    assert abs(max(ys)-min(ys)-plate['outline_xy_mm'][1])<1e-7
    drills=(folder/(stem+'-NPTH.drl')).read_text();assert 'METRIC' in drills
    tools={int(t):float(d) for t,d in re.findall(r'^T(\d+)C([\d.]+)$',drills,re.M)}
    tool=None;holes=[]
    for line in drills.splitlines():
        if re.fullmatch(r'T\d+',line):tool=int(line[1:])
        m=re.fullmatch(r'X(-?[\d.]+)Y(-?[\d.]+)',line)
        if m:holes.append((float(m[1])-10.,-float(m[2])-10.,tools[tool]))
    expected=sorted((h['x'],h['y'],h['d']) for h in plate['holes_mm'])
    actual=sorted(holes);assert len(actual)==2
    assert all(abs(a-b)<1e-7 for aa,bb in zip(actual,expected) for a,b in zip(aa,bb))
    assert not re.search(r'^X', (folder/(stem+'-PTH.drl')).read_text(),re.M)
    for suffix in ['F_Cu.gtl','B_Cu.gbl']:
        assert not re.search(r'D0[13]\*',(folder/(stem+'-'+suffix)).read_text())
    drc=json.loads((BASE/(name+'-drc.json')).read_text())
    assert not drc['violations'] and not drc['unconnected_items']
    results.append(dict(variant=name,closed_profile=True,holes_match=True,copper_empty=True,drc_violations=0))
report=dict(status='MECHANICAL_GERBER_EXCELLON_PARITY_PASS',variants=results,
    approved_for_fabrication=False,
    scope='Two local FR4 plates; excludes supplier capability, tolerances and all main player electronics',
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),source]})
(BASE/'export-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
