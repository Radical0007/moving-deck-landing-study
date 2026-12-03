"""Paired scenario inference, exposure and conditional event denominators."""
from collections import Counter, defaultdict
from math import comb
import numpy as np
from common import BASE,ROOT,read,readrows,write

arms=('NC','NV','LC','LV')
def summarise(x,seed,draws):
    x=np.array(x,float)
    resample=np.random.Generator(np.random.PCG64(seed)).integers(len(x),size=(draws,len(x)))
    lo,hi=np.quantile(x[resample].mean(axis=1),[.025,.975],method='linear')
    pos,neg=int(sum(x>0)),int(sum(x<0))
    p=sum(comb(pos+neg,k) for k in range(pos,pos+neg+1))/2**(pos+neg)
    loo=(sum(x)-x)/(len(x)-1)
    return dict(mean_pp=100*x.mean(),lower_pp=100*lo,upper_pp=100*hi,positive=pos,negative=neg,tied=len(x)-pos-neg,p_greater=p,loo_min_pp=100*loo.min(),loo_max_pp=100*loo.max())
def run():
    f=readrows('flight_outcomes.csv'); e=readrows('flight_event_solver.csv'); forecast=readrows('forecast_scores.csv')
    plan=read(BASE/'protocols/extension/plan.json'); seed=plan['inference']['seed']; draws=plan['inference']['draws']
    matched={str(k['fixed_seed']) for k in plan['scenarios'][:20]}
    ext=read(BASE/'statistics/extension_inference.json'); hist=read(BASE/'statistics/historical_audit.json')
    vectors={}; rows=[]; gammas=[]; scenario_rows=[]; armstats=[]
    for g in ['C1','C2','C3','Reference20',*[f'S{i}' for i in range(1,7)]]:
        subset=[r for r in f if (r['cohort']=='C3' and r['scenario'] in matched) ] if g=='Reference20' else [r for r in f if r['cohort']==g or r['setting']==g]
        bases=sorted({r['scenario'] for r in subset}); index={(r['scenario'],r['schedule'],r['preview']):int(r['Y']) for r in subset}
        x=np.array([[[index[b,s,a] for a in arms] for s in ('EE','LL')] for b in bases])
        n=x[:,:,1]-x[:,:,0];t=x[:,:,3]-x[:,:,2];v=np.stack([n.mean(1),t.mean(1),(t-n).mean(1)],1);vectors[g]=v
        for i,b in enumerate(bases):
            scenario_rows.append(dict(cohort=g,scenario=b,**{a+'_'+s:x[i,j,k] for j,s in enumerate(['EE','LL']) for k,a in enumerate(arms)},delta_N=v[i,0],delta_T=v[i,1],Delta=v[i,2]))
        for k,a in enumerate(arms):
            armstats.append(dict(cohort=g,arm=a,scenarios=len(bases),assigned=x.shape[0]*2,completed=x[:,:,k].sum(),percentage=100*x[:,:,k].mean()))
        thisseed,reps=seed,draws
        if g in ('C1','C2'):
            dec=read(BASE/('data/archived/'+('R110' if g=='C1' else 'R111')+'/decision.json'))['statistics']
            thisseed,reps=dec.get('seed',dec.get('bootstrap_seed')),dec['bootstrap_replicates']
        key='Baseline' if g=='Reference20' else g
        for i,op in enumerate(('delta_N','delta_T','Delta')):
            u=summarise(v[:,i],thisseed,reps)
            if g not in ('C1','C2'):
                orig=ext[key][('delta_N','delta_L','Delta')[i]]
                np.testing.assert_allclose([u['mean_pp'],u['lower_pp'],u['upper_pp']],100*np.array([orig['mean'],*orig['ci']]))
            rows.append(dict(cohort=g,effect=op,n=len(bases),seed=thisseed,draws=reps,**u))
        if g.startswith('S'):
            v0=vectors['Reference20']
            u=summarise(v[:,2]-v0[:,2],seed,draws);o=ext[g]['paired_change_from_baseline']['Delta']
            np.testing.assert_allclose([u['mean_pp'],u['lower_pp'],u['upper_pp']],100*np.array([o['mean'],*o['ci']]))
            for row,gi in zip(scenario_rows[-len(bases):],v[:,2]-v0[:,2]):row['Gamma']=gi
            gammas.append(dict(setting=g,scenarios=len(bases),blocks=len(bases)*2,reference='Reference20',**u))
    for r in scenario_rows:r.setdefault('Gamma','')
    write('scenario_interactions.csv',scenario_rows);write('c3_scenarios.csv',(r for r in scenario_rows if r['cohort']=='C3'));write('cohort_effects.csv',rows);write('arm_counts.csv',armstats);write('sensitivity_paired_change.csv',gammas)
    groups=defaultdict(list)
    for r in f:
        k=tuple(r[v] for v in ('cohort','setting','motion','schedule','preview')); groups[k].append(r)
        if r['cohort']=='C2':groups[('D',*k[1:])].append(r)
    allocation=[]
    for k,rs in sorted(groups.items()):
        counts=Counter(r['failure'] for r in rs)
        allocation.append(dict(zip(('cohort','setting','motion','schedule','preview'),k))|dict(reuses_C2=int(k[0]=='D' and not k[-1].endswith('K')),scenarios=len({r['scenario'] for r in rs}),assigned=len(rs),reached=sum(int(r['reached_branch']) for r in rs),exposed=sum(int(r['exposed']) for r in rs),complete=counts[''],**{v:counts[v] for v in ['F1','F2','F3','F4','F5','F6']},severe=sum(int(r['severe']) for r in rs)))
    write('allocation_exposure.csv',allocation)
    grid=defaultdict(list)
    for r in readrows('deadline_scenario_grid.csv'):grid[int(r['horizon_tick'])].append([int(r[a]) for a in arms])
    curve=[]
    for h,v in sorted(grid.items()):
        counts=np.array(v).sum(0); rates=100*counts/len(v)
        curve.append(dict(horizon_tick=h,horizon_s=h/240,blocks=len(v),**dict(zip(arms,counts)),delta_N_pp=rates[1]-rates[0],delta_T_pp=rates[3]-rates[2],Delta_pp=(rates[3]-rates[2])-(rates[1]-rates[0])))
    write('deadline_curve.csv',curve)
    g=defaultdict(list);by_id={r['case_id']:r for r in f}
    for r in e:
        if r['cohort']=='Sensitivity':lab=r['setting']
        else:lab=r['cohort']
        g[lab,r['motion'],r['preview']].append(r)
        if lab=='C3' and r['scenario'] in matched:g['Reference20',r['motion'],r['preview']].append(r)
        if lab=='C2':g['D',r['motion'],r['preview']].append(r)
    dist=[];sol=[];drive=[]
    for k,rs in sorted(g.items()):
        common=dict(cohort=k[0],motion=k[1],preview=k[2],assigned=len(rs))
        for field,scale in [('first_exit_tick',240),('exit_count',1),('recovery_s',1),('qualified_contact_tick',240),('completion_tick',240),('support_margin_s',1),('actual_support_headroom_s',1)]:
            vals=[float(v)/scale for r in rs if (v:=(by_id[r['case_id']] if field=='completion_tick' else r)[field])!='']
            stat=np.percentile(vals,[25,50,75]) if vals else ['','','']
            dist.append(dict(**common,measure=field.replace('_tick','_s'),observed=len(vals),q25=stat[0],median=stat[1],q75=stat[2]))
        calls,bad,fb=[sum(int(r[key]) for r in rs) for key in ('mpc_calls','solver_nonzero_status','fallback')]
        timed=[r for r in rs if r['recorded_solver_s']!='']; tc=sum(int(r['mpc_calls']) for r in timed);wall=sum(float(r['recorded_solver_s']) for r in timed)
        sol.append(dict(**common,calls=calls,nonzero_status=bad,fallback=fb,max_iterations=max(int(r['max_iterations']) for r in rs),timed_calls=tc,sum_wall_s=wall if tc else '',mean_wall_ms=1000*wall/tc if tc else ''))
        samples=sum(int(r['drive_precontact_samples']) for r in rs)
        drive.append(dict(**common,samples=samples,bias_m_s=sum(float(r['drive_signed_sum']) for r in rs)/samples if samples else '',rmse_m_s=(sum(float(r['drive_sq_sum']) for r in rs)/samples)**.5 if samples else '',max_abs_m_s=max((float(r['drive_max_abs']) for r in rs if r['drive_max_abs']!=''),default='')))
    write('flight_event_summary.csv',dist);write('solver_by_arm.csv',sol);write('drive_tracking.csv',drive)
    write('protocol_decisions.csv',(dict(round=rd,decision=d['status'],gate=gate,met=met) for rd,d in hist['decisions'].items() for gate,met in d['gates'].items()))
    au=[]
    def add(name,old,new,src,dec=8):
        assert np.isclose(old,new,atol=.5*10**-dec+1e-13,rtol=0),(name,old,new)
        au.append(dict(quantity=name,baseline=old,recalculated=new,units='as named',source=src,interpretation='Agrees at published precision' if old!=new else 'Exact agreement'))
    histfl=[r for r in f if r['setting']=='historical']; cnt=Counter(r['failure'] for r in histfl);inp='flight_outcomes.csv'
    for name,old,new in [('historical scenarios',118,len({r['scenario'] for r in histfl})),('historical flights',1144,len(histfl)),('historical successes',601,cnt['']),('historical failures',543,len(histfl)-cnt['']),*[(c,z,cnt[c]) for c,z in [('F2',378),('F5',143),('F3',22)]],('F2+F5',521,cnt['F2']+cnt['F5']),('F2+F5 percent of failures',95.9,100*(cnt['F2']+cnt['F5'])/(len(histfl)-cnt[''])),('C3 flights',320,sum(r['cohort']=='C3' for r in f)),('sensitivity unique flights',960,sum(r['cohort']=='Sensitivity' for r in f)),('new flights',1280,len(f)-len(histfl))]:add(name,old,new,inp,1)
    for r,old in zip([v for v in armstats if v['cohort']=='C3'],[47,27,33,41]):add('C3 '+r['arm']+' of 80',old,r['completed'],inp)
    for eff,expected in zip([r for r in rows if r['cohort']=='C3'],[(-25,-37.5,-13.75),(10,0,20),(35,22.5,47.5)]):
        for name,old in zip(('mean_pp','lower_pp','upper_pp'),expected):add('C3 '+eff['effect']+' '+name,old,eff[name],'cohort_effects.csv')
    delta=next(r for r in rows if r['cohort']=='C3' and r['effect']=='Delta')
    for col,old in [('positive',22),('negative',1),('tied',17),('p_greater',24/2**23)]:add('C3 '+col,old,delta[col],'cohort_effects.csv')
    for k,old in [('Reference20',32.5),('S3',5)]:
        add(k+' Delta pp',old,next(r['mean_pp'] for r in rows if r['cohort']==k and r['effect']=='Delta'),'cohort_effects.csv')
    add('S3 Gamma pp',-27.5,gammas[2]['mean_pp'],'sensitivity_paired_change.csv')
    lookup={r['operator']:float(r['normalized_loss']) for r in forecast if r['cohort']=='A2' and r['regime']=='N' and r['horizon_ticks']=='180'}
    for k,old in [('CA',.31018),('H',.00969)]:add('A2 nominal loss '+k,old,lookup[k],'forecast_scores.csv',5)
    add('A2 loss reduction percent',96.9,100*(1-lookup['H']/lookup['CA']),'forecast_scores.csv',1)
    for p,old in [('H',57),('CA',55)]:add('A2 nominal '+p+' of 96',old,sum(int(r['Y']) for r in f if (r['cohort'],r['motion'],r['preview'])==('A2','N',p)),inp)
    dx={(r['scenario'],r['schedule'],r['preview']):int(r['Y']) for r in f if r['cohort'] in ('C2','D')}
    keys={(b,s) for b,s,p in dx if p=='LC' and dx[b,s,'LV'] and not dx[b,s,'LC']}
    assert keys=={(str(b),s) for b,s in hist['opportunities']['keys']}
    for label,old,val in [('D CA of 20',10,sum(y for (b,s,p),y in dx.items() if p=='LC')),('D K of 20',13,sum(y for (b,s,p),y in dx.items() if p=='LK')),('D selected blocks',5,len(keys)),('D selected scenarios',4,len({b for b,s in keys})),('D selected successes',3,sum(dx[b,s,'LK'] for b,s in keys))]:add(label,old,val,inp+' and archived matched opportunity criteria')
    with (ROOT/'numerical_audit.csv').open('w',encoding='utf-8',newline='') as file:
        import csv
        writer=csv.DictWriter(file,fieldnames=au[0]);writer.writeheader();writer.writerows(au)
    print('Audited',len(au),'quantities; direct paired interactions',[(r['setting'],r['mean_pp'],r['lower_pp'],r['upper_pp']) for r in gammas])
if __name__=='__main__':run()

