"""Rescore new native files, verify shared prefixes, and export analysis cells."""
import argparse, csv, json, sys
from pathlib import Path
from hashlib import sha256
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from landing_repro.records import read_json, sha_file
from landing_repro.operators import forecast
from extension.storage import scorer

def table(path,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

def prefix(raw,branch,steps):
    end=steps if branch is None else min(branch,steps)
    h=sha256()
    def add(name,a):
        a=np.ascontiguousarray(a);h.update(name.encode());h.update(str(a.shape).encode());h.update(a.tobytes())
    add('states',raw['states'][:end+1]);add('rpm',raw['motor_rpm'][:end])
    n=end//10+1;add('obs',raw['measurement_xyz'][:n]);add('rel',raw['measurement_released'][:n])
    add('bank',raw['bank'][:n]);add('kalman',raw['kalman'][:n])
    o=raw['outer']; prior=o[:,0]<end; present=o[:,0]<=end
    add('outer',o[prior]);add('gate',raw['gate'][present]);add('fit',raw['regression'][present])
    add('forecast',raw['forecast'][prior]);inner=raw['inner'];add('inner',inner[inner[:,0]<end])
    add('phase',raw['drive_phase'][:end]);return h.hexdigest()

def fixed_forecasts(raw,base,schedule,arm,branch,contact,end):
    if branch is None or arm not in ('NC','LC'):return []
    outer=raw['outer']; fit=raw['regression'];state=raw['states'];rows=[]
    for offset in range(0,101,20):
        tick=branch+offset;future=tick+120
        slot=np.flatnonzero(outer[:,0]==tick)
        if future>end or (contact is not None and future>=contact) or len(slot)!=1 or fit[slot[0],0]!=1:continue
        b=fit[slot[0],6:].reshape(4,2);truth=state[future,[13,14,16,17]].reshape(2,2)
        pair={}
        for m in ('C','V'):
            predicted=forecast(b,m,np.array([.5]))[0]
            error=predicted-truth
            pair[m]=.5*np.sum((error[0]/.18)**2+(error[1]/.30)**2)
        rows.append(dict(base=base,schedule=schedule,source=arm,tick=tick,offset=offset,CA=float(pair['C']),CV=float(pair['V'])))
    return rows

def main(path):
    plan=read_json(ROOT/'protocols/extension/plan.json')
    rows=[];forecasts=[];files=[];prefixes={}
    for t in plan['tasks']:
        cfg=t['configuration'];case=t['case_id'];directory=path/'cases'/case
        data=directory/'raw'/(case+'.npz');metadata=data.with_suffix('.json'); result=read_json(directory/'result.json');m=read_json(metadata)
        digest=sha_file(data);assert digest==result['raw_sha256']==m['raw_sha256']
        with np.load(data,allow_pickle=False) as a:
            score=scorer(a,m);assert score==result['score']
            n=m['steps'];end=m['deadline_ticks'];assert n==end or m['numerical_termination']
            branch=m['motion_started'];index=m['latch_tick'];assert branch is None or branch==index+20
            label=(cfg,t['base'],t['contract'])
            own=(branch,prefix(a,branch,n))
            if label in prefixes: assert prefixes[label]==own,(case,'mismatched prefix')
            else:prefixes[label]=own
            o=a['outer'];op=a['operator'];st=a['states'];dt=o[:,0].astype(int);relevant=(dt>=branch) if branch is not None else np.zeros(len(o),bool)
            exitmask=(o[:-1,1]==1)&(o[1:,1]==2);exit_ticks=dt[1:][exitmask]
            ct=score['contact_tick'];qual=score['qualifying_contact'];lim=(end-156)/240
            def opt(x):return '' if x is None else x
            first=ct/240 if qual else None
            above=relevant & (o[:,12]>m['config']['margin'])
            # Count only the observed lifespan of each held outer command.
            next_times=np.minimum(dt+20,min(n,ct if ct is not None else n))
            p_err=st[dt,:2]-st[dt,13:15];v_err=st[dt,3:5]-st[dt,16:18]
            rms=lambda v:float(np.sqrt(np.mean(np.sum(v[relevant]**2,axis=1)))) if relevant.any() else ''
            row=dict(case_id=case,base=t['base'],schedule=t['contract'],arm=t['method'],config=cfg,end_tick=end,valid_steps=n,
                     success=int(score['success']),failure=score['failure'] or '',qualifying=int(qual),contact_tick=opt(ct),
                     qualifying_contact_s=opt(first),contact_margin_s=opt(lim-first if qual else None),complete_tick=opt(score['completion_tick']),stable_ticks=score['stable_ticks'],
                     no_contact=int(ct is None),late_qualified=int(qual and ct>end-156),F4=int(score['failure']=='F4'),F5=int(score['failure']=='F5'),F6=int(score['failure']=='F6'),
                     severe=int(any(score['severe'].values())),**{key:int(val) for key,val in score['severe'].items()},
                     branch_tick=opt(branch),exposed=int(bool(np.any(relevant & (op[:,2]>0)))),exits=len(exit_ticks),post_exits=int((exit_ticks>=branch).sum()) if branch is not None else 0,
                     margin_exceeded_s=float(np.sum((next_times-dt)[above])/240),post_pos_rmse_m=rms(p_err),post_vel_rmse_m_s=rms(v_err),
                     fallbacks=int(np.sum(o[:,18]==0)),solves=len(o),prefix_sha256=own[1])
            rows.append(row)
            for q in fixed_forecasts(a,t['base'],t['contract'],t['method'],branch,ct,end):forecasts.append(dict(config=cfg,**q))
        for f in (data,metadata,directory/'result.json'):
            files.append(dict(path=f.relative_to(path).as_posix(),bytes=f.stat().st_size,sha256=digest if f==data else sha_file(f)))
    stats=ROOT/'statistics';table(stats/'extension_trials.csv',rows);table(stats/'extension_forecast_cells.csv',forecasts)
    table(ROOT/'manifest/new_raw_files.csv',files)
    print(len(rows),'trials,',len(prefixes),'four-arm prefix checks,',len(forecasts),'evaluable forecast landmarks.')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('native_root',type=Path);main(ap.parse_args().native_root)

