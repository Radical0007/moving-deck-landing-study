"""Synthetic arithmetic examples only; no native flight, estimator or controller."""
import json
import numpy as np
from event_clock import EventClock
from prefix_comparison import compare_series


def synthetic(n, c=10, interruptions=(), invalid=False, ground=None, early=False):
    state=np.zeros((n+1,19)); state[:,9]=1.
    geom=np.full((n,11),np.nan)
    rpm=np.ones((n,4))
    if c <= n:
        geom[c-1:,0]=1.
        rpm[c+36:]=0.
        if invalid: state[c,0]=.25
    for tick in interruptions: geom[tick-1,0]=np.nan
    if ground is not None: geom[ground-1,8]=0.
    phy=np.zeros((n,6)); phy[:,0]=np.arange(1,n+1)
    phy[:,2]=phy[:,3]=np.isfinite(geom[:,0]); phy[:,4]=np.isfinite(geom[:,8])
    raw=dict(states=state,physical=phy,motor_rpm=rpm,contact_witnesses=geom,gate=np.empty((0,13)))
    meta=dict(steps=n,deadline_ticks=n+int(early),numerical_termination=early,latch_tick=None,motion_started=None)
    return EventClock(raw,meta)


def run_fixtures(out):
    a=synthetic(200); last=synthetic(200,c=44); late=synthetic(200,c=45)
    interrupted=synthetic(250,interruptions=(90,)); invalid=synthetic(200,invalid=True)
    severe=synthetic(200,ground=185); early=synthetic(150,early=True)
    one=np.arange(4.); other=one.copy();other[2]+=1e-12
    timing_a=np.array([[0.,1.,.01]]); timing_b=np.array([[0.,1.,.07]])
    early_raises=False
    try: early.score(151)
    except ValueError: early_raises=True
    intervals=[(11,11),(12,11),(12,12),(13,11),(13,12),(13,13)]
    coeff=dict(NC=1,NV=-1,LC=-1,LV=1)
    flags={
        "same_trace_three_cutoffs":[a.prefix_success(k) for k in (100,165,200)]==[0,0,1],
        "contact_at_D_minus_156":last.contact==44 and last.support_complete==200 and last.prefix_success(200)==1,
        "contact_at_D_minus_155":late.contact==45 and late.prefix_success(200)==0,
        "119_vs_120":a.score(165)["stable_ticks"]==119 and a.score(166)["stable_ticks"]==120,
        "interrupted_support":interrupted.support_complete==210 and interrupted.prefix_success(209)==0,
        "first_unqualified_fixed":not invalid.qualified and invalid.score(200)["failure"]=="F4",
        "severe_can_revoke":severe.prefix_success(180)==1 and severe.prefix_success(185)==0,
        "same_contact_different_completion":interrupted.contact==a.contact and interrupted.support_complete!=a.support_complete,
        "cancel_for_zero_interaction":coeff["NC"]+coeff["NV"]==0,
        "same_score_different_command":a.prefix_success(200)==last.prefix_success(200) and compare_series((np.arange(4),one),(np.arange(4),other))["first_difference_tick"]==2,
        "numerical_vs_wall":compare_series((np.array([0]),timing_a[:,:-1]),(np.array([0]),timing_b[:,:-1]))["first_difference_tick"] is None and not np.array_equal(timing_a,timing_b),
        "early_censored":early_raises, "triangular":len(intervals)==6 and all(d<=h for h,d in intervals),
        "signed_contributions":sum(coeff[a]*v for a,v in dict(NC=2,NV=1,LC=1,LV=3).items())==(3-1)-(1-2),
    }
    p=out/"fixtures.json"
    p.write_text(json.dumps(flags,allow_nan=False),encoding="utf-8")
    flags["standard_json_roundtrip"]=json.loads(p.read_text(encoding="utf-8"))==flags
    p.write_text(json.dumps(flags,indent=2,allow_nan=False),encoding="utf-8")
    if not all(flags.values()): raise ValueError(f"Fixture failure {flags}")
    return flags
