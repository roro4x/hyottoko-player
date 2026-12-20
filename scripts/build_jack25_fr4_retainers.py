"""Native KiCad mechanical retainer plates derived from native CAD report."""
from pathlib import Path
import json,hashlib
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'mechanical/jack25-fr4-retention/retention-study.json'
data=json.loads(source.read_text())
OUT=ROOT/'hardware/stm32-jack25/mechanical-retainers';OUT.mkdir(exist_ok=True)
def xy(x,y):return k.VECTOR2I(k.FromMM(x),k.FromMM(y))
rows=[]
for row in data['geometry']['retainers']:
    board=k.BOARD();board.GetDesignSettings().SetBoardThickness(k.FromMM(1.0))
    length=row['x_length_mm'];width=5.
    for a,b in [((10,10),(10+length,10)),((10+length,10),(10+length,15)),
                ((10+length,15),(10,15)),((10,15),(10,10))]:
        edge=k.PCB_SHAPE(board);edge.SetLayer(k.Edge_Cuts);edge.SetShape(k.SHAPE_T_SEGMENT)
        edge.SetStart(xy(*a));edge.SetEnd(xy(*b));edge.SetWidth(k.FromMM(.05));board.Add(edge)
    fp=k.FOOTPRINT(board);fp.SetReference('MP1');fp.SetValue('FR4_1mm_'+row['name'])
    fp.Reference().SetVisible(False);fp.Value().SetVisible(False)
    fp.SetPosition(xy(10,10));board.Add(fp)
    for x,diameter in [(row['screw_x_local_mm'],1.4),(row['foot_x_local_mm'],1.0)]:
        pad=k.PAD(fp);pad.SetAttribute(k.PAD_ATTRIB_NPTH);pad.SetShape(k.PAD_SHAPE_CIRCLE)
        pad.SetNumber('');pad.SetSize(xy(diameter,diameter));pad.SetDrillSize(xy(diameter,diameter))
        pad.SetLayerSet(k.LSET.AllCuMask());pad.SetPosition(xy(10+x,12.5));fp.Add(pad)
    target=OUT/('Retainer-'+row['name']+'.kicad_pcb');k.SaveBoard(str(target),board)
    check=k.LoadBoard(str(target));pads=[p for f in check.GetFootprints() for p in f.Pads()]
    assert len(pads)==2 and all(p.GetAttribute()==k.PAD_ATTRIB_NPTH for p in pads)
    assert abs(k.ToMM(check.GetDesignSettings().GetBoardThickness())-1)<1e-8
    expected=sorted([(row['screw_x_local_mm'],1.4),(row['foot_x_local_mm'],1.0)])
    for pad,(x,diameter) in zip(sorted(pads,key=lambda p:p.GetPosition().x),expected):
        assert abs(k.ToMM(pad.GetPosition().x)-10-x)<1e-8
        assert abs(k.ToMM(pad.GetPosition().y)-12.5)<1e-8
        assert abs(k.ToMM(pad.GetDrillSize().x)-diameter)<1e-8
    rows.append(dict(variant=row['name'],quantity=2,pcb=target.name,outline_xy_mm=[length,width],
                     holes_mm=[dict(x=row['screw_x_local_mm'],y=2.5,d=1.4),dict(x=row['foot_x_local_mm'],y=2.5,d=1.0)],
                     pcb_sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
report=dict(status='NATIVE_KICAD_MECHANICAL_PLATES_REOPEN_PASS',kicad_version=k.Version(),
    plates=rows,laminate_thickness_mm=1.,electrical_board=False,approved_for_fabrication=False,
    limits=['Separate mechanical FR4 parts, not the main STM32 PCB',
            'Laminate grade, thickness/drill/profile tolerances and supplier panelization are not selected'],
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),source]})
(OUT/'native-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
