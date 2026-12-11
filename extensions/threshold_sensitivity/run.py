"""Additive secondary analysis. From the repository root: python extensions/threshold_sensitivity/run.py --out <new-directory>"""
import argparse,csv,hashlib,json,math,platform,sys
from pathlib import Path
from statistics import mean
from collections import Counter,defaultdict
from itertools import product
sys.dont_write_bytecode=True
import numpy as np, scipy
from scipy.optimize import milp, Bounds, LinearConstraint
HERE=Path(__file__).resolve().parent
arg=argparse.ArgumentParser();arg.add_argument('--root',type=Path,default=HERE.parents[1]);arg.add_argument('--out',type=Path,required=True);args=arg.parse_args();root=args.root.resolve();out=args.out.resolve()
manifest=json.loads((HERE/'input_hashes.json').read_text());sha=lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
for f,h in manifest.items():
 if sha(root/f)!=h: raise ValueError('Input differs: '+f)
out.mkdir(parents=True,exist_ok=False)
sys.path.insert(0,str(root/'primary/code'));import run_v2_coverage_science as published
base=published.base;EPS=1e-12
read=lambda f:list(csv.DictReader((root/f).open(encoding='utf8')))
def save(f,rows):
 with (out/f).open('w',newline='',encoding='utf8') as fp:
  wr=csv.DictWriter(fp,rows[0]);wr.writeheader();wr.writerows(rows)
instances=json.loads((root/'primary/data/instances.json').read_text());methods=['Coverage','Pair + swap'];rows=[r for r in read('primary/reference/allocations.csv') if r['method'] in methods];ref={(r['instance'],int(r['budget'])):float(r['risk_ref']) for r in read('experiments/cover-cost/out/results.csv')};over={ (r['id'],r['template']):float(r['risk']) for r in read('experiments/route-overlap/results.csv')};interaction=[];sens=[];diag=[];overlap=[];elec=[];solves=[]
def effects(id,design,metric,values,b0,b1,a0,a1):
 y=[values[b,a] for b,a in [(b0,a0),(b1,a0),(b0,a1),(b1,a1)]];interaction.append(dict(instance=id,design=design,metric=metric,b0=b0,b1=b1,a0=a0,a1=a1,y00=y[0],y10=y[1],y01=y[2],y11=y[3],interaction=(y[3]-y[2])-(y[1]-y[0])))
for i in instances:
 id=i['id'];cs=i['controls'];n=len(cs);small=n<=10;routes=i['routes'];lo=[c['bounds'][0] for c in cs];cost=np.array([c['cost'] for c in cs]);A=np.array([[j in r for j in range(n)] for r in routes],float); W=A*(-np.log1p(-np.array(lo)));relevant=[r for r in rows if r['instance']==id];cache={}
 if small:
  masks=range(1<<n);cc=[base.cost(m,i) for m in masks];rr=[base.risk(m,i,lo) for m in masks];vals=defaultdict(dict)
  for lam in [.5,1.,1.5]:
   # Unique decrement on the original discrete support, including clipped observations.
   dec=[]
   for c,l in zip(cs,lo):
    ds=[d for d in [.1,.3,.5] if abs(max(.05,c['nominal']-d)-l)<EPS];assert len(ds)==1;dec.append(ds[0])
   e=[max(.05,c['nominal']-lam*d) for c,d in zip(cs,dec)];risks=[base.risk(m,i,e) for m in masks];
   for b in range(7):
    v=min(x for x,c in zip(risks,cc) if c<=b);vals['optimum'][b,lam]=v
    for name,mask in zip(methods,[published.coverage(i,b,e),published.comp.solve(i,b,e,True)]):
     y=risks[mask];gap=y-v;vals[name+' gap'][b,lam]=gap;sens.append(dict(instance=id,budget=b,severity=lam,method=name,mask=mask,optimum=v,risk=y,gap=gap,at_floor=sum(x==.05 for x in e)))
     if lam==1:
      orig=next(r for r in relevant if int(r['budget'])==b and r['method']==name);assert mask==int(orig['mask']) and abs(v-float(orig['optimum']))<EPS and abs(y-float(orig['risk']))<EPS
  for metric,g in vals.items():effects(id,'budget_severity',metric,g,2,6,.5,1.5)
  if n==10:
   g={}
   for k,label in [(2,'concentrated'),(3,'dispersed')]:
    scenario={**i,'routes':[[s,(s+1)%10,(s+k)%10] for s in range(10)]};risks=[base.risk(m,scenario,lo) for m in masks];
    for b in range(9):
     g[b,k]=min(y for y,c in zip(risks,cc) if c<=b);overlap.append(dict(instance=id,budget=b,k=k,optimum=g[b,k]));
     if b==4:assert abs(g[b,k]-over[id,label])<EPS
   effects(id,'budget_overlap','optimum',g,4,8,2,3)
 for r in relevant:
  b=int(r['budget']);m=int(r['mask']);risk=float(r['risk']);v=ref[id,b];
  if risk-v<=EPS:continue
  if (b,m) not in cache:
   old=np.array([m>>j&1 for j in range(n)]);left=b-int(cost@old);route=np.array([math.prod(1-lo[j] for j in path if old[j]) for path in routes]);active=abs(route-max(route))<=EPS;assert abs(max(route)-risk)<EPS
   def opt(obj,mat,lb,cap,tag):
    M=mat;L=lb;U=np.full(len(L),np.inf)
    if cap is not None:M=np.vstack([M,cost]);L=np.r_[L,-np.inf];U=np.r_[U,cap]
    z=milp(obj,integrality=np.ones(n),bounds=Bounds(np.zeros(n),1-old),constraints=LinearConstraint(M,L,U),options={'mip_rel_gap':0});solves.append(dict(instance=id,budget=b,mask=m,task=tag,status=z.status,gap=getattr(z,'mip_gap',None)));assert z.status in (0,2),z.message
    if z.status==2:return None
    x=np.rint(z.x).astype(int);assert np.all(x<=1-old) and np.all(M@x>=L-1e-8) and np.all(M@x<=U+1e-8);q=m|sum(int(bit)<<j for j,bit in enumerate(x));assert base.risk(q,i,lo)<risk-EPS;return int(obj@x)
   mc=opt(cost,A[active],np.ones(sum(active)),None,'strict_cost');size=opt(np.ones(n),A[active],np.ones(sum(active)),left,'affordable_size');target=.9*risk;kt=opt(cost,W,np.maximum(0,-math.log(target)-W@old),None,'target_cost');
   if small:
    ext=[q for q in masks if q&m==m];better=[q for q in ext if rr[q]<risk-EPS];assert mc==min((cc[q]-cc[m] for q in better),default=None);assert size==min(((q^m).bit_count() for q in better if cc[q]<=b),default=None);assert kt==min((cc[q]-cc[m] for q in ext if rr[q]<=target+EPS),default=None)
   cache[b,m]=(left,mc,size,target,kt)
  left,mc,size,target,kt=cache[b,m];diag.append(dict(instance=id,budget=b,method=r['method'],mask=m,risk=risk,reference=v,remaining=left,min_add_cost=mc,min_affordable_size=size,target=target,min_target_cost=kt,diagnosis='replacement necessary' if size is None else 'affordable addition'))
for row in read('service/portfolios.csv'):
 if int(row['slots'])==2:elec.append(row)
g={};sp=[]
for load,q in product([.8,1.,1.2],[.25,.5,.75]):
 subset=[r for r in elec if float(r['load_factor'])==load and float(r['q'])==q];assert len(subset)==6;loss={int(r['mask']):float(r['worst_conditional_MWh']) for r in subset};v=min(loss.values());w=max(loss.values());g[load,q]=w-v;sp.append(dict(load=load,q=q,best_masks=';'.join(str(m) for m in loss if abs(loss[m]-v)<EPS),worst_masks=';'.join(str(m) for m in loss if abs(loss[m]-w)<EPS),best=v,worst=w,spread=w-v))
effects('bus101','load_efficacy','two-slot spread (MWh)',g,.8,1.2,.25,.75)
for f,data in [('diagnostics',diag),('budget_severity',sens),('budget_overlap',overlap),('service',sp),('paired_interactions',interaction),('solver_status',solves)]:save(f+'.csv',data)
# Development-only pilot, defined after inspecting terminal diagnostics. One affordable
# strict extension; lexicographic choice by added cost, resulting risk, then mask.
pilot=[]
for i in instances:
 if len(i['controls'])>10:continue
 e=[c['bounds'][0] for c in i['controls']];items=[(q,base.cost(q,i),base.risk(q,i,e)) for q in range(1<<len(e))]
 for row in rows:
  if row['instance']!=i['id'] or row['method']!='Pair + swap':continue
  m=int(row['mask']);b=int(row['budget']);old=float(row['risk']);c=int(row['cost']); pool=[(cost-c,risk,q) for q,cost,risk in items if cost<=b and q&m==m and risk<old-EPS];delta,risk,q=min(pool,default=(0,old,m));pilot.append(dict(instance=i['id'],budget=b,initial=m,final=q,extra_cost=delta,initial_risk=old,final_risk=risk,optimum=ref[i['id'],b]));assert risk<=old+EPS and risk>=ref[i['id'],b]-EPS
assert len(pilot)==420;save('escape_pilot.csv',pilot);print('pilot improved',sum(x['initial']!=x['final'] for x in pilot),'mean reduction',mean(x['initial_risk']-x['final_risk'] for x in pilot));summary=[]
for design,metric in sorted(set((r['design'],r['metric']) for r in interaction)):
 d=[r['interaction'] for r in interaction if (r['design'],r['metric'])==(design,metric)];summary.append(dict(design=design,metric=metric,n=len(d),mean=mean(d),negative=sum(x<-EPS for x in d),zero=sum(abs(x)<=EPS for x in d),positive=sum(x>EPS for x in d)))
save('interaction_summary.csv',summary);assert len(rows)==888 and len(sens)==2520 and len(overlap)==288 and len(sp)==9
print(summary);print(Counter((r['method'],r['min_affordable_size']) for r in diag));print('targets',Counter('unattainable' if r['min_target_cost'] is None else 'affordable' if r['min_target_cost']<=r['remaining'] else 'over budget' for r in diag));(out/'environment.json').write_text(json.dumps(dict(python=sys.version,platform=platform.platform(),numpy=np.__version__,scipy=scipy.__version__,code=sha(Path(__file__)),inputs=manifest),indent=2));print('PASS')
