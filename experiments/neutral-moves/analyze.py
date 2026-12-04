"""Matched gate experiment. Python standard library. Run: python analyze.py"""
import csv,json,sys
from pathlib import Path
from statistics import mean
from math import prod
P=Path(__file__).resolve().parent
EPS=1e-12
with (P/'allocations.csv').open() as f:ref={(r['instance'],int(r['budget'])):r for r in csv.DictReader(f) if r['method']=='Coverage'}
def solve(i,b,allow):
    routes=i['routes'];cs=i['controls'];q=spent=neutral=0;rr=1.;routebits=[sum(1<<j for j in r) for r in routes]
    while True:
        opts=[]
        for j,c in enumerate(cs):
            bit=1<<j;d=c['cost'];nxt=q|bit
            if q==nxt or spent+d>b:continue
            nr=max(prod(1-cs[k]['bounds'][0] for k in r if nxt>>k&1) for r in routes);new=sum(not(q&r) and bool(bit&r) for r in routebits);gain=rr-nr
            if gain>EPS or (allow and new):opts.append((-round(gain/d,12),-new/d,d,j,nr))
        if not opts:break
        _,_,d,j,nr=min(opts);neutral+=int(rr-nr<=EPS);rr=nr;q|=1<<j;spent+=d
    selected={j for j in range(len(cs)) if q>>j&1};covered=sum(bool(selected.intersection(r)) for r in routes);assert spent==sum(cs[j]['cost'] for j in selected)<=b
    residuals=[1.]*len(routes)
    for j in sorted(selected):
        for k,r in enumerate(routes):
            if j in r:residuals[k]*=1-cs[j]['bounds'][0]
    assert abs(max(residuals)-rr)<=EPS and (allow or neutral==0)
    return dict(mask=q,risk=rr,cost=spent,covered=covered,full=int(covered==len(routes)),neutral_steps=neutral)
def save(name,rows):
    with (P/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
rows=[];blocks=[];summ=[]
for i in json.loads((P/'instances.json').read_text()):
    n=len(i['controls']);cohort='small' if n<=10 else str(n);delta=[]
    for b in range(7) if n<=10 else [n//3]:
        a=solve(i,b,True);s=solve(i,b,False);r=ref[i['id'],b];assert a['mask']==int(r['mask']) and a['cost']==int(r['cost']) and abs(a['risk']-float(r['risk']))<=EPS
        dif=s['risk']-a['risk'];delta.append(dif);rows.append(dict(instance=i['id'],cohort=cohort,budget=b,**{'on_'+k:v for k,v in a.items()},**{'off_'+k:v for k,v in s.items()},strict_minus_enabled=dif))
    blocks.append(dict(instance=i['id'],cohort=cohort,mean_delta=mean(delta)))
assert len(ref)==len(rows)==len(set((r['instance'],r['budget']) for r in rows))==444 and len(blocks)==84
for group in ['small','22','32']:
    vals=[r for r in rows if r['cohort']==group];d=[r['mean_delta'] for r in blocks if r['cohort']==group];summ.append(dict(cohort=group,instances=len(d),cases=len(vals),lower=sum(x>EPS for x in d),tie=sum(abs(x)<=EPS for x in d),higher=sum(x< -EPS for x in d),mean_delta=mean(d),**{k:mean(r[k] for r in vals) for k in ['on_risk','off_risk','on_cost','off_cost']},**{k:sum(r[k] for r in vals) for k in ['on_full','off_full']}))
save('cases.csv',rows);save('seed_effects.csv',blocks);save('summary.csv',summ);print(sys.version,*summ,sep='\n')
