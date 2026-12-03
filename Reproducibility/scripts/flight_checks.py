"""Physical endpoints, clocks, field-wise prefixes and aligned deadline rescoring."""
from collections import defaultdict
import numpy as np
from common import number

def acquisition(m,a):
    if "R83" in m:
        fork=m["R88"]["fork"]
        return (int(fork["first_consuming_tick"]) if fork else None, None, m["R83"]["recovery"])
    op=a["operator"]
    rec=op[op[:,3]>=0,3]
    d=m["latch_tick"]
    return (d+20 if d is not None else None, d, int(rec[0]) if len(rec) else None)

def held_intervals(a,ct,end):
    o=a["outer"];t=o[:,0].astype(int)
    return np.maximum(0,np.minimum(t+20, end if ct is None else ct)-t)

def flight_metrics(a,m,score,branch):
    o=a["outer"];t=o[:,0].astype(int);end=m["steps"];ct=score["contact_tick"]
    recovery=o[:,1]==2
    exits=t[1:][(o[:-1,1]==1)&(o[1:,1]==2)]
    dt=held_intervals(a,ct,end)
    solver=a.get("solver_outer",o)
    commanded=a["physical_speed"];errors=a["states"][1:,16]-commanded
    if branch is None:branch_mask=np.zeros(len(errors),bool)
    else:branch_mask=np.arange(len(errors))>=branch
    pre=np.arange(len(errors))<(ct if ct is not None else end)
    use=pre&branch_mask
    # A qualifying contact can still lack a completed support span.
    return dict(first_exit_tick=number(int(exits[0]) if len(exits) else None),exit_count=len(exits),
                recovery_s=np.sum(dt[recovery])/240,qualified_contact_tick=number(ct if score["qualifying_contact"] else None),
                support_margin_s=number((end-156-ct)/240 if score["qualifying_contact"] else None),
                actual_support_headroom_s=number((end-score["completion_tick"])/240 if score["success"] else None),
                longest_support_ticks=score["stable_ticks"],mpc_calls=len(o),solver_nonzero_status=int(np.sum(o[:,19]!=0)),
                fallback=int(np.sum(o[:,18]==0)),max_iterations=int(np.max(o[:,20])),
                recorded_solver_s=number(float(np.sum(solver[:,22])) if solver.shape[1]>22 else None),
                drive_precontact_samples=int(use.sum()),drive_signed_sum=float(errors[use].sum()),
                drive_sq_sum=float(errors[use]@errors[use]),drive_max_abs=number(float(np.max(abs(errors[use]))) if use.any() else None))

def verify_ramp(a,score):
    c=score["contact_tick"]
    if c is None:return
    rpm=a["motor_rpm"];idx=np.arange(c,len(rpm));fac=np.maximum(0.,1-(idx-c)/36.)
    np.testing.assert_array_equal(rpm[c:],fac[:,None]*rpm[c-1])
    if score["success"]:assert score["completion_tick"]>=c+156

def prefix_fields(a,m,tel,k,rd):
    end=m["steps"];k=end if k is None else k
    o=a["outer"];pre=o[:,0]<k;now=o[:,0]<=k;nm=min(k//10+1,len(a["measurement_released"]))
    fields=dict(state_vehicle_deck=a["states"][:k+1],applied_rpm=a["motor_rpm"][:k],deck_command=a["physical_speed"][:k],
                flags=a["physical_flags"][:k],contact_witness=a["contact_witnesses"][:k],potential_noise=a["noise"],
                delivered_measurement=a["measurement_xyz"][:nm],release=a["measurement_released"][:nm],
                previous_outer_control=o[pre,:22],requested_pid=a["inner_requested"][:(k+4)//5])
    if tel is not None:
        fields.update(applied_forecasts=tel["forecast"][pre],previous_optimizations=tel["controls"][pre],
                      previous_regression=tel["regression"][pre],bank_slice=tel["bank_slice"][pre])
        for key,v in m['R88']['prefix_hashes'].items():
            fields['original_digest_'+key]=np.frombuffer(v.encode(),dtype=np.uint8)
    else:
        fields.update(mixture_covariance=a["kalman"][:nm],model_diagnostics=a["bank"][:nm],
                      pid_input_output=a["inner"][a["inner"][:,0]<k],previous_forecast=a["forecast"][pre],
                      branch_fit=a["regression"][now],supervisor=a["gate"][now],previous_applied_operator=a["operator"][pre,2:])
        if "drive_phase" in a:fields["command_phase"]=a["drive_phase"][:k]
        if "snapshot" in a:
            fields["pre_solve_snapshot"]=a["snapshot"][now]
            fields["previous_solver_initial_and_final"]=a["lower"][pre]
    return fields

def difference(x,y):
    if x.shape!=y.shape:return False,None
    if np.array_equal(x,y,equal_nan=True):return True,0.
    if not np.array_equal(np.isfinite(x),np.isfinite(y)):return False,None
    m=np.isfinite(x)&np.isfinite(y)
    return False,float(np.max(np.abs(x[m].astype(float)-y[m].astype(float)),initial=0))

def prefix_report(records,field_report,block_rows,group):
    ref=records[0];base_fields=ref[3];issues=set()
    for _,cid,bound,other in records[1:]:
        if bound!=ref[2]:issues.add("branch_tick")
        for field,x in base_fields.items():
            ok,delta=difference(x,other[field]);items=field_report[group[0],field]
            items[0]+=1;items[1]+=int(ok)
            if delta is None:items[3]+=1
            else:items[2]=max(items[2],delta)
            if not ok:issues.add(field)
    block_rows.append(dict(cohort=group[0],config=group[1],scenario=group[2],schedule=group[3],approach=group[4],
                     flights=len(records),branch_tick=number(ref[2]),exact_recorded_fields=int(not issues),
                     differences="|".join(sorted(issues))))

def deadline_prefix(short,long,H):
    # State H is shared; action or sample at tick H belongs only to a continuing flight.
    report={}
    for key,s in short.items():
        x=long[key]
        if key=="contacts":v=x[x[:,0]<=H]
        else:v=x[:len(s)]
        if key=="solver_outer":s=s[:,:22];v=v[:,:22]
        ok,err=difference(s,v);report[key]=(ok,err)
    return report

def horizon_outcomes(a,m):
    s=a["states"];w=a["contact_witnesses"];rpm=a["motor_rpm"];n=len(rpm)
    distance=np.linalg.norm(s[:,:2]-s[:,13:15],axis=1)
    vel=s[:,3:6]-s[:,16:19];speed=np.linalg.norm(vel[:,:2],axis=1)
    tilt=np.rad2deg(np.arccos(np.clip(1-2*(s[:,6]**2+s[:,7]**2),-1,1)))
    top=np.isfinite(w[:,0]);touch=top|np.isfinite(w[:,4]);which=np.flatnonzero(touch)
    c=int(which[0]+1) if which.size else None
    support=top&(distance[1:]<=.18)&(speed[1:]<=.15)&(rpm==0).all(axis=1)
    def streak(mask,k):
        cum=np.r_[0,np.cumsum(mask)]
        out=np.zeros(len(mask)+1,bool);out[k:]=(cum[k:]-cum[:-k])==k
        return np.maximum.accumulate(out)
    qual=bool(c is not None and top[c-1] and distance[c]<=.18 and speed[c-1]<=.3 and abs(vel[c-1,2])<=.35 and tilt[c]<=15)
    severe=np.r_[False,np.maximum.accumulate(np.isfinite(w[:,8]))]|streak(tilt[1:]>60,24)
    if c is not None and abs(vel[c-1,2])>.6:severe[c:]=True
    if m["numerical_termination"]:severe[n]=True
    return qual & streak(support,120) & ~severe

