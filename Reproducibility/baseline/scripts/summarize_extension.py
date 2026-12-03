"""Regenerate scenario-level contrasts, uncertainty, and descriptive endpoints."""
import csv,json,sys
from collections import defaultdict
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from extension.inference import paired,fourway,paired_counts

def read(name):
    with (ROOT/'statistics'/name).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(name,rows):
    with (ROOT/'statistics'/name).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    plan=json.loads((ROOT/'protocols/extension/plan.json').read_text()); seed=plan['inference']['seed'];draws=plan['inference']['draws']
    data=read('extension_trials.csv');shadows=read('extension_forecast_cells.csv')
    configs=['C3']+[c['id'] for c in plan['configurations']]; ids=[str(r['fixed_seed']) for r in plan['scenarios']]
    detail={}; scat=[];armrows=[];effects=[];comparisons=[];shadowrows=[];vectors={}
    for label in configs:
        cfg='Baseline' if label=='C3' else label
        bases=ids if label=='C3' else ids[:20]; S=set(bases)
        sub=[r for r in data if r['config']==cfg and r['base'] in S]
        rows={(r['base'],r['schedule'],r['arm']):r for r in sub}
        assert len(sub)==len(rows)==len(bases)*8
        arms={}
        for arm in ('NC','NV','LC','LV'):
            rr=[rows[b,s,arm] for b in bases for s in ('EE','LL')]
            arms[arm]=np.array([int(r['success']) for r in rr]).reshape(len(bases),2)
            def count(k):return sum(int(r[k]) for r in rr)
            def avg(k):
                a=[float(r[k]) for r in rr if r[k]!='']
                return float(np.mean(a)) if a else None
            u=paired(arms[arm].mean(axis=1),seed,draws)
            armrows.append(dict(cohort=label,arm=arm,scenarios=len(bases),trials=len(rr),completed=count('success'),rate=u['mean'],ci_lo=u['ci'][0],ci_hi=u['ci'][1],no_contact=count('no_contact'),no_contact_rate=count('no_contact')/len(rr),
                late=count('late_qualified'),late_rate=count('late_qualified')/len(rr),F5=count('F5'),F4=count('F4'),F6=count('F6'),severe=count('severe'),
                contact_n=count('qualifying'),mean_qualified_contact_s=avg('qualifying_contact_s'),mean_contact_margin_s=avg('contact_margin_s'),
                exits=count('exits'),post_exits=count('post_exits'),exposed=count('exposed'),mean_exceeded_s=avg('margin_exceeded_s'),
                mean_track_position_rmse=avg('post_pos_rmse_m'),mean_track_speed_rmse=avg('post_vel_rmse_m_s'),solves=count('solves'),fallbacks=count('fallbacks')))
        v={k:x.mean(axis=1) for k,x in fourway(arms).items()};vectors[label]=v;detail[label]={}
        for k,x in v.items():
            u=paired(x,seed,draws);detail[label][k]=u
            effects.append(dict(cohort=label,effect=k,mean_pp=100*u['mean'],lower_pp=100*u['ci'][0],upper_pp=100*u['ci'][1],positive=u['signs'][0],negative=u['signs'][1],tied=u['signs'][2],p_greater=u['p_greater'],p_two=u['p_two'],loo_lo_pp=100*u['loo'][0],loo_hi_pp=100*u['loo'][1]))
        for i,b in enumerate(bases):scat.append(dict(cohort=label,base=b,**{k:v[k][i] for k in v}))
        for m in 'NL':comparisons.append(dict(cohort=label,regime=m,**paired_counts(arms[m+'V'],arms[m+'C'])))
        for arm in ('NC','LC'):
            cells=defaultdict(list)
            for r in shadows:
                if r['config']==cfg and r['base'] in S and r['source']==arm:cells[r['base'],r['schedule']].append([float(r['CA']),float(r['CV'])])
            by=defaultdict(list)
            for (b,s),pairs in cells.items():by[b].append(np.mean(pairs,axis=0))
            means=np.mean([np.mean(pairs,axis=0) for pairs in by.values()],axis=0)
            shadowrows.append(dict(cohort=label,source=arm,eligible_scenarios=len(by),eligible_blocks=len(cells),landmarks=sum(map(len,cells.values())),scheduled_slots=len(bases)*2*6,CA=means[0],CV=means[1]))
    for label in configs[2:]:
        detail[label]['paired_change_from_baseline']={k:paired(x-vectors['Baseline'][k],seed,draws) for k,x in vectors[label].items()}
    for fname,rows in [('extension_arms.csv',armrows),('extension_effects.csv',effects),('extension_scenarios.csv',scat),('extension_concordance.csv',comparisons),('extension_fixed_loss.csv',shadowrows)]:write(fname,rows)
    (ROOT/'statistics/extension_inference.json').write_text(json.dumps(detail,indent=2),'utf8')
    for r in effects:
        if r['effect']=='Delta':print(r)
if __name__=='__main__':main()

