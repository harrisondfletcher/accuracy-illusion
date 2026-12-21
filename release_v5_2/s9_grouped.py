"""Table S9. Paired agent bootstrap and grouped cross-validation, revision 5.2.
Run from this directory with Python 3.12 and requirements-simulation.txt.
The archived agents, generator, settings and primary statistic are unchanged.
"""
import os
for key in ['VECLIB_MAXIMUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[key]='1'
import argparse, json, csv, hashlib, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.interpolate import BSpline
from sklearn.model_selection import KFold

ROOT=Path(__file__).resolve().parent
INPUT=ROOT/'results/coupling_sweep_agents.json'
ALPHA=np.logspace(-3,3,13)
NAMES=['B_min','V_eff','C2','R','U']
LEVEL=[0.,.3,.6,.9]
SEED=520026
N=2000
FOLDS=10
B=2000
def load():
    a=np.asarray(json.loads(INPUT.read_text()),float).reshape(4,N,18)
    assert np.all(a[:,:,0]==np.array(LEVEL)[:,None]) and np.all(a[:,:,1]==np.arange(1,N+1))
    assert np.isfinite(a).all()
    return a[:,:,8:13],a[:,:,13:18]
A,BOTH=load()
def ridge_predict(x, y, w, test):
    # Each row represents a distinct agent. w is its integer bootstrap count.
    # Grouped leave-one-out error deletes the whole weight, including all copies.
    n=w.sum()
    mu=(w@x)/n
    mean=(w@y)/n
    xc=x-mu
    gram=xc.T@(w[:,None]*xc)
    eig,V=np.linalg.eigh(gram)
    eig=np.maximum(eig,0)
    q=xc@V
    rhs=q.T@(w*(y-mean))
    inverse=1/(eig[:,None]+ALPHA)
    beta=rhs[:,None]*inverse
    resid=(y-mean)[:,None]-q@beta
    leverage=w[:,None]*(1/n+(q*q)@inverse)
    errors=w@np.square(resid/np.maximum(1-leverage,1e-12))
    k=np.argmin(errors)
    return mean+(test-mu)@(V@beta[:,k])
def features(x,train,w):
    # Equivalent to StandardScaler, cubic SplineTransformer(5 uniform knots)
    # with constant extrapolation and PolynomialFeatures(interaction_only=True).
    t=x[train]
    mean=w@t/w.sum()
    sd=np.sqrt(w@((t-mean)**2)/w.sum())
    z=(x-mean)/np.where(sd>0,sd,1)
    low=z[train].min(0)
    high=z[train].max(0)
    assert np.all(high>low)
    a=np.clip(4*(z-low)/(high-low),0,4)
    spl=BSpline(np.arange(-3.,8.),np.eye(7),3)(a)
    return np.column_stack([spl.reshape(len(x),-1),z,z[:,I]*z[:,J]])
I,J=np.triu_indices(5,1)
COLS=[np.r_[np.repeat(np.arange(5)!=k,7),np.arange(5)!=k,(I!=k)&(J!=k)] for k in range(5)]
LIN=[np.arange(5)!=k for k in range(5)]
def evaluate(task):
    li,b=task
    rng=np.random.default_rng([SEED,li,b])
    if b:
        counts=np.bincount(rng.integers(N,size=N),minlength=N)
    else:
        counts=np.ones(N,dtype=int)
    ids=np.flatnonzero(counts)
    w=counts[ids].astype(float)
    a=A[li,ids]; yb=BOTH[li,ids]
    def center(x): return x-(w@x)/N
    ac=center(a);bc=center(yb)
    sa=w@(ac*ac);sb=w@(bc*bc)
    rel=(w@(ac*bc))/np.sqrt(sa*sb)
    # Split distinct IDs, never expanded bootstrap rows. Same folds for A and B.
    seed=42+li if not b else int(rng.integers(2**31))
    folds=KFold(FOLDS,shuffle=True,random_state=seed)
    pred=np.empty((2,len(ids),5))
    for tr,te in folds.split(ids):
        wt=w[tr]
        full=features(a,tr,wt)
        for k in range(5):
            x=full[:,COLS[k]]
            pred[1,te,k]=ridge_predict(x[tr],a[tr,k],wt,x[te])
            raw=a[:,LIN[k]]
            t=raw[tr]; mu=wt@t/wt.sum(); my=wt@a[tr,k]/wt.sum()
            tc=t-mu
            coef=np.linalg.solve(tc.T@(wt[:,None]*tc),tc.T@(wt*(a[tr,k]-my)))
            pred[0,te,k]=my+(raw[te]-mu)@coef
    def score(y,ss):
        return 1-np.einsum('i,mij->mj',w,(pred-y)**2)/ss
    r2=score(a,sa)
    cross=score(yb,sb)
    # Cross-administration check uses precisely the A-selected model and prediction.
    best=r2.argmax(0)
    return np.column_stack((rel,r2.T,rel-r2.max(0),cross[best,np.arange(5)]))
def run_block(job):
    li,start,end,path=job
    result=np.array([evaluate((li,b)) for b in range(start,end)])
    assert np.isfinite(result).all()
    np.save(path,result)
    return path
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--out',type=Path,default=ROOT/'rerun')
    args=parser.parse_args()
    out=args.out.resolve();out.mkdir(exist_ok=True,parents=True)
    tag=hashlib.sha256(Path(__file__).read_bytes()+INPUT.read_bytes()).hexdigest()[:12]
    blocks=out/('blocks_'+tag);blocks.mkdir(exist_ok=True)
    jobs=[(l,i,min(i+20,B+1),blocks/f'{l}_{i:04d}.npy') for i in range(1,B+1,20) for l in range(4)]
    start=time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i,path in enumerate(pool.map(run_block,[job for job in jobs if not job[3].exists()]),1):
            if i%8==0 or i==1: print('blocks completed',i,'seconds',round(time.time()-start,1),flush=True)
    rows=[]; draws=[]
    for l in range(4):
        vals=np.concatenate([np.load(path) for li,_,_,path in jobs if li==l])
        assert vals.shape==(B,5,5)
        draws.append(vals)
        point=evaluate((l,0))
        lo,hi=np.percentile(vals,[2.5,97.5],axis=0)
        for j,name in enumerate(NAMES):
            rel,lin,spl,gap,cross=point[j]
            rows.append([LEVEL[l],name,rel,lo[j,0],hi[j,0],lin,spl,max(lin,spl),gap,lo[j,3],hi[j,3],cross,lo[j,4],hi[j,4],*(int(hi[j,3]<c) for c in [.05,.10,.15])])
    np.save(out/'S9_draws.npy',np.stack(draws))
    with (out/'S9.csv').open('w',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow('r measure reliability rel_low rel_high linear_R2 spline_R2 best_R2 gap gap_low gap_high cross_R2 cross_low cross_high below_05 below_10 below_15'.split())
        writer.writerows(rows)
    print('Completed',len(rows),'rows,',B,'paired bootstrap draws per level.')
if __name__=='__main__': main()
