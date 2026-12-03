"""Historical native episode, with the noise array sized to the fixed mission duration."""
import time
import numpy as np
from native8 import (
    DURATION, OBS_PERIOD, OUTER_PERIOD, INNER_PERIOD, RAMP, TOP, HZ, INNER,
    ROOT, seed, file, save, savez, sha, append, utc, PRIMARY, TRUE_ARMS,
    Bank, MPC, Supervisor, FeedforwardPID, PhysicalDeck, observe_allowed, deck_command,
    contact_flags, as_contacts, names_for, apply_true_interface, SAVE_TICKS, MPC_TICKS,
    cascade, one_step, DroneModel
)

def one_episode(row,condition,method,trace_id,count):
    from datetime import datetime,timezone
    from io8 import read,AUTH
    assert datetime.now(timezone.utc)<datetime.fromisoformat(read(AUTH)["hard_utc"])
    assert not file(trace_id,"json").exists() and not file(trace_id,"npz").exists()
    count.add("episodes")
    privileged=method.startswith("TRUE-")
    is_mpc=method.endswith("-MPC")
    if is_mpc:
        count.add("mpc_episodes")
    append(ROOT/"ledger/episode_attempts.jsonl",dict(episode=trace_id,id=row["id"],condition=condition,method=method,
           start_UTC=utc(),privileged=privileged,uses_mpc=is_mpc))
    cpu,wall=time.process_time(),time.perf_counter()
    noise=np.random.default_rng(seed(row,"noise")).normal(0,.015,((DURATION+OBS_PERIOD-1)//OBS_PERIOD,3))
    x0=-.5
    y0=np.random.default_rng(seed(row,"initial_y")).uniform(-.2,.2)
    phase=np.random.default_rng(seed(row,"phase")).uniform(0,2*np.pi)
    uses_shadow=method in TRUE_ARMS
    filt=Bank(names_for(PRIMARY if uses_shadow else method)) if uses_shadow or not privileged else None
    mpc=MPC() if is_mpc else None
    sup=Supervisor()
    outer_log=[]
    measurements=[]
    physical=[]
    motor_rows=[]
    contact_events=[]
    commands=[]
    contact_tick=None
    rpm=np.zeros(4)
    requested=rpm.copy()
    first_rpm=rpm.copy()
    unsafe_nonfinite=False
    kalman=[]
    bank=[]
    predictions=[]
    shadow_predictions=[]
    with PhysicalDeck([x0,y0,TOP+.8]) as sim:
        controller=FeedforwardPID(drone_model=DroneModel.CF2X)
        native=sim.spec
        row0=sim.state()
        states=[row0]
        prior_deck_vel=row0[16:18]
        for tick in range(DURATION):
            current=states[-1]
            xyz,vel,q,omega=current[:3],current[3:6],current[6:10],current[10:13]
            deck,deck_vel=current[13:16],current[16:19]
            if tick%OBS_PERIOD==0:
                released=observe_allowed(condition,tick)
                idx=tick//OBS_PERIOD
                # The driver keeps noise and truth outside both legal policy classes.
                observed=deck-xyz+noise[idx] if released else None
                r=observed if released else np.zeros(3)
                measurements.append([tick,int(released),*r,idx])
                if filt is not None:
                    filt.ingest(tick,None if observed is None else observed[:2]+xyz[:2])
                    diag,individual=filt.diagnostic()
                    kalman.append(diag)
                    bank.append(individual)
                if tick in (720,1200,1680,2160):
                    if privileged:
                        dt=SAVE_TICKS[:,None]/24
                        acc=(deck_vel[:2]-prior_deck_vel)*HZ
                        fp=deck[:2]+dt*deck_vel[:2]+.5*dt**2*acc
                        fv=deck_vel[:2]+dt*acc
                    else:
                        fp,fv=filt.future(SAVE_TICKS)
                    predictions.extend([[tick,int(k)*10,*pp,*vv] for k,pp,vv in zip(SAVE_TICKS,fp,fv)])
                    if uses_shadow:
                        sp,sv=filt.future(SAVE_TICKS)
                        shadow_predictions.extend([[tick,int(k)*10,*pp,*vv] for k,pp,vv in zip(SAVE_TICKS,sp,sv)])
            if contact_tick is None:
                if tick%OUTER_PERIOD==0:
                    if privileged:
                        truth=(deck[:2].copy(),deck_vel[:2].copy(),(deck_vel[:2]-prior_deck_vel)*HZ)
                        target=apply_true_interface(method,truth,filt.state(tick) if uses_shadow else None)
                    else:
                        target=filt.state(tick)
                    count.add("outer")
                    if mpc:
                        future=filt.future(MPC_TICKS) if not privileged and len(filt.names)>1 else None
                        accel,solver,_=mpc.solve(xyz[:2],vel[:2],target,count,future=future)
                    else:
                        accel=cascade(target,xyz[:2],vel[:2])
                        solver=(-1,0,0,0.,0.)
                    margin,speed=sup.choose(tick,xyz,vel,target)
                    xy,vv,aa,sigma,age=target
                    outer_log.append([tick,sup.state,sup.reason,sup.hold_ticks,*xy,*vv,*aa,sigma,age,
                                      margin,speed,*accel,sup.zref,sup.zvel,*solver])
                if tick%INNER_PERIOD==0:
                    ref_xy,ref_v=one_step(xyz[:2],vel[:2],accel)
                    z,vz=sup.ref((tick%OUTER_PERIOD)/HZ)
                    position=np.array([*ref_xy,z])
                    velocity=np.array([*ref_v,vz])
                    controller.feedforward_force=sim.env.M*np.array([*accel,0.])
                    requested=controller.computeControl(control_timestep=INNER,cur_pos=xyz,cur_quat=q,cur_vel=vel,cur_ang_vel=omega,
                                    target_pos=position,target_vel=velocity,target_rpy=np.zeros(3))[0]
                    rpm=np.clip(requested,0.,sim.env.MAX_RPM)
                    commands.append([tick,*position,*velocity,*accel,*requested,*rpm])
            else:
                ramp=max(0.,1-(tick-contact_tick)/RAMP)
                rpm=first_rpm*ramp
                sup.state=3 if ramp>0 else 4
            if not np.isfinite(rpm).all():
                unsafe_nonfinite=True
                break
            speed_command=deck_command(tick,row["motion"],phase)
            count.add("phys")
            sim.step(rpm,speed_command)
            nxt=sim.state()
            events=sim.contacts(tick+1)
            contact_events.extend(events)
            flags=contact_flags(as_contacts(events),sim.deck,sim.ground)
            physical.append([tick+1,speed_command,*flags,sup.state])
            motor_rows.append([tick,*rpm])
            states.append(nxt)
            if not np.isfinite(nxt).all():
                unsafe_nonfinite=True
                break
            if contact_tick is None and flags[0]:
                contact_tick=tick+1
                first_rpm=rpm.copy()
            prior_deck_vel=deck_vel[:2].copy()
    data=savez(file(trace_id,"npz"),states=np.asarray(states),physical=np.asarray(physical),
        contacts=as_contacts(contact_events),motors=np.asarray(motor_rows),measurements=np.asarray(measurements),
        outer=np.asarray(outer_log),inner=np.asarray(commands),noise=noise,
        kalman=np.asarray(kalman),bank=np.asarray(bank),predictions=np.asarray(predictions).reshape(-1,6),
        shadow_predictions=np.asarray(shadow_predictions).reshape(-1,6))
    record=save(file(trace_id,"json"),dict(episode=trace_id,id=row["id"],role=row["role"],motion=row["motion"],condition=condition,
            method=method,privileged=privileged,periodic_shadow=uses_shadow,replay=bool(row.get("replay")),initial_y=y0,phase=phase,
            physical= native,steps=len(physical),outer=len(outer_log),motion_motor_force_limit_N=50,
            contact_trigger_tick=contact_tick,numerical_termination=unsafe_nonfinite,
            obs_count=sum(int(x[1]) for x in measurements),process_CPU=time.process_time()-cpu,wall=time.perf_counter()-wall,
            raw_sha256=sha(data)))
    print(trace_id,len(physical),"steps; contact",contact_tick,flush=True)
    return data,record

