"""Reuse the frozen integrated verifier, then audit the precise functional delta."""
from pathlib import Path
import json,hashlib
import pcbnew as k
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/pwm-draft'
source=ROOT/'scripts/check_integrated_kicad_draft.py'
code=source.read_text().replace("OUT=ROOT/'hardware/integrated-draft'","OUT=ROOT/'hardware/pwm-draft'")
code=code.replace("'consolidation-check.json'","'variant-input.json'").replace('==1208','==1209').replace("'tracks_vias':1208","'tracks_vias':1209")
assert code!=source.read_text();exec(compile(code,str(__file__),'exec'))
def netmap(path):
 t=loads(path.read_text());return {(child(p,'ref')[1],child(p,'pin')[1]):child(n,'name')[1] for n in children(child(t,'nets'),'net') for p in children(n,'node')}
old=netmap(ROOT/'hardware/integrated-draft/hyottoko-player-draft.net');new=netmap(OUT/'hyottoko-player-draft.net')
assert set(old)==set(new);delta={str(p):[old[p],new[p]] for p in old if old[p]!=new[p]}
assert delta=={"('U3', '7')":['GND','VSYS']},delta
b=k.LoadBoard(str(OUT/'hyottoko-player-draft.kicad_pcb'));b.BuildConnectivity();fps={f.GetReference():f for f in b.GetFootprints()}
assert next(p for p in fps['U3'].Pads() if p.GetNumber()=='7').GetNetname()=='VSYS'
assert next(p for p in fps['U3'].Pads() if p.GetNumber()=='9').GetNetname()=='GND'
assert [k.ToMM(fps['C5'].GetPosition().x),k.ToMM(fps['C5'].GetPosition().y)]==[26.5,31.8]
meta=json.loads((OUT/'variant-input.json').read_text());ids={t.m_Uuid.AsString() for t in b.GetTracks()}
assert not (set(meta['removed_tracks']+meta['removed_orphan_ground_vias'])&ids)
assert set(x['uuid'] for x in meta['new_tracks'])|{meta['new_via']['uuid']}<=ids
r=json.loads((OUT/'native-check.json').read_text());r['status']='FIXED_PWM_NATIVE_GRAPH_AND_SCHEMATIC_PARITY_PASS'
r['only_electrical_net_change']=delta;r['C5_xy_mm']=[26.5,31.8];r['forced_PWM_native_connection']=True
r['source_sha256'][str(source.relative_to(ROOT))]=hashlib.sha256(source.read_bytes()).hexdigest()
(OUT/'native-check.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'status':r['status'],'net_delta':delta},indent=2))
paste_source=ROOT/'scripts/check_via_paste_clearance.py'
paste_code=paste_source.read_text().replace('hardware/layout-study/hyottoko-xy-study.kicad_pcb','hardware/pwm-draft/hyottoko-player-draft.kicad_pcb').replace('hardware/layout-study/via-paste-check.json','hardware/pwm-draft/via-paste-check.json')
exec(compile(paste_code,str(__file__),'exec'))
pr=json.loads((OUT/'via-paste-check.json').read_text());pr['source_sha256'][str(paste_source.relative_to(ROOT))]=hashlib.sha256(paste_source.read_bytes()).hexdigest()
(OUT/'via-paste-check.json').write_text(json.dumps(pr,indent=2)+'\n')
