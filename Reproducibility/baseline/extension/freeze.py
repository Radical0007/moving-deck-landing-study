"""Materialize the fixed roster and fingerprint every scientific input before collection."""
from pathlib import Path
from datetime import datetime,timezone
import json, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from landing_repro.records import checked_rosters, stream_seed, STREAMS, write_json, sha_file

def main():
    dest=ROOT/'protocols/extension';dest.mkdir(parents=True,exist_ok=True)
    historic=checked_rosters()
    old={s for p in historic.values() for i in p['identities'] for s in i['seeds'].values()}
    old_ids={i['fixed_seed'] for p in historic.values() for i in p['identities']}
    namespace='Drones-C3-fresh-independent-v1-20261130'
    rows=[]
    for j in range(1,41):
        base=730000000+j
        r=dict(id=f'C3-{j:02d}',index=base,fixed_seed=base,role='independent_confirmation',motion='NONUNIFORM',frequency=.25)
        r['seeds']={s:stream_seed(namespace,r,s) for s in STREAMS}
        assert base not in old_ids and not old.intersection(r['seeds'].values())
        old.update(r['seeds'].values());rows.append(r)
    cfg=[dict(id=k,margin=m,ticks=int(240*t),height=z) for k,m,t,z in [
        ('Baseline',.18,12,.70),('S1',.16,12,.70),('S2',.20,12,.70),
        ('S3',.18,11,.70),('S4',.18,13,.70),('S5',.18,12,.60),('S6',.18,12,.80)]]
    tasks=[]
    for conf in cfg:
        for i,r in enumerate(rows):
            if i>=20 and conf['id']!='Baseline':continue
            for contract in ('EE','LL'):
                for arm in ('NC','NV','LC','LV'):
                    tasks.append(dict(case_id=f"{r['id']}_{conf['id']}_{contract}_{arm}",base=r['fixed_seed'],
                               configuration=conf['id'],contract=contract,method=arm,batch='sensitivity' if i<20 else 'replication'))
    assert len(tasks)==1280
    plan=dict(timestamp_utc=datetime.now(timezone.utc).isoformat(),namespace=namespace,scenarios=rows,configurations=cfg,tasks=tasks,
      population='Independent phase, lateral offset, Gaussian observations within the archived one-axis simulator; EE and LL share each scenario draw.',
      primary='C3 Baseline only, 40 scenarios x two equally weighted schedules x four arms. Delta=(LV-LC)-(NV-NC). Positive mean confirmed if lower endpoint of two-sided 95% percentile scenario bootstrap exceeds zero. One-sided exact sign test for greater direction on nonzero effects is prespecified as a separate direction diagnostic, not an additional success gate.',
      inference=dict(seed=113301,draws=20000,bootstrap='PCG64, consecutive increasing numeric scenario IDs, percentile interpolation linear at .025 and .975, same complete scenario sampled jointly across arms, schedules and configurations.',leave='Drop one whole scenario; report min and max. Report all signs, absolute counts, joint concordance.'),
      sensitivity='Baseline+S1 through S6 on exactly the first twenty C3 IDs. All estimates and baseline-paired changes descriptive, not multiple confirmatory tests. The first 160 baseline flights are counted once. Baseline on the remaining twenty ID slots finishes the independent C3. No sequential monitoring of outcome effects.',
      geometry='Keep physical qualification at 0.18 m, actual contact speed/tilt/vertical criteria and support unchanged. Change only the supervisory position gate in S1/S2. For S5/S6 first admission still requires 0.70 m and recovery re-entry requires its configured target. Climbing never commands a descent if already above the recovery target.',
      duration='Run all cases to their actual 11,12,13 s horizons, with equal-prefix draws at different lengths. The motor command, MPC and supervisor receive no time-to-go. Latest feasible contact tick=end_tick-156. Distinguish actual unqualified contact, inadequate support after contact, impact flags, no contact and late qualified contact.',
      secondary='Per arm: completion; all exits and post-branch exits; first qualifying contact time and time margin conditional on contact with denominator; no-contact, late, qualified noncompletion, F4 and every severe flag; time above position threshold after branch; solver fallbacks. For NC and LC factual arms take six offsets 0:20:100 after the branch, predict 120 ticks ahead from the same saved fit with CA and CV. A target endpoint must be available and strictly before the first contact. Average eligible landmarks within block and blocks within scenario; compare with delta_N and delta_L. Missing horizon-specific cells are counted and not imputed.',
      integrity='Require identical pre-branch state, applied RPMs, released observations, bank, prior control, gate and regressions inside each four-arm block. Exposure requires a scheduled branch and an admitted post-branch operator at a real MPC update. Keep unexposed cases and numerical terminations in assigned denominators. Missing/corrupt output: retry only same identity/configuration, preserve failed attempt and withhold confirmation if still incomplete. No data-based sample size or parameter changes.',
      budget='One historical end-to-end rehearsal was approx 0.49 s on this host. Allow 1–3 s/flight, up to 64 core-minutes and roughly 2 GB traces plus copies. Use six independent single-BLAS-thread workers on 14 cores, 20 logical CPUs. All original seven settings and all forty IDs retained.',
      interpretation='A positive cross-regime difference addresses neither a standalone transition benefit nor global superiority. Failure classes describe outcomes. All six secondary settings are disclosed even if effects reverse.')
    write_json(dest/'plan.json',plan)
    files=[dest/'plan.json',ROOT/'config/rosters.json']+sorted((ROOT/'extension').glob('*.py'))+sorted((ROOT/'source/native').glob('*.py'))+sorted((ROOT/'landing_repro').glob('*.py'))+sorted((ROOT/'vendor').rglob('*.pyd'))
    seal=dict(sha256={f.relative_to(ROOT).as_posix():sha_file(f) for f in files})
    write_json(dest/'seal.json',seal)
    print('1280 unique flights;',sha_file(dest/'plan.json'),sha_file(dest/'seal.json'))
if __name__=='__main__':main()

