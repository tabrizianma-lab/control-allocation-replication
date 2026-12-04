"""Run from any directory: python /path/to/run.py; never replace prior output."""
from pathlib import Path
from datetime import datetime,timezone
import sys,platform,os,signal,time,json,hashlib,subprocess,statistics
P=Path(__file__).resolve().parent; A=P.parent; sys.path.insert(0,str(A/'neutral-solver')); from gate import solve
subprocess.run([sys.executable, str(A.parent/'verify.py'), '--integrity-only'], check=True)
out=P/datetime.now(timezone.utc).strftime('run_%Y%m%dT%H%M%S%fZ');out.mkdir(); rows=[]; effects=[]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
(out/'environment.json').write_text(json.dumps(dict(python=sys.version,platform=platform.platform(),machine=platform.machine(),logical_cpus=os.cpu_count(),solver=digest(A/'neutral-solver/gate.py'),runner=digest(Path(__file__)),seed=None,deadline_seconds=120),indent=2))
def timeout(*_):raise TimeoutError('120 s wall deadline')
signal.signal(signal.SIGALRM,timeout)
for n in range(1,11):
 name=f'scp4{n}';t=iter(map(int,(A/f'set-cover-data/input/{name}.txt').read_text().split()));m,k=next(t),next(t);c=[next(t) for _ in range(k)];routes=[[next(t)-1 for _ in range(next(t))] for _ in range(m)];i=dict(routes=routes,controls=[dict(cost=d,bounds=[.5,.5]) for d in c]);universal=bool(set.intersection(*map(set,routes)));diff=[];costdiff=[];coverdiff=[]
 for numerator in (1,5,10,20):
  b=sum(c)*numerator//1000;pair=[]
  for allow in (False,True):
   r=dict(instance=name,budget=b,fraction_per_mille=numerator,enabled=allow,universal_column=universal);start=time.monotonic();signal.alarm(120)
   try:
    s=solve(i,b,allow);ids=[j for j in range(k) if s['mask']>>j&1];counts=[len(set(ids).intersection(row)) for row in routes];risk=2.**(-min(counts));spent=sum(c[j] for j in ids);covered=sum(v>0 for v in counts)
    if abs(s['risk']-risk)>1e-12 or s['cost']!=spent or spent>b or covered!=s['covered']:raise ValueError('independent rescore mismatch')
    r.update(status='ok',ids=ids,risk=risk,cost=spent,covered=covered,neutral=s['neutral_steps'])
   except Exception as e:r.update(status=type(e).__name__,error=str(e))
   finally:signal.alarm(0)
   r['seconds']=time.monotonic()-start;pair.append(r);rows.append(r)
   with (out/'arms.jsonl').open('a') as f:print(json.dumps(r),file=f)
  if all(x['status']=='ok' for x in pair):
   a,z=pair;diff.append(a['risk']-z['risk']);costdiff.append(z['cost']-a['cost']);coverdiff.append(z['covered']-a['covered'])
  else:diff.append(None)
 effects.append(dict(instance=name,paired_risk=diff,mean_risk=statistics.mean(diff) if None not in diff else None,enabled_extra_cost=costdiff,enabled_extra_covered=coverdiff))
v=[x['mean_risk'] for x in effects];d=[d for x in effects for d in x['paired_risk'] if d is not None];missing=40-len(d);summary=dict(instances=effects,missing_pairs=missing,bounds=[(sum(d)-missing)/40,(sum(d)+missing)/40]);
if not missing:summary.update(mean=statistics.mean(v),wtl=[sum(x>1e-12 for x in v),sum(abs(x)<=1e-12 for x in v),sum(x< -1e-12 for x in v)],loo=[statistics.mean(v[:j]+v[j+1:]) for j in range(10)])
(out/'summary.json').write_text(json.dumps(summary,indent=2));print(out,summary.get('mean'),summary.get('wtl'),missing)
