"""Audit archived paired estimates; all inputs are local frozen records."""
import argparse, csv, json, sys
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from landing_repro import records,metrics
from extension.inference import paired

def main():
    out=ROOT/'statistics';out.mkdir(exist_ok=True)
    runs=records.archived_trials(); plans=records.checked_rosters()
    scores=metrics.recompute()
    metrics.check_expected(scores)
    full={}; c=Counter(r['expected_score']['failure'] or 'complete' for r in runs)
    assert c==dict(complete=601,F2=378,F5=143,F3=22)
    assert len(set(x['base'] for x in runs))==118 and len(runs)==1144
    full['taxonomy']=dict(c);full['decisions']={};full['inference']={};full['exposure']={}
    contrast_rows=[]
    for k,plan in plans.items():
        dec=records.decision(k); full['decisions'][k]=dict(status=dec['status'],gates=dec.get('gates',dec.get('g',dec.get('G'))))
        for stratum,opts in scores[k].get('panels',{}).items():
            for label,record in opts.items():
                contrast_rows.append(dict(protocol=k,stratum=stratum,contrast=label,**{n:record[n] for n in ('n','bases','gross_gain','gross_loss','same_success','same_failure','positive_identities','negative_identities','tied_identities','mean')}))
        if k=='R91':
            pi=dec['nominal_inference']
            for key,arm in [('H_CA','H_minus_C'),('H_CV','H_minus_V')]:
                val=scores[k]['panels']['NOMINAL'][arm]['identity_values']
                u=paired([val[b] for b in sorted(val)],pi['seed'],pi['replicates']);assert np.allclose(np.array(u['ci'])*100,pi['intervals_95_pp'][key]);full['inference']['R91_'+key]=u
        if k not in ('R109','R110','R111'):continue
        st=dec['statistics'];rows=st.get('identity_rows',st.get('identities',st.get('rows')))
        cis=st['descriptive_intervals_95'];seed=st.get('seed',st.get('bootstrap_seed'))
        leave=st.get('leave_one_identity',st.get('leave',st.get('leave_one')))
        for col,interval in cis.items():
            x=np.array([a[col] if a[col] is not None else np.nan for a in rows]);assert np.isfinite(x).all()
            u=paired(x,seed,st['bootstrap_replicates'])
            assert np.allclose(u['ci'],interval), (k,col,u['ci'],interval)
            assert np.allclose(u['leave'],[a[col] for a in leave]),(k,col)
            full['inference'][k+'_'+col]=u
    for head in ('R110','R111'):
        legs=scores[head]
        blocks=metrics.trial_blocks([a for a in runs if a['round']==head])
        for regime,ca,cv in [('nominal','NC','NV'),('transition','LC','LV')]+([('nominal_K_CA','NC','NK'),('transition_K_CA','LC','LK'),('nominal_K_CV','NV','NK'),('transition_K_CV','LV','LK')] if head=='R111' else []):
            m=metrics.pairing({(b,c):a for (_,b,c),a in blocks.items()},cv,ca)
            contrast_rows.append(dict(protocol=head,stratum=regime,contrast=cv+'-'+ca,**{n:m[n] for n in contrast_rows[0] if n not in ('protocol','stratum','contrast')}))
    full['predictions']={k:scores[k]['prediction'] for k in ('R88','R91')}
    full['opportunities']=scores['R111']['opportunities']
    trips=records.read_json(ROOT/'data/processed/R91_forecast_cells.json')
    nominal=[v for v in trips if v['stratum']=='NOMINAL']
    byid={b:{m:np.mean([v['loss180'][m] for v in nominal if v['base']==b]) for m in nominal[0]['loss180']} for b in {v['base'] for v in nominal}}
    full['A2_common_nominal_loss']={m:float(np.mean([v[m] for v in byid.values()])) for m in nominal[0]['loss180']}
    full['exposure']['A2_nominal']=sum(not v['no_fork'] for v in nominal)
    for k in ['R108','R109','R110','R111']:
        data=records.read_json(ROOT/f'data/processed/{k}_exposure.json')
        for tag in sorted({(q['stratum'],q['contrast']) for q in data}):
            sub=[q for q in data if (q['stratum'],q['contrast'])==tag]
            full['exposure']['/'.join((k,*tag))]=dict(pairs=len(sub),scheduled=sum(q['scheduled'] for q in sub),both_applied=sum(q['both_applied'] for q in sub))
    (out/'historical_audit.json').write_text(json.dumps(full,indent=2),'utf8')
    with (out/'historical_paired_counts.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(contrast_rows[0]));w.writeheader();w.writerows(contrast_rows)
    print('Verified',len(runs),'records,',len(contrast_rows),'contrasts and',len(full['inference']),'sets of intervals and deletions.')
if __name__=='__main__': main()

