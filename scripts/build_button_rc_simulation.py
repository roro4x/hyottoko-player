"""Passive RC corner envelope and a small explicit ngspice cross-check deck."""
from pathlib import Path
import hashlib,itertools,json,math

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/button-rc';OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
parts=json.loads((ROOT/'hardware/alps-rc-study/schematic/connectivity.json').read_text())
for i in range(5):
 assert next(p for p in parts if p['reference']=='R'+str(32+i))['value']=='330 1%'
 assert next(p for p in parts if p['reference']=='R'+str(19+i))['value']=='10k 1%'
 assert next(p for p in parts if p['reference']=='C'+str(13+i))['value']=='10n 50V X7R'
def calc(v,rp,rs,c,ron,inj):
 high=v+inj*rp;series=rs+ron
 low=(v/rp+inj)/(1/rp+1/series)
 tau=c/(1/rp+1/series)
 press=-tau*math.log((v*.25-low)/(high-low))
 release=-rp*c*math.log((high-v*.75)/(high-low))
 return {'VDD':v,'Rp':rp,'Rs':rs,'C':c,'Ron':ron,'Iinj':inj,'high_V':high,'low_V':low,
         'peak_mA':high/series*1000,'resistor_peak_mW':high**2/series**2*rs*1000,
         'press_to_VIL_us':press*1e6,'release_to_VIH_us':release*1e6,
         'steady_contact_uA':low/series*1e6}
corners=[calc(*p) for p in itertools.product([3.,3.6],[10000*.9799,10000*1.0201],
 [330*.9799,330*1.0201],[7e-9,12.65e-9],[.01,.5],[-1e-6,1e-6])]
assert len(corners)==64 and all(p['peak_mA']<12 and p['steady_contact_uA']>10 for p in corners)
assert all(p['press_to_VIL_us']<10 and p['release_to_VIH_us']<200 for p in corners)
selected=[corners[i] for i in [0,7,8,15,32,39,56,63]]+[calc(3.3,10000,330,10e-9,.5,0)]
deck=['Passive ALPS button RC: no contact arc, mechanical or GPIO clamp model',
      '.options reltol=1e-6 abstol=1e-12 vntol=1e-8',
      'Vctrl ctrl 0 PULSE(0 1 100u 10n 10n 300u 1)',
      '.tran 100n 900u 0 100n']
vectors=[]
for i,p in enumerate(selected):
 deck += [f'Vdd{i} rail{i} 0 {p["VDD"]}',f'Rp{i} rail{i} gpio{i} {p["Rp"]}',
          f'Rs{i} gpio{i} contact{i} {p["Rs"]}',f'C{i} gpio{i} 0 {p["C"]}',
          f'Iinj{i} 0 gpio{i} {p["Iinj"]}',f'S{i} contact{i} 0 ctrl 0 SW{i}',
          f'.model SW{i} SW(Ron={p["Ron"]} Roff=1e12 Vt=0.5 Vh=0)']
 vectors.extend([f'v(gpio{i})',f'v(contact{i})'])
deck.append('.end');(OUT/'button-rc.cir').write_text('\n'.join(deck)+'\n')
report={'design_ready':False,'scope':'Passive first-order model only; not real switch or complete MCU model',
        'corners':corners,'simulated_cases':selected,'vectors':vectors,
        'envelope':{'maximum_contact_peak_mA':max(p['peak_mA'] for p in corners),
                    'maximum_resistor_peak_mW':max(p['resistor_peak_mW'] for p in corners),
                    'maximum_low_V':max(p['low_V'] for p in corners),
                    'minimum_steady_contact_uA':min(p['steady_contact_uA'] for p in corners),
                    'maximum_press_to_VIL_us':max(p['press_to_VIL_us'] for p in corners),
                    'maximum_release_to_VIH_us':max(p['release_to_VIH_us'] for p in corners)},
        'assumptions':['Supply3.0..3.6V and resistor+/-2.01% sensitivity scenario',
                       'C7..12.65nF is an effective capacitance scenario, not a qualified Murata minimum',
                       'GPIO current+/-1uA is a stress scenario, versus50nA at3.3V25C in module datasheet',
                       '0.25/0.75 supply thresholds specified at3.3V25C; application to other corners is a scenario',
                       'Contact Ron0.01..0.5ohm is ideal resistance, not a dynamic switch characterization',
                       'No capacitance/ESL trace parasitics, debounce, arc, contact-force dependence or EMC proof'],
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),
             ROOT/'hardware/alps-rc-study/schematic/connectivity.json',
             ROOT/'docs/datasheets/yageo-rc0402fr-07330rl-2026.pdf',ROOT/'docs/datasheets/esp32-mini-1.pdf']}}
(OUT/'model-input.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['envelope'],indent=2))
