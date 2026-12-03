"""Verbatim numerical functions extracted from the listed frozen source."""

import numpy as np


def longest(mask):
    borders=np.flatnonzero(np.diff(np.r_[False,mask,False]))
    return int(np.max(borders[1::2]-borders[::2],initial=0))


def tilt(q):
    return np.degrees(np.arccos(np.clip(1.-2.*np.sum(q[...,0:2]**2,axis=-1),-1,1)))


def score(raw,meta):
    s,trace,c,mo,o=(raw[k] for k in ("states","physical","contacts","motors","outer"))
    assert len(trace)==len(mo)==meta["steps"] and len(s)==len(trace)+1
    assert np.array_equal(trace[:,0],np.arange(1,len(trace)+1)) and np.array_equal(mo[:,0],np.arange(len(mo)))
    assert np.max(mo[:,1:],initial=0)<=meta["physical"]["max_rpm"]+1e-12
    assert np.min(mo[:,1:],initial=0)>=0
    valid=(c[:,13]<=1e-8)|(c[:,14]>0)
    deck=valid&(c[:,1]==meta["physical"]["deck"])
    ground=valid&(c[:,1]==meta["physical"]["ground"])
    top=deck&(c[:,6]>=.95)&(np.abs(c[:,12]-.25)<=.002)
    assert np.array_equal(trace[:,2]>0,np.isin(trace[:,0],c[deck,0]))
    assert np.array_equal(trace[:,3]>0,np.isin(trace[:,0],c[top,0]))
    assert np.array_equal(trace[:,4]>0,np.isin(trace[:,0],c[ground,0]))
    deck_ticks=c[deck,0].astype(int)
    contact=int(min(deck_ticks)) if len(deck_ticks) else None
    angle=tilt(s[:,6:10])
    distance=np.linalg.norm(s[:,:2]-s[:,13:15],axis=1)
    delta_v=s[:,3:6]-s[:,16:19]
    xy_speed=np.linalg.norm(delta_v[:,:2],axis=1)
    if contact is None:
        first=None
    else:
        first=dict(tick=contact,t_s=contact/240,top=bool(np.any(c[top,0]==contact)),
             v_xy=float(xy_speed[contact-1]),vz_abs=float(abs(delta_v[contact-1,2])),
             distance=float(distance[contact]),tilt_degrees=float(angle[contact]))
    first_ok=bool(first and first["top"] and first["v_xy"]<=.3 and first["vz_abs"]<=.35
               and first["distance"]<=.18 and first["tilt_degrees"]<=15.)
    severe=dict(ground=bool(np.any(ground)),impact=bool(first and first["vz_abs"]>.6),
                tilt=longest(angle[1:]>60)>=24,numerical=bool(meta["numerical_termination"]))
    stable=longest((trace[:,3]>0)&(distance[1:]<=.18)&(xy_speed[1:]<=.15)&np.all(mo[:,1:]==0.,axis=1))
    success=first_ok and stable>=120 and not any(severe.values())
    had_descent=np.any(o[:,1]==1)
    interruptions=int(np.count_nonzero((o[:-1,1]==1)&(o[1:,1]==2))) if len(o)>1 else 0
    lost_related=int(np.count_nonzero((o[:-1,1]==1)&(o[1:,1]==2)&((o[1:,2].astype(int)&5)!=0))) if len(o)>1 else 0
    if success:
        failure=None
    elif severe["ground"] or severe["tilt"] or severe["numerical"]:
        failure="F6"
    elif first and not first_ok:
        failure="F4"
    elif first_ok:
        failure="F5"
    elif not had_descent:
        failure="F1"
    elif lost_related:
        failure="F2"
    else:
        failure="F3"
    source=raw["measurements"]
    rows=o[:,0].astype(int)
    clean=rows<len(s)
    estimates=s[rows[clean]]
    pending=[]
    recaptured=[]
    for i in range(1,len(source)):
        if source[i,1] and not source[i-1,1]:
            begin=source[i,0]
            nxt=o[(o[:,0]>=begin)&(o[:,1]==1),0]
            pending.append(begin/240)
            recaptured.append(float((nxt[0]-begin)/240) if len(nxt) else None)
    solver=o[:,18:23]
    solves=int(np.count_nonzero(solver[:,0]>=0))
    err=estimates[:,13:15]-o[clean,4:6]
    verr=estimates[:,16:18]-o[clean,6:8]
    return dict(success=bool(success),first_touch=first,touchdown_valid=first_ok,severe=severe,
        longest_stable_s=stable/240,stable_ticks=stable,failure=failure,
        ever_descended=bool(had_descent),interruption_count=interruptions,uncertainty_or_distance_loss_transitions=lost_related,
        final_xy_distance=float(distance[-1]),side_steps=len(set(c[deck&~top,0])),ground_steps=len(set(c[ground,0])),
        force_rectified_sum=float(np.sum(c[top,14])),noise_release=int(np.sum(source[:,1])),
        state_outer_seconds={str(x):int(np.count_nonzero(o[:,1]==x))/12 for x in (0,1,2)},
        states_physics_seconds={str(x):int(np.count_nonzero(trace[:,5]==x))/240 for x in (0,1,2,3,4)},
        max_age=float(np.max(o[:,11],initial=0)),pos_est_RMSE=float(np.sqrt(np.mean(np.sum(err**2,axis=-1)))),
        vel_est_RMSE=float(np.sqrt(np.mean(np.sum(verr**2,axis=-1)))),max_position_sigma=float(np.max(o[:,10],initial=0)),
        position_uncertainty_contract="iso independent axes; sigma=sqrt(P00)",
        dropout_recovery_tick_s=pending,after_reacquisition_to_descent_s=recaptured,
        max_applied_rpm=float(np.max(mo[:,1:],initial=0)),
        rotor_clipped_counts=int(np.count_nonzero(raw["inner"][:,9:13]!=raw["inner"][:,13:17])),
        deck_velocity_tracking_RMSE=float(np.sqrt(np.mean((s[1:,16]-trace[:,1])**2))),
        solves=solves,fallbacks=int(np.count_nonzero(solver[:,0]==0)),
        actual_solver_wall_s=float(np.sum(solver[:,-1])),
        max_proposed_constraint_violation=float(np.max(solver[:,3],initial=0)),CPU_seconds=meta["process_CPU"],wall_seconds=meta["wall"])
