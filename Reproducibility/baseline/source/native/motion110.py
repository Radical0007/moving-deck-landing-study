"""Only the exogenous slide-motor target uses the frozen time warp."""
import inspect
import math

import numpy as np

HZ=240
T=.5
OMEGA=2*math.pi/4


def warp(time,start):
    u=time-start
    if u<=0:
        return time,1.
    if u>=T:
        return start+u-.1*(u-T/2),.9
    r=u/T
    smooth=10*r**3-15*r**4+6*r**5
    integral=2.5*r**4-3*r**5+r**6
    return start+u-.1*T*integral,1-.1*smooth


def motor_value(original,tick,kind,phase,condition,start):
    time=tick/HZ
    if condition=="N" or start is None or tick<=start:
        return original(tick,kind,phase),time,1.
    assert condition=="L" and kind=="NONUNIFORM" and start>=120
    s,rate=warp(time,start/HZ)
    value=.6+.3*np.sin(OMEGA*s+phase)*rate
    assert np.isfinite(value) and .30-1e-12<=value<=.90+1e-12
    return value,s,rate


def motion_fixtures(flight,world,motor):
    source=inspect.getsource(motor)
    step=inspect.getsource(world.step)
    native=inspect.getsource(flight.one_episode)
    assert "ramp*(.6+.3*np.sin(2*np.pi*t/4+phase)" in source
    assert "p.VELOCITY_CONTROL,targetVelocity=v_command,force=50." in step and "p.stepSimulation" in step
    assert "sim.step(rpm,speed_command)" in native and "resetBasePositionAndOrientation" not in step
    start=1800
    times=(0,1,119,120,start-1,start,start+1,start+119,start+120,start+121,2879)
    for tick in times:
        default=flight.deck_command(tick,"NONUNIFORM",.4)
        assert default==motor_value(motor,tick,"NONUNIFORM",.4,"N",start)[0]
        assert default==motor_value(motor,tick,"NONUNIFORM",.4,"L",None)[0]
        if tick<=start:
            assert default==motor_value(motor,tick,"NONUNIFORM",.4,"L",start)[0]
    assert warp(start/HZ,start/HZ)==(start/HZ,1.)
    assert np.allclose(warp(start/HZ+T,start/HZ),(start/HZ+.95*T,.9),atol=1e-14,rtol=0)
    assert 10-15+6==1 and 2.5-3+1==.5 and 30-60+30==0
    periodic=lambda t:-(.3/OMEGA)*math.cos(OMEGA*warp(t,start/HZ)[0]+.4)
    for tick in (start,start+60,start+120,start+240):
        t=tick/HZ
        diff=(periodic(t+1e-5)-periodic(t-1e-5))/2e-5
        assert abs(diff-(motor_value(motor,tick,"NONUNIFORM",.4,"L",start)[0]-.6))<1e-9
    assert abs(delta(0,0,0,1)-1)<1e-15 and delta(0,1,0,0)==-1 and delta(1,1,0,0)==0
    return dict(phase_C2=True,position_amplitude_m=.3/OMEGA,velocity_chain_rule_verified=True,
        blank_branch_native=True,motion_value_tB_m_s=float(motor(start,"NONUNIFORM",.4)),
        actual_target_interface="p.VELOCITY_CONTROL",unchanged_motor_force_N=50,
        offset_drift_m_s=.6,original_startup_ramp_unchanged=True,no_direct_reset=True)


def delta(nc,nv,lc,lv):
    return (lv-lc)-(nv-nc)


def validate_drive(a,m,start):
    """Recompute the frozen command vector directly from the archived physical clock."""
    assert m["motion_started"]==start
    dt=np.arange(m["steps"])/240.
    ramp=np.minimum(1.,2*dt)
    warped=dt.copy()
    rate=np.ones_like(dt)
    if start is not None and m["factorial"][0]=="L":
        u=dt-start/240.
        blend=(u>0)&(u<.5)
        later=u>=.5
        r=u[blend]/.5
        warped[blend]-=.05*(2.5*r**4-3*r**5+r**6)
        rate[blend]-=.1*(10*r**3-15*r**4+6*r**5)
        warped[later]-=.1*(u[later]-.25)
        rate[later]=.9
    assert np.allclose(a["drive_phase"][:,0],warped,atol=1e-14,rtol=0)
    assert np.allclose(a["drive_phase"][:,1],rate,atol=1e-14,rtol=0)
    speed=ramp*ramp*(3.-2.*ramp)*(.6+.3*np.sin(2*np.pi*warped/4+m["phase"])*rate)
    assert np.max(np.abs(speed-a["physical_speed"]),initial=0)<1e-14
    assert m["operations"]["platform_drive"]==len(dt)
