"""Offline deterministic replay of hidden controller states on audited common inputs."""
import argparse, hashlib, json, os, tempfile, warnings
from pathlib import Path
import numpy as np
from common import Archives,ROOT,REPRO,readrows,write
from landing_repro import runtime
from landing_repro.simulation import Operations

def digest(values):
    h=hashlib.sha256()
    for v in values:h.update(np.ascontiguousarray(v,dtype='<f8').tobytes())
    return h.hexdigest()

def replay(flight,a,m,branch):
    state=a['states'];mass=m['physical']['drone_mass'];end=m['steps'];k=int(branch) if branch!='' else end
    bank=flight.Bank(flight.names_for(flight.PRIMARY));mpc=flight.MPC();ops=Operations()
    pid=flight.FeedforwardPID(drone_model=flight.DroneModel.CF2X)
    maxima=[0.,0.,0.]; counts=[0,0,0]
    def check(i,l,r):
        np.testing.assert_allclose(l,r,rtol=0,atol=[1e-11,1e-10,1e-8][i],equal_nan=True)
        delta=np.asarray(l)-r;finite=np.isfinite(delta)
        if finite.any():maxima[i]=max(maxima[i],float(np.max(abs(delta[finite]))))
        counts[i]+=1
    for j,released in enumerate(a['measurement_released']):
        tick=10*j
        if tick>k:break
        obs=a['measurement_xyz'][j,:2]+state[tick,:2] if released else None
        bank.ingest(tick,obs)
        diag,ind=bank.diagnostic()
        check(0,diag,a['kalman'][j]);check(0,ind,a['bank'][j])
    for j,row in enumerate(a['outer']):
        tick=int(row[0])
        if tick>=k:break
        cur=state[tick];pred=a['forecast'][j,1];target=(row[4:6],row[6:8],row[8:10],row[10],row[11])
        accel,status,_=mpc.solve(cur[:2],cur[3:5],target,ops,future=(pred[:,0],pred[:,1]))
        check(1,accel,row[14:16]);check(1,status[:3],row[18:21])
    for row in a['inner']:
        tick=int(row[0])
        if tick>=k:break
        cur=state[tick];pid.feedforward_force=mass*np.array([*row[7:9],0.])
        rpm=pid.computeControl(control_timestep=flight.INNER,cur_pos=cur[:3],cur_quat=cur[6:10],cur_vel=cur[3:6],cur_ang_vel=cur[10:13],target_pos=row[1:4],target_vel=row[4:7],target_rpy=np.zeros(3))[0]
        check(2,rpm,row[9:13])
    return dict(boundary_tick=k,bank_diagnostic_arrays=counts[0],mpc_checks=counts[1],pid_updates=counts[2],max_bank_abs=maxima[0],max_accel_or_flag_abs=maxima[1],max_rpm_abs=maxima[2],bank_internal_sha256=digest([bank.weights,*[z for c in bank.components for z in [c.x,c.P]]]),mpc_internal_sha256=digest([mpc.warm,mpc.previous]),pid_internal_sha256=digest([pid.integral_pos_e,pid.integral_rpy_e,pid.last_rpy]))
def run(raw,assets,limit=None):
    warnings.filterwarnings('ignore',message='Values in x were outside bounds during a minimize step, clipping to bounds',category=RuntimeWarning,module=r'scipy\.optimize\._slsqp_py')
    flight,_=runtime.load(assets)
    ar=Archives(raw);records=readrows('flight_outcomes.csv');groups={}
    for r in records:
        c=r['cohort']
        if c in ('A1','A2'):continue
        key=('C2/D' if c in ('C2','D') else c,r['setting'],r['scenario'],r['schedule'],r['preview'][0] if c in ('B0','B1') else 'all')
        groups.setdefault(key,[]).append(r)
    rows=[]
    for i,(key,items) in enumerate(sorted(groups.items())):
        if limit and i>=limit:break
        item=items[0];a,m,_,_=ar.load(item['case_id'])
        row=replay(flight,a,m,item['branch_tick'])
        rows.append(dict(zip(('cohort','setting','scenario','schedule','approach'),key))|dict(source_case=item['case_id'],linked_arms=len(items),**row))
        if len(rows)%100==0:print('Verified blocks',len(rows),flush=True)
    if not limit:
        write('reconstructed_prefix_states.csv',rows)
        import pybullet
        with flight.PhysicalDeck([-.5,0,1.05]) as sim:
            prm=pybullet.getPhysicsEngineParameters(physicsClientId=sim.env.CLIENT)
        (REPRO/'provenance'/'pinned_engine_query.json').write_text(json.dumps(prm,indent=2)+'\n',encoding='utf-8')
    print(len(rows),rows[0],flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--raw',type=Path,default=ROOT/'Raw');ap.add_argument('--assets',type=Path);ap.add_argument('--limit',type=int);opts=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix='drones_revision_',dir=os.environ.get('PUBLIC')) as tmp:
        run(opts.raw,opts.assets or Path(tmp),opts.limit)

