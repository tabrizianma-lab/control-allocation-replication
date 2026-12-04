"""Run from any directory; inputs are frozen synthetic allocations and instances."""
from pathlib import Path
import json, platform
import numpy as np, pandas as pd, scipy
from scipy.optimize import Bounds,LinearConstraint as LC,milp
P=Path(__file__).resolve().parent
out=P/'out';out.mkdir(exist_ok=True)
f=pd.read_csv(P/'input/allocations.csv'); rows=[]
def solve(obj,integer,ub,constraints):
    z=milp(obj,integrality=integer,bounds=Bounds(np.zeros(len(obj)),ub),constraints=constraints,options={'mip_rel_gap':0})
    assert z.success and z.mip_gap<1e-9,z.message
    return z
for i in json.loads((P/'input/instances.json').read_text()):
    cs=i['controls'];rs=i['routes'];n=len(cs); assert [c['id'] for c in cs]==list(range(n))
    A=np.array([[j in r for j in range(n)] for r in rs],int);c=np.array([v['cost'] for v in cs]);l=np.array([v['bounds'][0] for v in cs]);u=np.ones(n);weights=A*(-np.log1p(-l)); ID=i['id']
    def score(x): return np.prod(1-A*l*x,axis=1).max()
    def mask(x):return sum(1<<int(j) for j in np.flatnonzero(x))
    cover=solve(c,u,u,LC(A,1,np.inf));xc=cover.x.round();mc=int(c@xc);assert min(A@xc)>=1 and abs(mc-cover.fun)<1e-8
    if n<22:
        X=(np.arange(1<<n)[:,None]>>np.arange(n))%2;costs=X@c; risks=np.array([score(x) for x in X]); assert costs[(X@A.T).min(axis=1)>0].min()==mc
    for b,g in f[f.instance==ID].groupby('budget'):
        z=solve(np.r_[u*0,-1],np.r_[u,0],np.r_[u,np.inf],[LC(np.r_[c,0],0,b),LC(np.c_[weights,-np.ones(len(rs))],0,np.inf)])
        xr=z.x[:-1].round();ref=score(xr);assert c@xr<=b and abs(ref-np.exp(z.fun))<1e-8 and ((ref<1-1e-12)==(mc<=b))
        if n<22:assert abs(risks[costs<=b].min()-ref)<1e-9 and np.allclose(g.optimum,ref,atol=1e-9,rtol=0)
        x=np.zeros(n,int)
        while True:
            gain=A[A@x==0].sum(axis=0);opts=np.flatnonzero((x==0)&(gain>0)&(c<=b-c@x));
            if not len(opts):break
            j=max(opts,key=lambda j:(gain[j]/c[j],-c[j],-j));x[j]=1
        for name,m in list(zip(g.method,g['mask']))+[('Cover/cost',mask(x))]:
            y=(m>>np.arange(n))%2;w=score(y);assert w>=ref-1e-9 and c@y<=b
            if name!='Cover/cost':assert abs(w-g.loc[g.method==name,'risk'].item())<1e-9
            rows.append(dict(instance=ID,n=n,routes=len(rs),budget=b,min_cover_cost=mc,cover_witness=mask(xc),risk_ref=ref,risk_witness=mask(xr),solver_gap=z.mip_gap,method=name,mask=m,cost=c@y,covered=(A@y>0).sum(),full=min(A@y)>0,risk=w,gap=max(0,w-ref)))
d=pd.DataFrame(rows);d.to_csv(out/'results.csv',index=False);d['cohort']=np.where(d.n<22,'small',d.n.astype(str));s=d.groupby(['cohort','method']).agg(pairs=('risk','size'),full=('full','sum'),mean_cost=('cost','mean'),mean_covered=('covered','mean'),mean_risk=('risk','mean'),mean_gap=('gap','mean'),mean_ref=('risk_ref','mean'));s.to_csv(out/'summary.csv');print(s.to_string());print(d[d.method=='Coverage'].groupby('cohort').min_cover_cost.agg(['min','max']));a=d[d.method=='Coverage'].set_index(['cohort','instance','budget']);h=d[d.method=='Cover/cost'].set_index(a.index.names);(a[['cost','covered','risk']]-h[['cost','covered','risk']]).to_csv(out/'paired_Coverage_minus_CoverCost.csv');(out/'environment.txt').write_text(str((platform.python_version(),np.__version__,pd.__version__,scipy.__version__)))
