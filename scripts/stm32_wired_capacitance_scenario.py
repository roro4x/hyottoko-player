"""Explicit derating assumptions for subsequent transient sensitivity models.

Typical individual graphs do not establish simultaneous guaranteed limits.
"""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/research/sources/stm32-wired-passives-2026-10-22'

if __name__=='__main__':
    rows=[]
    for refs,mpn,nominal,bias,dc,ac in [
        (['C104'],'GRM188R61A475KE15D',4.7,3.465,.55,.70),
        (['C201'],'GRM21BR71E475KA73L',4.7,3.465,.60,.60),
        (['C202'],'GRM21BR71E475KA73L',4.7,1.84,.80,.60),
        (['C209','C212'],'GRM21BR71A106KE51L',10,1.84,.95,.60),
        (['C210','C211'],'GRM21BR71C225KA12L',2.2,2.0,.95,.90),
        (['C107'],'GRM188R71C105KA12D',1,3.465,.70,.80),
        (['C110','C109','C101','C102','C103','C105','C106','C108',
          'C203','C204','C205','C206','C207','C208','C213'],
         'GRM188R71C104KA01D',.1,3.465,.95,.80),
    ]:
        # Initial/temperature correspond to nominal ratings. The DC, AC and
        # aging factors are engineering assumptions inspired by typical graphs.
        effective=nominal*.90*.85*dc*ac*.90
        for ref in refs:
            rows.append(dict(reference=ref,MPN=mpn,nominal_uF=nominal,
                             absolute_bias_scenario_V=bias,initial_factor=.9,
                             temperature_factor=.85,DC_factor=dc,
                             small_AC_factor=ac,aging_factor=.9,
                             effective_scenario_uF=effective))
    assert len(rows)==23 and len({r['reference'] for r in rows})==23
    # LDO local capacitor comparison only, not a model of PCB parasitics or
    # proof that the assumed capacitance applies to every manufactured part.
    local=[dict(reference=r['reference'],scenario_above_0_47uF=r['effective_scenario_uF']>=.47)
           for r in rows if r['reference'] in ['C201','C202']]
    assert all(r['scenario_above_0_47uF'] for r in local)
    report=dict(status='CAPACITANCE_SENSITIVITY_INPUTS',guaranteed_bounds=False,
                source='Selected exact-MPN typical curves and explicitly assumed independent factors',
                rows=rows,ldo_local_comparison=local,
                limits=['Product of factors is not a joint manufacturer guarantee',
                        'No ESR/ESL, layout, charge-pump ripple, settling or transient simulation',
                        'REF 10uF and charge-pump 2.2uF are TI nominal recommendations, not newly invented effective minima',
                        'C104, C107 and decoupling scenarios do not prove MCU supply or ADC performance'])
    (OUT/'capacitance-scenario.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps([r for r in rows if r['reference'] in ['C104','C201','C202','C209','C210','C107']],indent=2))
