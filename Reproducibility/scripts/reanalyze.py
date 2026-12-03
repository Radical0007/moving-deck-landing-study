"""Reanalyze all original and extension records without launching physics."""
import argparse
from collections import Counter,defaultdict
from itertools import groupby
from pathlib import Path
import numpy as np
from common import Archives,BASE,ROOT,read,write,shortarm,number,historical_score,extension_score,study
from flight_checks import acquisition,flight_metrics,verify_ramp,prefix_fields,prefix_report,deadline_prefix,horizon_outcomes
from forecasts import Forecasts,archive_a,diagnostic,extension

def all_flights(ar):
    groups=[];roster={}
    for run,d in ar.rosters.items():
        for item in d['identities']:
            roster[run,item['fixed_seed']]={None:'constant',.225:'low',.25:'N',.275:'high'}[item['frequency']]
    for k,r in ar.hrows.items():
        run=r['round'];arm=shortarm(run,r['method']);phase='C2/D' if run=='R111' else study(run,arm)
        groups.append(((phase,'historical',r['base'],r['contract'],arm[0] if run in ('R108','R109') else 'all'),
                        k,run,arm,roster[run,r['base']]))
    for k,r in ar.erows.items():
        groups.append((('C3' if r['configuration']=='Baseline' else 'Sensitivity',r['configuration'],r['base'],r['contract'],'all'),
                       k,'C3',r['method'],'N'))
    return sorted(groups)

def run(raw):
    ar=Archives(raw);ar.verify();fs=Forecasts();diagnostic(fs)
    flights=[];events=[];blocks=[];field=defaultdict(lambda:[0,0,0.,0])
    full={r['fixed_seed'] for r in ar.plan['scenarios'][:20]}
    histpairs={(r['seed'],r['arm']):r for r in read(BASE/'data/archived/R88/paired_results.json')}
    for g,entries in groupby(all_flights(ar),lambda q:q[0]):
        phase,cfg,base,sch,approach=g;prefix=[];a_source={}
        for _,case,rd,arm,stratum in entries:
            a,m,tel,expected=ar.load(case)
            score=(extension_score if rd=='C3' else historical_score)(a,m);assert score==expected,case
            branch,d,reacq=acquisition(m,a);o=a['outer'];ct=score['contact_tick'];verify_ramp(a,score)
            if rd in ('R88','R91'):
                a_source[arm]=(a,m,tel,score)
                exposed=branch is not None and bool(np.any(tel['regression'][o[:,0]>=branch,0]==1))
                divergence=number(int(histpairs[base,sch]['exposure'])) if rd=='R88' else ''
            else:
                op=a['operator'];after=(o[:,0]>=branch) if branch is not None else np.zeros(len(o),bool)
                code={'C':1,'V':2,'K':3}[arm[-1]]
                exposed=bool(np.any(after & (op[:,2]==code)));divergence=''
                if rd=='C3':
                    cohorts=(['C3','Reference20'] if base in full else ['C3']) if cfg=='Baseline' else [cfg]
                    extension(fs,cohorts,base,arm,a,m)
            regime=('N' if arm[0]=='N' else 'T') if rd in ['R110','R111','C3'] else stratum
            key=dict(case_id=case,cohort=study(rd,arm) if rd!='C3' or cfg=='Baseline' else 'Sensitivity',setting=cfg,
                     scenario=base,schedule=sch,motion=regime,preview=arm)
            flights.append(dict(**key,Y=int(score['success']),failure=score['failure'] or '',reached_branch=int(branch is not None),
                         exposed=int(exposed),A1_first_reference_changed=divergence,tR=number(reacq),tD=number(d),branch_tick=number(branch),
                         first_contact_tick=number(ct),completion_tick=number(score['completion_tick']),qualified=int(score['qualifying_contact']),
                         severe=int(any(score['severe'].values())),**{k:int(v) for k,v in score['severe'].items()}))
            events.append(dict(**key,**flight_metrics(a,m,score,branch)))
            prefix.append((arm,case,branch,prefix_fields(a,m,tel,branch,rd)))
        if a_source:archive_a(fs,phase,stratum,base,sch,a_source)
        prefix_report(prefix,field,blocks,g)
    write('flight_outcomes.csv',flights);write('flight_event_solver.csv',events);write('prefix_blocks.csv',blocks)
    write('prefix_fields.csv',(dict(cohort=k[0],field=k[1],comparisons=v[0],equal=v[1],max_abs_difference=v[2],shape_or_nan_mismatch=v[3]) for k,v in sorted(field.items())))
    fs.save()
    index={(r['setting'],r['scenario'],r['schedule'],r['preview']):r for r in flights if r['setting']!='historical'}
    horizon=[];verified=[];comparison=defaultdict(lambda:[0,0,0.,0])
    for b in sorted(full):
        for sc in ['EE','LL']:
            vectors={}
            for arm in ['NC','NV','LC','LV']:
                saved={}
                for cfg in ['S3','Baseline','S4']:
                    rec=index[cfg,b,sc,arm];a,m,_,score=ar.load(rec['case_id']);saved[cfg]=(a,m,score)
                for small,large in [('S3','Baseline'),('Baseline','S4'),('S3','S4')]:
                    s,sm,ss=saved[small];l,lm,ls=saved[large]
                    dif=deadline_prefix(s,l,sm['steps'])
                    for name,(ok,err) in dif.items():
                        stats=comparison[small+'_'+large,name];stats[0]+=1;stats[1]+=int(ok)
                        if err is None:stats[3]+=1
                        else:stats[2]=max(stats[2],err)
                    verified.append(dict(scenario=b,schedule=sc,arm=arm,comparison=small+'_'+large,
                       checked_fields=len(dif),mismatches='|'.join(n for n,v in dif.items() if not v[0])))
                a,m,score=saved['S4'];v=horizon_outcomes(a,m)
                for e,cfg in [(2640,'S3'),(2880,'Baseline'),(3120,'S4')]:
                    assert int(v[e])==int(saved[cfg][2]['success']),(b,sc,arm,cfg)
                vectors[arm]=v[2640:3121]
            for i,h in enumerate(range(2640,3121)):
                horizon.append(dict(scenario=b,schedule=sc,horizon_tick=h,**{arm:int(v[i]) for arm,v in vectors.items()}))
    write('deadline_prefix_pairs.csv',verified)
    write('deadline_prefix_fields.csv',(dict(comparison=k[0],field=k[1],flights=v[0],equal=v[1],max_abs_difference=v[2],shape_or_nan_mismatch=v[3]) for k,v in sorted(comparison.items())))
    if any(r['mismatches'] for r in verified):raise ValueError('Deadline histories differ; grid withheld.')
    write('deadline_scenario_grid.csv',horizon)
    print('Flights',len(flights),'blocks',len(blocks),'deadline comparisons',len(verified),
          'prefix fields with differences',[(k,v) for k,v in field.items() if v[0]!=v[1]])

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--raw',type=Path,default=ROOT/'Raw');args=ap.parse_args();run(args.raw)

