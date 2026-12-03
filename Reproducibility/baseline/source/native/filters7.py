"""Frozen continuous models and causal parallel Kalman filter bank."""
from functools import lru_cache
from dataclasses import dataclass
import numpy as np
from scipy.linalg import expm
from scipy.special import logsumexp
from control6 import estimator_matrices, HZ

DELTA=1/24
R=.015**2
MPC_TICKS=np.arange(1,13)*2
SAVE_TICKS=np.array([6,12,24])
NAMES=("CV","CA-q0.1","CA-q1","CA-q10","SINGER","HARMONIC")
OMEGA=2*np.pi*.25
EYE2=np.eye(2)

@dataclass(frozen=True)
class Model:
    F: np.ndarray
    Q: np.ndarray
    T: np.ndarray
    P0: np.ndarray
    future: np.ndarray
    generator: np.ndarray
    diffusion: np.ndarray

def van_loan(generator,diffusion,dt):
    n=len(generator)
    block=np.block([[generator,diffusion],[np.zeros((n,n)),-generator.T]])
    e=expm(block*dt)
    F=e[:n,:n]
    Q=e[:n,n:]@F.T
    return F,(Q+Q.T)/2

@lru_cache(maxsize=6)
def model(name):
    n=2 if name=="CV" else 4 if name=="HARMONIC" else 3
    g=np.eye(n,k=1)
    Qc=np.zeros_like(g)
    T=np.eye(3,n)
    p=[R,.25,1.][:n]
    if name=="HARMONIC":
        g=np.array([[0.,1,1,0],[0,0,0,0],[0,0,0,OMEGA],[0,0,-OMEGA,0]])
        Qc=np.diag([0.,.05,.02,.02])
        T=np.array([[1.,0,0,0],[0,1,1,0],[0,0,0,OMEGA]])
        p=[R,.25,.25,.25]
    elif name=="SINGER":
        g[-1,-1]=-1.
        Qc[-1,-1]=.5
    else:
        Qc[-1,-1]=.5 if name=="CV" else float(name[4:])
    if name in ("SINGER","HARMONIC"):
        F,Q=van_loan(g,Qc,DELTA)
    else:
        F,Q=estimator_matrices(n,DELTA)
        if n==3:
            Q*=Qc[-1,-1]
    future=np.asarray([T[:2]@np.linalg.matrix_power(F,k) for k in range(25)])
    return Model(F,Q,T,np.diag(p),future,g,Qc)

def names_for(method):
    name=method.rsplit("-",1)[0]
    return NAMES[:5] if name=="MMAE-GENERIC" else NAMES if name=="MMAE-PERIODIC" else (name,)

class Component:
    def __init__(self,m):
        self.model=m
        self.x=np.zeros((len(m.F),2))
        self.P=m.P0.copy()
        self.ix=np.eye(len(m.F))

    def predict(self):
        m=self.model
        self.x=m.F@self.x
        self.P=m.F@self.P@m.F.T+m.Q

    def observe(self,z):
        v=z-self.x[0]
        s=self.P[0,0]+R
        nis=float(v@v/s)
        gain=self.P[:,0]/s
        self.x+=gain[:,None]*v
        F=self.ix.copy()
        F[:,0]-=gain
        self.P=F@self.P@F.T+R*np.outer(gain,gain)
        return -.5*(nis+2*np.log(s)+2*np.log(2*np.pi)),nis

class Bank:
    def __init__(self,names):
        self.names=names
        self.components=[Component(model(n)) for n in names]
        self.log_weight=np.full(len(names),-np.log(len(names)))
        self.weights=np.exp(self.log_weight)
        self.last=None
        self.tick=None
        self.nis=np.full(len(names),-1.)
        self.ll=np.zeros(len(names))
        self.cache=None

    def ingest(self,tick,z):
        if self.tick is None:
            assert tick==0 and z is not None
            for c in self.components:
                c.x[0]=z
        else:
            assert tick-self.tick==10
            self.nis.fill(-1.)
            self.ll.fill(0.)
            for j,c in enumerate(self.components):
                c.predict()
                if z is not None:
                    self.ll[j],self.nis[j]=c.observe(z)
            if z is not None and len(self.names)>1:
                self.log_weight+=self.ll
                self.log_weight-=logsumexp(self.log_weight)
                self.weights=np.exp(self.log_weight)
        if z is not None:
            self.last=tick
        self.tick=tick
        self.cache=None

    def moments(self):
        if self.cache is None:
            mean_i=np.asarray([(c.model.T@c.x).ravel() for c in self.components])
            bar=self.weights@mean_i
            err=mean_i-bar
            per=np.asarray([c.model.T@c.P@c.model.T.T for c in self.components])
            within=np.kron(np.einsum("j,jik->ik",self.weights,per),EYE2)
            between=(err.T*self.weights)@err
            self.cache=bar,within,between,mean_i,per
        return self.cache

    def state(self,tick):
        bar,w,b,*_=self.moments()
        cov=w[:2,:2]+b[:2,:2]
        sigma=np.sqrt(cov[0,0]) if len(self.names)==1 else np.sqrt(np.linalg.eigvalsh(cov)[-1])
        return bar[:2],bar[2:4],bar[4:6],float(sigma),(tick-self.last)/HZ

    def future(self,ks):
        x=sum(w*(c.model.future[ks]@c.x) for w,c in zip(self.weights,self.components))
        return x[:,0],x[:,1]

    def diagnostic(self):
        bar,w,b,permean,pervar=self.moments()
        return (np.r_[self.tick,bar,w[:2,:2].ravel(),b[:2,:2].ravel(),
                     (w+b)[:4,:4].ravel()],
                np.stack([self.log_weight,self.ll,self.nis,permean[:,0],permean[:,1],pervar[:,0,0]],axis=1))
