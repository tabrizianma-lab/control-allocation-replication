"""Run with Python 3.11+; standard library only. Outputs beside script."""
from pathlib import Path
from itertools import combinations
from collections import Counter
from math import prod
from statistics import mean
import csv,json,sys
P=Path(__file__).resolve().parent
rows=[]; pairs=[]; summary=[]
def save(name,data):
    with (P/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=data[0]); w.writeheader();w.writerows(data)
for i in json.loads((P/'instances.json').read_text()):
    cs=i['controls'];n=len(cs)
    if n!=10:continue
    assert [c['id'] for c in cs]==list(range(n)); result=[]
    for label,k in [('concentrated',2),('dispersed',3)]:
        routes=[{j,(j+1)%n,(j+k)%n} for j in range(n)]
        h=Counter(len(a&b) for a,b in combinations(routes,2));assert len(set(map(frozenset,routes)))==10 and all(sum(j in r for r in routes)==3 for j in range(n)); assert sum(t*v for t,v in h.items())==30 and h[2]==(10 if k==2 else 0)
        covers=[]; feasible=[]
        for mask in range(1<<n):
            selected={j for j in range(n) if mask>>j&1};cost=sum(cs[j]['cost'] for j in selected)
            if all(selected&r for r in routes):covers.append((cost,mask))
            if cost<=4:feasible.append((max(prod(1-cs[j]['bounds'][0] for j in sorted(selected&r)) for r in routes),mask))
        mc,cm=min(covers);risk,rm=min(feasible);assert (mc<=4)==(risk<1);result.append((mc,risk));rows.append(dict(id=i['id'],template=label,min_cover_cost=mc,cover_mask=cm,risk=risk,risk_mask=rm,pairs_sharing_two=h[2]))
    pairs.append(dict(id=i['id'],cost_delta=result[0][0]-result[1][0],risk_delta=result[0][1]-result[1][1]))
assert len(pairs)==len(set(p['id'] for p in pairs))==16
for field,delta in [('min_cover_cost','cost_delta'),('risk','risk_delta')]:
    d=[p[delta] for p in pairs];summary.append(dict(metric=field,concentrated=mean(r[field] for r in rows[::2]),dispersed=mean(r[field] for r in rows[1::2]),mean_delta=mean(d),lower=sum(v< -1e-12 for v in d),tie=sum(abs(v)<=1e-12 for v in d),higher=sum(v>1e-12 for v in d)))
save('results.csv',rows); save('paired.csv',pairs);save('summary.csv',summary);print(sys.version,summary)
