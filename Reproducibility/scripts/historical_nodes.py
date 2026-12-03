"""Additional 12-node historical analyses and raw-target verification of the sealed D shadows."""
import argparse
import hashlib
from itertools import groupby
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np
from common import Archives,BASE,ROOT,read,write
from reanalyze import all_flights
from forecasts import Forecasts,archive_a,error_vector
sys.path.insert(0,str(BASE/'source/native'))
from known111 import anchors,preview

def run(raw):
    ar=Archives(raw);fs=Forecasts()
    path=BASE/'data/archived/R111/shadow_predictions_preregistered.json'
    pref=read(path);truth=read(BASE/'data/archived/R111/shadow_truth_evaluation.json')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==truth['frozen_prediction_SHA256']
    sealed={(r['tag'],r['offset']):r for r in pref['landmarks']}
    checked={(r['tag'],r['offset']):r for r in truth['rows']};comparisons=0;origins=0
    run_h=[*range(20,241,20),0];seconds=np.arange(1,13)/12
    for group,items in groupby(all_flights(ar),lambda x:x[0]):
        phase,cfg,scenario,schedule,_=group
        if phase in ('A1','A2'):
            loaded={}
            for _,case,rd,arm,stratum in items:
                a,m,tel,score=ar.load(case);loaded[arm]=(a,m,tel,score)
            archive_a(fs,phase,stratum,scenario,schedule,loaded,run_h)
        if phase!='C2/D':continue
        for _,case,rd,arm,_ in items:
            a,m,_,_=ar.load(case);branch=m['motion_started'];ct=m['contact_trigger_tick'];n=m['steps']
            regime='N' if arm[0]=='N' else 'T';source={'C':'CA','V':'CV','K':'K'}[arm[-1]]
            saved=[]
            for off in range(0,101,20):
                tick=branch+off if branch is not None else None
                why='no_branch' if tick is None else 'no_update' if tick//20>=len(a['outer']) else ''
                pred={};errs={}
                if not why:
                    j=tick//20;fit=a['regression'][j]
                    if fit[0]!=1 or a['operator'][j,3]<0:why='unavailable_fit'
                    else:
                        b=fit[6:].reshape(4,2);vv,acc=anchors(b,seconds);cc=vv.copy()
                        cc[:,0]+=.5*seconds[:,None]**2*acc;cc[:,1]+=seconds[:,None]*acc
                        pred={'C':cc,'V':vv,'K':preview(b,tick,seconds,m['phase'],arm[0],branch)}
                        for hh in range(20,241,20):
                            if tick+hh<=n:
                                target=a['states'][tick+hh,[13,14,16,17]].reshape(2,2)
                                for k,p in pred.items():errs[k,hh]=error_vector(p[hh//20-1],target)
                if (case,off) in sealed:
                    original=sealed[case,off];evalrow=checked[case,off];assert m['raw_sha256']==original['source_SHA256'] and original['tick']==tick
                    origins+=1
                    for jh,hh in enumerate((20,120,240)):
                        entry=evalrow['horizon_errors'][str(hh)]
                        if not why:
                            for k,arr in pred.items():np.testing.assert_allclose(arr[hh//20-1],original['predictions'][k][jh],rtol=0,atol=2e-13)
                        if 'models' in entry:
                            assert not why and tick+hh<=n-156 and (ct is None or tick+hh<ct)
                            for k,val in entry['models'].items():
                                np.testing.assert_allclose(errs[k,hh][:3],[val['position'],val['velocity'],val['normalized']],rtol=0,atol=2e-12);comparisons+=1
                        else:assert why or tick+hh>n-156 or (ct is not None and tick+hh>=ct)
                saved.append((tick,why,errs))
            for mask in ['latest_feasible_precontact','available_state','branch_available_state']:
                selected=saved[:1] if mask=='branch_available_state' else saved
                for h in run_h:
                    vals=defaultdict(list);reasons=[]
                    for tick,why,errs in selected:
                        last=h or 240
                        if not why and tick+last>n-(156 if mask=='latest_feasible_precontact' else 0):why='deadline'
                        if not why and mask=='latest_feasible_precontact' and ct is not None and tick+last>=ct:why='contact'
                        reasons.append(why)
                        if not why:
                            for k,model in [('C','CA'),('V','CV'),('K','K')]:
                                vector=errs[k,h] if h else (sum(errs[k,j] for j in range(20,241,20))+errs[k,240])/13
                                vals[model].append(vector)
                    fs.block('D',regime,source,mask,h,scenario,len(selected),reasons,vals)
    assert origins==len(sealed)==480
    fs.save('historical_nodes_')
    write('historical_shadow_validation.csv',[dict(sealed_landmarks=origins,valid_model_horizon_comparisons=comparisons,forecast_tolerance_abs=2e-13,error_tolerance_abs=2e-12,raw_state_source='Historical_Raw.zip')])
    print('Verified sealed D origins',origins,'and model-horizon losses',comparisons)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--raw',type=Path,default=ROOT/'Raw');run(ap.parse_args().raw)

