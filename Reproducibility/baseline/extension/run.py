"""Run a sealed single-factor trial roster through the original rigid-body loop."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, redirect_stdout
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from importlib import import_module
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from landing_repro import runtime
from landing_repro.records import read_json, write_json, sha_file
from landing_repro.simulation import bind
from extension.episode_driver import run_episode

def supervisor(original, config):
    import numpy as np
    from control6 import H, TOUCH
    class StudySupervisor(original):
        def choose(self,tick,pos,vel,target):
            deck,speed,_,sigma,age=target
            margin=float(np.linalg.norm(deck-pos[:2]))+2*sigma
            velocity=float(np.linalg.norm(speed-vel[:2]))
            self.reason=int(margin>config['margin'])+2*int(velocity>.30)+4*int(age>.75)
            valid=tick>=720 and self.reason==0
            if not valid:
                self.eligible_from=None
            elif self.eligible_from is None:
                self.eligible_from=tick
            self.hold_ticks=tick-self.eligible_from if self.eligible_from is not None else 0
            if self.state==1 and not valid:
                self.state=2
            entry_height=.70 if self.state==0 else config['height']
            if self.state in (0,2) and self.hold_ticks>=60 and self.zref>=entry_height-1e-12:
                self.state=1
            before=self.zref
            if self.state==1:
                self.zref=max(TOUCH,before-.25*H)
            if self.state==2:
                self.zref=max(before,min(config['height'],before+.25*H))
            self.segment_z=before
            self.zvel=(self.zref-before)/H
            return margin,velocity
    return StudySupervisor

def run_task(args):
    task,row,config,namespace,assets,directory=args
    dest=Path(directory);case=task['case_id'];final=dest/'cases'/case
    if (final/'result.json').exists():
        result=read_json(final/'result.json')
        assert result['raw_sha256']==sha_file(final/'raw'/(case+'.npz'))
        return case
    attempt=Path(tempfile.mkdtemp(prefix=case+'-',dir=dest/'attempts'))
    for n in ('raw','ledger','tmp'):(attempt/n).mkdir()
    native,_=runtime.load(assets)
    flight=import_module('extension.flight')
    io=import_module('io8')
    with (attempt/'execution.log').open('w',encoding='utf8') as log,redirect_stdout(log),ExitStack() as stack:
        stack.enter_context(bind(io,dict(ROOT=attempt,AUTH=dest/'run.json',NS=namespace)))
        stack.enter_context(bind(native,dict(ROOT=attempt)))
        stack.enter_context(bind(flight,dict(ROOT=attempt,DURATION=config['ticks'],Supervisor=supervisor(native.Supervisor, config))))
        result=run_episode(flight,io,row,task,config)
        write_json(attempt/'result.json',result)
    attempt.rename(final)
    return case

def paths_ok():
    plan=ROOT/'protocols/extension/plan.json'
    sealed=read_json(plan.with_name('seal.json'))
    for rel,expected in sealed['sha256'].items():
        if sha_file(ROOT/rel)!=expected:raise ValueError('Frozen input differs: '+rel)
    return read_json(plan)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets',required=True,type=Path)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--workers',type=int,default=6)
    parser.add_argument('--stage',choices=['sensitivity','replication','all'],default='all')
    opts=parser.parse_args()
    plan=paths_ok();dest=opts.out.resolve()
    dest.mkdir(exist_ok=True,parents=True)
    for name in ('cases','attempts'):(dest/name).mkdir(exist_ok=True)
    if not (dest/'run.json').exists():
        write_json(dest/'run.json',dict(start=datetime.now(timezone.utc).isoformat(),
            hard_utc=(datetime.now(timezone.utc)+timedelta(days=7)).isoformat(),
            plan_sha256=sha_file(ROOT/'protocols/extension/plan.json')))
    assert read_json(dest/'run.json')['plan_sha256']==sha_file(ROOT/'protocols/extension/plan.json')
    runtime.stage_assets(opts.assets)
    rows={x['fixed_seed']:x for x in plan['scenarios']}; cfg={x['id']:x for x in plan['configurations']}
    all_tasks=[(t,rows[t['base']],cfg[t['configuration']],plan['namespace'],str(opts.assets.resolve()),str(dest))
               for t in plan['tasks'] if opts.stage=='all' or t['batch']==opts.stage]
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
    with ProcessPoolExecutor(max_workers=opts.workers) as pool:
        for j,_ in enumerate(pool.map(run_task,all_tasks,chunksize=2),1):
            if j%160==0 or j==len(all_tasks):print(f'{j}/{len(all_tasks)} complete',flush=True)
if __name__=='__main__':main()

