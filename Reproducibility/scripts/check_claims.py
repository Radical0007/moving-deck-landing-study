"""Regression checks leave assignments intact and challenge mechanisms against raw histories."""
import argparse,csv,hashlib,json
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from common import BASE,ROOT,REPRO,DATA,Archives,read,readrows,write

def run(raw):
    ar=Archives(raw);flights=readrows('flight_outcomes.csv');scores=readrows('forecast_scores.csv')
    assert len({r['case_id'] for r in flights})==len(flights)==len({tuple(r[k] for k in ('cohort','setting','scenario','schedule','motion','preview')) for r in flights})
    with (ROOT/'numerical_audit.csv').open(encoding='utf-8') as file:
        audit=[r for r in csv.DictReader(file) if not r['source'].startswith('Check:')]
    def audit_one(name,old,new,unit,source,precision=8):
        assert abs(float(old)-float(new))<=.5*10**-precision+1e-12,(name,old,new)
        audit.append(dict(quantity=name,baseline=old,recalculated=new,units=unit,source='Check: '+source,interpretation='Agrees at the displayed precision.'))
    recorded={(r['case_id'],int(r['tick'])):r for r in readrows('historical_F2_events.csv')}
    recovered=[];repeated=0;late=0;offset=None
    for r in flights:
        if r['failure'] not in ('F2','F5','F4'):continue
        if r['failure']=='F5' and r['setting']=='historical':
            late+=int(int(r['first_contact_tick'])>2724);continue
        if r['failure']=='F4':
            a,m,_,_=ar.load(r['case_id']);c=int(r['first_contact_tick']);offset=np.linalg.norm(a['states'][c,:2]-a['states'][c,13:15]);continue
        if r['failure']!='F2' or r['setting']!='historical':continue
        a,m,_,_=ar.load(r['case_id']);o=a['outer'];ex=o[1:][(o[:-1,1]==1)&(o[1:,1]==2)]
        repeated+=int(len(ex)>1)
        for j,z in enumerate(ex):
            key=r['case_id'],int(z[0]);old=recorded[key];mask=int(z[2]);assert mask==int(old['mask'])
            np.testing.assert_allclose(z[[12,13,10,11]],[float(old[x]) for x in ('margin_m','speed_m_s','sigma_m','age_s')],rtol=0,atol=1e-12)
            recovered.append((key,mask,j==0,j==len(ex)-1))
    assert set(k for k,*_ in recovered)==set(recorded)
    for name,old,new in [('all F2 exit events',809,len(recovered)),('F2 flights with repeated exits',296,repeated),('F2 age-bit exits',0,sum(bool(q[1]&4) for q in recovered)),('position only',629,sum(q[1]==1 for q in recovered)),('speed only',170,sum(q[1]==2 for q in recovered)),('position and speed',10,sum(q[1]==3 for q in recovered)),('F5 contacts after 2724',143,late)]:
        audit_one(name,old,new,'count','raw historical outer/event histories and independent endpoints')
    audit_one('widened margin unqualified contact offset',.18164,offset,'m','C3-15_S2_EE_LC state and first-contact tick',5)
    audit_one('new severe flags',0,sum(int(r['severe']) for r in flights if r['setting']!='historical'),'flights','full extension horizons')
    for g,reg,mask,src,h,op,expected,digits in [
        ('C3','N','precontact','CA','120','CA',.0218,4),('C3','N','precontact','CA','120','CV',.2061,4),
        ('C3','T','precontact','CA','120','CA',.0369,4),('C3','T','precontact','CA','120','CV',.1587,4),
        ('D','T','registered_feasible_precontact','CA','120','CA',.04231,5),('D','T','registered_feasible_precontact','CA','120','CV',.13971,5),('D','T','registered_feasible_precontact','CA','120','K',.00285,5)]:
        got=next(r for r in scores if (r['cohort'],r['regime'],r['mask'],r['source'],r['horizon_ticks'],r['operator'])==(g,reg,mask,src,h,op))
        audit_one(f'{g} {reg} {src}-source {op} {h} ticks',expected,float(got['normalized_loss']),'normalized loss','forecast_scores.csv',digits)
    # Alternative sources are evaluated separately even when compact errors happen to coincide.
    ranks=defaultdict(dict)
    for r in scores:
        if r['horizon_ticks'] in ('0','120') and r['source'] in ('CA','CV') and r['cohort'] in ('C3','Reference20','S1','S2','S3','S4','S5','S6'):
            key=tuple(r[k] for k in ('cohort','regime','source','mask','horizon_ticks'));ranks[key][r['operator']]=r
    write('forecast_ordering.csv',(dict(zip(('cohort','regime','source','mask','horizon_ticks'),key))|dict(normalized_CA_minus_CV=float(op['CA']['normalized_loss'])-float(op['CV']['normalized_loss']),tracking_CA_minus_CV=float(op['CA']['tracking_weighted_score'])-float(op['CV']['tracking_weighted_score'])) for key,op in sorted(ranks.items())))
    coverage=readrows('forecast_coverage.csv'); cc={(r['mask'],r['regime']):int(r['valid_landmarks']) for r in coverage if r['cohort']=='C3' and r['source']=='CA' and r['horizon_ticks']=='120'}
    audit.append(dict(quantity='C3 0.50 s target eligibility',baseline='Text said latest feasible contact. Frozen evaluator actually used horizon and precontact.',recalculated=f"Actual mask N/T {cc['precontact','N']}/{cc['precontact','T']}. Feasibility mask N/T {cc['latest_feasible_precontact','N']}/{cc['latest_feasible_precontact','T']}. Each denominator 480.",units='landmarks per regime',source='Check: extension task scorer and forecast_coverage.csv',interpretation='Corrected methods. Original estimates and primary binary interaction are unchanged.'))
    # Verify all seal entries, the pre-specified subset and its three time-aligned configurations.
    for path,hexdigest in read(BASE/'protocols/extension/seal.json')['sha256'].items():assert hashlib.sha256((BASE/path).read_bytes()).hexdigest()==hexdigest,path
    plan=read(BASE/'protocols/extension/plan.json');cfg={x['id']:x for x in plan['configurations']}
    for other in ('S3','S4'):assert (cfg['Baseline']['margin'],cfg['Baseline']['height'])==(cfg[other]['margin'],cfg[other]['height'])
    ext=[r for r in flights if r['setting']!='historical']; start={r['fixed_seed'] for r in plan['scenarios'][:20]}
    for s in ['S1','S2','S3','S4','S5','S6']:assert {int(r['scenario']) for r in ext if r['setting']==s}==start
    for r in ext:
        assert int(r['tR'])=={'EE':1680,'LL':2040}[r['schedule']]
        if r['reached_branch']=='1':assert int(r['tR'])<=int(r['tD']) and int(r['branch_tick'])==int(r['tD'])+20
    for row in readrows('deadline_prefix_pairs.csv'):assert row['mismatches']=='' and row['checked_fields']=='23'
    for row in readrows('prefix_fields.csv'):assert int(row['equal'])==int(row['comparisons']) and float(row['max_abs_difference'])==0
    rrows=readrows('reconstructed_prefix_states.csv')
    for col in ('max_bank_abs','max_accel_or_flag_abs','max_rpm_abs'):assert max(float(r[col]) for r in rrows)==0
    with (ROOT/'numerical_audit.csv').open('w',encoding='utf-8',newline='') as file:
        w=csv.DictWriter(file,fieldnames=list(audit[0]));w.writeheader();w.writerows(audit)
    summary=dict(unique_flights=len(flights),numerical_audit_rows=len(audit),recorded_prefix_blocks=len(readrows('prefix_blocks.csv')),internal_replay_blocks=len(rrows),deadline_flight_comparisons=len(readrows('deadline_prefix_pairs.csv')),deadline_fields=23,horizon_ticks_scored=len(readrows('deadline_curve.csv')),scalar_score_rows=len(scores),coverage_rows=len(coverage),F2_exits_recomputed=len(recovered),ramp_flights_with_contact=sum(bool(r['first_contact_tick']) for r in flights),new_severe=sum(int(r['severe']) for r in ext))
    (REPRO/'provenance/scientific_checks.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(summary)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--raw',type=Path,default=ROOT/'Raw');run(ap.parse_args().raw)

