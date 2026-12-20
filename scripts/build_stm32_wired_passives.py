"""Create a candidate-parts revision of the frozen integrated circuit."""
from pathlib import Path
import copy,csv,hashlib,json,shutil
from sexp import loads,dumps,children,child

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/stm32-jack25/system'
OUT=BASE.with_name('system-passives')
SOURCE=ROOT/'docs/research/sources/stm32-wired-passives-2026-10-22/selection.json'

def main():
    OUT.mkdir(exist_ok=True)
    for p in BASE.glob('*.kicad_sch'):shutil.copy2(p,OUT/p.name)
    for name in ['hyottoko-stm32-wired.kicad_pro','fp-lib-table','sym-lib-table','assembly-supplement.csv']:
        shutil.copy2(BASE/name,OUT/name)
    shutil.copytree(BASE/'libraries',OUT/'libraries',dirs_exist_ok=True)
    selected=json.loads(SOURCE.read_text())['parts']
    assignment={ref:p for p in selected for ref in p['references']}
    assert len(assignment)==26
    # Propagate existing exact-MPN document evidence only when one URL agrees.
    evidence=list(csv.DictReader((BASE/'component-evidence.csv').open()))
    by_mpn={}
    for r in evidence:
        if r['MPN'] and r['Datasheet'].startswith(('http://','https://')):
            by_mpn.setdefault(r['MPN'],set()).add(r['Datasheet'])
    resistor_doc='https://static.chipdip.ru/lib/663/DOC012663139.pdf'
    resistor_catalog=json.loads((ROOT/'docs/research/sources/chipdip-resistors.json').read_text())
    resistor_mpns={p['mpn'] for p in resistor_catalog['offers']}
    # The RC_L series passport covers 33 ohms / 0603 as well; this assigns a
    # document, not an independently checked retail offer for these parts.
    resistor_mpns.add('RC0603FR-0733RL')
    extra_documents={'LPS3015-152MRC':'https://www.coilcraft.com/getmedia/5d262731-85ef-4348-8ab4-1044b4fc3cb8/lps3015.pdf'}
    changes=[];seen=set()
    for path in OUT.glob('*.kicad_sch'):
        sch=loads(path.read_text())
        title=child(sch,'title_block')
        if title is not None and child(title,'rev') is not None:
            child(title,'rev')[1]='STM32-parts-02'
        for sym in children(sch,'symbol'):
            ps={p[1]:p for p in children(sym,'property')};ref=ps['Reference'][2]
            before={key:p[2] for key,p in ps.items()}
            if ref in assignment:
                p=assignment[ref];assert ps['Footprint'][2]==p['footprint'],ref
                ps['MPN'][2]=p['mpn'];ps['Datasheet'][2]=p['datasheet_url']
                q=p.get('qualification',p.get('status','Exact prototype candidate'))
                ps['Qualification'][2]=q+'; offer evidence '+p['offer_checked']+'; not physically qualified'
                # Preserve functional suffixes; make displayed ratings agree.
                if ref in ['C201','C202']:ps['Value'][2]='4.7u 25V X7R'
                elif ref in ['C210','C211']:ps['Value'][2]=ps['Value'][2].replace('10V','16V')
                elif ref.startswith('C2') and ps['Value'][2].startswith('100n'):ps['Value'][2]='100n 16V X7R'
                elif ref=='C104':ps['Value'][2]='4.7u 10V X5R / bulk'
                seen.add(ref)
            mpn=ps.get('MPN',[None,None,''])[2]
            if not ps['Datasheet'][2].startswith(('http://','https://')):
                if mpn in resistor_mpns:ps['Datasheet'][2]=resistor_doc
                elif mpn in extra_documents:ps['Datasheet'][2]=extra_documents[mpn]
                elif mpn in by_mpn and len(by_mpn[mpn])==1:ps['Datasheet'][2]=next(iter(by_mpn[mpn]))
            after={key:p[2] for key,p in ps.items()}
            if after!=before:changes.append(dict(ref=ref,before=before,after=after))
        path.write_text(dumps(sch)+'\n')
    assert seen==set(assignment)
    modifications={r['ref']:r['after'] for r in changes}
    rows=list(csv.DictReader((BASE/'bom-draft.csv').open()))
    for r in rows:
        if r['Reference'] in modifications:
            fields=modifications[r['Reference']]
            for field in ['Value','MPN','Footprint','Qualification']:r[field]=fields[field]
    with (OUT/'bom-draft.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    composition=json.loads((BASE/'composition.json').read_text())
    composition['status']='INTEGRATED_CIRCUIT_WITH_EXACT_PASSIVE_CANDIDATES'
    composition['parent']=str(BASE.relative_to(ROOT))
    (OUT/'composition.json').write_text(json.dumps(composition,indent=2)+'\n')
    report=dict(status='CANDIDATE_PART_FIELDS_APPLIED',missing_MPN_positions_assigned=len(seen),
                footprint_changes=0,changes=changes,design_ready=False,
                source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in [Path(__file__),SOURCE,BASE/'bom-draft.csv']})
    (OUT/'part-revision.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(assigned=len(seen),changed_symbols=len(changes),footprint_changes=0)))

if __name__=='__main__':main()
