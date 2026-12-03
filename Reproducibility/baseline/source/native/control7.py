"""Legal target filtering, shared descent supervision, and the two frozen outer controllers."""
import math
import time
import numpy as np
from scipy.optimize import Bounds,LinearConstraint,minimize

HZ=240
H=1/12
INNER=1/48
TOP=.25
TOUCH=TOP+.0125
SAFE=TOP+.45
ACC=2.
VEL=2.5
AX=ACC/np.sqrt(2)
VX=VEL/np.sqrt(2)

def clip_norm(x,cap):
    return x*min(1.,cap/max(np.linalg.norm(x),1e-15))

def estimator_matrices(order,h):
    A=np.array([[h**(j-i)/math.factorial(j-i) if j>=i else 0.
                 for j in range(order)] for i in range(order)])
    indices=np.arange(order-1,-1,-1)
    Q=np.array([[h**(i+j+1)/(math.factorial(i)*math.factorial(j)*(i+j+1)) for j in indices] for i in indices])
    return A,Q*(.5 if order==2 else 1.)

class MotionKF:
    def __init__(self,order):
        self.n=order
        self.A,self.Q=estimator_matrices(order,1/24)
        self.P=np.diag([.015**2,.25,1.][:order])
        self.x=np.zeros((order,2))
        self.last=None

    def ingest(self,tick,absolute_position):
        if self.last is None:
            assert absolute_position is not None and tick==0
            self.x[0]=absolute_position
            self.last=tick
            return
        self.x=self.A@self.x
        self.P=self.A@self.P@self.A.T+self.Q
        if absolute_position is None:
            return
        gain=self.P[:,0]/(self.P[0,0]+.015**2)
        self.x+=gain[:,None]*(absolute_position-self.x[0])
        F=np.eye(self.n)
        F[:,0]-=gain
        self.P=F@self.P@F.T+.015**2*np.outer(gain,gain)
        self.last=tick

    def state(self,tick):
        assert self.last is not None
        a=self.x[2].copy() if self.n==3 else np.zeros(2)
        return self.x[0].copy(),self.x[1].copy(),a,float(np.sqrt(self.P[0,0])),(tick-self.last)/HZ

class Supervisor:
    def __init__(self):
        self.state=0              # approach, descent, recover, ramp down, passive support
        self.zref=TOP+.8
        self.zvel=0.
        self.hold_ticks=0
        self.eligible_from=None
        self.reason=0

    def choose(self,tick,pos,vel,target):
        deck,speed,_,sigma,age=target
        margin=float(np.linalg.norm(deck-pos[:2]))+2*sigma
        vel_err=float(np.linalg.norm(speed-vel[:2]))
        self.reason=(int(margin>.18)+2*int(vel_err>.30)+4*int(age>.75))
        valid=tick>=720 and self.reason==0
        if not valid:
            self.eligible_from=None
        elif self.eligible_from is None:
            self.eligible_from=tick
        self.hold_ticks=tick-self.eligible_from if self.eligible_from is not None else 0
        if self.state==1 and not valid:
            self.state=2
        if self.state in (0,2) and self.hold_ticks>=60 and self.zref>=SAFE-1e-12:
            self.state=1
        before=self.zref
        if self.state==1:
            self.zref=max(TOUCH,before-.25*H)
        if self.state==2:
            self.zref=max(before,min(SAFE,before+.25*H))
        self.segment_z=before
        self.zvel=(self.zref-before)/H
        return margin,vel_err

    def ref(self,offset):
        return self.segment_z+offset*self.zvel,self.zvel

def cascade(target,pos,vel):
    deck,speed,acc,*_=target
    return clip_norm(acc+3*(deck-pos)+3*(speed-vel),ACC)

N=12
K=np.arange(1,N+1)[:,None]*H
V=H*np.tril(np.ones((N,N)))
P=H**2*np.maximum(0.,np.arange(N)[:,None]-np.arange(N)[None,:]+.5)
D=np.eye(N)-np.eye(N,k=-1)
W=np.r_[np.ones(N-1),2.][:,None]
A_VEL=np.kron(V,np.eye(2))
ACC_BOUNDS=Bounds(-AX*np.ones(2*N),AX*np.ones(2*N))

def bound_velocity(vel):
    max_change=AX*K
    lo=np.minimum(-VX,vel[None,:]+max_change)
    hi=np.maximum(VX,vel[None,:]-max_change)
    return lo,hi

def objective_factory(pos,vel,target,previous,future=None):
    deck,speed,acc,*_=target
    target_p,target_v=(deck+K*speed+.5*K*K*acc,speed+K*acc) if future is None else future
    p0=pos+K*vel-target_p
    v0=vel-target_v
    offset=np.vstack((previous,np.zeros((N-1,2))))
    def objective(x):
        u=x.reshape(N,2)
        perr=p0+P@u
        verr=v0+V@u
        step=D@u-offset
        cost=np.sum(W*(4*perr**2+2*verr**2))+.1*np.sum(u**2+step**2)
        grad=8*P.T@(W*perr)+4*V.T@(W*verr)+.2*(u+D.T@step)
        return float(cost),grad.ravel()
    return objective

class MPC:
    def __init__(self):
        self.warm=np.zeros((N,2))
        self.previous=np.zeros(2)

    def solve(self,pos,vel,target,count,fixture=False,future=None):
        lo,hi=bound_velocity(vel)
        delta=vel.copy()
        x0=np.empty((N,2))
        for i in range(N):
            low=np.maximum(-AX,(lo[i]-delta)/H)
            high=np.minimum(AX,(hi[i]-delta)/H)
            assert np.all(low-high<1e-9)
            x0[i]=np.clip(self.warm[i],low,high)
            delta+=H*x0[i]
        constraints=LinearConstraint(A_VEL,(lo-vel).ravel(),(hi-vel).ravel())
        count.add("fixture_solves" if fixture else "solves")
        start=time.perf_counter()
        found=minimize(objective_factory(pos,vel,target,self.previous,future),x0.ravel(),jac=True,method="SLSQP",
             bounds=ACC_BOUNDS,constraints=constraints,options={"maxiter":60,"ftol":1e-7,"disp":False})
        seq=found.x.reshape(N,2)
        predicted=vel+V@seq
        resid=float(max(np.max(np.abs(seq)-AX),np.max(lo-predicted),np.max(predicted-hi)))
        legal=bool(found.success and np.isfinite(seq).all() and resid<1e-7)
        accel=seq[0].copy() if legal else cascade(target,pos,vel)
        self.warm=np.vstack((seq[1:],seq[-1])) if legal else np.zeros((N,2))
        self.previous=accel
        return accel,(int(legal),int(found.status),int(found.nit),resid,time.perf_counter()-start),x0

def one_step(pos,vel,acc):
    # The same current-state one-inner-tick reference for all controllers.
    target_vel=clip_norm(vel+INNER*acc,VEL)
    target_pos=pos+.5*INNER*(vel+target_vel)
    return target_pos,target_vel

def observe_allowed(condition,tick):
    return condition=="HEALTHY" or not (840<=tick<1200 or 1680<=tick<2040)
