"""Score recorded anchors with explicit target masks, common nodes and weighting."""
from collections import Counter,defaultdict
import numpy as np
from common import BASE,forecast,read,write

REASONS=("no_branch","no_update","unavailable_fit","deadline","contact","missing_state","other_arm_missing")
class Forecasts:
    def __init__(self):
        self.cover=defaultdict(Counter)
        self.pools=defaultdict(lambda:defaultdict(list))
    def block(self,cohort,regime,source,mask,h,base,scheduled,reasons,values,pooled=False):
        key=(cohort,regime,source,mask,h)
        c=self.cover[key];c['blocks']+=1;c['scheduled']+=scheduled;c['valid']+=len(reasons)-sum(bool(x) for x in reasons)
        c['valid_blocks']+=int(any(not x for x in reasons))
        c.update(x for x in reasons if x)
        for model,lines in values.items():
            if len(lines):
                arr=np.array(lines)
                self.pools[key,model][base].append((arr.sum(axis=0),len(arr)))
    def save(self,prefix=""):
        coverage=[];scores=[]
        for key,c in sorted(self.cover.items()):
            cohort,regime,src,mask,h=key
            group=dict(cohort=cohort,regime=regime,source=src,mask=mask,horizon_ticks=h)
            models=[model for (k,model) in self.pools if k==key]
            sc=self.pools[key,models[0]] if models else {}
            schedules=4 if cohort in ('A1','A2') else 2
            assert c['valid']+sum(c[k] for k in REASONS)==c['scheduled']
            coverage.append(dict(**group,assigned_scenarios=c['blocks']//schedules,eligible_scenarios=len(sc),
                                 assigned_blocks=c['blocks'],eligible_blocks=c['valid_blocks'],candidate_landmarks=c['scheduled'],
                                 valid_landmarks=c['valid'],**{k:c[k] for k in REASONS}))
            for model in models:
                pools=self.pools[key,model]
                if cohort=='A1':
                    v=sum(row[0] for blocks in pools.values() for row in blocks)/sum(row[1] for blocks in pools.values() for row in blocks)
                else:v=np.mean([np.mean([a/n for a,n in block],axis=0) for block in pools.values()],axis=0)
                scores.append(dict(**group,operator=model,mean_norm_position_m=v[0],mean_norm_velocity_m_s=v[1],
                              normalized_loss=v[2],tracking_weighted_score=v[3]))
        write(prefix+'forecast_coverage.csv',coverage);write(prefix+'forecast_scores.csv',scores)

def error_vector(pred,truth,scale=.5):
    ep,ev=np.linalg.norm(pred-truth,axis=1)
    return np.array([ep,ev,scale*((ep/.18)**2+(ev/.30)**2),4*ep**2+2*ev**2])

def archive_a(fs,cohort,regime,base,schedule,loaded,horizons=None):
    names=list(loaded);r=next(iter(loaded.values()))[1]
    origin=1680 if schedule[1]=='E' else 2040
    for h in (horizons if horizons is not None else ([20,180] if cohort=='A1' else [20,180,240])):
        issues={n:[] for n in names};values={n:[] for n in names}
        for tick in range(origin,origin+180,20):
            each={};reasons={}
            for n,(a,m,tel,_) in loaded.items():
                target=tick+(h or 240);c=m['contact_trigger_tick'];j=tick//20
                if not m['R88']['fork']:why='no_branch'
                elif c is not None and target>=c:why='contact'
                elif target>m['steps']:why='deadline'
                elif j>=len(tel['slot']):why='no_update'
                else:
                    why='';assert int(tel['slot'][j,0])==tick
                    def error_at(node):
                        truth=a['states'][tick+node,[13,14,16,17]].reshape(2,2)
                        return error_vector(tel['forecast'][j,1,node//20-1],truth,1.)
                    each[n]=error_at(h) if h else (sum(error_at(node) for node in range(20,241,20))+error_at(240))/13
                reasons[n]=why
            good=all(not v for v in reasons.values())
            for n in names:
                issues[n].append(reasons[n] or ('' if good else 'other_arm_missing'))
                if good:values[n].append(each[n])
        for n in names:fs.block(cohort,regime,n,'common_realized',h,base,9,issues[n],{n:values[n]})

def diagnostic(fs):
    d=read(BASE/'data/archived/R111/shadow_truth_evaluation.json')
    pref=read(BASE/'data/archived/R111/shadow_predictions_preregistered.json')
    assert len(pref['landmarks'])==len(d['rows'])==480
    grouped=defaultdict(list)
    for row in d['rows']:grouped[row['base'],row['contract'],row['arm']].append(row)
    mapping={'NO_ACTUAL_POST_LANDMARK':'no_update','ORIGINAL_NUMERIC_FALLBACK_OR_UNAVAILABLE_FIT':'unavailable_fit',
             'PAST_ORIGINAL_DEADLINE':'deadline','COMPETING_PLATFORM_CONTACT':'contact','MISSING_STATE_OR_COMPETING_TERMINATION':'missing_state'}
    for (base,sch,arm),rows in grouped.items():
        for h in (20,120,240):
            issues=[];values=defaultdict(list)
            for row in rows:
                cell=row['horizon_errors'][str(h)];why=cell.get('missing')
                issues.append('no_branch' if row['tick'] is None else mapping.get(why,''))
                if why:continue
                for name,metric in cell['models'].items():
                    ep,ev=metric['position'],metric['velocity']
                    v=[ep,ev,.5*((ep/.18)**2+(ev/.30)**2),4*ep**2+2*ev**2]
                    assert abs(v[2]-metric['normalized'])<1e-10
                    values[{'C':'CA','V':'CV','K':'K'}[name]].append(v)
            fs.block('D','N' if arm[0]=='N' else 'T',arm[-1].replace('C','CA'),'registered_feasible_precontact',h,base,6,issues,values)

def extension(fs,cohorts,base,arm,a,m):
    branch=m['motion_started'];end=m['steps'];ct=m['contact_trigger_tick']
    st=a['states'];o=a['outer'];fit=a['regression'];arrivals={int(k):i for i,k in enumerate(o[:,0])}
    src=arm[-1];regime='N' if arm[0]=='N' else 'T'
    prepared=[]
    for off in range(0,101,20):
        t=None if branch is None else branch+off
        j=arrivals.get(t);why='no_branch' if t is None else 'no_update' if j is None else 'unavailable_fit' if fit[j,0]!=1 else ''
        node_errors={}
        if not why:
            coeff=fit[j,6:].reshape(4,2)
            for op in 'CV':
                pred=forecast(coeff,op)
                for i,h in enumerate(range(20,241,20)):
                    if t+h<=end:node_errors[op,h]=error_vector(pred[i],st[t+h,[13,14,16,17]].reshape(2,2))
        prepared.append((t,why,node_errors))
    for mask in ('precontact','available_state','branch_available_state','latest_feasible_precontact'):
        subset=prepared[:1] if mask=='branch_available_state' else prepared
        horizons=[120] if mask=='latest_feasible_precontact' else [*range(20,241,20),0]
        for h in horizons:
            reasons=[];vals=defaultdict(list)
            last=h or 240
            for t,original,err in subset:
                why=original
                if not why:
                    if t+last>end-(156 if mask=='latest_feasible_precontact' else 0):why='deadline'
                    elif mask in ('precontact','latest_feasible_precontact') and ct is not None and t+last>=ct:why='contact'
                reasons.append(why)
                if why:continue
                for op,name in [('C','CA'),('V','CV')]:
                    if h:val=err[op,h]
                    else:val=(sum(err[op,k] for k in range(20,241,20))+err[op,240])/13
                    vals[name].append(val)
            for cohort in cohorts:fs.block(cohort,regime,{'C':'CA','V':'CV'}[src],mask,h,base,len(subset),reasons,vals)

