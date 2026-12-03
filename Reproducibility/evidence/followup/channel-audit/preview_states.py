"""Classify the saved factual preview independently of the ambiguous applied=0 code."""
from collections import Counter
import numpy as np
from landing_repro import operators


def stored_coefficient_reference(coef,bits):
    h=operators.H;omega=operators.OMEGA
    if bits=="H":
        phase=omega*h
        position_basis=np.column_stack((np.ones(len(h)),h/4,np.sin(phase),np.cos(phase)))
        velocity_basis=np.column_stack((np.zeros(len(h)),np.full(len(h),.25),omega*np.cos(phase),-omega*np.sin(phase)))
        return np.stack((position_basis@coef,velocity_basis@coef),axis=1)
    p0,v0,a0=coef[0]+coef[3],coef[1]/4+omega*coef[2],-omega*omega*coef[3]
    dt=h[:,None]
    pos=p0+dt*v0+.5*dt*dt*a0 if bits[0]=="1" else p0+dt*v0
    vel=v0+dt*a0 if bits[1]=="1" else np.broadcast_to(v0,pos.shape)
    return np.stack((pos,vel),axis=1)


def legal_clock(measurements, outer):
    """Reconstruct the two recorded observation gaps, using no fitted model or simulated state."""
    rt=measurements[measurements[:,1]==1,0].astype(int)
    now=outer[:,0].astype(int)
    slots=np.searchsorted(rt,now,side="right")-1
    last=np.full(len(now),-1,dtype=int)
    have=slots>=0
    last[have]=rt[slots[have]]
    fresh=(last>=0)&(outer[:,11]<=.75)
    drop=np.flatnonzero(np.r_[False,fresh[:-1]] & ~fresh)
    activation=int(now[drop[1]]) if len(drop)>=2 else None
    after=np.flatnonzero((last>activation)&(now>=activation)) if activation is not None else []
    recovery=int(last[after[0]]) if len(after) else None
    return activation,recovery


def factual_contract(raw,meta,arm):
    reg=raw["regression"];op=raw["operator"];use=raw["channel_use"];f=raw["forecast"];outer=raw["outer"]
    activation,recovery=legal_clock(raw["measurements"],outer)
    tb=meta["motion_started"];counts=Counter();nodes=0;max_error=0.;ranges=[];diff_by_state={};known=None;raw_diff_H=0
    for j,row in enumerate(reg):
        tick=int(outer[j,0]);state=row[0];applied=int(op[j,2]);has_recovery=recovery is not None and tick>=recovery
        assert int(op[j,3])==(recovery if has_recovery else -1)
        after=tb is not None and tick>=tb
        if activation is None or tick<activation:
            status="BASELINE_INACTIVE";target=f[j,0];expected_applied=0
            assert np.isnan(state)
        elif state==-1:
            status="BASELINE_FIT_REJECTED";target=f[j,0];expected_applied=0
        else:
            assert state==1 and row[1]>=8 and row[2]==4 and 0<row[3]<=10000 and np.isfinite(row[6:]).all()
            coef=row[6:].reshape(4,2)
            if not has_recovery:
                status="VALID_H_BEFORE_RECOVERY";target=stored_coefficient_reference(coef,"H");expected_applied=0
            elif not after:
                status="VALID_C_AFTER_RECOVERY_BEFORE_CHANNEL_SWITCH";target=stored_coefficient_reference(coef,"11");expected_applied=1
            else:
                bits=arm[1:]
                target=stored_coefficient_reference(coef,bits)
                status="VALID_POST_BRANCH_"+bits;expected_applied=1 if bits[0]=="1" else 2
            nodes+=len(target)
        expected_use=bool(has_recovery and after and state==1)
        assert bool(use[j,1])==expected_use and expected_applied==applied
        assert (tuple(use[j,2:])==tuple(map(int,arm[1:]))) if expected_use else (tuple(use[j,2:])==(-1,-1))
        diff=float(np.max(np.abs(target-f[j,1])))
        if not np.array_equal(target,f[j,1],equal_nan=True):
            first_bad=np.argwhere(target!=f[j,1])[0].tolist()
            raise ValueError(f"Factual preview mismatch {arm} tick {tick}: {status}, node/component/axis {first_bad}, max {diff}")
        max_error=max(max_error,diff);counts[status]+=1
        if status=="VALID_H_BEFORE_RECOVERY" and not np.array_equal(f[j,0],f[j,1]):raw_diff_H+=1
        if meta.get("episode")=="LF02-01_EE_N00" and tick==1500:
            known=dict(tick=tick,status=status,rank=int(row[2]),used_rows=int(row[1]),
                       fitted_consumed_max_abs=diff,base_consumed_max_abs=float(np.max(np.abs(f[j,0]-f[j,1]))))
        high=diff_by_state.setdefault(status,[0.,0.])
        for component in (0,1):high[component]=max(high[component],float(np.max(np.abs(target[:,component]-f[j,1,:,component]))))
        if ranges and ranges[-1]["source"]==status:
            ranges[-1]["last_tick"]=tick;ranges[-1]["rows"]+=1
        else:
            ranges.append(dict(source=status,first_tick=tick,last_tick=tick,rows=1))
    return dict(activation=activation,recovery=recovery,outer_records=len(outer),factual_nodes_from_saved_fit=nodes,
                states=dict(counts),ranges=ranges,max_abs_error=max_error,max_position_velocity_error=diff_by_state,
                pre_H_difference_from_raw=raw_diff_H,known_witness=known)
