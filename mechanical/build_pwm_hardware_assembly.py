"""Current full shell/PCB candidate with C5 placement propagated from the native PCB."""
from pathlib import Path
import json,hashlib
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/pwm-draft';OUT.mkdir(exist_ok=True)
SRC=ROOT/'mechanical/pcb-spring-retention';HW=ROOT/'hardware/pwm-draft';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for rel,h in json.loads((SRC/'artifact-manifest.json').read_text())['files'].items():assert sha(ROOT/rel)==h,rel
v=json.loads((HW/'variant-input.json').read_text());assert v['moved_footprints']=={'C5':{'old_xy_mm':[26.,31.8],'new_xy_mm':[26.5,31.8]}}
doc=App.openDocument(str(SRC/'pcb-spring-retention.FCStd'));V=App.Vector
c5=doc.getObject('C5Envelope');assert c5 is not None
s=c5.Shape.copy();s.translate(V(.5,0,0));c5.Shape=s;c5.Label='C5: actual PWM-draft position X26.5; inherited conservative body envelope'
pcb=doc.getObject('NativeALPSRC_PCB');old=pcb.Shape.copy();body=Part.read(str(HW/'board-native.step'))
assert body.isValid() and len(body.Solids)==1
body.translate(V(0,0,1.39468-(body.BoundBox.ZMax+.035)))
assert abs(body.BoundBox.ZMin-.63048)<1e-8
diff=old.cut(body).Volume+body.cut(old).Volume
pcb.Shape=body;pcb.Label='Native current fixed PWM PCB body; nominal stack only'
objects=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()];assert len(objects)==126
checks=[]
for o in objects:
 if o==c5:continue
 volume=c5.Shape.common(o.Shape).Volume;assert volume<1e-7,('C5 shifted',o.Name,volume)
 checks.append({'moving':'C5Envelope','fixed':o.Name,'intersection_mm3':volume})
for shell in ['LowerShell','UpperShell']:
 volume=body.common(doc.getObject(shell).Shape).Volume;assert volume<1e-7
 checks.append({'moving':'NativeALPSRC_PCB','fixed':shell,'intersection_mm3':volume})
doc.recompute();target=OUT/'pwm-draft.FCStd';doc.saveAs(str(target))
# Reopen the saved document so the evidence does not refer only to in-memory changes.
App.closeDocument(doc.Name);doc=App.openDocument(str(target));assert len([o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()])==126
assert doc.getObject('C5Envelope').Shape.isValid() and doc.getObject('NativeALPSRC_PCB').Shape.isValid()
r={'status':'PWM_NATIVE_PCB_AND_SHIFTED_C5_FIT_IN_FULL_ASSEMBLY','design_ready':False,'print_ready':False,
 'object_count':126,'case_xyz_mm':[86.,54.7,4.9],'C5_shift_x_mm':.5,'native_PCB_body_symmetric_difference_mm3':diff,
 'checks':checks,'limits':['Inherited envelopes and nominal stack; no new full tolerance, RF or FDM strength qualification',
 'PCB STEP export scope excludes via barrels/copper; via/paste and electrical checks are separate',
 'Spring geometry and module roof clearance unchanged; inherited rigid-capture limitations remain'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC/'artifact-manifest.json',HW/'variant-input.json',HW/'board-native.step']},
 'artifact_sha256':{str(target.relative_to(ROOT)):sha(target)}}
(OUT/'assembly-check.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'status':r['status'],'checks':len(checks),'body_difference_mm3':diff},indent=2))
