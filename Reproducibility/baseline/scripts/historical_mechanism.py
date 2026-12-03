"""Extract exclusive historical F2 trigger masks and aligned control comparisons."""
import argparse,csv,json,sys
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from landing_repro.records import archived_trials,rosters
from landing_repro.metrics import FREQUENCIES
def write(name,rows):
    with (ROOT/'statistics'/name).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def readjson(p):return json.loads(p.read_text('utf-8-sig'))
def triggers(code):
    return '+'.join(t for bit,t in ((1,'position'),(2,'speed'),(4,'age')) if int(code)&bit) or 'none'
def main(h):
    plans=rosters();meta={k:{r['fixed_seed']:r for r in j['identities']} for k,j in plans.items()}
    cases=archived_trials();events=[];flightrows=[];series=[];paired=[];allarms=[];groups=defaultdict(dict)
    for r in cases:
        rnd,base,arm,sc=r['round'],r['base'],r['method'],r['contract']
        reg=FREQUENCIES[meta[rnd][base]['frequency']] if rnd not in ('R110','R111') else ('NOMINAL' if arm[0]=='N' else 'TRANSITION_ASSIGNED')
        inf=r['expected_score']
        if inf['failure']=='F2':
            with np.load(h/r['raw_archive']) as a:o=a['outer']
            ix=np.flatnonzero((o[:-1,1]==1)&(o[1:,1]==2))+1
            assert len(ix) and any((o[ix,2].astype(int)&5)!=0)
            rr=[]
            for j,i in enumerate(ix):
                row=o[i]; t=int(row[0]); mask=int(row[2]);check=int(row[12]>.18)+2*int(row[13]>.30)+4*int(row[11]>.75)
                assert check==mask
                rr.append(dict(case_id=r['case_id'],round=rnd,base=base,schedule=sc,arm=arm,regime=reg,event=j+1,first=int(j==0),last=int(j==len(ix)-1),tick=t,
                         time_s=t/240,remaining_mission_s=(2880-t)/240,remaining_contact_s=(2724-t)/240,mask=mask,trigger=triggers(mask),margin_m=row[12],speed_m_s=row[13],sigma_m=row[10],age_s=row[11]))
            events.extend(rr);flightrows.append(dict(case_id=r['case_id'],round=rnd,arm=arm,regime=reg,exits=len(ix),first=rr[0]['trigger'],last=rr[-1]['trigger'],ever='|'.join(sorted({e['trigger'] for e in rr}))))
        if rnd in ('R110','R111'):groups[(rnd,base,sc)][arm]=r
    # Positive and tied examples chosen by closest case to each class median in each historical cohort; smallest ID breaks ties.
    idx=ROOT/'data/archived/figure2_identity_values.csv'
    with idx.open() as f: identity=list(csv.DictReader(f))
    selected={('R111',111204,'EE'),('R111',111204,'LL'),('R111',111209,'EE')}; rationale=[]
    for rnd in ('R110','R111'):
        for sign in (1,0,-1):
            data=[(float(r['interaction']),int(r['base'])) for r in identity if r['study']==rnd and np.sign(float(r['interaction']))==sign]
            if data:
                median=np.median([a for a,b in data]);v,b=min(data,key=lambda pair:(abs(pair[0]-median),pair[1]))
                selected.add((rnd,b,'EE'));rationale.append(dict(cohort=rnd,sign=sign,base=b,schedule='EE',interaction=v))
    for (rnd,b,sc),arms in groups.items():
        for m in 'NL':
            arms_loaded={}
            for code in [a for a in arms if a[0]==m]:
                r=arms[code];info=readjson(h/r['metadata_archive'])
                with np.load(h/r['raw_archive']) as a:
                    o,f,st,rpm=a['outer'],a['forecast'],a['states'],a['motor_rpm'];tick=o[:,0].astype(int);br=info['motion_started']
                    actual=st[tick,:2]-st[tick,13:15]; ve=st[tick,3:5]-st[tick,16:18]
                    output=dict(tick=tick,margin=o[:,12],speed=o[:,13],sigma=o[:,10],age=o[:,11],ux=o[:,14],uy=o[:,15],zref=o[:,16],z=st[tick,2],
                                drone_x=st[tick,0],drone_vx=st[tick,3],deck_x=st[tick,13],deck_vx=st[tick,16],deck_ax=(st[tick,16]-st[np.maximum(0,tick-1),16])*240,
                                drone_ax=(st[tick,3]-st[np.maximum(0,tick-1),3])*240,xy_error=np.linalg.norm(actual,axis=1),vel_error=np.linalg.norm(ve,axis=1),
                                predicted_x_500=f[:,1,5,0,0],predicted_vx_500=f[:,1,5,1,0],predicted_ax_node6=(f[:,1,5,1,0]-f[:,1,4,1,0])*12,
                                truth_x_500=st[np.minimum(tick+120,len(st)-1),13],truth_vx_500=st[np.minimum(tick+120,len(st)-1),16],
                                horizon_available=(tick+120<=info['steps']).astype(int),
                                rotor1=rpm[tick,0],rotor2=rpm[tick,1],rotor3=rpm[tick,2],rotor4=rpm[tick,3],state=o[:,1].astype(int),reason=o[:,2].astype(int),solver_ok=o[:,18].astype(int))
                    arms_loaded[code]=(output,br,info['contact_trigger_tick'])
                    if (rnd,b,sc) in selected:
                        for i,t in enumerate(tick):
                            if br is not None and t>=br-120:
                                series.append(dict(cohort=rnd,base=b,schedule=sc,arm=code,branch_tick=br,**{k:(v[i].item() if k not in ('truth_x_500','truth_vx_500') or output['horizon_available'][i] else '') for k,v in output.items()}))
            for candidate in ('V','K'):
                if m+candidate not in arms_loaded:continue
                ref,br,ct=arms_loaded[m+'C'];other,br2,ct2=arms_loaded[m+candidate]
                assert br==br2
                if br is None:continue
                n=min(len(ref['tick']),len(other['tick']));t=ref['tick'][:n];assert np.array_equal(t,other['tick'][:n])
                window=t>=br
                if not window.any():continue
                err=lambda a:a['predicted_x_500'][:n]-a['truth_x_500'][:n]
                endpoint=window & (t+120<min(ct or 2881,ct2 or 2881,2881))
                def rms(a):return float(np.sqrt(np.mean(a*a)))
                dif=other['ux'][:n]-ref['ux'][:n]
                paired.append(dict(cohort=rnd,base=b,schedule=sc,regime=m,contrast=candidate+'-C',updates=int(window.sum()),first_delta_ux=float(dif[window][0]),common_command_rms_diff=rms(dif[window]),
                    ca_mean_abs_ux=float(np.mean(abs(ref['ux'][:n][window]))),other_mean_abs_ux=float(np.mean(abs(other['ux'][:n][window]))),
                    ca_tracking_rmse=rms(ref['xy_error'][:n][window]),other_tracking_rmse=rms(other['xy_error'][:n][window]),
                    ca_mean_signed_x_forecast_error=float(np.mean(err(ref)[endpoint])) if endpoint.any() else '',other_mean_signed_x_forecast_error=float(np.mean(err(other)[endpoint])) if endpoint.any() else '',
                    paired_endpoints=int(endpoint.sum()),ca_fallbacks=int((ref['solver_ok'][:n][window]==0).sum()),other_fallbacks=int((other['solver_ok'][:n][window]==0).sum())))
    assert len(flightrows)==378
    write('historical_F2_events.csv',events);write('historical_F2_trials.csv',flightrows)
    grouped=[]
    for kind in ('all','regime','arm','round'):
        vals=['all'] if kind=='all' else sorted({r[kind] for r in events})
        for v in vals:
            sub=events if kind=='all' else [r for r in events if r[kind]==v]
            for mask in range(1,8):
                ss=[r for r in sub if r['mask']==mask]
                grouped.append(dict(grouping=kind,group=v,trigger=triggers(mask),all_events=len(ss),first_exits=sum(r['first'] for r in ss),last_exits=sum(r['last'] for r in ss),unique_flights=len({r['case_id'] for r in ss}),median_remaining_mission_s=np.median([r['remaining_mission_s'] for r in ss]) if ss else ''))
    write('historical_F2_counts.csv',grouped);write('historical_control_pairs.csv',paired);write('historical_control_timeseries.csv',series);write('example_selection.csv',rationale)
    print('F2 flights/events/multiple:',len(flightrows),len(events),sum(r['exits']>1 for r in flightrows))
    print('First/last/all',Counter(r['first'] for r in flightrows),Counter(r['last'] for r in flightrows),Counter(r['trigger'] for r in events))
    print(len(paired),'common-window paired records;',len(series),'example updates')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('archive',type=Path);main(a.parse_args().archive)

