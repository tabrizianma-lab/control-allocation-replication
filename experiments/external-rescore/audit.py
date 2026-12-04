"""Audit the already executed Step 12 contrast; stdlib only, no solver imports."""
import csv,json,itertools,statistics
from pathlib import Path
P=Path(__file__).resolve().parent; A=P.parent; ext=A/'set-cover-data/input'; run=A/'external-run/run_20261124T084459332375Z'; fractions=(1,5,10,20)

def main():
    rows=[json.loads(l) for l in (run/'arms.jsonl').read_text().splitlines()]; index={(r['instance'],r['fraction_per_mille'],r['enabled']):r for r in rows};names=['scp4'+str(i) for i in range(1,11)];assert len(rows)==len(index)==80 and set(index)==set(itertools.product(names,fractions,(False,True)))
    saved=json.loads((run/'summary.json').read_text());details=[];effects=[];spends=[]
    for name in names:
        it=iter(map(int,(ext/(name+'.txt')).read_text().split()));n,m=next(it),next(it);assert (n,m)==(200,1000);costs=[next(it) for _ in range(m)];routes=[{next(it)-1 for _ in range(next(it))} for _ in range(n)];assert next(it,None) is None and not set.intersection(*routes);ds=[]
        for f in fractions:
            pair=[]
            for enabled in (False,True):
                r=index[name,f,enabled];ids=set(r['ids']);assert r['status']=='ok' and len(ids)==len(r['ids']) and all(0<=j<m for j in ids) and r['seconds']<=120
                cap=sum(costs)*f//1000;cost=sum(costs[j] for j in ids);hits=[len(s&ids) for s in routes];risk=2**(-min(hits));covered=sum(h>0 for h in hits);assert cap==r['budget'] and cost==r['cost']<=cap and risk==r['risk'] and covered==r['covered'];pair.append((risk,cost));details.append([name,f,cap,enabled,'ok',False,cost,covered,risk])
            ds.append(pair[0][0]-pair[1][0]);spends.append(pair[1][1]-pair[0][1])
        assert ds==next(a['paired_risk'] for a in saved['instances'] if a['instance']==name);effects.append(statistics.mean(ds))
    mean=statistics.mean(effects);assert mean==saved['mean'];loo=[statistics.mean(effects[:j]+effects[j+1:]) for j in range(10)];assert max(abs(a-b) for a,b in zip(loo,saved['loo']))<1e-12
    with (P/'external_results.csv').open('w', encoding='utf-8', newline='') as h:
        w=csv.writer(h);w.writerow('matrix per_mille budget neutral_enabled status excluded cost covered risk'.split());w.writerows(details)
    (P/'summary.json').write_text(json.dumps(dict(arms=len(details),failed=[],excluded=[],matrix_effects=dict(zip(names,effects)),mean_risk_difference=mean,mean_extra_spending=statistics.mean(spends),leave_one_out_range=[min(loo),max(loo)]),indent=2), encoding='utf-8', newline='\n')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    main()
