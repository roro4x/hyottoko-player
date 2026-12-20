"""Derive a conservative rail-load scenario from native passives, ESP supply reserve and SD power."""
from pathlib import Path
import csv,json,hashlib
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/combined-load-study';OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for directory in ['hardware/pwm-draft','simulation/pwm-operating-study']:
    for rel,h in json.loads((ROOT/directory/'artifact-manifest.json').read_text())['files'].items():assert sha(ROOT/rel)==h,rel
net=ROOT/'hardware/pwm-draft/hyottoko-player-draft.net';tree=loads(net.read_text())
pins={(child(p,'ref')[1],child(p,'pin')[1]):child(n,'name')[1] for n in children(child(tree,'nets'),'net') for p in children(n,'node')}
bom=ROOT/'hardware/pwm-draft/bom-draft.csv';parts={r['Reference']:r for r in csv.DictReader(bom.open())}
pullups=sorted({ref for (ref,pin),name in pins.items() if ref.startswith('R') and name=='+3V3'})
assert len(pullups)==15
assert all(parts[ref]['Value']=='10k 1%' for ref in pullups)
assert parts['R24']['Value']=='2.2k 1%'
assert {pins['R24',str(p)] for p in [1,2]}=={'LED_STATUS','LED_ANODE'}
passive=sum(3.6/(10000*.99) for ref in pullups)+3.6/(2200*.99)
assert passive<.01
audio=ROOT/'firmware/bluetooth/main/audio_source.c';assert 'SDSPI_HOST_DEFAULT();host.max_freq_khz=10000' in audio.read_text()
source=ROOT/'simulation/pwm-operating-study/low-input.cir';s=source.read_text()
assert 'V_LOAD LOAD_COMMAND 0 PWL(0 0.2 500u 0.2 501u 0.5 700u 0.5 701u 0.2)' in s
rows=[]
for vin in [3.,3.5]:
    name='vin'+str(vin).replace('.','p')
    deck=OUT/(name+'.cir')
    deck.write_text(s.replace('V_BAT BAT 0 2.75','V_BAT BAT 0 '+str(vin)).replace('501u 0.5 700u 0.5','501u 0.63 700u 0.63'))
    rows.append({'name':name,'vin_v_scenario':vin,'source_R_ohm_scenario':.25,'load_low_a_scenario':.2,
        'load_high_a_scenario':.63,'tight_settings':False,'deck':str(deck.relative_to(ROOT))})
r={'design_ready':False,'cases':rows,'native_mode':'U3.7=U3.5=VSYS; fixed frequency',
   'load_budget':{'ESP32_source_capacity_reserve_a':.5,'SD_power_envelope_w_scenario':.36,'SD_min_rail_v':3.,
       'SD_current_envelope_a_scenario':.12,'other_3V3_reserve_a_scenario':.01,
       'native_direct_pullup_refs':pullups,'passive_upper_bound_at3p6V_1percent_minR_a':passive,
       'LED_assumption':'Zero LED forward voltage and GPIO output 3.6V; conservative R24 steady-current bound',
       'total_high_load_a_scenario':.63},
   'scope':['0.63A is a rail capacity scenario, not predicted actual continuous ESP32 playback consumption',
       'SD0.36W/3.0V=0.12A is a conservative SPI scenario; card-specific transients and compliance unqualified',
       '15 pullups and LED static bounds are included; GPIO dynamic loading and unknown external loads unqualified',
       '0.2A startup load inherited as abstract total sink; not EN-aware ESP32/SD startup model',
       'Isolated unchanged typical TI macro-model; no full BQ24074, PCM, battery discharge, efficiency or thermal/RF qualification',
       'No battery cutoff or firmware thresholds changed; 3.5V source does not establish a selected operating limit'],
   'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),net,bom,audio,source]},
   'artifact_sha256':{c['deck']:sha(ROOT/c['deck']) for c in rows}}
(OUT/'native-input.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'budget':r['load_budget'],'cases':rows},indent=2))
