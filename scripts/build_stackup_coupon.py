"""Copy a diagnostic USB coupon to four layers with an explicit stackup."""
from pathlib import Path
import json,hashlib
import pcbnew as k
from pcb_stackup import apply_stackup,PROFILE
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/stackup-study'
source=ROOT/'hardware/blocks/usb/milling-study/usb4500-r050.kicad_pcb'
target=OUT/'stackup-coupon.kicad_pcb'
b=k.LoadBoard(str(source));b.SetCopperLayerCount(4);k.SaveBoard(str(target),b)
p=apply_stackup(target,k)
report={'status':'STACKUP_COUPON_ONLY','design_ready':False,'source_profile':p['source_profile'],
 'source_sha256':{str(a.relative_to(ROOT)):hashlib.sha256(a.read_bytes()).hexdigest() for a in [Path(__file__),ROOT/'scripts/pcb_stackup.py',PROFILE,source]},
 'board_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
(OUT/'coupon-provenance.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
