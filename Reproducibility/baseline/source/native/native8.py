"""Native R05 CF2X Bullet physics; the new deck is a velocity-driven prismatic link."""
import time
import numpy as np
from native_bullet import p,CtrlAviary,DroneModel,Physics,fixed_scene_files
from native_position_feedforward import FeedforwardPID
from control6 import HZ,INNER,TOP,Supervisor,cascade,one_step,observe_allowed
from control7 import MPC
from filters7 import Bank, names_for, MPC_TICKS, SAVE_TICKS
from io8 import ROOT,seed,file,save,savez,sha,append,utc,PRIMARY,TRUE_ARMS
from factors8 import apply_true_interface

DURATION=2880
OBS_PERIOD=10
OUTER_PERIOD=20
INNER_PERIOD=5
RAMP=36
UP_NORMAL=.95
TOP_TOL=.002

class PhysicalDeck:
    def __init__(self,xyz):
        with fixed_scene_files():
            self.env=CtrlAviary(drone_model=DroneModel.CF2X,num_drones=1,initial_xyzs=np.array([xyz]),
                    initial_rpys=np.zeros((1,3)),physics=Physics.PYB,pyb_freq=HZ,ctrl_freq=48,
                    gui=False,record=False,obstacles=False,user_debug_gui=False,output_folder=str(ROOT/"tmp"))
        self.c=self.env.CLIENT
        self.uav=int(self.env.DRONE_IDS[0])
        self.ground=int(self.env.PLANE_ID)
        body=p.createCollisionShape(p.GEOM_BOX,halfExtents=[.25,.25,.025],physicsClientId=self.c)
        self.deck=p.createMultiBody(baseMass=0,basePosition=[0,0,0],linkMasses=[2.],
            linkCollisionShapeIndices=[body],linkVisualShapeIndices=[-1],linkPositions=[[0,0,TOP-.025]],
            linkOrientations=[[0,0,0,1]],linkInertialFramePositions=[[0,0,0]],linkInertialFrameOrientations=[[0,0,0,1]],
            linkParentIndices=[0],linkJointTypes=[p.JOINT_PRISMATIC],linkJointAxis=[[1,0,0]],physicsClientId=self.c)
        p.changeDynamics(self.deck,0,lateralFriction=.8,restitution=0,physicsClientId=self.c)
        assert p.getNumJoints(self.deck,physicsClientId=self.c)==1
        j=p.getJointInfo(self.deck,0,physicsClientId=self.c)
        assert j[2]==p.JOINT_PRISMATIC and j[13]==(1.,0.,0.)
        assert self.env.PYB_FREQ==240 and self.env.CTRL_FREQ==48 and self.env.M==.027
        assert p.getDynamicsInfo(self.deck,0,physicsClientId=self.c)[0]==2.
        raw_shapes=p.getCollisionShapeData(self.uav,-1,physicsClientId=self.c)
        actual_shapes=[[v.decode("utf-8",errors="replace") if isinstance(v,bytes) else v for v in row] for row in raw_shapes]
        self.spec={"vehicle":self.uav,"ground":self.ground,"deck":self.deck,"deck_link":0,
                   "drone_mass":self.env.M,"g":self.env.G,"kf":self.env.KF,"km":self.env.KM,"max_rpm":self.env.MAX_RPM,
                   "collision":actual_shapes,
                   "drone_dynamics":p.getDynamicsInfo(self.uav,-1,physicsClientId=self.c),
                   "deck_dynamics":p.getDynamicsInfo(self.deck,0,physicsClientId=self.c),
                   "prismatic_axis":j[13],"controller_hz":48,"physical_hz":240,
                   "deck_AABB":p.getAABB(self.deck,0,physicsClientId=self.c)}
        # Everything after the legal initial placement is an ordinary physics action.

    def __enter__(self):
        return self

    def __exit__(self,*error):
        self.env.close()

    def state(self):
        xyz,quaternion=p.getBasePositionAndOrientation(self.uav,physicsClientId=self.c)
        vel,omega=p.getBaseVelocity(self.uav,physicsClientId=self.c)
        d=p.getLinkState(self.deck,0,computeLinkVelocity=1,computeForwardKinematics=1,physicsClientId=self.c)
        deck=(*d[0][:2],d[0][2]+.025)
        return np.array((*xyz,*vel,*quaternion,*omega,*deck,*d[6]))

    def step(self,rpm,v_command):
        p.setJointMotorControl2(self.deck,0,p.VELOCITY_CONTROL,targetVelocity=v_command,force=50.,physicsClientId=self.c)
        self.env._physics(rpm,0)
        p.stepSimulation(physicsClientId=self.c)

    def contacts(self,tick):
        events=p.getContactPoints(bodyA=self.uav,physicsClientId=self.c)
        return [(tick,event[2],event[3],event[4],*event[7],*event[5],*event[6],
                 event[8],event[9],event[10],event[12]) for event in events]

def deck_command(tick,motion,phase):
    t=tick/HZ
    u=min(1.,2*t)
    ramp=u*u*(3.-2.*u)
    return ramp*(.6+.3*np.sin(2*np.pi*t/4+phase) if motion=="NONUNIFORM" else .6)

def as_contacts(rows):
    return np.asarray(rows,dtype=float).reshape(-1,17)

def contact_flags(contacts,deck,ground):
    good=(contacts[:,13]<=1e-8)|(contacts[:,14]>0)
    target=good&(contacts[:,1]==deck)
    top=target&(contacts[:,6]>=UP_NORMAL)&(np.abs(contacts[:,12]-TOP)<=TOP_TOL)
    earth=good&(contacts[:,1]==ground)
    return bool(target.any()),bool(top.any()),bool(earth.any())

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
    noise=np.random.default_rng(seed(row,"noise")).normal(0,.015,(288,3))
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

def physics_fixture(label,xyz,trajectory,steps,count):
    count.add("fixture_episodes")
    with PhysicalDeck(xyz) as sim:
        actual=[sim.state()]
        events=[]
        motors=[]
        for k in range(steps):
            accel=trajectory(k)
            count.add("fixture_phys")
            sim.step(np.zeros(4),accel)
            actual.append(sim.state())
            events.extend(sim.contacts(k+1))
            motors.append(accel)
        return np.asarray(actual),as_contacts(events),sim.spec,np.asarray(motors)
