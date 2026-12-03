"""Only the diagnostic K arm can request the predeclared command residual."""
from math import pi

import numpy as np

from motion110 import warp

OMEGA=pi/2
AMP=.3/OMEGA
H=np.arange(1,13)/12


def reference(t,phase,variant,start):
    s,rate=warp(t,start) if variant=="L" else (t,1.)
    angle=OMEGA*s+phase
    return -AMP*np.cos(angle),.3*np.sin(angle)*rate


def residual(t,h,phase,variant,start):
    p,v=reference(t,phase,variant,start)
    future=np.array([reference(t+u,phase,variant,start) for u in h])
    return np.stack((future[:,0]-p-h*v,future[:,1]-v),axis=1)


def anchors(b,h):
    h=np.asarray(h)
    a,l,s,c=b
    p,v=a+c,l/4+OMEGA*s
    t=h[:,None]
    p_linear=p+t*v
    v_linear=np.broadcast_to(v,p_linear.shape)
    return np.stack((p_linear,v_linear),axis=1),-OMEGA**2*c


def preview(b,tick,h,phase,variant,start_tick):
    h=np.asarray(h)
    out,acc=anchors(b,h)
    # x is the sole nominal drive axis. Preserve the original C nuisance-axis term.
    out[:,:,0]+=residual(tick/240,h,phase,variant,start_tick/240)
    out[:,0,1]+=.5*h*h*acc[1]
    out[:,1,1]+=h*acc[1]
    return out


def permit(method,phase):
    if method not in ("NK","LK"):
        return None
    def invoke(b,t,h,start):
        assert start<=t and start>=120
        return preview(b,t,h,phase,method[0],start)
    return invoke


def fixtures():
    h=np.array([0.,1/12,.5,1.])
    b=np.arange(8.,dtype=float).reshape(4,2)/10
    p,v=anchors(b,h)[0][0]
    for method in ("NK","LK"):
        predicted=permit(method,.8)(b,1800,h,1800)
        assert np.array_equal(predicted[0,0],p) and np.array_equal(predicted[0,1],v)
        assert np.array_equal(predicted,preview(b,1800,h,.8,method[0],1800))
    assert all(permit(m,.8) is None for m in ("NC","NV","LC","LV"))
    x=lambda t: (.8*t+.15*t*t,.8+.30*t)
    t=7.5
    assert np.allclose([x(t+u)[0]-x(t)[0]-u*x(t)[1] for u in h],.15*h*h)
    assert np.allclose([x(t+u)[1]-x(t)[1] for u in h],.30*h)
    assert np.allclose([.8*(t+u)-.8*t-.8*u for u in h],0)
    assert not np.allclose(residual(t,h,.8,"N",t),residual(0,h,.8,"N",0))
    return dict(axis=[1,0,0],orthogonal_y_preserves_C=True,known_only_enabled_on_K=True,
       no_future_truth_interface=True,same_anchor=True,constant_velocity=True,constant_acceleration=True,absolute_time=True)
